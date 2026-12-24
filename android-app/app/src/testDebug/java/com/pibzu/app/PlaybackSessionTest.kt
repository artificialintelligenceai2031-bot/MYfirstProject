@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.pibzu.app

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.pager.VerticalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.media3.common.ForwardingPlayer
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], application = android.app.Application::class)
class PlaybackSessionTest {
    @get:Rule val compose = createComposeRule()
    private val events = mutableListOf<String>()

    // Exercise Media3 commands without a network source or a hardware decoder.
    private fun player(id: String) = object : ForwardingPlayer(
        ExoPlayer.Builder(RuntimeEnvironment.getApplication()).build()
    ) {
        override fun play() {
            super.play()
            assertEquals(Player.REPEAT_MODE_ONE, repeatMode)
            assertTrue(playWhenReady)
            events.add("play $id")
        }
        override fun release() {
            events.add("release $id")
            super.release()
        }
    }

    @Test fun briefBufferingDoesNotFlashOrCarryOverToTheNextClip() {
        var clip by mutableIntStateOf(1)
        var buffering by mutableStateOf(true)
        compose.setContent {
            key(clip) {
                androidx.compose.material3.Text("Clip $clip")
                if (buffering) DelayedBuffering { androidx.compose.material3.Text("Loading") }
            }
        }
        compose.mainClock.autoAdvance = false
        compose.mainClock.advanceTimeBy(200)
        compose.onNodeWithText("Loading").assertDoesNotExist()
        // Let Compose apply the page change before measuring the new timer.
        compose.mainClock.autoAdvance = true
        compose.runOnIdle { clip++ }
        compose.onNodeWithText("Clip 2").assertExists()
        compose.mainClock.autoAdvance = false
        compose.mainClock.advanceTimeBy(200)
        compose.onNodeWithText("Loading").assertDoesNotExist()
        compose.mainClock.advanceTimeBy(200)
        compose.mainClock.autoAdvance = true
        compose.onNodeWithText("Loading").assertExists()
        compose.runOnIdle { buffering = false }
        compose.onNodeWithText("Loading").assertDoesNotExist()
    }

    @Test fun swipeBothWaysThenRevokeConsent() {
        var consent = true
        compose.setContent {
            PibzuTheme {
                VerifiedSession({}, { check(consent) }) {
                    val pager = rememberPagerState { 2 }
                    VerticalPager(pager, Modifier.fillMaxSize().testTag("feed")) { page ->
                        if (page == pager.settledPage) {
                            PlaybackSession("$page", 1, false, { player("$page") }, {}, {}, { fail() })
                        }
                    }
                }
            }
        }
        compose.onNodeWithTag("feed").performTouchInput { swipeUp() }
        compose.waitForIdle()
        compose.onNodeWithTag("feed").performTouchInput { swipeDown() }
        compose.runOnIdle {
            assertEquals(listOf("play 0", "release 0", "play 1", "release 1", "play 0"), events)
            consent = false
        }
        compose.mainClock.advanceTimeBy(15_100)
        compose.onNodeWithTag("feed").assertDoesNotExist()
        compose.runOnIdle {
            assertEquals("release 0", events.last())
            assertEquals(6, events.size)
        }
    }

    @Test fun withdrawnLessonReleasesLoopingPlayer() {
        compose.setContent {
            PlaybackSession("moon", 1, false, { player("moon") }, {}, {},
                { events.add("blocked") }, verify = { false })
        }
        compose.waitForIdle()
        compose.mainClock.advanceTimeBy(15_100)
        compose.runOnIdle {
            assertEquals(listOf("play moon", "release moon", "blocked"), events)
        }
    }

    @Test fun stalledVisibilityCheckReleasesLoopingPlayer() {
        compose.setContent {
            PlaybackSession("moon", 1, false, { player("moon") }, {}, {},
                { events.add("blocked") }, verify = { kotlinx.coroutines.awaitCancellation() })
        }
        compose.waitForIdle()
        compose.mainClock.advanceTimeBy(23_200)
        compose.runOnIdle {
            assertEquals(listOf("play moon", "release moon", "blocked"), events)
        }
    }

    @Test fun replacedClipCannotStartAfterLateLoad() {
        val ready = CompletableDeferred<Unit>()
        var id by mutableStateOf("moon")
        compose.setContent {
            val clip = id
            PlaybackSession(clip, 1, false, {
                // Simulate a slow provider that returns a player even after cancellation.
                if (clip == "moon") kotlinx.coroutines.withContext(kotlinx.coroutines.NonCancellable) {
                    ready.await()
                }
                player(clip)
            }, {}, {}, { fail() })
        }
        compose.runOnIdle { id = "whale" }
        compose.runOnIdle {
            assertEquals(listOf("play whale"), events)
            ready.complete(Unit)
        }
        compose.runOnIdle { assertEquals(listOf("play whale", "release moon"), events) }
    }

    @Test fun panelOpenedDuringLoadPreventsLateAutoplay() {
        val ready = CompletableDeferred<Unit>()
        var panel by mutableStateOf(false)
        var attached: Player? = null
        compose.setContent {
            PlaybackSession("moon", 1, panel, { ready.await(); player("moon") },
                { attached = it }, { attached = null }, { fail() })
        }
        compose.runOnIdle { panel = true }
        compose.runOnIdle { ready.complete(Unit) }
        compose.runOnIdle {
            assertNotNull(attached)
            assertFalse(attached!!.playWhenReady)
            panel = false
        }
        compose.runOnIdle { assertTrue(events.isEmpty()) }
    }
}
