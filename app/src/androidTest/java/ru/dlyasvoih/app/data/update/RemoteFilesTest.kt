package ru.dlyasvoih.app.data.update

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayInputStream
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * Bounded HTTPS transfers used by catalog and APK updates. No network: a stub connection feeds
 * canned responses, which is the only way to exercise the redirect, size and checksum rules on a
 * device.
 */
@RunWith(AndroidJUnit4::class)
class RemoteFilesTest {
    private class StubConnection(
        url: URL,
        private val status: Int,
        private val body: ByteArray = ByteArray(0),
        private val location: String? = null,
        private val declaredLength: Long = body.size.toLong()
    ) : HttpURLConnection(url) {
        var disconnected = false
        override fun connect() {}
        override fun disconnect() { disconnected = true }
        override fun getResponseCode(): Int = status
        override fun getHeaderField(name: String?): String? =
            if (name.equals("Location", ignoreCase = true)) location else null
        override fun getContentLengthLong(): Long = declaredLength
        override fun getInputStream() = ByteArrayInputStream(body)
        override fun usingProxy(): Boolean = false
    }

    private fun sha256(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

    private fun target(name: String) = File(
        androidx.test.core.app.ApplicationProvider.getApplicationContext<android.content.Context>().cacheDir,
        "remote-files-test-$name").also { it.delete() }

    @Test fun httpsAddressMustBeCompleteAndClean() {
        assertNotNull(RemoteFiles.httpsUrl("https://example.com/catalog.zip"))
        for (value in listOf(null, "", "http://example.com/x", "https://user:pass@example.com/x",
            "https://example.com/x#fragment", "ftp://example.com/x",
            "https://" + "a".repeat(2050) + ".com/x")) {
            try {
                RemoteFiles.httpsUrl(value)
                fail("Должно быть отклонено: $value")
            } catch (expected: IllegalArgumentException) {
                assertTrue(expected.message.orEmpty().contains("HTTPS"))
            }
        }
    }

    @Test fun downloadVerifiesSizeAndChecksum() {
        val payload = "catalog-bytes".toByteArray()
        val file = target("ok")
        val files = RemoteFiles { url -> StubConnection(url, 200, payload) }
        val observed = mutableListOf<Long>()
        files.download("https://example.com/catalog.zip", file, payload.size.toLong(), sha256(payload)) {
            observed += it
        }
        assertArrayEquals(payload, file.readBytes())
        assertTrue(observed.isNotEmpty())
        file.delete()
    }

    @Test fun downloadRejectsAWrongChecksumAndRemovesThePartialFile() {
        val payload = "catalog-bytes".toByteArray()
        val file = target("bad-hash")
        val files = RemoteFiles { url -> StubConnection(url, 200, payload) }
        try {
            files.download("https://example.com/catalog.zip", file, payload.size.toLong(), "0".repeat(64)) {}
            fail("Неверная контрольная сумма должна быть отклонена")
        } catch (expected: IOException) {
            assertTrue(expected.message.orEmpty().contains("verification"))
        }
        assertFalse("Частично скачанный файл должен быть удалён", file.exists())
    }

    @Test fun downloadRejectsAWrongDeclaredLength() {
        val payload = ByteArray(10)
        val file = target("bad-length")
        // Server declares a different length than the size announced in the feed.
        val files = RemoteFiles { url -> StubConnection(url, 200, payload, declaredLength = 999) }
        try {
            files.download("https://example.com/catalog.zip", file, payload.size.toLong(), sha256(payload)) {}
            fail("Несовпадение длины должно быть отклонено")
        } catch (expected: IOException) {
            assertTrue(expected.message.orEmpty().contains("Unexpected download size"))
        }
        assertFalse(file.exists())
    }

    @Test fun downloadFollowsHttpsRedirectsAndRejectsTooMany() {
        val payload = "redirected".toByteArray()
        val file = target("redirect")
        val files = RemoteFiles { url ->
            if (url.toString().endsWith("/first")) StubConnection(url, 302, location = "https://example.com/second")
            else StubConnection(url, 200, payload)
        }
        files.download("https://example.com/first", file, payload.size.toLong(), sha256(payload)) {}
        assertArrayEquals(payload, file.readBytes())
        file.delete()

        // A redirect chain longer than the limit is refused.
        var count = 0
        val looping = RemoteFiles { url ->
            count += 1
            StubConnection(url, 302, location = "https://example.com/loop$count")
        }
        try {
            looping.download("https://example.com/start", file, payload.size.toLong(), sha256(payload)) {}
            fail("Цепочка редиректов сверх лимита должна быть отклонена")
        } catch (expected: IOException) {
            assertTrue(expected.message.orEmpty().contains("redirect"))
        }
        // A redirect pointing to plain HTTP must be refused too.
        val insecure = RemoteFiles { url ->
            StubConnection(url, 302, location = "http://example.com/plain")
        }
        try {
            insecure.download("https://example.com/start", file, payload.size.toLong(), sha256(payload)) {}
            fail("Редирект на HTTP должен быть отклонён")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("HTTPS"))
        }
    }

    @Test fun textRejectsAnOversizedFeed() {
        val huge = ByteArray(65 * 1024) { 'a'.code.toByte() }
        val files = RemoteFiles { url -> StubConnection(url, 200, huge) }
        try {
            files.text("https://example.com/latest.json")
            fail("Слишком большой фид должен быть отклонён")
        } catch (expected: IOException) {
            assertTrue(expected.message.orEmpty().contains("Feed"))
        }
    }
}
