@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.pibzu.app

import androidx.media3.common.C
import androidx.media3.datasource.DataSpec
import androidx.media3.datasource.HttpDataSource.InvalidResponseCodeException
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.LoadEventInfo
import androidx.media3.exoplayer.source.MediaLoadData
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy.FallbackOptions
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy.LoadErrorInfo
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], application = android.app.Application::class)
class MediaRecoveryTest {
    private val policy = MediaRetry()
    private val variants = FallbackOptions(1, 0, 2, 0)

    private fun failure(file: String, status: Int, count: Int = 1): LoadErrorInfo {
        val spec = DataSpec.Builder().setUri("https://example.invalid/$file").build()
        val error = InvalidResponseCodeException(status, null, null, emptyMap(), spec, byteArrayOf())
        return LoadErrorInfo(LoadEventInfo(1, spec, 0), MediaLoadData(C.DATA_TYPE_MEDIA), error, count)
    }

    @Test fun unavailableSegmentCanSwitchQualityButDeniedMediaCannot() {
        val segment = "r720_00001.ts"
        for (status in listOf(408, 500, 502, 503, 504)) {
            val fallback = policy.getFallbackSelectionFor(variants, failure(segment, status))
            assertEquals(LoadErrorHandlingPolicy.FALLBACK_TYPE_TRACK, fallback?.type)
        }
        for (status in listOf(401, 403, 404, 410, 416, 429)) {
            val error = failure(segment, status)
            assertNull(policy.getFallbackSelectionFor(variants, error))
            assertEquals(C.TIME_UNSET, policy.getRetryDelayMsFor(error))
        }
    }

    @Test fun singleCaptionTrackRetriesWithBoundedDelays() {
        val single = FallbackOptions(1, 0, 1, 0)
        for ((index, delay) in listOf(1000L, 3000L, C.TIME_UNSET).withIndex()) {
            val error = failure("subtitles.vtt", 503, index + 1)
            assertNull(policy.getFallbackSelectionFor(single, error))
            assertEquals(delay, policy.getRetryDelayMsFor(error))
        }
        assertEquals(C.TIME_UNSET, policy.getRetryDelayMsFor(failure("subtitles.vtt", 403)))
    }

    @Test fun retryRestoresPositionAndCaptionsWithQualityLimitBeforePreparing() {
        val player = ExoPlayer.Builder(RuntimeEnvironment.getApplication()).build()
        val base = "https://example.invalid/"
        val clip = Video("moon", "Moon", null, "Space", base+"video.mp4", base+"index.m3u8",
            base+"subtitles.vtt", null, 20.0, "studio", null, "en", null, null, null, false)
        try {
            player.applyViewingPreferences(true, true, 720)
            player.loadLesson(clip, 6200)
            val media = player.currentMediaItem!!.localConfiguration!!
            assertEquals(clip.hls_url, media.uri.toString())
            assertEquals(clip.subtitle_url, media.subtitleConfigurations.single().uri.toString())
            assertEquals(6200L, player.currentPosition)
            assertEquals(480, player.trackSelectionParameters.maxVideoWidth)
            assertFalse(C.TRACK_TYPE_TEXT in player.trackSelectionParameters.disabledTrackTypes)
            player.applyViewingPreferences(false, true, 360)
            assertEquals(360, player.trackSelectionParameters.maxVideoWidth)
            assertTrue(C.TRACK_TYPE_TEXT in player.trackSelectionParameters.disabledTrackTypes)
            player.loadLesson(clip.copy(hls_url = null), 21000)
            assertEquals(0L, player.currentPosition)
            assertEquals(clip.video_url, player.currentMediaItem!!.localConfiguration!!.uri.toString())
        } finally {
            player.release()
        }
    }
}
