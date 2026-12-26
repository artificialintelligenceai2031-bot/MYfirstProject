import com.android.aapt.Resources.XmlElement
import com.android.aapt.Resources.XmlNode
import java.util.zip.ZipFile
import java.net.URI

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.devtools.ksp")
    id("com.google.dagger.hilt.android")
}

fun setting(name: String, fallback: String = "") =
    providers.gradleProperty("pibzu.$name").orNull ?: fallback

val releaseSettings = listOf("api", "host", "policy", "webClientId", "firebaseAppId",
    "firebaseApiKey", "firebaseProject").associateWith { setting(it) }

val verifyReleaseConfig = tasks.register("verifyReleaseConfig") {
    val config = releaseSettings
    doLast {
        val missing = config.filterValues { it.isBlank() }.keys
        require(missing.isEmpty()) { "Missing pibzu.* release properties: $missing" }
        fun validHost(host: String) = host.contains('.') && !host.endsWith(".invalid", true)
            && host.split('.').all { it.matches(Regex("[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")) }
        require(validHost(config.getValue("host"))) { "Invalid pibzu.host" }
        for (key in listOf("api", "policy")) {
            val url = URI(config.getValue(key))
            require(url.scheme == "https" && validHost(url.host.orEmpty()) && url.userInfo == null
                && url.fragment == null && url.port in -1..65535 && url.port != 0
                && (key != "api" || url.query == null)) { "Invalid HTTPS URL for pibzu.$key" }
        }
        require(config.getValue("firebaseAppId").matches(Regex("1:[0-9]+:android:[a-fA-F0-9]+"))) {
            "Expected an Android Firebase application ID"
        }
        require(config.getValue("webClientId").endsWith(".apps.googleusercontent.com")) {
            "Expected a Google Web OAuth client ID"
        }
    }
}
tasks.matching { it.name == "preReleaseBuild" }.configureEach { dependsOn(verifyReleaseConfig) }

val phoneDemo = setting("phoneDemo", "false").toBooleanStrict()

val usbTest = setting("usbTest", "false").toBooleanStrict()
require(!usbTest || (!phoneDemo && releaseSettings.values.all { it.isBlank() }
    && setting("debugApi").isBlank() && !setting("debugAppCheck", "false").toBooleanStrict())) {
    "Use a clean Gradle configuration for isolated USB tests"
}

android {
    namespace = "com.pibzu.app"
    compileSdk = 36
    defaultConfig {
        buildConfigField("boolean", "PHONE_DEMO", "false")
        applicationId = "com.pibzu.app"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        resourceConfigurations += "en"
        val host = setting("host", "pibzu.invalid")
        require(host.matches(Regex("^[a-z0-9.-]+$")))
        manifestPlaceholders["linkHost"] = host
        buildConfigField("String", "LINK_HOST", "\"$host\"")
        listOf("webClientId", "firebaseAppId", "firebaseApiKey", "firebaseProject", "policy").forEach {
            val value = setting(it)
            require(value.none { c -> c == '"' || c == '\\' || c.isISOControl() })
            buildConfigField("String", it.uppercase(), "\"$value\"")
        }
    }
    sourceSets.getByName("release").java.srcDir("src/standard/java")
    sourceSets.getByName("debug").java.srcDir(if (usbTest) "src/usb/java" else "src/standard/java")
    if (usbTest) {
        sourceSets.getByName("testDebug").java.srcDir("src/usbTest/java")
        sourceSets.getByName("debug").manifest.srcFile("src/usb/AndroidManifest.xml")
    }
    if (phoneDemo) {
        sourceSets.getByName("testDebug").java.srcDir("src/demoTest/java")
        sourceSets.getByName("debug") {
            manifest.srcFile("src/demo/AndroidManifest.xml")
            assets.srcDir(layout.buildDirectory.dir("generated/phoneDemo/assets"))
        }
    }
    buildTypes {
        getByName("debug") {
            if (usbTest) applicationIdSuffix = ".usb"
            if (phoneDemo) {
                applicationIdSuffix = ".demo"
                buildConfigField("boolean", "PHONE_DEMO", "true")
            }
            buildConfigField("boolean", "APP_CHECK", setting("debugAppCheck", "false").toBooleanStrict().toString())
            val api = if (usbTest) "http://127.0.0.1:8115/" else setting("debugApi", setting("api", "http://10.0.2.2:8100/"))
            buildConfigField("String", "API", "\"${api.trimEnd('/')}/\"")
        }
        getByName("release") {
            buildConfigField("boolean", "APP_CHECK", "true")
            val api = setting("api", "https://api.pibzu.invalid/")
            require(api.startsWith("https://")) { "Release API must use HTTPS" }
            buildConfigField("String", "API", "\"${api.trimEnd('/')}/\"")
        }
    }
    buildFeatures { compose = true; buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    testOptions { unitTests.isIncludeAndroidResources = true }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2025.05.01")
    implementation(composeBom)
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.1")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.9.1")
    implementation("androidx.navigation:navigation-compose:2.9.0")
    implementation("androidx.media3:media3-exoplayer:1.7.1")
    implementation("androidx.media3:media3-exoplayer-hls:1.7.1")
    implementation("androidx.media3:media3-datasource-okhttp:1.7.1")
    implementation("androidx.media3:media3-ui:1.7.1")
    implementation("androidx.datastore:datastore-preferences:1.1.7")
    implementation("androidx.room:room-runtime:2.7.2")
    implementation("androidx.room:room-ktx:2.7.2")
    ksp("androidx.room:room-compiler:2.7.2")
    implementation("androidx.work:work-runtime-ktx:2.10.2")
    implementation("androidx.credentials:credentials:1.5.0")
    implementation("androidx.credentials:credentials-play-services-auth:1.5.0")
    implementation("com.google.android.libraries.identity.googleid:googleid:1.1.1")
    implementation("com.google.firebase:firebase-auth:23.2.1")
    implementation("com.google.firebase:firebase-appcheck-playintegrity:18.0.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-play-services:1.10.2")
    implementation("com.google.dagger:hilt-android:2.56.2")
    ksp("com.google.dagger:hilt-android-compiler:2.56.2")
    implementation("io.coil-kt:coil-compose:2.7.0")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
    testImplementation(composeBom)
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}

