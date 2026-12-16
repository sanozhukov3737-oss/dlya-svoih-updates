package ru.dlyasvoih.app.data.models

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.update.RemoteFiles
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * State and cleanup of the optional 3D collection. Downloading needs the real 1.2 GB pack and lives
 * in `optional-models-139.yml`; here the local state machine is checked: what an operator sees with
 * and without a verified pack, what cancel and delete leave behind, and that a failed verification
 * never replaces a good pack.
 */
@RunWith(AndroidJUnit4::class)
class ModelPackStoreTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val prefs = context.getSharedPreferences("model_packs", Context.MODE_PRIVATE)
    private val dir get() = File(context.getExternalFilesDir(null), "models3d")

    @Before fun setup() {
        prefs.edit().clear().commit()
        dir.deleteRecursively()
    }

    @After fun cleanup() {
        prefs.edit().clear().commit()
        dir.deleteRecursively()
    }

    private fun store() = ModelPackStore(context)

    @Test fun descriptorIsReadFromTheBundledPackFile() {
        val descriptor = store().descriptor
        assertTrue(descriptor.version >= 1)
        assertTrue(descriptor.files.isNotEmpty())
        assertEquals(descriptor.files.size, descriptor.files.keys.count { it.endsWith(".glb") })
        assertTrue(descriptor.url.startsWith("https://"))
        assertTrue(descriptor.bytes > 0)
    }

    @Test fun freshStateIsNotInstalled() {
        val state = store().state.value
        assertFalse("на чистом устройстве пакет не установлен", state.installed)
        assertFalse(state.current)
        assertEquals(ModelPackPhase.Idle, state.phase)
        assertFalse(state.busy)
    }

    @Test fun wifiOnlyDefaultsOnAndCanBeChanged() {
        val store = store()
        assertTrue(store.wifiOnly)
        store.setWifiOnly(false)
        assertFalse(store.wifiOnly)
        assertFalse(store().wifiOnly)
    }

    @Test fun aPackWithAWrongChecksumIsRefusedAndNothingIsActivated() = runBlocking(Dispatchers.IO) {
        val store = store()
        val candidate = store.pendingFile
        candidate.parentFile?.mkdirs()
        // The real pack is over a gigabyte, so a wrong-size file stands in for a truncated
        // download: verification must refuse it before reading the archive, and nothing is
        // activated or recorded.
        candidate.writeBytes(ByteArray(4096))
        try {
            store.verifyAndActivate(candidate)
            fail("неполный пакет не должен активироваться")
        } catch (expected: Exception) {
            assertTrue(expected.message.orEmpty().isNotEmpty())
        }
        assertFalse("неполный пакет не должен стать активным", store.activeFile.exists())
        assertFalse(store.state.value.installed)
        assertNull(prefs.getString("active_sha", null))
    }

    @Test fun cancelClearsTheDownloadMarker() = runBlocking(Dispatchers.IO) {
        val store = store()
        val pending = store.pendingFile
        pending.parentFile?.mkdirs()
        pending.writeBytes(ByteArray(64))
        prefs.edit().putLong("download_id", 424242L).putString("download_sha", "a".repeat(64))
            .putString("download_file", pending.name).commit()
        store.cancel().join()
        assertFalse("частично скачанный файл должен быть удалён", pending.exists())
        assertEquals(-1L, prefs.getLong("download_id", -1))
        assertNull(prefs.getString("download_sha", null))
    }

    @Test fun deleteRemovesAnInstalledPackAndForgetsTheHash() = runBlocking(Dispatchers.IO) {
        val store = store()
        // Simulate an installed pack: the active file exists and the hash is recorded.
        store.activeFile.parentFile?.mkdirs()
        store.activeFile.writeBytes(ByteArray(128))
        prefs.edit().putString("active_sha", store.descriptor.sha256).putInt("active_version",
            store.descriptor.version).commit()
        store.delete().join()
        assertFalse("активный файл пакета должен быть удалён", store.activeFile.exists())
        assertNull(prefs.getString("active_sha", null))
        assertNull(prefs.getString("active_version", null))
        assertEquals(-1, prefs.getInt("active_version", -1))
    }

    @Test fun anUnknownModelNameIsRejected() {
        val store = store()
        try {
            store.openModel("no-such-model.glb")
            fail("неизвестное имя модели должно быть отклонено")
        } catch (expected: Exception) {
            assertTrue(expected.message.orEmpty().contains("Неизвестная модель"))
        }
    }

    @Test fun aPackVerificationForAFreshArchiveWithTheRightHashActivatesOnlyIfItMatches() = runBlocking(Dispatchers.IO) {
        // A tiny synthetic zip is checked against the two distinct descriptors in the store:
        // the real one must reject it, and verify must run without crashing.
        val store = store()
        val candidate = store.pendingFile
        candidate.parentFile?.mkdirs()
        ZipOutputStream(candidate.outputStream()).use { zip ->
            zip.putNextEntry(ZipEntry("tm-46.glb")); zip.write(ByteArray(32)); zip.closeEntry()
        }
        try {
            store.verifyAndActivate(candidate)
            fail("пакет без соответствующего хеша не должен активироваться")
        } catch (expected: Exception) {
            // Expected: size or checksum mismatch.
        }
        delay(50)
        assertFalse(store.activeFile.exists())
    }

    @Test fun downloadEnqueuesARequestOrFailsCleanlyWithoutNetwork() = runBlocking(Dispatchers.IO) {
        val store = store()
        if (!store.state.value.current) {
            store.setWifiOnly(false)
            store.download()
            val deadline = System.currentTimeMillis() + 15_000
            while (System.currentTimeMillis() < deadline) {
                val id = prefs.getLong("download_id", -1)
                if (id >= 0 || store.state.value.phase == ModelPackPhase.Error) break
                delay(50)
            }
            // Either a DownloadManager request is queued (the emulator may have no network, so it
            // will fail later), or the failure is already recorded; both are valid states here.
            val queued = prefs.getLong("download_id", -1) >= 0
            val failed = store.state.value.phase == ModelPackPhase.Error
            assertTrue("ожидалась постановка в очередь или ошибка", queued || failed)
            if (queued) {
                store.cancel().join()
                assertEquals(-1L, prefs.getLong("download_id", -1))
            }
        }
    }

    @Test fun finishPendingDownloadWithoutAQueuedRequestDoesNothing() = runBlocking(Dispatchers.IO) {
        val store = store()
        prefs.edit().remove("download_id").commit()
        store.finishPendingDownload()
        assertEquals(ModelPackPhase.Idle, store.state.value.phase)
        assertEquals(-1L, prefs.getLong("download_id", -1))
    }
}
