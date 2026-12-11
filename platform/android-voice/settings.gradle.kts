pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
        // S2: Chaquopy's Gradle plugin is published here, not on the portal.
        maven { url = uri("https://chaquo.com/maven") }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "JumiVoice"
include(":app")
