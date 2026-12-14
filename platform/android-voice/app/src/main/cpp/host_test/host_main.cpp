// Host runtime proof (beast slice 46): exercises the shared core
// (../jumi_llama_core.cpp) on a host against a real pinned test GGUF
// (+ a temp template-stripped copy) to settle slice-44 conditions:
//
//  (a) runtime abort: a watchdog thread flips ONLY the abort atomic
//      mid-decode; the counted abort callback (installed before
//      llama_init_from_model by load_engine) must fire and
//      llama_process must return 2 (abandonment) within bounded
//      elapsed -- proven TWICE, plus a non-abort control that
//      generates >= 1 token (cap 8, seed 42) to show decode works.
//  (b) chat template: llama_model_chat_template non-null on the
//      primary GGUF, llama_chat_apply_template (use_jinja=false)
//      renders the ChatML markers, the rendered prompt tokenizes,
//      and a generated token detokenizes; on the stripped copy the
//      template is null and the core fallback produces the exact
//      Jumi CHATML string.
//
// Exit 0 iff every assertion held. All numbers are printed as PROOF
// lines for the CI log (pin/GGUF hash are verified by the CI step
// before this binary runs; sizes are checked there too). This binary
// is host-only test tooling: it never ships in the APK, and the test
// GGUF is never tracked, shipped or slotted as Jumi weights.

#include "jumi_llama_core.h"

#include <chrono>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

namespace {

int g_failures = 0;

void require(bool ok, const char * what) {
    std::printf("PROOF %s=%d\n", what, ok ? 1 : 0);
    std::fflush(stdout);
    if (!ok) {
        ++g_failures;
    }
}

void quiet_log(enum ggml_log_level level, const char * text, void * /*user*/) {
    if (level == GGML_LOG_LEVEL_ERROR) {
        std::fprintf(stderr, "%s", text);
    }
}

bool contains(const std::string & hay, const char * needle) {
    return hay.find(needle) != std::string::npos;
}

} // namespace

