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
import ru.dlyasvoih.app.data.CatalogFilter
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.SavedCardsCodec
import ru.dlyasvoih.app.data.SavedCardsExport
import ru.dlyasvoih.app.data.local.GuideDatabase
import ru.dlyasvoih.app.ui.BackupState
import ru.dlyasvoih.app.ui.BackupViewModel

/**
 * The backup screen's view model: preparing the text once, restoring a file, and failing safely
 * on a file that is not a backup. The codec and the repository restore are covered separately;
 * what is checked here is how the screen behaves.
 */
@RunWith(AndroidJUnit4::class)
class BackupViewModelTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "backup-viewmodel-test.db"
    private lateinit var db: GuideDatabase
    private lateinit var repo: GuideRepository

    @Before fun setup() {
        context.deleteDatabase(name)
        db = GuideDatabase.create(context, name)
        repo = GuideRepository(db, context.getSharedPreferences("backup-viewmodel-test", Context.MODE_PRIVATE))
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences("backup-viewmodel-test", Context.MODE_PRIVATE).edit().clear().commit()
    }

    private fun awaitState(vm: BackupViewModel, timeoutMs: Long = 5_000,
            accept: (BackupState) -> Boolean): BackupState {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < deadline) {
            val state = vm.state.value
            if (accept(state)) return state
            Thread.sleep(25)
        }
        return vm.state.value
    }

    @Test fun preparingAnExportReturnsTextWithCounts() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(CatalogFilter()).take(2)
        repo.toggleFavorite(cards[0])
        db.guideDao().saveReading(ru.dlyasvoih.app.data.local.ReadingEntity(cards[1], 1, 5,
            System.currentTimeMillis(), repo.contentVersion()))
        val vm = BackupViewModel(repo)
        vm.prepareExport("2026-12-15")
        val state = awaitState(vm) { it !is BackupState.Preparing && it !is BackupState.Idle }
        assertTrue("ожидалось Ready, получено $state", state is BackupState.Ready)
        state as BackupState.Ready
        assertEquals(1, state.favorites)
        assertEquals(1, state.reading)
        assertTrue(state.text.startsWith("DLYA_SVOIH_SAVED_CARDS v1"))
        assertTrue(state.text.contains("# exportedAt=2026-12-15"))
        // The text is a valid backup: decoding gives the same counts back.
        val decoded = SavedCardsCodec.decode(state.text)
        assertEquals(1, decoded.favorites.size)
        assertEquals(1, decoded.reading.size)
    }

    @Test fun restoringAValidBackupReportsTheRestoredCards() = runBlocking(Dispatchers.IO) {
        val cards = repo.cardIds(CatalogFilter()).take(1)
        val export = SavedCardsExport(
            listOf(ru.dlyasvoih.app.data.local.ContinueReading(cards[0], "Одна карточка")),
            emptyList())
        val text = SavedCardsCodec.encode(export, "2026-12-15")
        val vm = BackupViewModel(repo)
        vm.restore(text)
        val state = awaitState(vm) { it !is BackupState.Preparing && it !is BackupState.Idle }
        assertTrue("ожидалось Restored, получено $state", state is BackupState.Restored)
        state as BackupState.Restored
        assertEquals(1, state.result.favoritesRestored)
        assertTrue(state.result.favoritesMissing.isEmpty())
        assertTrue(runBlocking(Dispatchers.IO) { db.guideDao().isFavorite(cards[0]).first() })
    }

    @Test fun restoringAForeignFileShowsItsReason() {
        val vm = BackupViewModel(repo)
        vm.restore("просто текст без заголовка")
        val state = awaitState(vm) { it !is BackupState.Preparing && it !is BackupState.Idle }
        assertTrue("ожидалась ошибка, получено $state", state is BackupState.Error)
        assertTrue((state as BackupState.Error).message.contains("не файл резервной копии"))
    }

    @Test fun restoringABackupFromTheFutureIsRejected() {
        val vm = BackupViewModel(repo)
        vm.restore("DLYA_SVOIH_SAVED_CARDS v2\n[favorites]\n")
        val state = awaitState(vm) { it !is BackupState.Preparing && it !is BackupState.Idle }
        assertTrue(state is BackupState.Error)
        assertTrue((state as BackupState.Error).message.contains("Неподдерживаемая версия"))
    }

    @Test fun resetReturnsToIdle() {
        val vm = BackupViewModel(repo)
        vm.prepareExport("2026-12-15")
        awaitState(vm) { it !is BackupState.Preparing && it !is BackupState.Idle }
        vm.reset()
        assertEquals(BackupState.Idle, vm.state.value)
    }
}
