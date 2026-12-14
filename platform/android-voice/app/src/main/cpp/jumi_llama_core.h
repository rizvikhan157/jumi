// Jumi llama core (beast slice 46): shared abort/decode/generate logic
// extracted from the JNI-only bridge so the exact same code compiles
// and runs on a host (no jni.h, no android/log.h) for the host runtime
// proof of slice-44 conditions (a)-runtime and (b). The Android JNI
// bridge (jumi_llama_jni.cpp) is a thin wrapper over this core; the
// host harness (cpp/host_test/) calls it directly. Android behaviour
// is unchanged: abort callback + Jumi-owned state are installed in the
// context params BEFORE the first decode (slice 24), sampling values
// are explicit (slice 44), context is clamped DOWN to the trained
// size, and the chat-template path keeps the Jumi CHATML fallback.
//
// Timeout design (slice 24, unchanged): mid-flight only the atomic
// flag inside AbortState is flipped (watchdog thread). The abort
// callback is a single atomic load plus a counter increment (slice 46
// adds the counter so a host proof can assert the callback fired;
// the increment is one relaxed atomic op on the ggml compute thread,
// no locks, no llama API calls). llama_process returning 2 means
// abandonment (timeout), never a fatal error and never ggml_abort.

#pragma once

#include <llama.h>

#include <atomic>
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>

namespace jumi_llama {

// Explicit sampling parameters (slice 44 recorded choice; set here in
// the core, never inherited from llama-common defaults).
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
    std::atomic<long long> callback_count{0};
    void reset(bool aborted = false) {
        abort.store(aborted, std::memory_order_relaxed);
        callback_count.store(0, std::memory_order_relaxed);
    }
};

// Counted abort callback (slice 46): one relaxed counter increment
// plus the single atomic load the slice-24 design allows. Installed
// in the context params before any decode; see load_engine.
bool abort_callback(void * data);

struct Engine {
    llama_model * model = nullptr;
    llama_context * ctx = nullptr;
    llama_batch_ext * batch = nullptr;
    AbortState abort;
    std::mutex mutex;
};

// Load a GGUF by direct path (CPU only, n_gpu_layers=0) with the
// abort callback installed BEFORE llama_init_from_model and the
// requested context clamped DOWN to the trained size. Locks internally.
bool load_engine(Engine & engine, const char * path, int32_t n_ctx_req,
                 int32_t n_threads);
void free_engine(Engine & engine);

// Decode tokens at start_pos; returns the raw llama_process code:
// 0 = ok, 2 = abandonment (abort callback fired, slice 24), -1 =
// setup failure. Callers that only care about success treat rc != 0
// as failure, exactly as the slice-44 bridge did.
int32_t decode_tokens_rc(Engine & engine,
                         const std::vector<llama_token> & tokens,
                         llama_pos start_pos, bool compute_last_logit);

const char * chat_template_of(llama_model * model);
bool has_chat_template(llama_model * model);
// Render one user prompt: model chat template via the legacy
// use_jinja=false path when present, else the Jumi CHATML fallback.
std::string format_prompt_for_model(llama_model * model,
                                    const std::string & prompt);

// Tokenize with the bridge contract: add_special=true,
// parse_special=false. Returns the token count (<= 0 on failure).
int32_t tokenize_text(llama_model * model, const std::string & text,
                      std::vector<llama_token> & out);
std::string detokenize_one(llama_model * model, llama_token id);

struct GenerateResult {
    std::string text;
    int32_t tokens_generated = 0;
    int32_t last_decode_rc = 0;
    long long callback_count = 0;
    long long elapsed_ms = 0;
    bool aborted = false;
};

// One bounded synchronous generation (the slice-44 bridge semantics):
// watchdog flips only the abort atomic at timeout_ms (0 = no watchdog),
// explicit sampler chain top_k/top_p/min_p/temp/dist(seed).
GenerateResult generate_text(Engine & engine, const std::string & prompt,
                             int32_t max_tokens, int64_t timeout_ms,
                             uint32_t seed);

} // namespace jumi_llama