int main(int argc, char ** argv) {
    if (argc != 3) {
        std::fprintf(stderr, "usage: jumi_host_proof GGUF GGUF_NO_TEMPLATE\n");
        return 2;
    }
    const char * gguf = argv[1];
    const char * gguf_no_template = argv[2];

    llama_log_set(quiet_log, nullptr);
    llama_backend_init();

    jumi_llama::Engine engine;
    require(jumi_llama::load_engine(engine, gguf, 2048, 4), "load_primary");
    if (engine.model == nullptr) {
        std::printf("HOSTPROOF_FAIL load failed\n");
        return 1;
    }

    // --- (b) present-template half -------------------------------------
    const char * tmpl = jumi_llama::chat_template_of(engine.model);
    require(tmpl != nullptr, "template_present");
    const std::string prompt = "Say hello in one short sentence.";
    if (tmpl != nullptr) {
        llama_chat_message msg{ "user", prompt.c_str() };
        const int32_t needed = llama_chat_apply_template(
            tmpl, &msg, 1, /*add_ass=*/true, nullptr, 0);
        require(needed > 0, "apply_template_sizing");
        std::string rendered;
        if (needed > 0) {
            std::vector<char> buf((size_t) needed + 1);
            const int32_t written = llama_chat_apply_template(
                tmpl, &msg, 1, /*add_ass=*/true, buf.data(),
                (int32_t) buf.size());
            require(written > 0 && written < (int32_t) buf.size(),
                    "apply_template_render");
            if (written > 0) {
                rendered.assign(buf.data(), (size_t) written);
            }
        }
        require(contains(rendered, "<|im_start|>user"), "render_im_start_user");
        require(contains(rendered, "<|im_end|>"), "render_im_end");
        require(contains(rendered, "<|im_start|>assistant"), "render_im_start_assistant");
        std::vector<llama_token> toks;
        const int32_t n_toks = jumi_llama::tokenize_text(engine.model, rendered, toks);
        std::printf("PROOF rendered_tokens=%d\n", (int) n_toks);
        require(n_toks > 0, "render_tokenizes");
        const std::string formatted = jumi_llama::format_prompt_for_model(
            engine.model, prompt);
        require(contains(formatted, "<|im_start|>user"), "core_format_markers");
    }

    // --- (a) non-abort control (timeout disabled, cap 8, seed 42) -------
    const jumi_llama::GenerateResult control =
        jumi_llama::generate_text(engine, prompt, 8, 0, 42);
    std::printf("PROOF control_tokens=%d control_text_len=%zu control_rc=%d "
                "control_callbacks=%lld control_elapsed_ms=%lld\n",
                (int) control.tokens_generated, control.text.size(),
                (int) control.last_decode_rc, control.callback_count,
                control.elapsed_ms);
    require(control.tokens_generated >= 1, "control_generates");
    require(!control.text.empty(), "control_text_nonempty");
    require(!control.aborted, "control_not_aborted");

    // --- (a) runtime abort, twice ---------------------------------------
    std::string long_text;
    for (int i = 0; i < 160; ++i) {
        long_text += "Hello world, this is a fairly long prompt for abort testing. ";
    }
    std::vector<llama_token> long_tokens;
    const int32_t n_long = jumi_llama::tokenize_text(engine.model, long_text,
                                                     long_tokens);
    std::printf("PROOF abort_prompt_tokens=%d\n", (int) n_long);
    require(n_long > 512, "abort_prompt_longer_than_one_batch");
    for (int run = 1; run <= 2; ++run) {
        llama_memory_clear(llama_get_memory(engine.ctx), false);
        engine.abort.reset(false);
        const auto started = std::chrono::steady_clock::now();
        std::thread flipper([&engine]() {
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
            engine.abort.abort.store(true, std::memory_order_relaxed);
        });
        const int32_t rc = jumi_llama::decode_tokens_rc(
            engine, long_tokens, 0, /*compute_last_logit=*/true);
        flipper.join();
        const long long elapsed = (long long) std::chrono::duration_cast<
            std::chrono::milliseconds>(std::chrono::steady_clock::now() - started)
                                      .count();
        const long long callbacks =
            engine.abort.callback_count.load(std::memory_order_relaxed);
        std::printf("PROOF abort_run=%d rc=%d callbacks=%lld elapsed_ms=%lld "
                    "deadline_ms=50\n",
                    run, (int) rc, callbacks, elapsed);
        char name[64];
        std::snprintf(name, sizeof(name), "abort%d_return2", run);
        require(rc == 2, name);
        std::snprintf(name, sizeof(name), "abort%d_counter_pos", run);
        require(callbacks > 0, name);
        std::snprintf(name, sizeof(name), "abort%d_bounded", run);
        require(elapsed >= 40 && elapsed < 20000, name);
    }

    jumi_llama::free_engine(engine);

    // --- (b) absent-template half (temp stripped copy) -------------------
    jumi_llama::Engine stripped;
    require(jumi_llama::load_engine(stripped, gguf_no_template, 2048, 4),
            "load_stripped");
    if (stripped.model == nullptr) {
        std::printf("HOSTPROOF_FAIL stripped load failed\n");
        return 1;
    }
    const char * tmpl2 = jumi_llama::chat_template_of(stripped.model);
    require(tmpl2 == nullptr, "stripped_template_absent");
    const std::string fallback =
        jumi_llama::format_prompt_for_model(stripped.model, "Hello");
    const std::string expected =
        "<|im_start|>user\nHello<|im_end|>\n<|im_start|>assistant\n";
    std::printf("PROOF fallback_exact=%d\n", fallback == expected ? 1 : 0);
    require(fallback == expected, "fallback_chatml_exact");
    jumi_llama::free_engine(stripped);

    llama_backend_free();
    if (g_failures == 0) {
        std::printf("HOSTPROOF_OK\n");
        return 0;
    }
    std::printf("HOSTPROOF_FAIL failures=%d\n", g_failures);
    return 1;
}
