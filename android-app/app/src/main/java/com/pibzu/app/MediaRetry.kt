@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.pibzu.app

import androidx.media3.common.C
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.upstream.DefaultLoadErrorHandlingPolicy
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy.LoadErrorInfo

// Media3 resumes the interrupted data request and retains the current play position.
internal class MediaRetry : DefaultLoadErrorHandlingPolicy(2) {
    override fun getRetryDelayMsFor(info: LoadErrorInfo): Long {
        val status = (info.exception as? HttpDataSource.InvalidResponseCodeException)?.responseCode
        return mediaRetryDelay(info.errorCount, status, super.getRetryDelayMsFor(info))
    }
}

internal fun mediaRetryDelay(count: Int, httpStatus: Int?, defaultDelay: Long): Long {
    if (count !in 1..2 || defaultDelay == C.TIME_UNSET) return C.TIME_UNSET
    if (httpStatus != null && httpStatus !in listOf(408, 500, 502, 503, 504)) return C.TIME_UNSET
    return if (count == 1) 1000L else 3000L
}
