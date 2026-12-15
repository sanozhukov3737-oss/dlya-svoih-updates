package ru.dlyasvoih.app.data.update

import android.app.NotificationManager
import android.content.Context
import ru.dlyasvoih.app.GuideApplication
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import java.io.ByteArrayInputStream
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * `UpdateNotifications.check` — the periodic network check behind the notification job. The feed
 * is served by a stub connection, so the whole path runs on the emulator without internet.
 */
@RunWith(AndroidJUnit4::class)
class UpdateCheckTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val prefs = context.getSharedPreferences("dlya_svoih", Context.MODE_PRIVATE)
    private val manager = context.getSystemService(NotificationManager::class.java)

    private class Stub(url: URL, private val body: ByteArray) : HttpURLConnection(url) {
        override fun connect() {}
        override fun disconnect() {}
        override fun getResponseCode(): Int = 200
        override fun getContentLengthLong(): Long = body.size.toLong()
        override fun getInputStream() = ByteArrayInputStream(body)
        override fun usingProxy(): Boolean = false
    }

    @Before fun setup() {
        prefs.edit().clear().commit()
        manager.cancel(UpdateNotifications.APP_ID)
        manager.cancel(UpdateNotifications.CATALOG_ID)
        UpdateNotifications.configure(context, true)
    }

    @After fun cleanup() {
        prefs.edit().clear().commit()
        manager.cancel(UpdateNotifications.APP_ID)
        manager.cancel(UpdateNotifications.CATALOG_ID)
    }

    private fun files(feed: String) = RemoteFiles { url -> Stub(url, feed.toByteArray()) }

    private fun installSigner(): String {
        val info = context.packageManager.getPackageInfo(context.packageName,
            android.content.pm.PackageManager.GET_SIGNING_CERTIFICATES)
        return java.security.MessageDigest.getInstance("SHA-256")
            .digest(info.signingInfo!!.apkContentsSigners.first().toByteArray())
            .joinToString("") { "%02x".format(it.toInt() and 255) }
    }

    private fun feed(app: RemoteApp? = null, catalogVersion: Long = 1): String {
        val root = JSONObject().put("formatVersion", 1).put("contentVersion", catalogVersion)
            .put("url", "https://example.com/catalog-$catalogVersion.zip").put("bytes", 100)
            .put("sha256", "a".repeat(64)).put("changes", "Тест").put("minAppCode", 1)
        if (app != null) root.put("app", JSONObject(RemoteAppSource.encode(app)).getJSONObject("app"))
        return root.toString()
    }

    @Test fun aCompatibleHigherAppOfferIsCachedAndNotified() = runBlocking {
        val app = RemoteApp(9_999_999, "9.9.9", context.packageName, 26,
            "https://example.com/app.apk", 1000, "a".repeat(64), installSigner(), "Проверка")
        UpdateNotifications.check(context, files(feed(app)))
        assertNotNull("предложение должно быть закешировано",
            prefs.getString("app_update_cached_offer", null))
        if (UpdateNotifications.enabled(context)) {
            assertEquals(9_999_999, prefs.getInt("app_update_notified_code", 0))
        }
    }

    @Test fun anOfferSignedWithAnotherKeyIsNotCached() = runBlocking {
        val app = RemoteApp(9_999_999, "9.9.9", context.packageName, 26,
            "https://example.com/app.apk", 1000, "a".repeat(64), "b".repeat(64), "Проверка")
        UpdateNotifications.check(context, files(feed(app)))
        assertNull("чужое предложение не должно кешироваться",
            prefs.getString("app_update_cached_offer", null))
        assertEquals(0, prefs.getInt("app_update_notified_code", 0))
    }

    @Test fun aFeedWithOnlyTheCatalogStillChecksTheCatalog() = runBlocking {
        // No app section at all: the catalog part of the feed must still be read without crashing.
        UpdateNotifications.check(context, files(feed(null, catalogVersion = 9_999_999L)))
        assertNull(prefs.getString("app_update_cached_offer", null))
    }

    @Test fun anUnreachableFeedIsAnErrorNotACrash() {
        val failing = RemoteFiles { throw IOException("нет сети") }
        try {
            runBlocking { UpdateNotifications.check(context, failing) }
            fail("ошибка сети должна выйти наружу, а не проглотиться в check")
        } catch (expected: IOException) {
            assertTrue(expected.message.orEmpty().contains("нет сети"))
        }
    }

    @Test fun disabledNotificationsSkipTheNetworkEntirely() = runBlocking {
        UpdateNotifications.configure(context, false)
        val failing = RemoteFiles { throw IOException("сеть не должна вызываться") }
        // With notifications disabled, check() returns before touching the network.
        UpdateNotifications.check(context, failing)
        assertNull(prefs.getString("app_update_cached_offer", null))
    }
}
