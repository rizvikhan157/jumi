# Host runtime-proof harness (beast slice 46): builds the SAME shared
# core (../jumi_llama_core.cpp) against the vendored llama.cpp pin
# sources for a plain host (CI ubuntu primary; no Android SDK/NDK, no
# jni.h/android/log.h, KleidiAI OFF so no FetchContent, no network
# beyond the one hash-verified temp GGUF download in the CI step).
# This file is never used by the Android build; the Android app CMake
# (../CMakeLists.txt) builds jumi_llama_core.cpp into jumi_llama_jni.
cmake_minimum_required(VERSION 3.16)

project(jumi_host_proof C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(GGML_BACKEND_DL OFF CACHE BOOL "" FORCE)
set(GGML_CPU_ALL_VARIANTS OFF CACHE BOOL "" FORCE)
set(GGML_CPU_KLEIDIAI OFF CACHE BOOL "" FORCE)
set(GGML_NATIVE OFF CACHE BOOL "" FORCE)
set(GGML_LLAMAFILE OFF CACHE BOOL "" FORCE)
set(GGML_OPENMP OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_COMMON OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_TOOLS OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_SERVER OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_APP OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_MTMD OFF CACHE BOOL "" FORCE)
set(LLAMA_OPENSSL OFF CACHE BOOL "" FORCE)
set(LLAMA_LLGUIDANCE OFF CACHE BOOL "" FORCE)

add_subdirectory(../third_party/llama.cpp build-llama)

find_package(Threads REQUIRED)

add_executable(jumi_host_proof host_main.cpp ../jumi_llama_core.cpp)
target_include_directories(jumi_host_proof PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/..
    ${CMAKE_CURRENT_SOURCE_DIR}/../third_party/llama.cpp/include
    ${CMAKE_CURRENT_SOURCE_DIR}/../third_party/llama.cpp/ggml/include)
target_link_libraries(jumi_host_proof PRIVATE llama Threads::Threads)
