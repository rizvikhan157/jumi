# Open-Source Runtime Evaluation — Jumi Pocket Runtime

Base commit: `c99585d9684a08aa909c77bd513e8c5b1ca40f6c` (`feat/jumi-beast-architecture`)
Preservation rule: Existing Hermes MIT wiring is preserved untouched.

| Component | License | Size / Footprint (verified) | Phone Fit & Security | Decision |
| --- | --- | --- | --- | --- |
| **Termux** (`termux/termux-app` v0.118.3, 2025-05-22) | **GPLv3 only** | ~33.5 MB `arm64-v8a` APK / ~112 MB universal APK; ~120–180 MB with bootstrap | Non-FHS NDK packages (`apt`/`dpkg`). GPLv3 copyleft prevents silent bundling into Jumi without GPLv3 compliance. | **Rejected for bundling**; pattern-only (isolated app-private prefix). |
| **PRoot-Distro** (`termux/proot-distro`) | **GPLv3+** | Requires `proot` + rootfs tarballs (tens to hundreds of MB per distro) | Uses `ptrace()` (2 context switches/syscall); UNIXbench ~44% lower than docker/chroot, CPU ~7–10% lower, GPU >7x lower in reported benchmarks. **PRoot is NOT a security sandbox** — never run untrusted code in the privileged Jumi process. | **Rejected for bundling & untrusted execution**; pattern-only (SHA-256 digest pinning, offline cache). |
| **Wasmtime** (`bytecodealliance/wasmtime`) | **Apache-2.0 WITH LLVM-exception** | x86_64 Arch pkg ~10.5 MB compressed / ~42.1 MB installed (Android `aarch64` binary must still be built & measured on Pixel) | Supports `aarch64` via Cranelift (64-bit only). Strong capability-based WASI sandbox model compatible with Hermes MIT wiring. | **Pattern-only in this patch** (primary candidate for future pinned Android NDK integration + Pixel benchmark). |
| **AndroidIDE** (`AndroidIDEOfficial/AndroidIDE` v2.7.1-beta) | **GPLv3 only** | ~77.82 MB (GitHub) / ~81.23 MB (F-Droid) APK *before* JDK + Android SDK downloads | Multi-hundred-MB SDK/JDK footprint + Gradle RAM/thermal load on phones; GPLv3 copyleft. | **Rejected for bundling / Gradle-on-phone**; pattern-only (project detection). |

## Integration Rule Applied
No GPLv3 binaries or copied code are bundled into this patch. All implemented modules are clean-room Jumi-style code using Python stdlib + Android SDK APIs only.
