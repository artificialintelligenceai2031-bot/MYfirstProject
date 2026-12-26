package com.pibzu.app

import android.app.Activity
import android.app.Application
import android.os.Looper
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], application = Application::class)
class UsbSdkTest {
    @Test fun firebaseLoginAndReauthentication() {
        val activity = Robolectric.buildActivity(Activity::class.java).setup().get()
        val repo = Repository(activity.application)
        val task = CoroutineScope(Dispatchers.IO).async {
            repo.signIn(activity)
            val first = repo.api.me(repo.headers(parent = true))
            assertTrue(first.canConsent)
            repo.signIn(activity)
            assertEquals(first.uid,repo.api.me(repo.headers(parent = true)).uid)
            repo.auth!!.signOut()
            assertNull(repo.auth!!.currentUser)
        }
        try {
            val deadline = System.nanoTime() + 30_000_000_000L
            while (!task.isCompleted && System.nanoTime() < deadline) {
                shadowOf(Looper.getMainLooper()).idle()
                Thread.sleep(20)
            }
            assertTrue("Firebase emulator timeout",task.isCompleted)
            runBlocking { task.await() }
        } finally {
            task.cancel()
        }
    }
}
