plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "dev.sketch2app.sketch2app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "dev.sketch2app.sketch2app"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        // Android 11+: LiteRT-LM (on-device layout model) requires API 30.
        minSdk = 30
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    // The app is arm64-only (LiteRT-LM ships arm64 only). Plugin AARs (ONNX Runtime, ML Kit) bring
    // armeabi-v7a and x86_64 libraries too, which nearly doubled the APK (195 MB); `ndk.abiFilters` did not
    // remove them because the Flutter Gradle plugin sets the ABI filters itself, so exclude them here.
    // S2A_ABI=x86_64 (scripts/build_apk.ps1 -Abi x86_64) keeps x86_64 instead, for the laptop's emulator.
    val keepAbi = System.getenv("S2A_ABI") ?: "arm64-v8a"
    packaging {
        jniLibs {
            excludes += setOf("armeabi-v7a", "arm64-v8a", "x86", "x86_64")
                .filter { it != keepAbi }
                .map { "lib/$it/**" }
        }
    }

    buildTypes {
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
            // No R8: it renamed ONNX Runtime's Java classes, which its native code looks up by name
            // (OrtSession.run aborted with "JNI DETECTED ERROR ... java_class == null"), and broke ML Kit
            // text recognition (NullPointerException in merged internal classes). Every native SDK here
            // (ONNX Runtime, ML Kit, LiteRT-LM) crosses JNI; the app's own Java code is a few classes,
            // so shrinking saves little. Found on the emulator with the release APK (2026-10-12).
            isMinifyEnabled = false
            isShrinkResources = false
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
