plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "dev.jumi.voice"
    compileSdk = 34

    defaultConfig {
        applicationId = "dev.jumi.voice"
        minSdk = 26          // Android 8.0 — required for foreground service + VoiceInteractionService
        targetSdk = 34       // Android 14 — foreground-service type requirements apply
        versionCode = 3
        versionName = "4.0.0-dev33"
        // Only the ABIs the sherpa-onnx AAR ships.
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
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
