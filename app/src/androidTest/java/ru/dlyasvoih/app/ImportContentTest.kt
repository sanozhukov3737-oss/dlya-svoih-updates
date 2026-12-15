package ru.dlyasvoih.app

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.UpdateState
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.data.update.ContentUpdater
import ru.dlyasvoih.app.data.update.PackFiles
import java.io.ByteArrayInputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.util.zip.CRC32
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * `GuideRepository.importContent` — importing a downloaded catalog pack chosen by the user. The
 * error paths matter most: a wrong file should end in `UpdateState.Error` and leave the installed
 * catalog untouched.
 */
@RunWith(AndroidJUnit4::class)
class ImportContentTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "import-content-test.db"
    private lateinit var db: GuideDatabase
    private lateinit var updater: ContentUpdater
    private lateinit var repo: GuideRepository
    private val work = File(context.cacheDir, "import-content-test")

    @Before fun setup() {
        context.deleteDatabase(name)
        work.deleteRecursively()
        db = GuideDatabase.create(context, name)
        updater = ContentUpdater(context, db)
        repo = GuideRepository(db, context.getSharedPreferences("import-content-test", Context.MODE_PRIVATE),
            updater, appCode = 1)
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        work.deleteRecursively()
        context.getSharedPreferences("import-content-test", Context.MODE_PRIVATE).edit().clear().commit()
    }

    private fun bundledVersion(): Long =
        context.assets.open("database/content-version.txt").bufferedReader().use { it.readText().trim().toLong() }

    private fun writePack(file: File, version: Long, corruptHash: Boolean = false) {
        work.mkdirs()
        val source = File(work, "pack-src.db")
        context.assets.open("database/guide-v29.db").use { input ->
            FileOutputStream(source).use { output -> input.copyTo(output) }
        }
        SQLiteDatabase.openDatabase(source.path, null,
            SQLiteDatabase.OPEN_READWRITE or SQLiteDatabase.NO_LOCALIZED_COLLATORS).use { database ->
            database.execSQL("DELETE FROM images")
            database.execSQL("UPDATE cards SET thumbnailPath = NULL")
            database.execSQL("UPDATE metadata SET value = ? WHERE `key` = 'content_version'",
                arrayOf(version.toString()))
        }
        val bytes = source.readBytes()
        val sha = if (corruptHash) "0".repeat(64) else PackFiles.sha256(source)
        val manifest = JSONObject().put("formatVersion", 1).put("contentVersion", version)
            .put("files", JSONArray().put(JSONObject().put("path", "guide.db")
                .put("bytes", bytes.size.toLong()).put("sha256", sha)))
        ZipOutputStream(FileOutputStream(file)).use { zip ->
            for ((entryName, content) in listOf("manifest.json" to manifest.toString().toByteArray(),
                "guide.db" to bytes)) {
                val entry = ZipEntry(entryName).apply {
                    method = ZipEntry.STORED
                    size = content.size.toLong()
                    compressedSize = content.size.toLong()
                    crc = CRC32().apply { update(content) }.value
                }
                zip.putNextEntry(entry)
                zip.write(content)
                zip.closeEntry()
            }
        }
    }

    private fun awaitState(timeoutMs: Long = 10_000, accept: (UpdateState) -> Boolean): UpdateState {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < deadline) {
            val state = repo.updateState.value
            if (accept(state)) return state
            Thread.sleep(25)
        }
        return repo.updateState.value
    }

    @Test fun aValidPackIsImportedAndUpdatesTheCatalogVersion() = runBlocking(Dispatchers.IO) {
        val version = bundledVersion() + 1
        val pack = File(work, "ok.zip")
        writePack(pack, version)
        repo.importContent { FileInputStream(pack) }
        val state = awaitState { it is UpdateState.Done || it is UpdateState.Error }
        assertTrue("ожидалось Done, получено $state", state is UpdateState.Done)
        assertEquals(version, (state as UpdateState.Done).version)
        assertEquals(version.toString(), db.guideDao().metadata("content_version"))
    }

    @Test fun aPackWithAWrongChecksumEndsInAnErrorAndKeepsTheCatalog() = runBlocking(Dispatchers.IO) {
        val version = bundledVersion() + 1
        val pack = File(work, "bad.zip")
        writePack(pack, version, corruptHash = true)
        repo.importContent { FileInputStream(pack) }
        val state = awaitState { it is UpdateState.Done || it is UpdateState.Error }
        assertTrue("ожидалась ошибка, получено $state", state is UpdateState.Error)
        assertEquals("версия установленного каталога не должна измениться",
            bundledVersion().toString(), db.guideDao().metadata("content_version"))
    }

    @Test fun aFileThatIsNotAPackEndsInAnError() = runBlocking(Dispatchers.IO) {
        repo.importContent { ByteArrayInputStream("это не пакет".toByteArray()) }
        val state = awaitState { it is UpdateState.Done || it is UpdateState.Error }
        assertTrue("ожидалась ошибка, получено $state", state is UpdateState.Error)
        assertEquals(bundledVersion().toString(), db.guideDao().metadata("content_version"))
    }
}
