import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    // ★ kotlin.android プラグインは削除（AGP 9.0の組み込みKotlinを使用）
}

android {
    namespace = "jp.hukuoka_555.legacytube"
    compileSdk {
        version = release(36) {
            minorApiLevel = 1
        }
    }

    defaultConfig {
        applicationId = "jp.hukuoka_555.legacytube"
        minSdk = 21
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_1_8
        targetCompatibility = JavaVersion.VERSION_1_8
    }

    buildFeatures {
        viewBinding = false
        dataBinding = false
    }
}

// ★ kotlinOptions は廃止。トップレベルの kotlin {} で compilerOptions を設定
kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_1_8)
    }
}

dependencies {
    // core-ktx: 1.17.0 が minSdk 21 対応の上限（1.18.0以降は minSdk 23）
    implementation("androidx.core:core-ktx:1.17.0")

    // activity: 1.11.0 が minSdk 21 対応の最後のバージョン
    implementation("androidx.activity:activity:1.11.0")
}