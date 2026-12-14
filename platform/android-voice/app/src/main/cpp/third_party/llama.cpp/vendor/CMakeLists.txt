# Jumi vendoring trim (beast slice 44, recorded in docs/OPEN_SOURCE_REUSE_AUDIT.md):
# Route A builds no llama-common and no mtmd, so the upstream vendor
# subdirectories (hash/miniaudio/nlohmann/sheredom/wuffs, and cpp-httplib
# which only common uses) are NOT vendored. Nothing in llama/ggml targets
# references vendor:: targets when LLAMA_BUILD_COMMON is OFF.
if (LLAMA_BUILD_COMMON)
    add_subdirectory(cpp-httplib)
endif()
