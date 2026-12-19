package com.pibzu.app

import java.time.Instant
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Test

class PlaybackClockTest {
    @Test fun rapidSwipesRetainPartialSeconds() {
        val total = (1..240).sumOf {
            val clock = PlaybackClock()
            clock.sample(true, 10)
            clock.sample(false, 260)
        }
        assertEquals(60_000L, total)
    }

    @Test fun pausesAndBufferingDoNotCountOrDoubleCharge() {
        val clock = PlaybackClock()
        assertEquals(0L, clock.sample(false, 0))
        assertEquals(0L, clock.sample(true, 100))
        assertEquals(1250L, clock.sample(true, 1350))
        assertEquals(150L, clock.sample(false, 1500))
        assertEquals(0L, clock.sample(false, 2500))
        assertEquals(0L, clock.sample(true, 7000))
        assertEquals(500L, clock.sample(false, 7500))
        assertEquals(0L, clock.sample(false, 7501))
    }

    @Test fun midnightUsesTheChildTimeZone() {
        val end = Instant.parse("2026-06-01T18:30:00.250Z")
        assertEquals(listOf("2026-06-01" to 750L, "2026-06-02" to 250L),
            viewingDays(end, ZoneId.of("Asia/Kolkata"), 1000))
        assertEquals(listOf("2026-06-01" to 1000L), viewingDays(end, ZoneId.of("UTC"), 1000))
    }
}
