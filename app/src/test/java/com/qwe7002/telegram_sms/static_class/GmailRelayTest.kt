package com.qwe7002.telegram_sms.static_class

import com.google.gson.JsonParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GmailRelayTest {
    private val token = "fixture_" + "a".repeat(40)

    @Test
    fun allowlistIsExplicitAndExact() {
        val settings = requireNotNull(GmailRelay.settingsFromInput(token, " ParcelCo, +447000000001"))
        assertTrue(settings.allows("parcelco"))
        assertTrue(settings.allows("+447000000001"))
        assertFalse(settings.allows("Fake ParcelCo"))
        assertFalse(settings.allows("+4470000000012"))
    }

    @Test
    fun invalidOrMissingCredentialsAndSendersFailClosed() {
        assertNull(GmailRelay.settingsFromInput("short", "ParcelCo"))
        assertNull(GmailRelay.settingsFromInput(token, "  , "))
        assertNull(GmailRelay.settingsFromInput(token, "*"))
        assertNull(GmailRelay.settingsFromInput(token, (0..20).joinToString(",") { "Sender$it" }))
    }

    @Test
    fun usesFixedEndpointAndExactRelayJsonContract() {
        val message = "From: TESTPARCEL\nOut for delivery, \"please leave outside\""
        val json = JsonParser.parseString(GmailRelay.payload("TESTPARCEL", message)).asJsonObject
        assertEquals(setOf("title", "message"), json.keySet())
        assertEquals("Receive SMS", json["title"].asString)
        assertEquals("From: TESTPARCEL\n$message", json["message"].asString)
        assertEquals("https://sms-alert.kulikov.uk/v1/sms-alert", GmailRelay.URL)
    }
}
