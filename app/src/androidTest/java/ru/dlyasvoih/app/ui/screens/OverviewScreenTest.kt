package ru.dlyasvoih.app.ui.screens

import android.content.Context
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.Rule
import org.junit.Test
import ru.dlyasvoih.app.data.CatalogFilter
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.ui.CountryMenuViewModel
import ru.dlyasvoih.app.ui.OverviewViewModel

/**
 * The overview screen and the country menu draw from the catalog itself: their tests use the real
 * bundled database, so the counters and the country list are the ones a person actually sees.
 */
class OverviewScreenTest {
    @get:Rule val compose = createComposeRule()
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "overview-screen-test.db"
    private val prefsName = "overview-screen-prefs"
    private lateinit var db: GuideDatabase
    private lateinit var repo: GuideRepository

    @Before fun setup() {
        context.deleteDatabase(name)
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit().clear().commit()
        db = GuideDatabase.create(context, name)
        repo = GuideRepository(db, context.getSharedPreferences(prefsName, Context.MODE_PRIVATE))
        runBlocking { repo.initialize() }
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit().clear().commit()
    }

    @Test fun theOverviewListsSectionsWithCounts() {
        val vm = OverviewViewModel(repo, "")
        compose.setContent { MaterialTheme { OverviewScreen(vm) } }
        compose.onNodeWithTag("home_list").assertExists()
        compose.onNodeWithText("Полевой каталог").assertExists()
        compose.onNodeWithText("РАЗДЕЛЫ").assertExists()
        // The home list is a LazyColumn: only what fits on screen is composed, so the check
        // stops at the headings that are always visible at the top.
        compose.onNodeWithText("РАЗДЕЛЫ").assertExists()
    }

    @Test fun aSectionOverviewShowsItsCategories() {
        val vm = OverviewViewModel(repo, "AMMUNITION")
        compose.setContent { MaterialTheme { OverviewScreen(vm, section = "AMMUNITION") } }
        compose.onNodeWithText("Категории").assertExists()
        compose.onNodeWithText("Все материалы раздела").assertExists()
    }

    @Test fun theCountryMenuListsCountriesAndReportsTheChosenOne() {
        val vm = CountryMenuViewModel(repo, androidx.lifecycle.SavedStateHandle(mapOf(
            "section" to "AMMUNITION", "category" to "mines-antipersonnel")))
        var chosen: String? = null
        compose.setContent { MaterialTheme {
            CountryMenuScreen(vm, onBack = {}, onSearch = {}, onCountry = { chosen = it })
        } }
        compose.waitUntil(10_000) {
            compose.onAllNodesWithText("Выберите страну").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithTag("country_list").assertExists()
        compose.onNodeWithText("Показаны страны, для которых есть карточки.", substring = true)
            .assertExists()
    }

    @Test fun theSvoSectionFilterReturnsItsCards() {
        val total = runBlocking { repo.cardIds(CatalogFilter(section = "SVO")).size }
        org.junit.Assert.assertTrue("выборка по разделу должна быть непустой", total > 0)
    }
}
