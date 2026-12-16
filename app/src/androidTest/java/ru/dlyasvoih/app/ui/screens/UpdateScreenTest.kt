package ru.dlyasvoih.app.ui.screens

import android.content.Context
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.runBlocking
import org.junit.*
import ru.dlyasvoih.app.data.GuideRepository
import ru.dlyasvoih.app.data.local.GuideDatabase

/**
 * The updates screen: what it shows when no update source is configured, and what it offers when
 * one is. The screen reads its state from the repository, so a repository without an updater (the
 * instrumented test has no network) gives the "not connected" branch, and a configured source
 * gives the manual-check branch.
 */
class UpdateScreenTest {
    @get:Rule val compose = createComposeRule()
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val name = "update-screen-test.db"
    private val prefsName = "update-screen-prefs"
    private lateinit var db: GuideDatabase

    @Before fun setup() {
        context.deleteDatabase(name)
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit().clear().commit()
        db = GuideDatabase.create(context, name)
    }

    @After fun cleanup() {
        db.close()
        context.deleteDatabase(name)
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit().clear().commit()
    }

    private fun repo() = GuideRepository(db, context.getSharedPreferences(prefsName, Context.MODE_PRIVATE))

    @Test fun withoutASourceTheScreenExplainsItIsNotConnected() {
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit()
            .putString("update_source", "").commit()
        compose.setContent { MaterialTheme { UpdateScreen(repo(), onBack = {}) } }
        compose.onNodeWithText("Обновления").assertExists()
        compose.onNodeWithText("Каталог: новые карточки и фотографии без установки APK.", substring = true)
            .assertExists()
        compose.onNodeWithText("Источник обновлений ещё не подключён. Адрес выдаёт автор каталога.")
            .assertExists()
    }

    @Test fun withASourceTheScreenShowsTheHostAndCheckButton() {
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit()
            .putString("update_source", "https://example.com/latest.json")
            .putBoolean("update_auto_check", true).commit()
        compose.setContent { MaterialTheme { UpdateScreen(repo(), onBack = {}) } }
        compose.onNodeWithText("Источник: example.com").assertExists()
        compose.onNodeWithText("Проверка при запуске: раз в сутки").assertExists()
        compose.onNodeWithText("Проверить обновления", substring = true).assertExists()
    }

    @Test fun manualModeIsNamedOnTheScreen() {
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit()
            .putString("update_source", "https://example.com/latest.json")
            .putBoolean("update_auto_check", false).commit()
        compose.setContent { MaterialTheme { UpdateScreen(repo(), onBack = {}) } }
        compose.onNodeWithText("Проверка: вручную").assertExists()
    }

    @Test fun aCachedOfferIsShownWithItsVersionAndSize() {
        val offer = """{"formatVersion":1,"contentVersion":9_999_999,"url":"https://example.com/catalog.zip",
            "bytes":1048576,"sha256":"${"a".repeat(64)}","changes":"Проверочное описание","minAppCode":1}"""
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit()
            .putString("update_source", "https://example.com/latest.json")
            .putString("update_cached_offer", offer).commit()
        compose.setContent { MaterialTheme { UpdateScreen(repo(), onBack = {}) } }
        compose.onNodeWithText("Доступна версия 9999999").assertExists()
        compose.onNodeWithText("Проверочное описание").assertExists()
        compose.onNodeWithText("Размер: 1.0 МБ").assertExists()
        compose.onNodeWithText("Скачать и установить").assertExists()
    }
}
