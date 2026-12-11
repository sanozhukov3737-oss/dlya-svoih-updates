import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.devtools.ksp")
    id("androidx.baselineprofile")
}

// Keep the canonical source models available to authoring tools, but never copy
// GLBs into an APK. The optional collection is a verified, removable data ZIP.
val optionalAppAssets = tasks.register<Sync>("prepareOptionalAppAssets") {
    from("src/main/assets")
    exclude("viewer3d/*.glb")
    into(layout.buildDirectory.dir("optional-app-assets"))
}

val keystorePropertiesFile = rootProject.file("keystore.properties")
val keystoreProperties = Properties().apply {
    if (keystorePropertiesFile.isFile) {
        keystorePropertiesFile.inputStream().use(::load)
    }
}

android {
    namespace = "ru.dlyasvoih.app"
    compileSdk = 36

    defaultConfig {
        applicationId = "ru.dlyasvoih.app"
        minSdk = 26
        targetSdk = 36
        versionCode = 151
        versionName = "0.3.146"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildFeatures {
        compose = true
    }
    sourceSets.getByName("main").assets.setSrcDirs(listOf(layout.buildDirectory.dir("optional-app-assets")))

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    signingConfigs {
        // CI must use the restored key explicitly, regardless of runner defaults.
        providers.gradleProperty("ciSigningKeystore").orNull?.let { keyPath ->
            val keyFile = rootProject.file(keyPath)
            require(keyFile.isFile) { "CI signing keystore is missing" }
            getByName("debug") {
                storeFile = keyFile
                storePassword = "android"
                keyAlias = "androiddebugkey"
                keyPassword = "android"
            }
        }
        if (keystorePropertiesFile.isFile) {
            create("release") {
                storeFile = rootProject.file(requireNotNull(keystoreProperties.getProperty("storeFile")))
                storePassword = requireNotNull(keystoreProperties.getProperty("storePassword"))
                keyAlias = requireNotNull(keystoreProperties.getProperty("keyAlias"))
                keyPassword = requireNotNull(keystoreProperties.getProperty("keyPassword"))
            }
        }
    }

    buildTypes {
        release {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (keystorePropertiesFile.isFile) {
                signingConfig = signingConfigs.getByName("release")
            } else if (providers.gradleProperty("ciSigningKeystore").isPresent) {
                // Preserve update compatibility with installed APKs while publishing
                // optimized, non-debuggable release bytecode.
                signingConfig = signingConfigs.getByName("debug")
            }
        }
        create("benchmark") {
            initWith(getByName("release"))
            signingConfig = signingConfigs.getByName("debug")
            matchingFallbacks += listOf("release")
            applicationIdSuffix = ".benchmark"
            isDebuggable = false
        }
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }
ksp { arg("room.schemaLocation", "$projectDir/schemas") }
baselineProfile {
    automaticGenerationDuringBuild = false
    saveInSrc = true
    mergeIntoMain = true
}

dependencies {
    implementation("androidx.core:core-ktx:1.17.0")
    implementation("androidx.profileinstaller:profileinstaller:1.4.1")
    "baselineProfile"(project(":baselineprofile"))
    implementation("androidx.activity:activity-compose:1.11.0")
    implementation("androidx.compose.ui:ui:1.9.4")
    implementation("androidx.compose.foundation:foundation:1.9.4")
    implementation("androidx.compose.material3:material3:1.4.0")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.9.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-savedstate:2.9.4")
    implementation("androidx.navigation:navigation-compose:2.9.5")
    implementation("androidx.room:room-runtime:2.8.4")
    implementation("androidx.room:room-ktx:2.8.4")
    implementation("androidx.room:room-paging:2.8.4")
    ksp("androidx.room:room-compiler:2.8.4")
    implementation("androidx.paging:paging-compose:3.3.6")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")
    implementation("io.coil-kt.coil3:coil-compose:3.3.0")
    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test:core-ktx:1.7.0")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4:1.9.4")
    debugImplementation("androidx.compose.ui:ui-test-manifest:1.9.4")
    debugImplementation("androidx.compose.ui:ui-tooling:1.9.4")
}

// The large external collection is restored from its pinned source archive.
// Refuse to produce a misleading partial APK from a fresh checkout.
tasks.named("preBuild").configure {
    dependsOn(optionalAppAssets)
    doFirst {
        val directory = file("src/main/assets/viewer3d")
        require(directory.resolve("card-index.json").isFile &&
            directory.resolve("models.json").readText().contains("\"collectionVersion\"") &&
            directory.resolve("pack.json").isFile) {
            "Prepare the optional model metadata first: python3 tools/prepare_optional_models139.py"
        }
        // Only the production database may be packaged; stray scratch .db files silently
        // inflate the APK and break the release invariant in tools/test_release_v042.py.
        val database = file("src/main/assets/database")
        val stray = database.listFiles { entry -> entry.isFile && entry.name.endsWith(".db") &&
            entry.name != "guide-v29.db" }
        require(stray.isNullOrEmpty()) {
            "Only guide-v29.db may be packaged, found: ${stray?.joinToString { it.name }}"
        }
        require(database.resolve("content-version.txt").isFile) {
            "Missing src/main/assets/database/content-version.txt; build the catalog first"
        }
    }
}
