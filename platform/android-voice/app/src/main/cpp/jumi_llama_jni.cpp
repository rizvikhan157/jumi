// Jumi-owned thin JNI bridge for the vendored llama.cpp rank-1 runner
// (beast slice 44, Route A: llama + ggml ONLY, no llama-common).
// Beast slice 46 extracted the abort/decode/generate logic into the
// shared host-compilable core (jumi_llama_core.h/.cpp, no jni.h, no
// android/log.h) so the host harness can prove conditions (a)-runtime
// and (b); this file keeps only the Android/JNI surface (android log
// callback, backend load from the APK lib dir, JNI string marshaling)
// and delegates everything else to the core. Android behaviour is
// unchanged from slice 44.
//
// Text-only synchronous surface: init backends from the APK lib dir, load a
// GGUF by direct path, generate ONE bounded answer, unload. The bridge
// proposes nothing, calls no tools and wires no grammar (the
// llama_sampler_init_grammar* surfaces stay unused); whatever text it
// returns can only become an answer-only Proposal on the Python side.

#include <jni.h>

#include <android/log.h>

#include "jumi_llama_core.h"

#include <cstdint>

namespace {

using jumi_llama::Engine;
using jumi_llama::free_engine;
using jumi_llama::generate_text;
using jumi_llama::load_engine;

void android_log_callback(enum ggml_log_level level, const char * text, void * /*user_data*/) {
    int priority = ANDROID_LOG_INFO;
    if (level == GGML_LOG_LEVEL_ERROR) {
        priority = ANDROID_LOG_ERROR;
    } else if (level == GGML_LOG_LEVEL_WARN) {
        priority = ANDROID_LOG_WARN;
    }
    __android_log_print(priority, "jumi-llama", "%s", text);
}

Engine g_engine;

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
    const char * path = env->GetStringUTFChars(j_path, nullptr);
    if (path == nullptr) {
        return JNI_FALSE;
    }
    const bool ok = load_engine(g_engine, path, (int32_t) n_ctx_req,
                                (int32_t) n_threads);
    env->ReleaseStringUTFChars(j_path, path);
    return ok ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jstring JNICALL
Java_dev_jumi_voice_JumiLlamaNative_nativeGenerate(JNIEnv * env, jobject /*unused*/,
                                                   jstring j_prompt, jint max_tokens,
                                                   jlong timeout_ms, jint seed) {
    const char * prompt_chars = env->GetStringUTFChars(j_prompt, nullptr);
    if (prompt_chars == nullptr) {
        return env->NewStringUTF("");
    }
    const std::string prompt(prompt_chars);
    env->ReleaseStringUTFChars(j_prompt, prompt_chars);
    const jumi_llama::GenerateResult result =
        generate_text(g_engine, prompt, (int32_t) max_tokens,
                      (int64_t) timeout_ms, (uint32_t) seed);
    return env->NewStringUTF(result.text.c_str());
}

JNIEXPORT void JNICALL
Java_dev_jumi_voice_JumiLlamaNative_nativeUnload(JNIEnv * /*env*/, jobject /*unused*/) {
    free_engine(g_engine);
}

} // extern "C"
