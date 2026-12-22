package com.pibzu.app

import androidx.compose.material3.Surface
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.graphics.asAndroidBitmap
import android.graphics.Bitmap
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], qualifiers = "hi-rIN-w393dp-h852dp-xxhdpi", application = android.app.Application::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class InterfaceTest {
    @get:Rule val compose = createComposeRule()

    @Test fun revokedConsentDisposesPlaybackAndAllowsVerifiedRetry() {
        var allowed = true
        var released = false
        var asked = false
        compose.setContent {
            PibzuTheme {
                VerifiedSession({ asked = true }, { check(allowed) }) {
                    androidx.compose.runtime.DisposableEffect(Unit) { onDispose { released = true } }
                    androidx.compose.material3.Text("Playing lesson")
                }
            }
        }
        compose.onNodeWithText("Playing lesson").assertIsDisplayed()
        compose.runOnIdle { allowed = false }
        compose.mainClock.advanceTimeBy(15_100)
        compose.onNodeWithText("Playing lesson").assertDoesNotExist()
        org.junit.Assert.assertTrue(released)
        compose.onNodeWithText("Ask a Parent").performClick()
        compose.runOnIdle {
            org.junit.Assert.assertTrue(asked)
            allowed = true
        }
        compose.onNodeWithText("Try Again").performClick()
        compose.onNodeWithText("Playing lesson").assertIsDisplayed()
    }

    @Test fun resumeChecksAgainBeforeRestoringChildContent() {
        val owner = object : androidx.lifecycle.LifecycleOwner {
            override val lifecycle = androidx.lifecycle.LifecycleRegistry.createUnsafe(this)
        }
        var checks = 0
        var exits = 0
        owner.lifecycle.currentState = androidx.lifecycle.Lifecycle.State.RESUMED
        compose.setContent {
            androidx.compose.runtime.CompositionLocalProvider(
                androidx.lifecycle.compose.LocalLifecycleOwner provides owner
            ) {
                PibzuTheme {
                    VerifiedSession({}, { checks++; check(checks == 1) }, { exits++ }) {
                        androidx.compose.material3.Text("Playing lesson")
                    }
                }
            }
        }
        compose.onNodeWithText("Playing lesson").assertIsDisplayed()
        compose.runOnIdle { owner.lifecycle.currentState = androidx.lifecycle.Lifecycle.State.STARTED }
        compose.onNodeWithText("Playing lesson").assertDoesNotExist()
        compose.runOnIdle { owner.lifecycle.currentState = androidx.lifecycle.Lifecycle.State.RESUMED }
        compose.onNodeWithText("Try Again").assertIsDisplayed()
        compose.onNodeWithText("Playing lesson").assertDoesNotExist()
        org.junit.Assert.assertEquals(2, checks)
        org.junit.Assert.assertEquals(1, exits)
    }

    @Test fun stalledProfileCheckNeverOpensPlayback() {
        compose.setContent {
            PibzuTheme {
                VerifiedSession({}, { kotlinx.coroutines.awaitCancellation() }) {
                    androidx.compose.material3.Text("Playing lesson")
                }
            }
        }
        compose.onNodeWithText("Playing lesson").assertDoesNotExist()
        compose.mainClock.advanceTimeBy(8_100)
        compose.onNodeWithText("Try Again").assertIsDisplayed()
        compose.onNodeWithText("Playing lesson").assertDoesNotExist()
    }

    @Test fun guestRequestsNeedNoFirebase() {
        kotlinx.coroutines.runBlocking {
            val repository = Repository(org.robolectric.RuntimeEnvironment.getApplication())
            org.junit.Assert.assertTrue(repository.headers().isEmpty())
        }
    }

    @Test fun quizProvidesEncouragementAndAllowsRetryInEnglish() {
        val quiz = Quiz("Where does moonlight come from?", listOf("Earth","The Sun","Mars"), 1, "The Moon reflects sunlight.")
        compose.setContent { PibzuTheme { Surface { QuizCard(quiz) } } }
        compose.onNodeWithText("Mars").performClick()
        compose.onNodeWithText("Nice Try! Let's Learn Together.").assertIsDisplayed()
        compose.onNodeWithText("The Sun").performClick()
        compose.onNodeWithText("Great Job!").assertIsDisplayed()
        compose.onNodeWithText("The Moon reflects sunlight.").assertIsDisplayed()
    }

    @Test fun savedEmptyStateOffersAnAction() {
        var opened = false
        compose.setContent { PibzuTheme { Surface { Landing("Saved","Your favourite videos will appear here.") {
            Action("Explore Videos") { opened = true }
        } } } }
        compose.onNodeWithText("Explore Videos").performClick()
        assert(opened)
    }
}
