package ru.dlyasvoih.app

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.data.update.ContentUpdater
import java.io.File

/**
 * A device that has been carrying the app since schema version 1 must upgrade through both
 * migrations (1→2 adds `archived` and `reading`, 2→3 adds the three source fields) without losing
 * favourites and with the full-text index still answering. The repository keeps a real v1 database
 * asset for this; `tools/test_updates.py` checks the same SQL on a desktop, here Room runs it.
 */
@RunWith(AndroidJUnit4::class)
class MigrationTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "migration-v1.db"

    @Before fun setup() { context.deleteDatabase(name) }
    @After fun cleanup() { context.deleteDatabase(name) }

    private fun writeLegacyDatabase() {
        val target = context.getDatabasePath(name)
        target.parentFile?.mkdirs()
        // v1.db лежит в ассетах тестового APK, а не приложения: открывать его нужно через
        // контекст инструментации.
        InstrumentationRegistry.getInstrumentation().context.assets
            .open("database/v1.db").use { input ->
            target.outputStream().use { output -> input.copyTo(output) }
        }
        // A favourite and a reading position written by the old version, plus one card for the index.
        SQLiteDatabase.openDatabase(target.path, null, SQLiteDatabase.OPEN_READWRITE).use { database ->
            database.execSQL("INSERT OR REPLACE INTO favorites VALUES ('first-aid-burn', 42)")
            database.execSQL("UPDATE cards SET summary = 'Старое описание' WHERE id = 'first-aid-burn'")
        }
    }

    @Test fun versionOneDatabaseMigratesToCurrentSchemaAndKeepsUserData() = runBlocking(Dispatchers.IO) {
        writeLegacyDatabase()
        val db = GuideDatabase.create(context, name)
        try {
            val columns = db.openHelper.readableDatabase
                .query("PRAGMA table_info(cards)").use { cursor ->
                    buildList { while (cursor.moveToNext()) add(cursor.getString(1)) }
                }
            for (column in listOf("archived", "modelStatus", "sourceGrade", "verifiedAt")) {
                assertTrue("колонка $column должна появиться после миграции", column in columns)
            }
            val reading = db.openHelper.readableDatabase
                .query("SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'reading'")
                .use { it.moveToFirst() }
            assertTrue("таблица чтения должна появиться после миграции", reading)
            assertEquals("42", db.openHelper.readableDatabase
                .query("SELECT savedAt FROM favorites WHERE cardId = 'first-aid-burn'")
                .use { it.moveToFirst(); it.getLong(0).toString() })
            assertEquals("Старое описание", db.guideDao().card("first-aid-burn").first()!!.summary)
            // The FTS index still answers after Room rebuilt it for the new schema.
            val found = db.openHelper.readableDatabase
                .query("SELECT COUNT(*) FROM cards_fts WHERE cards_fts MATCH ?", arrayOf("проточ*"))
                .use { it.moveToFirst(); it.getLong(0) }
            assertTrue(found > 0)
            assertFalse("после миграции в базе не должно быть архивных карточек",
                db.openHelper.readableDatabase
                    .query("SELECT COUNT(*) FROM cards WHERE archived != 0")
                    .use { it.moveToFirst(); it.getLong(0) > 0 })
        } finally { db.close() }
    }

    @Test fun bundledCatalogUpdateAppliesOnTopOfAMigratedLegacyDatabase() = runBlocking(Dispatchers.IO) {
        writeLegacyDatabase()
        val db = GuideDatabase.create(context, name)
        try {
            ContentUpdater(context, db).initialize()
            val bundledVersion = context.assets.open("database/content-version.txt").bufferedReader()
                .use { it.readText().trim() }
            assertEquals(bundledVersion, db.guideDao().metadata("content_version"))
            assertTrue(db.guideDao().isFavorite("first-aid-burn").first())
        } finally { db.close() }
    }
}
