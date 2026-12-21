@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.pibzu.app

import java.io.IOException
import androidx.media3.common.C
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.upstream.DefaultLoadErrorHandlingPolicy
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy.LoadErrorInfo

private val temporaryStatuses = setOf(408, 500, 502, 503, 504)

// Media3 resumes the interrupted data request and retains the current play position.
internal class MediaRetry : DefaultLoadErrorHandlingPolicy(2) {
    // Media3 considers some denials eligible for a different HLS rendition.
    // Keep access decisions final across qualities as well as direct retries.
    override fun isEligibleForFallback(exception: IOException): Boolean =
        (exception as? HttpDataSource.InvalidResponseCodeException)?.responseCode in temporaryStatuses

    override fun getRetryDelayMsFor(info: LoadErrorInfo): Long {
        val status = (info.exception as? HttpDataSource.InvalidResponseCodeException)?.responseCode
        return mediaRetryDelay(info.errorCount, status, super.getRetryDelayMsFor(info))
    }
}

internal fun mediaRetryDelay(count: Int, httpStatus: Int?, defaultDelay: Long): Long {
    if (count !in 1..2 || defaultDelay == C.TIME_UNSET) return C.TIME_UNSET
    if (httpStatus != null && httpStatus !in temporaryStatuses) return C.TIME_UNSET
    return if (count == 1) 1000L else 3000L
}
