package com.pibzu.app

import android.app.Activity
import android.content.Context
import com.google.firebase.FirebaseApp
import com.google.firebase.FirebaseOptions
import com.google.firebase.auth.AuthCredential
import com.google.firebase.auth.FirebaseAuth
import com.google.firebase.auth.GoogleAuthProvider

// Compiled only into the isolated USB debug application. The Auth emulator
// accepts a synthetic Google profile and issues a local Firebase test token.
internal object AccountMode {
    const val usb = true
    const val identity = """{"sub":"pibzu-usb-parent","email":"parent@example.invalid","email_verified":true}"""

    fun initialize(context: Context): FirebaseApp {
        check(BuildConfig.DEBUG && BuildConfig.APPLICATION_ID == "com.pibzu.app.usb")
        check(BuildConfig.API == "http://127.0.0.1:8115/" && !BuildConfig.APP_CHECK)
        val options = FirebaseOptions.Builder().setApplicationId("1:1234567890:android:abcdef123456")
            .setProjectId("demo-pibzu-usb").setApiKey("demo-pibzu-usb").build()
        return FirebaseApp.initializeApp(context, options, "usb-test")
    }

    fun auth(app: FirebaseApp): FirebaseAuth = FirebaseAuth.getInstance(app).apply {
        useEmulator("127.0.0.1", 8115)
    }

    suspend fun credential(activity: Activity): AuthCredential =
        GoogleAuthProvider.getCredential(identity, null)
}
