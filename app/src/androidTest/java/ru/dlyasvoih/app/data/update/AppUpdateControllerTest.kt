package ru.dlyasvoih.app.data.update

import android.content.Context
import android.content.SharedPreferences
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import java.io.ByteArrayInputStream
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * `AppUpdateController.check()` against a stubbed feed: the network is replaced by a fake
 * `HttpURLConnection`, so the state machine can be exercised on the emulator without internet.
 * The rules for a valid APK offer are in `ApkUpdatePolicy`, covered by host tests; here the
 * question is whether the controller reaches the right state for each answer of the feed.
 */
@RunWith(AndroidJUnit4::class)
class AppUpdateControllerTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private lateinit var prefs: SharedPreferences
    private val cache = File(context.cacheDir, "app-update-test")

    private class Stub(url: URL, private val body: ByteArray, private val status: Int = 200) : HttpURLConnection(url) {
        override fun connect() {}
        override fun disconnect() {}
        override fun getResponseCode(): Int = status
        override fun getContentLengthLong(): Long = body.size.toLong()
        override fun getInputStream() = ByteArrayInputStream(body)
        override fun usingProxy(): Boolean = false
    }

    @Before fun setup() {
        prefs = context.getSharedPreferences("app-update-test", Context.MODE_PRIVATE)
        prefs.edit().clear().commit()
        cache.deleteRecursively()
    }

    @After fun cleanup() {
        prefs.edit().clear().commit()
        cache.deleteRecursively()
    }

    private fun installSigner(): String {
        val info = context.packageManager.getPackageInfo(context.packageName,
            android.content.pm.PackageManager.GET_SIGNING_CERTIFICATES)
        return MessageDigest.getInstance("SHA-256").digest(info.signingInfo!!.apkContentsSigners.first().toByteArray())
            .joinToString("") { "%02x".format(it.toInt() and 255) }
    }

    private fun controller(feed: String?): AppUpdateController {
        val files = if (feed == null) RemoteFiles { url -> Stub(url, ByteArray(0), 404) }
        else RemoteFiles { url -> Stub(url, feed.toByteArray()) }
        return AppUpdateController(context, prefs, RemoteAppSource(cache, files))
    }

    private fun offer(code: Int, signer: String = installSigner(), minSdk: Int = 26): String =
        RemoteAppSource.encode(RemoteApp(code, "9.9.9", context.packageName, minSdk,
            "https://example.com/app.apk", 1000, "a".repeat(64), signer, "Проверка"))

    private fun awaitState(controller: AppUpdateController, timeoutMs: Long = 10_000,
            accept: (AppUpdateState) -> Boolean): AppUpdateState {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < deadline) {
            val state = controller.state.value
            if (accept(state)) return state
            runBlocking { delay(25) }
        }
        return controller.state.value
    }

    @Test fun aHigherVersionSignedWithTheInstalledKeyBecomesAvailable() {
        val controller = controller(offer(9_999_999))
        controller.check(automatic = false)
        val state = awaitState(controller) { it is AppUpdateState.Available || it is AppUpdateState.Error }
        assertTrue("ожидалось Available, получено $state", state is AppUpdateState.Available)
        // The offer is cached for the next launch.
        assertNotNull(prefs.getString("app_update_cached_offer", null))
    }

    @Test fun anOfferSignedWithAnotherKeyIsRejected() {
        val controller = controller(offer(9_999_999, signer = "b".repeat(64)))
        controller.check(automatic = false)
        val state = awaitState(controller) { it !is AppUpdateState.Idle && it !is AppUpdateState.Checking }
        assertTrue("ожидалась ошибка подписи, получено $state", state is AppUpdateState.Error)
        assertTrue((state as AppUpdateState.Error).message.contains("другим ключом"))
    }

    @Test fun anOfferForTheInstalledVersionIsCurrent() {
        val installedCode = context.packageManager.getPackageInfo(context.packageName, 0).longVersionCode
        val controller = controller(offer(installedCode.toInt()))
        controller.check(automatic = false)
        val state = awaitState(controller) { it !is AppUpdateState.Idle && it !is AppUpdateState.Checking }
        assertEquals(AppUpdateState.Current, state)
    }

    @Test fun anOfferForAnotherPackageIsRejected() {
        val app = RemoteApp(9_999_999, "9.9.9", "com.example.other", 26, "https://example.com/app.apk",
            1000, "a".repeat(64), installSigner(), "Проверка")
        val controller = controller(RemoteAppSource.encode(app))
        controller.check(automatic = false)
        val state = awaitState(controller) { it !is AppUpdateState.Idle && it !is AppUpdateState.Checking }
        assertTrue("ожидалась ошибка пакета, получено $state", state is AppUpdateState.Error)
    }

    @Test fun anOfferThatNeedsANewerAndroidIsUnsupported() {
        val controller = controller(offer(9_999_999, minSdk = 99))
        controller.check(automatic = false)
        val state = awaitState(controller) { it !is AppUpdateState.Idle && it !is AppUpdateState.Checking }
        assertEquals(AppUpdateState.Unsupported(99), state)
    }

    @Test fun aCatalogOnlyFeedReportsNotPublished() {
        val controller = controller(JSONObject().put("formatVersion", 1).put("contentVersion", 500).toString())
        controller.check(automatic = false)
        val state = awaitState(controller) { it !is AppUpdateState.Idle && it !is AppUpdateState.Checking }
        assertEquals(AppUpdateState.NotPublished, state)
    }

    @Test fun anUnreachableServerBecomesAnError() {
        val controller = controller(null)
        controller.check(automatic = false)
        val state = awaitState(controller) { it !is AppUpdateState.Idle && it !is AppUpdateState.Checking }
        assertTrue("ожидалась ошибка сети, получено $state", state is AppUpdateState.Error)
    }
}
