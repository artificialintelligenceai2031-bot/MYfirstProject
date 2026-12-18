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
