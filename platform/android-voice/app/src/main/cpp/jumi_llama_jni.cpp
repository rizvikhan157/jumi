// Jumi-owned thin JNI bridge for the vendored llama.cpp rank-1 runner
// (beast slice 44, Route A: llama + ggml ONLY, no llama-common).
//
// Text-only synchronous surface: init backends from the APK lib dir, load a
// GGUF by direct path, generate ONE bounded answer, unload. The bridge
// proposes nothing, calls no tools and wires no grammar (the
// llama_sampler_init_grammar* surfaces stay unused); whatever text it
// returns can only become an answer-only Proposal on the Python side.
//
// Timeout design (slice 24, implemented here): the ggml abort callback and
// a pointer to Jumi-owned abort state are installed in the context params
// BEFORE the first decode (both setters are plain stores and the in-flight
// compute plan snapshots the pair at compute start, so installing
// mid-flight would race). Mid-flight, only the atomic flag inside that
// state is flipped (by a small watchdog thread at the deadline). The
// callback itself is a single atomic load: cheap, lock-free, no llama API
// calls (it runs on a ggml compute thread, polled per computed graph
// node). llama_process returning 2 means abandonment (timeout), never a
// fatal error and never the ggml_abort path; there is no mid-op
// interruption, so promptness is bounded by the longest single op.
//
// Sampling is explicit (never inherited from common defaults, slice 22):
// top_k=40, top_p=0.95 (min_keep=1), min_p=0.05 (min_keep=1), temp=0.80,
// dist with the caller-supplied seed. Context size is clamped DOWN to the
// model's trained size (the slice-21 example clamp bug is not copied).
// Chat template comes from llama_model_chat_template(model, nullptr) via
// the legacy pre-defined-template path (no jinja parser compiled,
// use_jinja=false); when the model carries no template the bridge falls
// back to a Jumi-owned CHATML rendering (recorded decision, slice 44).

#include <jni.h>

#include <android/log.h>
#include <ggml.h>
#include <llama.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace {

// Explicit sampling parameters (slice 44 recorded choice; these values are
// set here in the bridge, never inherited from llama-common defaults).
constexpr int32_t  kTopK       = 40;
constexpr float    kTopP       = 0.95f;
constexpr float    kMinP       = 0.05f;
constexpr float    kTemp       = 0.80f;
constexpr size_t   kMinKeep    = 1;
constexpr uint32_t kBatchSize  = 512;
constexpr int32_t  kThreadsMin = 1;
constexpr int32_t  kThreadsMax = 8;

struct AbortState {
    std::atomic<bool> abort{false};
};

AbortState g_abort;

bool abort_callback(void * data) {
    // Cheap lock-free poll on the ggml compute thread: one atomic load, no
    // llama API calls, no locks (slice 24 design).
    return static_cast<AbortState *>(data)->abort.load(std::memory_order_relaxed);
}

void android_log_callback(enum ggml_log_level level, const char * text, void * /*user_data*/) {
    int priority = ANDROID_LOG_INFO;
    if (level == GGML_LOG_LEVEL_ERROR) {
        priority = ANDROID_LOG_ERROR;
    } else if (level == GGML_LOG_LEVEL_WARN) {
        priority = ANDROID_LOG_WARN;
    }
    __android_log_print(priority, "jumi-llama", "%s", text);
}

std::mutex g_mutex;
llama_model * g_model = nullptr;
llama_context * g_ctx = nullptr;
llama_batch_ext * g_batch = nullptr;

void free_all_locked() {
    if (g_batch) {
        llama_batch_ext_free(g_batch);
        g_batch = nullptr;
    }
    if (g_ctx) {
        llama_free(g_ctx);
        g_ctx = nullptr;
    }
    if (g_model) {
        llama_model_free(g_model);
        g_model = nullptr;
    }
}

bool decode_tokens(const std::vector<llama_token> & tokens, llama_pos start_pos,
                   bool compute_last_logit) {
    // Returns true on success. A llama_process return of 2 is abandonment
    // (the abort callback fired), surfaced here as failure of this pass.
    const int32_t n = (int32_t) tokens.size();
    for (int32_t i = 0; i < n; i += (int32_t) kBatchSize) {
        const int32_t cur = std::min((int32_t) kBatchSize, n - i);
        llama_batch_ext_clear(g_batch);
        for (int32_t j = 0; j < cur; ++j) {
            const int32_t idx = llama_batch_ext_add_token(g_batch, 0, tokens[i + j]);
            if (idx < 0) {
                return false;
            }
            const llama_pos pos = start_pos + i + j;
            if (!llama_batch_ext_set_pos(g_batch, idx, &pos)) {
                return false;
            }
            const bool want_logit = compute_last_logit && (i + j == n - 1);
            if (want_logit && !llama_batch_ext_set_output_logits(g_batch, idx, true)) {
                return false;
            }
        }
        const int32_t rc = llama_process(g_ctx, LLAMA_PROCESS_TYPE_DECODE, g_batch);
        if (rc != 0) {
            return false; // rc == 2: aborted (timeout); other codes: error
        }
    }
    return true;
}

