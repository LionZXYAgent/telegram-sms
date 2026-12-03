package com.qwe7002.telegram_sms.static_class

import android.content.Context
import com.google.gson.Gson
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.Locale

/** Optional, restricted second destination. No settings are shared with Telegram or HAR export. */
object GmailRelay {
    const val SERVICE_NAME = "Gmail relay"
    const val URL = "https://sms-alert.kulikov.uk/v1/sms-alert"
    private const val PREFS = "gmail_alert_relay"
    private const val TOKEN = "token"
    private const val SENDERS = "senders"
    private val validToken = Regex("[A-Za-z0-9_-]{32,128}")
    private val validSender = Regex("[A-Za-z0-9+ ._-]{1,40}")
    private val json = "application/json".toMediaType()
    private val gson = Gson()

    class Settings(val token: String, val senders: Set<String>) {
        fun allows(sender: String): Boolean = senders.contains(normalize(sender))
    }

    fun settingsFromInput(token: String, senders: String): Settings? {
        val cleanToken = token.trim()
        if (!validToken.matches(cleanToken)) return null
        val raw = senders.split(',', '\n').map { it.trim() }.filter { it.isNotEmpty() }
        if (raw.isEmpty() || raw.size > 20 || raw.any { !validSender.matches(it) }) return null
        return Settings(cleanToken, raw.map(::normalize).toSet())
    }

    fun load(context: Context): Settings? {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val token = prefs.getString(TOKEN, null) ?: return null
        val senders = prefs.getStringSet(SENDERS, null) ?: return null
        return settingsFromInput(token, senders.joinToString(","))
    }

    fun store(context: Context, settings: Settings?) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
        if (settings == null) prefs.clear()
        else prefs.putString(TOKEN, settings.token).putStringSet(SENDERS, settings.senders)
        prefs.apply()
    }

    private fun normalize(sender: String): String = sender.trim().uppercase(Locale.ROOT)

    // Constant event title intentionally matches the relay contract regardless of app locale.
    internal fun payload(sender: String, message: String): String = gson.toJson(
        mapOf("title" to "Receive SMS", "message" to "From: ${sender.trim()}\n$message")
    )

    fun send(client: OkHttpClient, settings: Settings, sender: String, message: String): Boolean {
        val request = Request.Builder()
            .url(URL)
            .header("Authorization", "Bearer ${settings.token}")
            .post(payload(sender, message).toRequestBody(json))
            .build()
        // Don't follow redirects or log any response text, credential, sender, or SMS text.
        val endpointClient = client.newBuilder().followRedirects(false).followSslRedirects(false).build()
        return try {
            endpointClient.newCall(request).execute().use { it.isSuccessful }
        } catch (_: IOException) {
            false
        }
    }
}