// Inspect the manifest packaged in the AAB, including contributions from SDKs.
tasks.register("verifyReleaseBundle") {
    dependsOn("bundleRelease")
    val bundle = layout.buildDirectory.file("outputs/bundle/release/app-release.aab")
    val host = releaseSettings.getValue("host")
    val expectedVersion = android.defaultConfig.versionCode
    inputs.file(bundle)
    doLast {
        fun XmlElement.children(tag: String) = childList.map { it.element }.filter { it.name == tag }
        fun XmlElement.attr(key: String) = attributeList.singleOrNull { it.name == key }
        fun XmlElement.text(key: String) = attr(key)?.let { it.value.ifEmpty { it.compiledItem.str.value } }
        fun XmlElement.number(key: String) = attr(key)?.compiledItem?.prim?.intDecimalValue
        fun XmlElement.flag(key: String) = attr(key)?.compiledItem?.prim?.booleanValue
        ZipFile(bundle.get().asFile).use { zip ->
            val entry = requireNotNull(zip.getEntry("base/manifest/AndroidManifest.xml"))
            val root = zip.getInputStream(entry).use { XmlNode.parseFrom(it).element }
            require(root.text("package") == "com.pibzu.app" && root.number("versionCode") == expectedVersion) {
                "Release package or version mismatch"
            }
            val sdk = root.children("uses-sdk").single()
            require(sdk.number("minSdkVersion") == 26 && sdk.number("targetSdkVersion") == 36) {
                "Review SDK requirements before changing the release target"
            }
            val app = root.children("application").single()
            require(app.flag("debuggable") != true && app.flag("usesCleartextTraffic") == false &&
                app.flag("allowBackup") == false && app.attr("networkSecurityConfig") == null) {
                "Unexpected release network, debug or backup settings"
            }
            val permissions = root.children("uses-permission") + root.children("uses-permission-sdk-23")
            val allowed = setOf("android.permission.INTERNET", "android.permission.ACCESS_NETWORK_STATE",
                "android.permission.USE_BIOMETRIC", "android.permission.USE_FINGERPRINT",
                "com.google.android.providers.gsf.permission.READ_GSERVICES",
                "android.permission.WAKE_LOCK", "android.permission.RECEIVE_BOOT_COMPLETED",
                "android.permission.FOREGROUND_SERVICE", "com.pibzu.app.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION")
            val names = permissions.map { it.text("name") }.toSet()
            require("android.permission.INTERNET" in names && names.all { it in allowed }) {
                "Review release permissions: $names"
            }
            val main = app.children("activity").single { it.text("name") == "com.pibzu.app.MainActivity" }
            require(main.children("intent-filter").any { filter ->
                filter.flag("autoVerify") == true && filter.children("data").any {
                    it.text("scheme") == "https" && it.text("host") == host && it.text("pathPrefix") == "/v/"
                }
            }) { "Release App Links do not match the configured host" }
            require(zip.getEntry("base/assets/lessons.json") == null && zip.getEntry("base/dex/classes.dex") != null)
        }
        logger.lifecycle("Verified release bundle package, SDK, permissions, network settings and App Links")
    }
}
