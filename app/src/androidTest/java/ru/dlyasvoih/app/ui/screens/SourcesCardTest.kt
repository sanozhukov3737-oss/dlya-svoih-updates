package ru.dlyasvoih.app.ui.screens

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule
import org.junit.Test
import ru.dlyasvoih.app.data.local.ImageEntity
import ru.dlyasvoih.app.data.local.SourceEntity

/**
 * The sources block is where the card now keeps what used to sit under every photograph: the
 * illustration kind, its caption and its rights line. Since batch 379 a card shows only the
 * picture, so this block has to carry that information — and it must stay collapsed by default.
 */
class SourcesCardTest {
    @get:Rule val compose = createComposeRule()

    private fun sources() = listOf(
        SourceEntity("s1", "card", "GICHD — Explosive Ordnance Guide for Ukraine (2022)",
            "https://www.gichd.org/guide.pdf", "2026-10-04"),
        SourceEntity("s2", "card", "«Инж. боеприпасы иностр армий.pdf», PDF-стр. 64",
            null, null))

    private fun images() = listOf(
        ImageEntity("i1", "card", "images/a.webp",
            "ПМН — внешний вид. «Инж. боеприпасы.pdf», с. 12. CC BY-SA 4.0.", 100, 100, 0),
        ImageEntity("i2", "card", "images/b.webp",
            "ПМН — 3D-модель реконструкция", 100, 100, 1))

    private fun show(grade: String = "B", verifiedAt: String? = "2026-12-06") {
        compose.setContent { MaterialTheme {
            SourcesCard(sources(), grade, verifiedAt, listOf("Примечание к документу."), images())
        } }
    }

    @Test fun blockShowsTheLevelAndTheVerificationDateWithoutExpanding() {
        show(grade = "B", verifiedAt = "2026-12-06")
        compose.onNodeWithText("Источники").assertIsDisplayed()
        compose.onNodeWithText("2 ссылок и документов · 2 иллюстраций").assertIsDisplayed()
        compose.onNodeWithText(
            "Уровень источника: B — профильный справочник · Проверено: 2026-12-06").assertIsDisplayed()
        // Collapsed by default: neither illustrations nor links are visible yet.
        compose.onNodeWithText("Иллюстрации").assertDoesNotExist()
        compose.onNodeWithText("Открыть источник").assertDoesNotExist()
        compose.onNodeWithText("Показать").assertIsDisplayed()
    }

    @Test fun legacyGradeIsSpelledOutWithoutAVerificationDate() {
        show(grade = "legacy", verifiedAt = null)
        compose.onNodeWithText(
            "Уровень источника: архивная редакционная запись, без повторной сверки").assertIsDisplayed()
        compose.onNodeWithText("Проверено:", substring = true).assertDoesNotExist()
    }

    @Test fun expandingShowsIllustrationsWithTheirKindCaptionAndRights() {
        show()
        compose.onNodeWithText("Показать").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("Иллюстрации").assertExists()
        compose.onNodeWithText("Справочная фотография").assertExists()
        // Второй кадр подписан как 3D-реконструкция, поэтому его тип — учебный макет.
        compose.onNodeWithText("Учебный макет / реконструкция").assertExists()
        compose.onNodeWithText("Лицензия: CC BY-SA 4.0").assertExists()
        compose.onNodeWithText("Права: сверяйте условия в указанном источнике").assertExists()
        compose.onNodeWithText("ПМН — внешний вид. «Инж. боеприпасы.pdf», с. 12. CC BY-SA 4.0.")
            .assertExists()
    }

    @Test fun expandingShowsLinksAndTheOfflineSourceNotice() {
        show()
        compose.onNodeWithText("Показать").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("Открыть источник").assertExists()
        compose.onNodeWithText("Офлайн-источник: ссылки нет, сверяйте по самому документу").assertExists()
        compose.onNodeWithText("GICHD — Explosive Ordnance Guide for Ukraine (2022)").assertExists()
        compose.onNodeWithText("Примечания к документам").assertExists()
        compose.onNodeWithText("Свернуть").performClick()
        compose.waitForIdle()
        compose.onNodeWithText("Иллюстрации").assertDoesNotExist()
    }
}
