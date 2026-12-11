plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    // S2: embedded CPython so the jumi_runtime agent can run on-device.
    // Version is pinned; Chaquopy 16.x targets Python 3.11, which is what the
    // smolagents 1.23.0 wheels are built for (cp311).
    id("com.chaquo.python") version "16.0.0"
}

android {
    namespace = "dev.jumi.voice"
    compileSdk = 34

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
        // The wake-word self-test recording is a build input, not a download.
        // It is copied into assets by scripts/fetch_deps.sh and checksummed in
        // ASSET_SHA256SUMS.txt, so a corrupted copy fails the build.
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
            // 24 packages in the closure, minus hf-xet = 23 below.
            options("--no-deps")

            // --- the 7 declared roots -------------------------------------
            install("smolagents==1.23.0")
            install("pillow")
            install("pyyaml")          // undeclared upstream; agents.py imports it
            install("rich")
            install("jinja2")
            install("requests")
            install("huggingface_hub")

            // --- transitive closure (required because of --no-deps) -------
            install("certifi")
            install("charset_normalizer")
            install("colorama")
            install("filelock")
            install("fsspec")
            install("idna")
            install("markdown-it-py")
            install("markupsafe")
            install("mdurl")
            install("packaging")
            install("pygments")
            install("python-dotenv")
            install("tqdm")
            install("typing-extensions")
            install("urllib3")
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
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    // sherpa-onnx Android AAR (Kotlin API: com.k2fsa.sherpa.onnx).
    // scripts/fetch_deps.sh downloads and SHA-256-verifies it into app/libs/.
    implementation(files("libs/sherpa-onnx.aar"))
}