std::string format_prompt(const std::string & prompt) {
    const char * tmpl = llama_model_chat_template(g_model, nullptr);
    if (tmpl != nullptr) {
        llama_chat_message msg{ "user", prompt.c_str() };
        // Two-pass sizing: the first call reports the required length.
        const int32_t needed = llama_chat_apply_template(
            tmpl, &msg, 1, /*add_ass=*/true, nullptr, 0);
        if (needed > 0) {
            std::vector<char> buf((size_t) needed + 1);
            const int32_t written = llama_chat_apply_template(
                tmpl, &msg, 1, /*add_ass=*/true, buf.data(), (int32_t) buf.size());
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

} // namespace

extern "C" {

JNIEXPORT jboolean JNICALL
Java_dev_jumi_voice_JumiLlamaNative_nativeInit(JNIEnv * env, jobject /*unused*/,
                                               jstring j_native_lib_dir) {
    llama_log_set(android_log_callback, nullptr);
    const char * path = env->GetStringUTFChars(j_native_lib_dir, nullptr);
    if (path != nullptr) {
        ggml_backend_load_all_from_path(path);
        env->ReleaseStringUTFChars(j_native_lib_dir, path);
    }
    llama_backend_init();
    return JNI_TRUE;
}

JNIEXPORT jboolean JNICALL
Java_dev_jumi_voice_JumiLlamaNative_nativeLoad(JNIEnv * env, jobject /*unused*/,
                                               jstring j_path, jint n_ctx_req,
                                               jint n_threads) {
    std::lock_guard<std::mutex> lock(g_mutex);
    free_all_locked();

    llama_model_params model_params = llama_model_default_params();
    model_params.n_gpu_layers = 0; // CPU-only runner (slice 44)

    const char * path = env->GetStringUTFChars(j_path, nullptr);
    if (path == nullptr) {
        return JNI_FALSE;
    }
    g_model = llama_model_load_from_file(path, model_params);
    env->ReleaseStringUTFChars(j_path, path);
    if (g_model == nullptr) {
        return JNI_FALSE;
    }

    // Clamp the requested context DOWN to the trained size (the slice-21
    // example bug assigned the unclamped value after logging otherwise).
    const int32_t trained = llama_model_n_ctx_train(g_model);
    uint32_t n_ctx = (uint32_t) std::max(1, (int) n_ctx_req);
    if (trained > 0) {
        n_ctx = std::min(n_ctx, (uint32_t) trained);
    }

    const int32_t threads = std::max(kThreadsMin, std::min(kThreadsMax, (int) n_threads));

    llama_context_params ctx_params = llama_context_default_params();
    ctx_params.n_ctx = n_ctx;
    ctx_params.n_batch = kBatchSize;
    ctx_params.n_ubatch = kBatchSize;
    ctx_params.n_threads = threads;
    ctx_params.n_threads_batch = threads;
    // Abort callback + Jumi-owned state installed BEFORE any decode
    // (slice 24): only the atomic inside g_abort is flipped mid-flight.
    g_abort.abort.store(false, std::memory_order_relaxed);
    ctx_params.abort_callback = abort_callback;
    ctx_params.abort_callback_data = &g_abort;

    g_ctx = llama_init_from_model(g_model, ctx_params);
    if (g_ctx == nullptr) {
        llama_model_free(g_model);
        g_model = nullptr;
        return JNI_FALSE;
    }
    g_batch = llama_batch_ext_init(g_ctx);
    if (g_batch == nullptr) {
        llama_free(g_ctx);
        g_ctx = nullptr;
        llama_model_free(g_model);
        g_model = nullptr;
        return JNI_FALSE;
    }
    llama_memory_clear(llama_get_memory(g_ctx), false);
    return JNI_TRUE;
}

JNIEXPORT jstring JNICALL
Java_dev_jumi_voice_JumiLlamaNative_nativeGenerate(JNIEnv * env, jobject /*unused*/,
                                                   jstring j_prompt, jint max_tokens,
                                                   jlong timeout_ms, jint seed) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (g_model == nullptr || g_ctx == nullptr || g_batch == nullptr) {
        return env->NewStringUTF("");
    }
    const char * prompt_chars = env->GetStringUTFChars(j_prompt, nullptr);
    if (prompt_chars == nullptr) {
        return env->NewStringUTF("");
    }
    const std::string prompt(prompt_chars);
    env->ReleaseStringUTFChars(j_prompt, prompt_chars);
    if (prompt.empty() || max_tokens <= 0) {
        return env->NewStringUTF("");
    }

    llama_memory_clear(llama_get_memory(g_ctx), false);
    g_abort.abort.store(false, std::memory_order_relaxed);

    // Watchdog: flips ONLY the atomic abort flag at the deadline. It exits
    // promptly when generation finishes (finished flag), so joining never
    // waits out the full timeout.
    std::atomic<bool> finished{false};
    std::thread watchdog;
    if (timeout_ms > 0) {
        watchdog = std::thread([timeout_ms, &finished]() {
            const auto deadline = std::chrono::steady_clock::now() +
                                  std::chrono::milliseconds((long long) timeout_ms);
            while (!finished.load(std::memory_order_relaxed)) {
                if (std::chrono::steady_clock::now() >= deadline) {
                    g_abort.abort.store(true, std::memory_order_relaxed);
                    return;
                }
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
        });
    }

    const std::string formatted = format_prompt(prompt);
    const llama_vocab * vocab = llama_model_get_vocab(g_model);

    std::vector<llama_token> tokens(formatted.size() + 64);
    const int32_t n_tokens = llama_tokenize(
        vocab, formatted.data(), (int32_t) formatted.size(), tokens.data(),
        (int32_t) tokens.size(), /*add_special=*/true, /*parse_special=*/false);
    std::string answer;
    if (n_tokens > 0) {
        tokens.resize((size_t) n_tokens);
        const uint32_t n_ctx = llama_n_ctx(g_ctx);
        // Keep prompt + generation inside the (already clamped) context.
        const int32_t room = (int32_t) n_ctx - 1;
        if ((int32_t) tokens.size() < room) {
            bool ok = decode_tokens(tokens, 0, /*compute_last_logit=*/true);
            llama_pos pos = (llama_pos) tokens.size();
            // Explicit sampler chain (slice 44): top_k, top_p, min_p, temp,
            // then dist(seed) selects the token. No grammar sampler.
            llama_sampler * sampler =
                llama_sampler_chain_init(llama_sampler_chain_default_params());
            llama_sampler_chain_add(sampler, llama_sampler_init_top_k(kTopK));
            llama_sampler_chain_add(sampler, llama_sampler_init_top_p(kTopP, kMinKeep));
            llama_sampler_chain_add(sampler, llama_sampler_init_min_p(kMinP, kMinKeep));
            llama_sampler_chain_add(sampler, llama_sampler_init_temp(kTemp));
            llama_sampler_chain_add(sampler,
                                    llama_sampler_init_dist((uint32_t) seed));
            if (ok) {
                char piece[512];
                for (int32_t i = 0; i < max_tokens && pos < room; ++i) {
                    if (g_abort.abort.load(std::memory_order_relaxed)) {
                        break; // deadline reached between tokens
                    }
                    const llama_token id = llama_sampler_sample(sampler, g_ctx, -1);
                    llama_sampler_accept(sampler, id);
                    if (llama_vocab_is_eog(vocab, id)) {
                        break;
                    }
                    const int32_t len = llama_token_to_piece(
                        vocab, id, piece, (int32_t) sizeof(piece), 0, false);
                    if (len > 0) {
                        answer.append(piece, (size_t) len);
                    }
                    if (!decode_tokens({id}, pos, /*compute_last_logit=*/true)) {
                        break; // includes abort (rc == 2) mid-generation
                    }
                    ++pos;
                }
            }
            llama_sampler_free(sampler);
        }
    }

    finished.store(true, std::memory_order_relaxed);
    if (watchdog.joinable()) {
        watchdog.join();
    }
    return env->NewStringUTF(answer.c_str());
}

JNIEXPORT void JNICALL
Java_dev_jumi_voice_JumiLlamaNative_nativeUnload(JNIEnv * /*env*/, jobject /*unused*/) {
    std::lock_guard<std::mutex> lock(g_mutex);
    free_all_locked();
}

} // extern "C"
