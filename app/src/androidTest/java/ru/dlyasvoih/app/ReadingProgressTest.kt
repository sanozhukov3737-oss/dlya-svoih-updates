package ru.dlyasvoih.app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.CatalogFilter
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.data.local.MetadataEntity
import ru.dlyasvoih.app.data.local.ReadingEntity

/**
 * Where the reader left off: the debounced writer, the reset on a catalog version change and the
 * dismissal. A reading position that survives a restart but not a catalog update (or the other way
 * round) is a bug a reader notices immediately.
 */
@RunWith(AndroidJUnit4::class)
class ReadingProgressTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "reading-progress-test.db"
    private lateinit var db: GuideDatabase
    private lateinit var repo: GuideRepository

    @Before fun setup() {
        context.deleteDatabase(name)
        db = GuideDatabase.create(context, name)
        repo = GuideRepository(db, context.getSharedPreferences("reading-progress-test", Context.MODE_PRIVATE))
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences("reading-progress-test", Context.MODE_PRIVATE).edit().clear().commit()
    }

    private suspend fun awaitReading(cardId: String, timeoutMs: Long = 5_000): ReadingEntity? {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < deadline) {
            val reading = db.guideDao().reading(cardId)
            if (reading != null) return reading
            delay(50)
        }
        return db.guideDao().reading(cardId)
    }

    @Test fun debouncedSaveKeepsTheLastPosition() = runBlocking(Dispatchers.IO) {
        val card = repo.cardIds(CatalogFilter()).first()
        val version = repo.contentVersion()
        repo.scheduleReading(card, 1, 10, version)
        repo.scheduleReading(card, 2, 20, version)
        repo.scheduleReading(card, 3, 33, version)
        val reading = awaitReading(card)
        assertNotNull("запись чтения должна появиться после задержки", reading)
        assertEquals("сохраняется последняя позиция", 3, reading!!.itemIndex)
        assertEquals(33, reading.offset)
        assertEquals(version, reading.contentVersion)
    }

    @Test fun immediateSaveDoesNotWaitForTheDebounce() = runBlocking(Dispatchers.IO) {
        val card = repo.cardIds(CatalogFilter()).take(2)[1]
        val version = repo.contentVersion()
        repo.scheduleReading(card, 4, 72, version, immediate = true)
        // A direct read right after — no delay in the test — must already see the position.
        val reading = awaitReading(card, timeoutMs = 2_000)
        assertNotNull(reading)
        assertEquals(4, reading!!.itemIndex)
        assertEquals(72, reading.offset)
    }

    @Test fun readingIsResetWhenTheCatalogVersionChanges() = runBlocking(Dispatchers.IO) {
        val card = repo.cardIds(CatalogFilter()).first()
        db.guideDao().saveReading(ReadingEntity(card, 5, 120, System.currentTimeMillis(), 100))
        db.guideDao().putMetadata(MetadataEntity("content_version", "101"))
        val reading = repo.reading(card)
        assertNotNull(reading)
        assertEquals("позиция сбрасывается при смене версии каталога", 0, reading!!.itemIndex)
        assertEquals(0, reading.offset)
    }

    @Test fun readingSurvivesWhenTheCatalogVersionIsTheSame() = runBlocking(Dispatchers.IO) {
        val card = repo.cardIds(CatalogFilter()).first()
        val version = repo.contentVersion()
        db.guideDao().saveReading(ReadingEntity(card, 5, 120, System.currentTimeMillis(), version))
        val reading = repo.reading(card)
        assertEquals(5, reading!!.itemIndex)
        assertEquals(120, reading.offset)
    }

    @Test fun dismissReadingRemovesThePosition() = runBlocking(Dispatchers.IO) {
        val card = repo.cardIds(CatalogFilter()).first()
        val version = repo.contentVersion()
        repo.scheduleReading(card, 1, 50, version, immediate = true)
        assertNotNull(awaitReading(card, 2_000))
        repo.dismissReading(card)
        assertNull("после отказа от продолжения запись должна исчезнуть", db.guideDao().reading(card))
    }

    @Test fun aReadingForAnUnknownCardIsNotStored() = runBlocking(Dispatchers.IO) {
        repo.scheduleReading("card-that-does-not-exist", 1, 10, repo.contentVersion(), immediate = true)
        delay(300)
        assertNull(db.guideDao().reading("card-that-does-not-exist"))
    }
}
