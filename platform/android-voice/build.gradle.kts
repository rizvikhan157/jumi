// Jumi Always-Ready Voice — root build file.
// Toolchain: Android Gradle Plugin 8.5.x, Kotlin 1.9.x, JDK 17.
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.24" apply false
    // D-A Chaquopy feasibility spike. Declared here with `apply false` so the
    // version is resolved once; it is applied only in :app.
    // 17.2 supports AGP 7.3-9.5, minSdk 24, Python 3.10-3.15.
    id("com.chaquo.python") version "17.2.0" apply false
}
