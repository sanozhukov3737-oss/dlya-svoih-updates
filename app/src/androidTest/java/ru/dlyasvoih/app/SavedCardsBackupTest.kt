package ru.dlyasvoih.app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.SavedCardsExport
import ru.dlyasvoih.app.data.local.ContinueReading
import ru.dlyasvoih.app.data.local.GuideDatabase

/**
 * The backup of favourites and reading progress that a person can take outside the app.
 * `SavedCardsCodecTest` covers the text format on the host; here the repository side is checked:
 * what is exported, what a restore brings back, and what it reports as missing.
 */
@RunWith(AndroidJUnit4::class)
class SavedCardsBackupTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "saved-backup-test.db"
    private lateinit var db: GuideDatabase
    private lateinit var repo: GuideRepository

    @Before fun setup() {
        context.deleteDatabase(name)
        db = GuideDatabase.create(context, name)
        repo = GuideRepository(db, context.getSharedPreferences("saved-backup-test", Context.MODE_PRIVATE))
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences("saved-backup-test", Context.MODE_PRIVATE).edit().clear().commit()
    }

    @Test fun exportContainsFavouritesAndReadingOfThisInstall() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(ru.dlyasvoih.app.data.CatalogFilter()).take(3)
        repo.toggleFavorite(cards[0])
        repo.toggleFavorite(cards[2])
        db.guideDao().saveReading(ru.dlyasvoih.app.data.local.ReadingEntity(cards[1], 2, 33,
            System.currentTimeMillis(), repo.contentVersion()))
        val export = repo.exportSavedCards()
        assertEquals(setOf(cards[0], cards[2]), export.favorites.map { it.cardId }.toSet())
        assertEquals(listOf(cards[1]), export.reading.map { it.cardId })
        // The exported title is the card title, not the id.
        assertTrue(export.favorites.all { it.title.isNotBlank() && it.title != it.cardId })
        assertFalse(export.isEmpty)
    }

    @Test fun restoreBringsFavouritesAndReportsCardsMissingFromTheCatalog() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(ru.dlyasvoih.app.data.CatalogFilter()).take(2)
        val export = SavedCardsExport(
            favorites = listOf(ContinueReading(cards[0], "Карточка один"),
                               ContinueReading("card-that-does-not-exist", "Удалённая карточка")),
            reading = listOf(ContinueReading(cards[1], "Карточка два"),
                             ContinueReading("missing-reading", "Пропавшая закладка")))
        val result = repo.importSavedCards(export)
        assertEquals(1, result.favoritesRestored)
        assertEquals(listOf("Удалённая карточка"), result.favoritesMissing)
        assertEquals(1, result.readingRestored)
        assertEquals(listOf("Пропавшая закладка"), result.readingMissing)
        assertTrue(result.hasMissing)
        assertTrue(db.guideDao().isFavorite(cards[0]).first())
        assertNotNull(db.guideDao().reading(cards[1]))
    }

    @Test fun restoreDoesNotOverwriteExistingReadingProgress() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(ru.dlyasvoih.app.data.CatalogFilter()).take(2)
        val version = repo.contentVersion()
        db.guideDao().saveReading(ru.dlyasvoih.app.data.local.ReadingEntity(cards[0], 3, 77,
            System.currentTimeMillis(), version))
        repo.importSavedCards(SavedCardsExport(emptyList(),
            listOf(ContinueReading(cards[0], "Карточка с прогрессом"),
                   ContinueReading(cards[1], "Новая карточка"))))
        assertEquals(77, db.guideDao().reading(cards[0])!!.offset)
        assertNotNull("новая карточка должна получить запись чтения", db.guideDao().reading(cards[1]))
    }

    @Test fun restoringTheSameExportTwiceDoesNotDuplicateFavourites() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(ru.dlyasvoih.app.data.CatalogFilter()).take(1)
        val export = SavedCardsExport(listOf(ContinueReading(cards[0], "Одна")), emptyList())
        repo.importSavedCards(export)
        repo.importSavedCards(export)
        val favourites = db.guideDao().allFavorites()
        assertEquals(1, favourites.count { it.cardId == cards[0] })
    }
}
