package com.pibzu.app

import androidx.media3.common.C
import org.junit.Assert.assertEquals
import org.junit.Test

class MediaRetryTest {
    @Test fun networkRetriesBackOffAndStop() {
        for (status in listOf(null, 408, 500, 502, 503, 504)) {
            assertEquals(1000L, mediaRetryDelay(1, status, 0))
            assertEquals(3000L, mediaRetryDelay(2, status, 1000))
            assertEquals(C.TIME_UNSET, mediaRetryDelay(3, status, 2000))
        }
    }

    @Test fun noRetriesForDeniedRemovedOrInvalidMedia() {
        for (status in listOf(401, 403, 404, 410, 416, 429, 451)) {
            assertEquals(C.TIME_UNSET, mediaRetryDelay(1, status, 0))
        }
        assertEquals(C.TIME_UNSET, mediaRetryDelay(1, null, C.TIME_UNSET))
    }
}
