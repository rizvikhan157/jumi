// Jumi llama core implementation (beast slice 46). See jumi_llama_core.h
// for the design contract inherited from the slice-44 bridge.

#include "jumi_llama_core.h"

#include <algorithm>
#include <chrono>
#include <thread>

namespace jumi_llama {

bool abort_callback(void * data) {
    // Cheap lock-free poll on the ggml compute thread (slice 24): one
    // counter increment + one atomic load, no llama API calls, no locks.
    AbortState * state = static_cast<AbortState *>(data);
    state->callback_count.fetch_add(1, std::memory_order_relaxed);
    return state->abort.load(std::memory_order_relaxed);
}

void free_engine(Engine & engine) {
    std::lock_guard<std::mutex> lock(engine.mutex);
    if (engine.batch) {
        llama_batch_ext_free(engine.batch);
        engine.batch = nullptr;
    }
    if (engine.ctx) {
        llama_free(engine.ctx);
        engine.ctx = nullptr;
    }
    if (engine.model) {
        llama_model_free(engine.model);
        engine.model = nullptr;
    }
}

bool load_engine(Engine & engine, const char * path, int32_t n_ctx_req,
                 int32_t n_threads) {
    std::lock_guard<std::mutex> lock(engine.mutex);
    // Free any previous load (same mutex; inline the frees to avoid
    // re-locking in free_engine).
    if (engine.batch) { llama_batch_ext_free(engine.batch); engine.batch = nullptr; }
    if (engine.ctx) { llama_free(engine.ctx); engine.ctx = nullptr; }
    if (engine.model) { llama_model_free(engine.model); engine.model = nullptr; }
    if (path == nullptr) {
        return false;
    }

    llama_model_params model_params = llama_model_default_params();
    model_params.n_gpu_layers = 0; // CPU-only runner (slice 44)

    engine.model = llama_model_load_from_file(path, model_params);
    if (engine.model == nullptr) {
        return false;
    }

    // Clamp the requested context DOWN to the trained size (the slice-21
    // example bug assigned the unclamped value after logging otherwise).
    const int32_t trained = llama_model_n_ctx_train(engine.model);
    uint32_t n_ctx = (uint32_t) std::max(1, (int) n_ctx_req);
    if (trained > 0) {
        n_ctx = std::min(n_ctx, (uint32_t) trained);
    }

    const int32_t threads =
        std::max(kThreadsMin, std::min(kThreadsMax, (int) n_threads));

    llama_context_params ctx_params = llama_context_default_params();
    ctx_params.n_ctx = n_ctx;
    ctx_params.n_batch = kBatchSize;
    ctx_params.n_ubatch = kBatchSize;
    ctx_params.n_threads = threads;
    ctx_params.n_threads_batch = threads;
    // Abort callback + Jumi-owned state installed BEFORE any decode
    // (slice 24): only the atomic inside engine.abort is flipped mid-flight.
    engine.abort.reset(false);
    ctx_params.abort_callback = abort_callback;
    ctx_params.abort_callback_data = &engine.abort;

    engine.ctx = llama_init_from_model(engine.model, ctx_params);
    if (engine.ctx == nullptr) {
        llama_model_free(engine.model);
        engine.model = nullptr;
        return false;
    }
    engine.batch = llama_batch_ext_init(engine.ctx);
    if (engine.batch == nullptr) {
        llama_free(engine.ctx);
        engine.ctx = nullptr;
        llama_model_free(engine.model);
        engine.model = nullptr;
        return false;
    }
    llama_memory_clear(llama_get_memory(engine.ctx), false);
    return true;
}

int32_t decode_tokens_rc(Engine & engine,
                         const std::vector<llama_token> & tokens,
                         llama_pos start_pos, bool compute_last_logit) {
    if (engine.ctx == nullptr || engine.batch == nullptr) {
        return -1;
    }
    // Returns the llama_process code of the failing chunk: 0 on success,
    // 2 for abandonment (the abort callback fired). A return of 2 is
    // abandonment (timeout), never a fatal error and never ggml_abort.
    const int32_t n = (int32_t) tokens.size();
    for (int32_t i = 0; i < n; i += (int32_t) kBatchSize) {
        const int32_t cur = std::min((int32_t) kBatchSize, n - i);
        llama_batch_ext_clear(engine.batch);
        for (int32_t j = 0; j < cur; ++j) {
            const int32_t idx =
                llama_batch_ext_add_token(engine.batch, 0, tokens[i + j]);
            if (idx < 0) {
                return -1;
            }
            const llama_pos pos = start_pos + i + j;
            if (!llama_batch_ext_set_pos(engine.batch, idx, &pos)) {
                return -1;
            }
            const bool want_logit = compute_last_logit && (i + j == n - 1);
            if (want_logit &&
                !llama_batch_ext_set_output_logits(engine.batch, idx, true)) {
                return -1;
            }
        }
        const int32_t rc =
            llama_process(engine.ctx, LLAMA_PROCESS_TYPE_DECODE, engine.batch);
        if (rc != 0) {
            return rc; // rc == 2: aborted (timeout); other codes: error
        }
    }
    return 0;
}

const char * chat_template_of(llama_model * model) {
    if (model == nullptr) {
        return nullptr;
    }
    return llama_model_chat_template(model, nullptr);
}

bool has_chat_template(llama_model * model) {
    return chat_template_of(model) != nullptr;
}

std::string format_prompt_for_model(llama_model * model,
                                    const std::string & prompt) {
    const char * tmpl = llama_model_chat_template(model, nullptr);
    if (tmpl != nullptr) {
        llama_chat_message msg{ "user", prompt.c_str() };
        // Two-pass sizing: the first call reports the required length.
        const int32_t needed = llama_chat_apply_template(
            tmpl, &msg, 1, /*add_ass=*/true, nullptr, 0);
        if (needed > 0) {
            std::vector<char> buf((size_t) needed + 1);
            const int32_t written = llama_chat_apply_template(
                tmpl, &msg, 1, /*add_ass=*/true, buf.data(),
                (int32_t) buf.size());
            if (written > 0 && written < (int32_t) buf.size()) {
                return std::string(buf.data(), (size_t) written);
            }
        }
        // Fall through to the CHATML fallback if templating failed.
    }
    // Jumi-owned CHATML fallback (recorded slice-44 decision): used only
    // when the GGUF carries no chat template we can apply.
    return "<|im_start|>user\n" + prompt + "<|im_end|>\n<|im_start|>assistant\n";
}

int32_t tokenize_text(llama_model * model, const std::string & text,
                      std::vector<llama_token> & out) {
    if (model == nullptr) {
        return -1;
    }
    const llama_vocab * vocab = llama_model_get_vocab(model);
    out.assign(text.size() + 64, 0);
    const int32_t n_tokens = llama_tokenize(
        vocab, text.data(), (int32_t) text.size(), out.data(),
        (int32_t) out.size(), /*add_special=*/true, /*parse_special=*/false);
    if (n_tokens > 0) {
        out.resize((size_t) n_tokens);
    } else {
        out.clear();
    }
    return n_tokens;
}

std::string detokenize_one(llama_model * model, llama_token id) {
    if (model == nullptr) {
        return "";
    }
    const llama_vocab * vocab = llama_model_get_vocab(model);
    char piece[512];
    const int32_t len = llama_token_to_piece(vocab, id, piece,
                                             (int32_t) sizeof(piece), 0, false);
    if (len <= 0) {
        return "";
    }
    return std::string(piece, (size_t) len);
}

GenerateResult generate_text(Engine & engine, const std::string & prompt,
                             int32_t max_tokens, int64_t timeout_ms,
                             uint32_t seed) {
    GenerateResult result;
    std::lock_guard<std::mutex> lock(engine.mutex);
    const auto started = std::chrono::steady_clock::now();
    auto finish = [&]() {
        result.elapsed_ms = (long long) std::chrono::duration_cast<
            std::chrono::milliseconds>(std::chrono::steady_clock::now() -
                                       started)
                                .count();
        result.callback_count =
            engine.abort.callback_count.load(std::memory_order_relaxed);
        return result;
    };
    if (engine.model == nullptr || engine.ctx == nullptr ||
        engine.batch == nullptr || prompt.empty() || max_tokens <= 0) {
        return finish();
    }

    llama_memory_clear(llama_get_memory(engine.ctx), false);
    engine.abort.reset(false);

    // Watchdog: flips ONLY the atomic abort flag at the deadline. It exits
    // promptly when generation finishes (finished flag), so joining never
    // waits out the full timeout.
    std::atomic<bool> finished{false};
    std::thread watchdog;
    if (timeout_ms > 0) {
        watchdog = std::thread([timeout_ms, &finished, &engine]() {
            const auto deadline = std::chrono::steady_clock::now() +
                                  std::chrono::milliseconds((long long) timeout_ms);
            while (!finished.load(std::memory_order_relaxed)) {
                if (std::chrono::steady_clock::now() >= deadline) {
                    engine.abort.abort.store(true, std::memory_order_relaxed);
                    return;
                }
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
        });
    }

    const std::string formatted = format_prompt_for_model(engine.model, prompt);
    std::vector<llama_token> tokens;
    const int32_t n_tokens = tokenize_text(engine.model, formatted, tokens);
    if (n_tokens > 0) {
        const llama_vocab * vocab = llama_model_get_vocab(engine.model);
        const uint32_t n_ctx = llama_n_ctx(engine.ctx);
        // Keep prompt + generation inside the (already clamped) context.
        const int32_t room = (int32_t) n_ctx - 1;
        if ((int32_t) tokens.size() < room) {
            int32_t rc = decode_tokens_rc(engine, tokens, 0,
                                          /*compute_last_logit=*/true);
            result.last_decode_rc = rc;
            llama_pos pos = (llama_pos) tokens.size();
            // Explicit sampler chain (slice 44): top_k, top_p, min_p, temp,
            // then dist(seed) selects the token. No grammar sampler.
            llama_sampler * sampler =
                llama_sampler_chain_init(llama_sampler_chain_default_params());
            llama_sampler_chain_add(sampler, llama_sampler_init_top_k(kTopK));
            llama_sampler_chain_add(sampler,
                                    llama_sampler_init_top_p(kTopP, kMinKeep));
            llama_sampler_chain_add(sampler,
                                    llama_sampler_init_min_p(kMinP, kMinKeep));
            llama_sampler_chain_add(sampler, llama_sampler_init_temp(kTemp));
            llama_sampler_chain_add(sampler,
                                    llama_sampler_init_dist(seed));
            if (rc == 0) {
                for (int32_t i = 0; i < max_tokens && pos < room; ++i) {
                    if (engine.abort.abort.load(std::memory_order_relaxed)) {
                        result.aborted = true;
                        break; // deadline reached between tokens
                    }
                    const llama_token id = llama_sampler_sample(sampler, engine.ctx, -1);
                    llama_sampler_accept(sampler, id);
                    if (llama_vocab_is_eog(vocab, id)) {
                        break;
                    }
                    result.text += detokenize_one(engine.model, id);
                    ++result.tokens_generated;
                    rc = decode_tokens_rc(engine, {id}, pos,
                                          /*compute_last_logit=*/true);
                    result.last_decode_rc = rc;
                    if (rc != 0) {
                        if (rc == 2) {
                            result.aborted = true;
                        }
                        break; // includes abort (rc == 2) mid-generation
                    }
                    ++pos;
                }
            } else if (rc == 2) {
                result.aborted = true;
            }
            llama_sampler_free(sampler);
        }
    }

    finished.store(true, std::memory_order_relaxed);
    if (watchdog.joinable()) {
        watchdog.join();
    }
    return finish();
}

} // namespace jumi_llama
