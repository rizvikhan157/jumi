plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    // S2: embedded CPython so the jumi_runtime agent can run on-device.
    // Version is pinned; Chaquopy 16.x targets Python 3.11, which is what the
    // smolagents 1.23.0 wheels are built for (cp311).
    id("com.chaquo.python") version "16.1.0"
}

android {
    namespace = "dev.jumi.voice"
    compileSdk = 34

    buildFeatures {
        aidl = true
    }

    defaultConfig {
        applicationId = "dev.jumi.voice"
        minSdk = 26          // Android 8.0 - required for foreground service + VoiceInteractionService
        targetSdk = 34       // Android 14 - foreground-service type requirements apply
        versionCode = 6
        versionName = "4.0.0-dev37"
        // Only the ABIs the sherpa-onnx AAR ships.
        //
        // `-PjumiLite=true` restricts the build to arm64-v8a (every Pixel 6 is
        // arm64) and is used by the lite artifact, which exists because the full
        // APK is 481 MB and would not install on the user's device. See
        // docs/M4_INSTALL_FAILURE_ANALYSIS.md.
        val lite = (project.findProperty("jumiLite") as String?)?.toBoolean() ?: false
        ndk {
            abiFilters += if (lite) listOf("arm64-v8a") else listOf("arm64-v8a", "armeabi-v7a")
        }
        if (lite) {
            versionNameSuffix = "-lite"
        }
        // Beast slice 44 (llama.cpp Route A integration): the vendored
        // text-only runner builds ONLY for arm64-v8a (see
        // src/main/cpp/CMakeLists.txt); armeabi-v7a in the full flavor
        // ships without llama by design (slice-26 option 1) and the
        // on-device slot stays loaded=False there. Toolchain is pinned:
        // NDK 27.0.12077973 + CMake 3.22.1 (the AGP 8.5.2-era pairing;
        // the upstream example's NDK 29 / CMake 3.31.6 / minSdk 33 /
        // android-28 route is recorded in the slice-44 audit, not copied:
        // Jumi is compile/target 34, minSdk 26, so AGP passes
        // ANDROID_PLATFORM=android-26 and the bridge uses only
        // android/log + the C++ STL, both fine at API 26).
        externalNativeBuild {
            cmake {
                arguments += listOf(
                    "-DCMAKE_BUILD_TYPE=Release",
                    "-DBUILD_SHARED_LIBS=ON",
                    "-DLLAMA_BUILD_COMMON=OFF",
                    "-DLLAMA_BUILD_TESTS=OFF",
                    "-DLLAMA_BUILD_TOOLS=OFF",
                    "-DLLAMA_BUILD_EXAMPLES=OFF",
                    "-DLLAMA_BUILD_SERVER=OFF",
                    "-DLLAMA_BUILD_APP=OFF",
                    "-DLLAMA_OPENSSL=OFF",
                    "-DLLAMA_LLGUIDANCE=OFF",
                    "-DGGML_NATIVE=OFF",
                    "-DGGML_BACKEND_DL=ON",
                    "-DGGML_CPU_ALL_VARIANTS=ON",
                    "-DGGML_CPU_KLEIDIAI=OFF",
                    "-DGGML_LLAMAFILE=OFF",
                    "-DGGML_OPENMP=ON",
                )
            }
        }
        // The wake-word self-test recording is a build input, not a download.
        // It is copied into assets by scripts/fetch_deps.sh and checksummed in
        // ASSET_SHA256SUMS.txt, so a corrupted copy fails the build.
    }

    ndkVersion = "27.0.12077973"

    externalNativeBuild {
        cmake {
            path = file("src/main/cpp/CMakeLists.txt")
            version = "3.22.1"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }

    // ONNX model files must NOT be compressed inside the APK: sherpa-onnx mmaps them.
    androidResources { noCompress += listOf("onnx") }

    packaging {
        resources.excludes += setOf("META-INF/*.kotlin_module")
    }

    lint {
        // The hotword service is API 31+; it is declared unconditionally and is
        // simply never bound on older devices. That is intentional, not a defect.
        abortOnError = false
    }
}

// ---------------------------------------------------------------------------
// S2: embedded Python (Chaquopy)
//
// The pip list below is the MINIMAL set that makes `import smolagents` work.
// Every entry was verified as a hard requirement by blocking it and re-importing
// (see docs/S2_CHAQUOPY_FEASIBILITY.md). There is no trimming left to do:
// smolagents/__init__.py imports every submodule, so the whole surface loads.
//
// Two packages are deliberately EXCLUDED:
//   hf-xet  - 11.5 MB native Rust wheel, lazy-imported only. Marker-gated to
//             arm64, so pip WOULD pull it on Android; it must be excluded here.
//   numpy   - 69.5 MB, not imported by smolagents at all.
//
// pyyaml is listed EXPLICITLY even though smolagents 1.23.0 omits it from
// Requires-Dist: agents.py does `import yaml` at module level, so without it
// the runtime dies at import. This is an upstream packaging bug we compensate
// for rather than patch.
// ---------------------------------------------------------------------------
chaquopy {
    defaultConfig {
        version = "3.11"
        // ABI selection is NOT repeated here: Chaquopy reads
        // android.defaultConfig.ndk.abiFilters, which this module already sets
        // above (arm64-v8a, or arm64-v8a only under -PjumiLite=true). Keeping
        // one source of truth avoids the two lists drifting apart.
        pip {
            // `--no-deps` is deliberate: it is the ONLY way to keep hf-xet out.
            // pip would otherwise pull it on arm64 (it is marker-gated to that
            // ABI), and it is an 11.5 MB native Rust wheel smolagents only
            // lazy-imports. So the full transitive closure is listed by hand.
            //
            // This list was computed from the installed metadata, not guessed:
            // 29 install(...) entries below (7 roots + 15 transitive + the
            // 3 Chaquopy companions added in slice 40 + the 4 slice-64
            // encryption closure entries), all pinned to exact versions
            // (the original 22 in slice 6; see
            // docs/DEPENDENCY_LICENSE_INVENTORY.md). An earlier comment here
            // incorrectly claimed 23; the count was reconciled in slice 6,
            // updated to 25 in slice 40 and to 29 in slice 64.
            options("--no-deps")

            // --- the 7 declared roots -------------------------------------
            install("smolagents==1.23.0")
            install("pillow==11.0.0")
            install("pyyaml==6.0.3")          // undeclared upstream; agents.py imports it
            install("rich==15.0.0")
            install("jinja2==3.1.6")
            install("requests==2.34.2")
            install("huggingface_hub==2.7.0")

            // --- transitive closure (required because of --no-deps) -------
            install("certifi==2026.11.20")
            install("charset_normalizer==3.5.3")
            install("colorama==0.4.6")
            install("filelock==4.5.3")
            install("fsspec==2026.9.0")
            install("idna==3.22")
            install("markdown-it-py==4.3.0")
            install("markupsafe==3.0.3")
            install("mdurl==0.1.2")
            install("packaging==26.4")
            install("pygments==2.21.0")
            install("python-dotenv==1.2.4")
            install("tqdm==4.70.1")
            install("typing-extensions==4.16.0")
            install("urllib3==2.8.0")

            // --- Chaquopy companions (slice 40) ---------------------------
            // Native libraries declared by the pillow/pyyaml wheel METADATA
            // (chaquopy-libjpeg >=1.5.3, chaquopy-freetype >=2.9.1,
            // chaquopy-libyaml >=0.2.5) but excluded by --no-deps before
            // slice 40; each supplies its chaquopy/lib/*.so at runtime.
            // chaquopy-freetype is pinned by exact build-1 direct URL
            // (slice 42): ==2.9.1 floats to build 2, whose arm64
            // libfreetype.so LOAD align is 0x1000; build 1 wheel
            // (668735 bytes, sha256 c2261797b0162e4015f1f26d6a667df890c07e86ea0ddfc93c852cc0d54dda2f)
            // has libfreetype.so LOAD 0x10000 with the same SONAME/
            // DT_NEEDED/license (FTL). Chaquopy reconstructs later-ABI
            // reqs as name==version, so armeabi-v7a (full APK) still
            // resolves build 2 and stays 0x1000; the 16KB claim is
            // scoped to the arm64 lite APK (arm64 is android_abis[0]
            // by TreeSet order and receives the Gradle reqs verbatim).
            install("chaquopy-libjpeg==1.5.3")
            install("chaquopy-freetype @ https://chaquo.com/pypi-13.1/chaquopy-freetype/chaquopy_freetype-2.9.1-1-py3-none-android_21_arm64_v8a.whl")
            install("chaquopy-libyaml==0.2.5")

            // --- Slice 64: phone-active encryption-at-rest closure -----
            // pyca/cryptography (proven, production-used; Apache-2.0 OR
            // BSD-3-Clause) via Chaquopy Android cp311 wheels, reusing the
            // shipped slice-63 AES-256-GCM snapshot seam unchanged - no
            // homebrew crypto. Pinned by exact direct URL (freetype/slice-42
            // precedent) because Chaquopy reconstructs later-ABI reqs as
            // name==version from its index (armeabi-v7a wheels for
            // cryptography/cffi exist there; chaquopy-libffi armeabi is
            // android_16 build 1/2): direct URLs fix the arm64 builds CI
            // can verify. Verified 2026-12-15 from the Chaquopy index:
            // cryptography wheel 1090096 bytes sha256
            // efca75f2ad2b0e29e2c6994316af98b59fc8f28161065e599a816678f061258e;
            // cffi wheel 184596 bytes sha256
            // 87f4d395d14d77f3cbe65a3468904b35214bd68c8c34233bc0fc6422a4c0052b;
            // chaquopy-libffi wheel 35618 bytes sha256
            // dc60147da7a265a29515b968edf989d37f2fd6bcb7aa946c6a7914c511f79e10;
            // pycparser (pure, PyPI direct URL - Chaquopy index 404s it)
            // 117552 bytes sha256
            // c3702b6d3dd8c7abc1afa565d7e63d53a1d0bd86cdc24edd75470f4de499cfcc.
            // ELF LOAD aligns measured in those wheels: cryptography
            // _rust.so 0x1000 (so the slice-42 scoped 16KB-page claim does
            // NOT extend to this closure; Pixel 6 4KB pages unaffected and
            // the bridge import probe degrades to plain honestly if a
            // 16KB device refuses the .so), cffi _cffi_backend.so 0x4000,
            // chaquopy libffi.so 0x10000. CI CPython keeps cryptography
            // 44.0.3 (same AESGCM API); the APK gets these exact wheels.
            install("cryptography @ https://chaquo.com/pypi-13.1/cryptography/cryptography-42.0.8-0-cp311-cp311-android_24_arm64_v8a.whl")
            install("cffi @ https://chaquo.com/pypi-13.1/cffi/cffi-1.17.1-1-cp311-cp311-android_24_arm64_v8a.whl")
            install("chaquopy-libffi @ https://chaquo.com/pypi-13.1/chaquopy-libffi/chaquopy_libffi-3.3-1-py3-none-android_21_arm64_v8a.whl")
            install("pycparser @ https://files.pythonhosted.org/packages/13/a3/a812df4e2dd5696d1f351d58b8fe16a405b234ad2886a0dab9183fb78109/pycparser-2.22-py3-none-any.whl")
            // hf-xet: EXCLUDED on purpose (see above).
            // numpy:  EXCLUDED - not imported by smolagents at all.
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.lifecycle:lifecycle-service:2.8.4")
    implementation("androidx.work:work-runtime-ktx:2.9.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    // Mika seat (2026-12-20): ScreenPort/LaunchChooser use kotlinx-serialization
    // JSON builders (JsonObject/buildJsonObject). Runtime-only use, no plugin.
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    // Slice 64: ZXing core (Apache-2.0, production-proven) for QR pairing
    // encode/decode only. Maven Central com.google.zxing:core:3.5.3
    // (607650-byte jar, sha1 ca1349214a356cd7958651b2d5a0e1f3811a9c4b).
    implementation("com.google.zxing:core:3.5.3")

    // sherpa-onnx Android AAR (Kotlin API: com.k2fsa.sherpa.onnx).
    // scripts/fetch_deps.sh downloads and SHA-256-verifies it into app/libs/.
    implementation(files("libs/sherpa-onnx.aar"))
}
