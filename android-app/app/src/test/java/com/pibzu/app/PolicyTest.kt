package com.pibzu.app

import org.junit.Assert.*
import org.junit.Test
import java.time.ZonedDateTime

class PolicyTest {
    @Test fun signedRequestsSeparateParentAndChildHeaders() {
        val parent = signedHeaders("identity", null, "proof")
        assertEquals(mapOf("Authorization" to "Bearer identity", "X-Firebase-AppCheck" to "proof"), parent)
        assertEquals(parent + ("X-Profile-Id" to "child"), signedHeaders("identity", "child", "proof"))
        assertFalse(signedHeaders("identity", null, null).containsKey("X-Firebase-AppCheck"))
        assertThrows(IllegalArgumentException::class.java) { signedHeaders("identity", null, " ") }
    }
    @Test fun guestLimitCountsOnlyDifferentClips() {
        val watched = setOf("moon","oceans","flowers")
        assertTrue(canWatch("moon",watched,3))
        assertFalse(canWatch("sun",watched,3))
        assertTrue(canWatch("sun",watched,4))
        assertFalse(canWatch("sun",emptySet(),0))
    }

    @Test fun overnightAndDaytimeQuietHours() {
        val overnight = Rules(bedtime = "20:00",wake_time = "07:00")
        fun at(t: String) = ZonedDateTime.parse("2026-01-01T${t}:00Z")
        assertFalse(overnight.restTime(at("19:59")))
        assertTrue(overnight.restTime(at("20:00")))
        assertTrue(overnight.restTime(at("06:59")))
        assertFalse(overnight.restTime(at("07:00")))
        assertTrue(overnight.copy(bedtime = "12:00",wake_time = "14:00").restTime(at("12:15")))
        assertFalse(overnight.copy(bedtime = "07:00").restTime(at("04:00")))
    }

    @Test fun searchAndProfileValidation() {
        assertFalse(safeQuery("person@example.com"))
        assertFalse(safeQuery("555-555-0123"))
        assertFalse(safeQuery("www.example.com"))
        assertTrue(safeQuery("chapter 10"))
        assertTrue(validName("Sky"))
        assertFalse(validName("555 123 4567"))
        assertFalse(validName("Pibu@example.com"))
        assertTrue(validTime("00:00"))
        assertFalse(validTime("24:00"))
    }

    @Test fun deepLinksOnlyContainAnOpaqueVideoId() {
        val domain = "pibzu.test"
        assertEquals("moon",linkId(domain,"https",listOf("v","moon"),domain))
        assertNull(linkId("other.test","https",listOf("v","moon"),domain))
        assertNull(linkId(domain,"https",listOf("v",".."),domain))
        assertNull(linkId(domain,"http",listOf("v","moon"),domain))
        assertNull(linkId(domain,"https",listOf("parent","moon"),domain))
    }

    @org.junit.Test fun startOnlyOnCompletedSwipeOrPermittedAdvance() {
        org.junit.Assert.assertFalse(shouldStartClip(0, 0, null))
        org.junit.Assert.assertTrue(shouldStartClip(0, 1, null))
        org.junit.Assert.assertTrue(shouldStartClip(1, 0, null))
        org.junit.Assert.assertFalse(shouldStartClip(1, 1, null))
        org.junit.Assert.assertFalse(shouldStartClip(1, 0, 0))
    }
}
