package com.pibzu.app

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import java.io.IOException
import okhttp3.ResponseBody.Companion.toResponseBody
import retrofit2.HttpException
import retrofit2.Response

class ReportTest {
    @Test fun lostReplyKeepsTheSameCaseAndProfile() = runBlocking {
        val attempts = mutableListOf<HeadersMap>()
        val identity = signedHeaders("test", "child", null)
        deliverReport(identity) {
            attempts.add(it)
            if (attempts.size == 1) throw IOException()
        }
        assertEquals(2, attempts.size)
        assertEquals(attempts.first(), attempts.last())
        assertTrue(attempts.first().getValue("Idempotency-Key").isNotBlank())
        assertEquals(identity, attempts.last() - "Idempotency-Key")
    }

    @Test fun deniedReportIsNeverResubmitted() {
        var calls = 0
        assertThrows(HttpException::class.java) {
            runBlocking {
                deliverReport(emptyMap()) {
                    calls++
                    throw HttpException(Response.error<Unit>(403, "".toResponseBody()))
                }
            }
        }
        assertEquals(1, calls)
    }
}
