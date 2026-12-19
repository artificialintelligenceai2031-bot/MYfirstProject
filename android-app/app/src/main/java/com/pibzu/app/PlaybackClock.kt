package com.pibzu.app

import java.time.Instant
import java.time.ZoneId

/** One clock per player. Sample on state changes, periodic checks and disposal. */
internal class PlaybackClock {
    private var started: Long? = null

    fun sample(playing: Boolean, nowMs: Long): Long {
        val previous = started
        started = if (playing) nowMs else null
        return if (previous == null) 0L else (nowMs - previous).coerceAtLeast(0L)
    }
}

// Use wall time only to locate the profile's local day boundary.
internal fun viewingDays(end: Instant, zone: ZoneId, elapsedMs: Long): List<Pair<String, Long>> {
    val day = end.atZone(zone).toLocalDate()
    val sinceMidnight = end.toEpochMilli() - day.atStartOfDay(zone).toInstant().toEpochMilli()
    val today = minOf(elapsedMs, sinceMidnight)
    return buildList {
        if (elapsedMs > today) add(day.minusDays(1).toString() to elapsedMs - today)
        add(day.toString() to today)
    }
}
