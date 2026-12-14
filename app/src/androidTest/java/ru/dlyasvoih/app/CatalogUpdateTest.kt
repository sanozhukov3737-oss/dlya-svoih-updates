package ru.dlyasvoih.app

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.data.local.MetadataEntity
import ru.dlyasvoih.app.data.update.ContentUpdater
import ru.dlyasvoih.app.data.update.PackFiles
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.util.zip.CRC32
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * The catalog update path: applying the bundled seed over an existing database and importing a
 * downloaded pack. `Paper`-like negative cases are kept next to the positive ones on purpose —
 * every `require` in ContentUpdater is a place where a device loses the update if data is wrong.
 */
@RunWith(AndroidJUnit4::class)
class CatalogUpdateTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "catalog-update-test.db"
    private lateinit var db: GuideDatabase
    private val work = File(context.cacheDir, "catalog-update-test")

    @Before fun setup() {
        context.deleteDatabase(name)
        work.deleteRecursively()
        db = GuideDatabase.create(context, name)
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        work.deleteRecursively()
    }

    private fun bundledVersion(): Long =
        context.assets.open("database/content-version.txt").bufferedReader().use { it.readText().trim().toLong() }

    /**
     * Regression for the batch-394 failure. When two cards are merged, a source record can keep its
     * old id while moving to the surviving card. On a device that still holds the disappeared card,
     * its source row lives until pruneArchived() at the end of apply(), and the old plain INSERT
     * failed with `UNIQUE constraint failed: sources.id`, leaving the app on «Не удалось открыть
     * локальную базу». Now the row is replaced.
     */
    @Test fun updateOverwritesARowWhoseKeyMovedToAnotherCard() = runBlocking(Dispatchers.IO) {
        val dao = db.guideDao()
        val source = dao.sources("eng-pmn").first().first()
        val original = dao.card("eng-pmn").first()!!
        val maxRowId = db.openHelper.readableDatabase
            .query("SELECT MAX(rowid) FROM cards").use { it.moveToFirst(); it.getLong(0) }
        dao.putCard(original.copy(rowId = maxRowId + 1, id = "phantom-removed-card"))
        db.openHelper.writableDatabase.execSQL(
            "UPDATE sources SET cardId = 'phantom-removed-card' WHERE id = ?", arrayOf(source.id))
        dao.putMetadata(MetadataEntity("content_version", (bundledVersion() - 1).toString()))

        ContentUpdater(context, db).initialize()

        assertEquals(bundledVersion().toString(), dao.metadata("content_version"))
        assertTrue(dao.sources("eng-pmn").first().any { it.id == source.id })
        assertNull(dao.card("phantom-removed-card").first())
    }

    private fun writePack(file: File, entries: List<Pair<String, ByteArray>>, manifest: JSONObject) {
        file.parentFile?.mkdirs()
        ZipOutputStream(FileOutputStream(file)).use { zip ->
            for ((entryName, bytes) in listOf("manifest.json" to manifest.toString().toByteArray()) + entries) {
                val entry = ZipEntry(entryName).apply {
                    method = ZipEntry.STORED
                    size = bytes.size.toLong()
                    compressedSize = bytes.size.toLong()
                    crc = CRC32().apply { update(bytes) }.value
                }
                zip.putNextEntry(entry)
                zip.write(bytes)
                zip.closeEntry()
            }
        }
    }

    /** A small but valid pack: only guide.db, without media, so the test does not move 100 MB. */
    private fun databaseOnlyPack(version: Long): Pair<File, ByteArray> {
        val source = File(work, "pack-src.db")
        work.mkdirs()
        context.assets.open("database/guide-v29.db").use { input ->
            FileOutputStream(source).use { output -> input.copyTo(output) }
        }
        // NO_LOCALIZED_COLLATORS: without it Android adds its own android_metadata table, and the
        // schema stops matching the bundled seed («Несовместимая схема каталога»).
        SQLiteDatabase.openDatabase(source.path, null,
            SQLiteDatabase.OPEN_READWRITE or SQLiteDatabase.NO_LOCALIZED_COLLATORS).use { database ->
            database.execSQL("DELETE FROM images")
            database.execSQL("UPDATE cards SET thumbnailPath = NULL")
            database.execSQL("UPDATE metadata SET value = ? WHERE `key` = 'content_version'",
                arrayOf(version.toString()))
        }
        val bytes = source.readBytes()
        val manifest = JSONObject().put("formatVersion", 1).put("contentVersion", version)
            .put("files", JSONArray().put(JSONObject().put("path", "guide.db")
                .put("bytes", bytes.size.toLong()).put("sha256", PackFiles.sha256(source))))
        val pack = File(work, "pack.zip")
        writePack(pack, listOf("guide.db" to bytes), manifest)
        return pack to bytes
    }

    @Test fun importPackInstallsADatabaseOnlyPack() = runBlocking(Dispatchers.IO) {
        val version = bundledVersion() + 1
        val (pack, _) = databaseOnlyPack(version)
        val installed = FileInputStream(pack).use { ContentUpdater(context, db).importPack(it, version) }
        assertEquals(version, installed)
        assertEquals(version.toString(), db.guideDao().metadata("content_version"))
        // The pack had no media, so the card keeps its identity but drops the removed picture link.
        assertNotNull(db.guideDao().card("first-aid-burn").first())
    }

    @Test fun importPackRejectsATamperedFileAndAStaleVersion() = runBlocking(Dispatchers.IO) {
        val version = bundledVersion() + 1
        val (pack, bytes) = databaseOnlyPack(version)
        // Same name, different content: the checksum recorded in the manifest no longer matches.
        val tampered = File(work, "tampered.zip")
        val manifest = JSONObject().put("formatVersion", 1).put("contentVersion", version)
            .put("files", JSONArray().put(JSONObject().put("path", "guide.db")
                .put("bytes", bytes.size.toLong()).put("sha256", "0".repeat(64))))
        writePack(tampered, listOf("guide.db" to bytes), manifest)
        try {
            FileInputStream(tampered).use { ContentUpdater(context, db).importPack(it, version) }
            fail("A pack with a wrong checksum must be rejected")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("контрольная сумма"))
        }
        // Same version as installed: the updater refuses to import it again.
        val current = File(work, "current.zip")
        val (_, sourceBytes) = databaseOnlyPack(bundledVersion())
        val staleManifest = JSONObject().put("formatVersion", 1).put("contentVersion", bundledVersion())
            .put("files", JSONArray().put(JSONObject().put("path", "guide.db")
                .put("bytes", sourceBytes.size.toLong())
                .put("sha256", PackFiles.sha256(work.resolve("pack-src.db")))))
        writePack(current, listOf("guide.db" to sourceBytes), staleManifest)
        try {
            FileInputStream(current).use { ContentUpdater(context, db).importPack(it, bundledVersion()) }
            fail("A pack with the installed version must be rejected")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("уже установлена"))
        }
    }

    @Test fun importPackRejectsAFileListThatDoesNotMatchTheArchive() = runBlocking(Dispatchers.IO) {
        val version = bundledVersion() + 1
        val (_, bytes) = databaseOnlyPack(version)
        val manifest = JSONObject().put("formatVersion", 1).put("contentVersion", version)
            .put("files", JSONArray()
                .put(JSONObject().put("path", "guide.db").put("bytes", bytes.size.toLong())
                    .put("sha256", "0".repeat(64)))
                .put(JSONObject().put("path", "images/absent.webp").put("bytes", 1L)
                    .put("sha256", "0".repeat(64))))
        val pack = File(work, "list.zip")
        writePack(pack, listOf("guide.db" to bytes), manifest)
        try {
            FileInputStream(pack).use { ContentUpdater(context, db).importPack(it, version) }
            fail("A manifest listing files absent from the archive must be rejected")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("Неполный список файлов"))
        }
    }
}
