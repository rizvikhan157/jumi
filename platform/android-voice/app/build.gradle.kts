plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    // D-A Chaquopy feasibility spike: embeds CPython so jumi_core can run
    // in-process. Applied ONLY on this spike branch; main is untouched.
    id("com.chaquo.python")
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
// D-A Chaquopy feasibility spike
//
// Python source lives in the Chaquopy default location, app/src/main/python,
// so no srcDir override is needed. jumi_core v3.0.0 is copied there verbatim
// from the verified M3 approved release; it is not rewritten.
//
// Python 3.11 is pinned because:
//   * it is the version the M3 baseline was verified against (192 tests + 70
//     subtests), and
//   * Chaquopy 17.2 supports armeabi-v7a only for Python 3.11 and older, which
//     the non-lite build still ships.
//
// No `pip` block: jumi_core declares no third-party dependencies. Every import
// is CPython stdlib, so nothing is downloaded at build time.
// ---------------------------------------------------------------------------
chaquopy {
    defaultConfig {
        version = "3.11"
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
