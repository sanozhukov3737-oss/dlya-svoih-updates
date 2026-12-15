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
import ru.dlyasvoih.app.data.*
import ru.dlyasvoih.app.data.local.FavoriteEntity
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.data.local.ReadingEntity

/**
 * The status, favourites and history filters, compared against the same predicate expressed as SQL.
 * A filter that quietly drops a card (or shows an archived one) is invisible until a user complains,
 * so each filter is checked for exact set equality rather than "not empty".
 */
@RunWith(AndroidJUnit4::class)
class CatalogFilterTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "catalog-filter-test.db"
    private lateinit var db: GuideDatabase
    private lateinit var repo: GuideRepository

    @Before fun setup() {
        context.deleteDatabase(name)
        db = GuideDatabase.create(context, name)
        repo = GuideRepository(db, context.getSharedPreferences("catalog-filter-test", Context.MODE_PRIVATE))
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences("catalog-filter-test", Context.MODE_PRIVATE).edit().clear().commit()
    }

    private fun expected(sql: String): Set<String> =
        db.openHelper.readableDatabase.query(sql).use { cursor ->
            buildSet { while (cursor.moveToNext()) add(cursor.getString(0)) }
        }

    @Test fun statusFiltersPartitionTheCatalogue() = runBlocking(Dispatchers.IO) {
        val all = repo.cardIds(CatalogFilter()).toSet()
        val verified = repo.cardIds(CatalogFilter(status = CatalogStatus.VERIFIED)).toSet()
        val reviewed = repo.cardIds(CatalogFilter(status = CatalogStatus.REVIEWED)).toSet()
        val sourceOnly = repo.cardIds(CatalogFilter(status = CatalogStatus.SOURCE_ONLY)).toSet()
        val candidate = repo.cardIds(CatalogFilter(status = CatalogStatus.CANDIDATE)).toSet()
        assertEquals(expected("SELECT id FROM cards WHERE archived = 0 AND contentStatus = 'reviewed'"), reviewed)
        assertEquals(expected("SELECT id FROM cards WHERE archived = 0 AND contentStatus = 'source_only'"), sourceOnly)
        assertEquals(expected("SELECT id FROM cards WHERE archived = 0 AND contentStatus IN ('candidate','medical_review_required')"), candidate)
        // Verified means a verified model status, excluding anything still marked a candidate.
        assertEquals(expected("SELECT id FROM cards WHERE archived = 0 AND modelStatus LIKE 'verified-%' AND contentStatus != 'candidate'"), verified)
        // Every visible card belongs to at least one bucket. Buckets may overlap by design:
        // «Проверено по источникам» is a content status, «Подтверждено» is a model status, and
        // seven cards currently carry both.
        assertEquals(all, verified + reviewed + sourceOnly + candidate)
    }

    @Test fun favouritesAndHistoryFiltersFollowTheirOwnOrder() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(CatalogFilter()).take(3)
        val dao = db.guideDao()
        dao.addFavorite(FavoriteEntity(cards[0], 100))
        dao.addFavorite(FavoriteEntity(cards[2], 300))
        dao.saveReading(ReadingEntity(cards[1], 1, 10, 200, 396))
        dao.saveReading(ReadingEntity(cards[0], 1, 20, 400, 396))
        assertEquals(listOf(cards[2], cards[0]), repo.cardIds(CatalogFilter(favoritesOnly = true)))
        assertEquals(listOf(cards[0], cards[1]), repo.cardIds(CatalogFilter(historyOnly = true)))
        // A favourite inside a section filter still obeys that filter.
        val section = db.guideDao().card(cards[2]).first()!!.section
        val scoped = repo.cardIds(CatalogFilter(favoritesOnly = true, section = section))
        assertTrue(scoped.contains(cards[2]))
        assertTrue(scoped.all { dao.card(it).first()!!.section == section })
    }

    @Test fun archivedCardDisappearsFromEveryFilter() = runBlocking(Dispatchers.IO) {
        val victim = repo.cardIds(CatalogFilter()).first()
        val card = db.guideDao().card(victim).first()!!
        db.guideDao().putCard(card.copy(archived = true))
        assertFalse(repo.cardIds(CatalogFilter()).contains(victim))
        for (status in listOf(CatalogStatus.VERIFIED, CatalogStatus.REVIEWED,
                CatalogStatus.SOURCE_ONLY, CatalogStatus.CANDIDATE)) {
            assertFalse("архивная карточка не должна всплывать в фильтре $status",
                repo.cardIds(CatalogFilter(status = status)).contains(victim))
        }
        assertFalse(repo.cardIds(CatalogFilter(photo = PhotoSelection.WITH_PHOTO)).contains(victim))
        assertFalse(repo.cardIds(CatalogFilter(photo = PhotoSelection.WITHOUT_PHOTO)).contains(victim))
    }
}
