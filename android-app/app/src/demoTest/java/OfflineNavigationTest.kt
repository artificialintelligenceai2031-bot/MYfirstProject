package com.pibzu.app

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], qualifiers = "en-w393dp-h852dp-xxhdpi", application = Pibzu::class)
class OfflineNavigationTest {
    @get:Rule val compose = createComposeRule()

    @Test fun browseFiveBundledLessons() {
        val family = Family(Repository(RuntimeEnvironment.getApplication()))
        var selected = ""
        compose.setContent {
            PibzuTheme {
                if (family.ready) Browse(family, "explore", { selected = it.id }, {})
            }
        }
        compose.waitUntil(10_000) {
            org.robolectric.Shadows.shadowOf(android.os.Looper.getMainLooper()).idle()
            family.ready || family.failed
        }
        org.junit.Assert.assertTrue(family.ready)
        compose.onNodeWithText("Space").performClick()
        compose.onNodeWithText("Pibu’s Moon Mission").performClick()
        org.junit.Assert.assertEquals("moon", selected)
        compose.onNodeWithContentDescription("Back").performClick()
        compose.onNodeWithText("Animals").performClick()
        compose.onNodeWithText("Why Whales Sing").performClick()
        org.junit.Assert.assertEquals("whale", selected)
    }
}
