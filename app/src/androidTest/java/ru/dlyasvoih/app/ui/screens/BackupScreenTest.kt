package ru.dlyasvoih.app.ui.screens

import android.content.Context
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.CatalogFilter
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.SavedCardsCodec
import ru.dlyasvoih.app.data.SavedCardsExport
import ru.dlyasvoih.app.data.local.ContinueReading
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.ui.BackupViewModel

/**
 * The backup screen: what a person sees before, during and after exporting and restoring. The
 * view model itself is covered in `BackupViewModelTest`; here the screen has to show the right
 * controls and wording.
 */
@RunWith(AndroidJUnit4::class)
class BackupScreenTest {
    @get:Rule val compose = createComposeRule()
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "backup-screen-test.db"
    private lateinit var db: GuideDatabase
    private lateinit var repo: GuideRepository

    @Before fun setup() {
        context.deleteDatabase(name)
        db = GuideDatabase.create(context, name)
        repo = GuideRepository(db, context.getSharedPreferences("backup-screen-test", Context.MODE_PRIVATE))
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences("backup-screen-test", Context.MODE_PRIVATE).edit().clear().commit()
    }

    private fun vm() = BackupViewModel(repo)

    @Test fun screenExplainsWhyABackupIsNeededAndOffersBothActions() {
        compose.setContent { MaterialTheme { BackupScreen(vm(), onBack = {}) } }
        compose.onNodeWithText("Резервная копия").assertExists()
        compose.onNodeWithText("переустановке с другим ключом подписи", substring = true).assertExists()
        compose.onNodeWithText("Подготовить резервную копию").assertExists()
        compose.onNodeWithText("Выбрать файл резервной копии").assertExists()
        // Before preparing, the save/share row is hidden.
        compose.onNodeWithText("Сохранить в файл").assertDoesNotExist()
        compose.onNodeWithText("Поделиться").assertDoesNotExist()
    }

    @Test fun afterPreparingTheCountsAndSaveActionsAppear() = runBlocking {
        val card = repo.cardIds(CatalogFilter()).first()
        repo.toggleFavorite(card)
        val viewModel = vm()
        compose.setContent { MaterialTheme { BackupScreen(viewModel, onBack = {}) } }
        compose.onNodeWithText("Подготовить резервную копию").performClick()
        compose.waitUntil(5_000) {
            compose.onAllNodesWithText("Сохранить в файл").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText("Готово: 1 избранных, 0 недавних.").assertExists()
        compose.onNodeWithText("Поделиться").assertExists()
    }

    @Test fun restoringShowsWhatWasRestoredAndWhatWasMissing() = runBlocking {
        val card = repo.cardIds(CatalogFilter()).first()
        val export = SavedCardsExport(
            listOf(ContinueReading(card, "Есть в каталоге"),
                   ContinueReading("missing-card", "Пропавшая карточка")),
            emptyList())
        val viewModel = vm()
        compose.setContent { MaterialTheme { BackupScreen(viewModel, onBack = {}) } }
        runBlocking { viewModel.restore(SavedCardsCodec.encode(export, "2026-12-15")) }
        compose.waitUntil(5_000) {
            compose.onAllNodesWithText("Восстановлено: 1 избранных, 0 недавних.").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText("Не найдены в этом каталоге и не восстановлены:").assertExists()
        compose.onNodeWithText("· Пропавшая карточка").assertExists()
    }

    @Test fun anInvalidBackupFileShowsTheErrorMessage() = runBlocking {
        val viewModel = vm()
        compose.setContent { MaterialTheme { BackupScreen(viewModel, onBack = {}) } }
        runBlocking { viewModel.restore("просто текст") }
        compose.waitUntil(5_000) {
            compose.onAllNodesWithText("не файл резервной копии", substring = true)
                .fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText("не файл резервной копии", substring = true).assertExists()
    }
}
