package com.pibzu.app

import com.google.gson.Gson
import com.google.gson.JsonObject
import kotlinx.coroutines.runBlocking
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.junit.Assert.*
import org.junit.Test
import retrofit2.HttpException
import java.net.URLEncoder
import java.time.LocalDate
import java.time.ZoneOffset

// Runs on the JVM against the real local API and Firebase Auth emulator.
class UsbIntegrationTest {
    private val client = OkHttpClient.Builder().followRedirects(false).build()
    private val api = service()
    private fun auth(path: String, data: Map<String,String>): JsonObject {
        val body = Gson().toJson(data).toRequestBody("application/json".toMediaType())
        val request = Request.Builder().url(BuildConfig.API + path).post(body).build()
        return client.newCall(request).execute().use {
            check(it.code == 200) { "Auth emulator returned ${it.code}" }
            Gson().fromJson(it.body!!.string(), JsonObject::class.java)
        }
    }

    private suspend fun denied(code: Int, block: suspend () -> Unit) {
        try { block(); fail("Access unexpectedly allowed") }
        catch (e: HttpException) { assertEquals(code, e.code()) }
    }

    @Test fun localFamily() = runBlocking {
        assertEquals("http://127.0.0.1:8115/", BuildConfig.API)
        assertEquals("com.pibzu.app.usb", BuildConfig.APPLICATION_ID)
        assertTrue(api.config().guest_limit == 5)
        assertTrue(api.list(emptyMap(),"feed",emptyMap(),0).items.isNotEmpty())
        denied(401) { api.me(emptyMap()) }
        val prefix = "www.googleapis.com/identitytoolkit/v3/relyingparty/"
        val response = auth(prefix+"verifyAssertion", mapOf("requestUri" to "http://localhost",
            "postBody" to "id_token="+URLEncoder.encode(AccountMode.identity,"UTF-8")+"&providerId=google.com"))
        val id = response["idToken"].asString
        auth(prefix+"getAccountInfo", mapOf("idToken" to id))
        val refreshed = auth("securetoken.googleapis.com/v1/token", mapOf(
            "grantType" to "refresh_token","refreshToken" to response["refreshToken"].asString))
        val parent = signedHeaders(refreshed["id_token"].asString,null,null)
        val account = api.me(parent)
        assertTrue(account.canConsent)
        if (account.consent) api.post(parent,"consents",mapOf("accepted" to false))
        denied(403) { api.profiles(parent,0) }
        api.post(parent,"consents",api.me(parent).consentRequest())
        val profile = api.create(parent,mapOf("nickname" to "Pibu","age_group" to "6-8","avatar" to "bee"))
        val child = parent + ("X-Profile-Id" to profile.id)
        val settings = mapOf("profile_id" to profile.id,"wake_time" to "00:00","bedtime" to "00:00")
        api.put(parent,"parent/settings",settings)
        val clip = api.video(child,"moon")
        val media = mediaClient(child)
        fun read(url: String, expected: Int) {
            val request = Request.Builder().url(url).header("Range","bytes=0-5").build()
            media.newCall(request).execute().use {
                assertEquals(expected,it.code)
                if (expected == 206) assertEquals(6,it.body!!.bytes().size)
            }
        }
        read(clip.video_url,206)
        read(checkNotNull(clip.subtitle_url),206)
        api.post(child,"videos/moon/bookmark",mapOf("saved" to true))
        assertTrue(api.video(child,"moon").saved)
        api.put(parent,"parent/settings",settings + ("blocked_categories" to listOf(clip.category)))
        read(clip.video_url,404)
        api.put(parent,"parent/settings",settings + mapOf("daily_minutes" to 1,"blocked_categories" to emptyList<String>()))
        val day = LocalDate.now(ZoneOffset.UTC).toString()
        val sample = ScreenTime(day,"a".repeat(32),60000)
        assertTrue(api.syncTime(child,profile.id,sample).break_required)
        read(clip.video_url,403)
        api.post(parent,"consents",mapOf("accepted" to false))
        denied(403) { api.list(child,"feed",emptyMap(),0) }
        api.delete(parent,profile.id)
    }
}
