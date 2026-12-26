package com.pibzu.app

import android.app.Activity
import android.content.Context
import com.google.firebase.FirebaseApp
import com.google.firebase.appcheck.FirebaseAppCheck
import com.google.firebase.auth.AuthCredential
import com.google.firebase.auth.FirebaseAuth
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.firebase.appcheck.playintegrity.PlayIntegrityAppCheckProviderFactory
import com.google.firebase.FirebaseOptions
import com.google.firebase.auth.GoogleAuthProvider

internal object AccountMode {
    const val usb = false

    fun initialize(context: Context): FirebaseApp? =
        if (listOf(BuildConfig.FIREBASEAPIKEY, BuildConfig.FIREBASEPROJECT, BuildConfig.FIREBASEAPPID, BuildConfig.WEBCLIENTID).any { it.isBlank() }) null
        else {
            val app = FirebaseApp.getApps(context).firstOrNull() ?: FirebaseApp.initializeApp(context,
                FirebaseOptions.Builder().setApplicationId(BuildConfig.FIREBASEAPPID)
                    .setProjectId(BuildConfig.FIREBASEPROJECT).setApiKey(BuildConfig.FIREBASEAPIKEY).build())
            if (BuildConfig.APP_CHECK) {
                FirebaseAppCheck.getInstance(app).installAppCheckProviderFactory(
                    PlayIntegrityAppCheckProviderFactory.getInstance()
                )
            }
            app
        }

    fun auth(app: FirebaseApp): FirebaseAuth = FirebaseAuth.getInstance(app)

    suspend fun credential(activity: Activity): AuthCredential {
        val option = GetSignInWithGoogleOption.Builder(BuildConfig.WEBCLIENTID).build()
        val credential = CredentialManager.create(activity).getCredential(
            activity, GetCredentialRequest.Builder().addCredentialOption(option).build()
        ).credential
        val google = GoogleIdTokenCredential.createFrom(credential.data)
        return GoogleAuthProvider.getCredential(google.idToken, null)
    }
}
