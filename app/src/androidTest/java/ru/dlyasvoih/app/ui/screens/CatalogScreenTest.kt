package ru.dlyasvoih.app.ui.screens

import android.content.Context
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.lifecycle.SavedStateHandle
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.Rule
import org.junit.Test
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.ui.CatalogMode
import ru.dlyasvoih.app.ui.CatalogViewModel

/**
 * The catalog screen with real paging over the bundled database: the title, the search field,
 * the filter row and the first cards a person sees. Paging is the real Pager here, not a stub —
 * the database is small enough in this category that the first page arrives at once.
 */
class CatalogScreenTest {
    @get:Rule val compose = createComposeRule()
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "catalog-screen-test.db"
    private val prefsName = "catalog-screen-prefs"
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

    private fun vm(mode: CatalogMode, section: String = "AMMUNITION", category: String = "mines-antipersonnel") =
        CatalogViewModel(repo, SavedStateHandle(mapOf("section" to section, "category" to category)), mode)

    @Test fun theCategoryScreenShowsItsTitleFiltersAndCards() {
        val viewModel = vm(CatalogMode.CATALOG)
        compose.setContent { MaterialTheme { CatalogScreen(viewModel, onOpen = {}) } }
        // The title comes from the category, so it is the human name, not the id.
        compose.waitUntil(10_000) {
            compose.onAllNodesWithText("Противопехотные мины", substring = true)
                .fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText("Фильтры").assertExists()
        // The list tag appears only when the first page has arrived and the screen is no longer
        // waiting: the placeholder panel is shown instead of the list while paging loads.
        compose.waitUntil(10_000) {
            compose.onAllNodesWithTag("catalog_list").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithTag("catalog_list").assertExists()
    }

    @Test fun theSearchScreenShowsItsFieldAndAcceptsAQuery() {
        val viewModel = vm(CatalogMode.SEARCH, section = "")
        compose.setContent { MaterialTheme { CatalogScreen(viewModel, onOpen = {}) } }
        compose.waitUntil(5_000) {
            compose.onAllNodesWithTag("search_input").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithTag("search_input").assertExists()
        compose.onNodeWithTag("search_input").performTextInput("ПМН")
        compose.waitUntil(10_000) {
            compose.onAllNodesWithTag("search_input").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithTag("search_input").assert(hasText("ПМН"))
    }

    @Test fun theFavoritesScreenNamesItselfAndCanBeEmpty() {
        val viewModel = vm(CatalogMode.FAVORITES)
        compose.setContent { MaterialTheme { CatalogScreen(viewModel, onOpen = {}) } }
        compose.waitUntil(5_000) {
            compose.onAllNodesWithText("Избранное").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText("Избранное").assertExists()
    }

    @Test fun theSearchToggleIsAvailableOutsideSearchMode() {
        val viewModel = vm(CatalogMode.CATALOG)
        compose.setContent { MaterialTheme { CatalogScreen(viewModel, onOpen = {}) } }
        compose.waitUntil(5_000) {
            compose.onAllNodesWithTag("search_toggle").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithTag("search_toggle").assertExists()
    }
}
