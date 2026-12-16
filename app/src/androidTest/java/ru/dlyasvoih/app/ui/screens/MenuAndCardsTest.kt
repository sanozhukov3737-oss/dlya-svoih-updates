package ru.dlyasvoih.app.ui.screens

import android.content.Context
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import org.junit.*
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

/**
 * Small pieces that appear on the overview screen and in the updates card: a menu row with its
 * count and the notification switch. They are shared by several screens, so a regression there
 * would be seen everywhere.
 */
class MenuAndCardsTest {
    @get:Rule val compose = createComposeRule()

    @Test fun aMenuRowShowsTitleSubtitleAndCountAndReportsClicks() {
        var clicks = 0
        compose.setContent { MaterialTheme {
            CatalogMenuRow(iconKey = "ammunition", title = "Боеприпасы", subtitle = "Мины, гранаты, снаряды",
                count = 2346) { clicks++ }
        } }
        compose.onNodeWithTag("menu:ammunition").assertExists()
        compose.onNodeWithText("Боеприпасы").assertExists()
        compose.onNodeWithText("Мины, гранаты, снаряды").assertExists()
        compose.onNodeWithText("2346 карточек").assertExists()
        compose.onNodeWithTag("menu:ammunition").performClick()
        assertEquals(1, clicks)
    }

    @Test fun aMenuRowWithoutACountOmitsTheCounter() {
        compose.setContent { MaterialTheme {
            CatalogMenuRow(iconKey = "reference", title = "Справочные материалы",
                subtitle = "Как читать карточки", count = null) {}
        } }
        compose.onNodeWithText("Справочные материалы").assertExists()
        compose.onNodeWithText("карточек", substring = true).assertDoesNotExist()
    }

    @Test fun modelSizeFormatsMegabytesAndGigabytes() {
        assertEquals("1.0 МБ", modelSize(1024L * 1024))
        assertEquals("1.50 ГБ", modelSize(1024L * 1024 * 1024 * 3 / 2))
        assertEquals("0.5 МБ", modelSize(512L * 1024))
    }

    @Test fun theNotificationCardOffersASwitchWhenPermissionIsGranted() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val prefs = context.getSharedPreferences("dlya_svoih", Context.MODE_PRIVATE)
        prefs.edit().clear().commit()
        ru.dlyasvoih.app.data.update.UpdateNotifications.configure(context, true)
        compose.setContent { MaterialTheme { UpdateNotificationCard(prompt = false) } }
        compose.onNodeWithTag("update_notification_card").assertExists()
        compose.onNodeWithText("Уведомления об обновлениях").assertExists()
        // On the emulator notifications are permitted, so the switch is shown; the prompt mode is
        // exercised separately by the permission flow.
        compose.onNodeWithText("Одна версия — одно уведомление.", substring = true).assertExists()
    }
}
