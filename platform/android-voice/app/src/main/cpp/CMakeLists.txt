# Jumi native bridge (beast slice 44): vendored llama.cpp rank-1 text-only
# runner, Route A. Only arm64-v8a builds llama; other ABIs (armeabi-v7a in
# the full flavor) ship without the bridge by design (slice-26 option 1),
# and the Kotlin/Python slot then stays honestly loaded=False.
cmake_minimum_required(VERSION 3.22)

project(jumi_llama C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 16KB page-size alignment for every native .so in this build (slices 41-42
# precedent): applied directory-wide before adding the llama subtree so
# libllama/libggml/backend modules inherit it; repeated on the bridge below.
add_link_options(-Wl,-z,max-page-size=16384)

if(ANDROID_ABI STREQUAL "arm64-v8a")
    set(GGML_SYSTEM_ARCH "ARM")

    # Recorded slice-44 build choices (docs/OPEN_SOURCE_REUSE_AUDIT.md):
    # shared libs + backend-DL CPU variants (the evidenced example route),
    # KleidiAI OFF (plan default ii: no build-time tarball fetch, no MD5
    # gate needed), no llama-common/tools/tests/examples/server/app.
    set(BUILD_SHARED_LIBS ON CACHE BOOL "" FORCE)
    set(GGML_BACKEND_DL ON CACHE BOOL "" FORCE)
    set(GGML_CPU_ALL_VARIANTS ON CACHE BOOL "" FORCE)
    set(GGML_CPU_KLEIDIAI OFF CACHE BOOL "" FORCE)
    set(GGML_NATIVE OFF CACHE BOOL "" FORCE)
    set(GGML_LLAMAFILE OFF CACHE BOOL "" FORCE)
    set(GGML_OPENMP ON CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_COMMON OFF CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_TESTS OFF CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_TOOLS OFF CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_SERVER OFF CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_APP OFF CACHE BOOL "" FORCE)
    set(LLAMA_BUILD_MTMD OFF CACHE BOOL "" FORCE)
    set(LLAMA_OPENSSL OFF CACHE BOOL "" FORCE)
    set(LLAMA_LLGUIDANCE OFF CACHE BOOL "" FORCE)

    add_subdirectory(third_party/llama.cpp build-llama)

    add_library(jumi_llama_jni SHARED jumi_llama_jni.cpp jumi_llama_core.cpp)
    target_include_directories(jumi_llama_jni PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/third_party/llama.cpp/include
        ${CMAKE_CURRENT_SOURCE_DIR}/third_party/llama.cpp/ggml/include)
    target_link_libraries(jumi_llama_jni PRIVATE llama android log)
    target_link_options(jumi_llama_jni PRIVATE -Wl,-z,max-page-size=16384)
else()
    message(STATUS
        "Jumi llama bridge skipped for ABI '${ANDROID_ABI}': armeabi-v7a "
        "ships without llama by design (beast slice 44, slice-26 option 1); "
        "the on-device slot stays loaded=False on this ABI.")
endif()
