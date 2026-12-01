package ru.dlyasvoih.app.ui.screens

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import ru.dlyasvoih.app.data.local.CardEntity
import ru.dlyasvoih.app.data.local.CardPreview
import ru.dlyasvoih.app.ui.DataState

class ComparisonSheetTest {
    @get:Rule val compose = createComposeRule()

    private fun card(id: String, body: String) = CardEntity(
        rowId = 1, id = id, section = "S1", categoryId = "C1", title = id,
        summary = "Описание $id", body = "| Параметр | Значение |\n| --- | --- |\n$body",
        tags = "", sortTitle = id, searchText = "", thumbnailPath = null,
        contentStatus = "reviewed", reviewedAt = null)

    private fun preview(card: CardEntity) = CardPreview(card.id, card.section, card.title,
        card.summary, card.thumbnailPath, card.categoryId, card.contentStatus, card.modelStatus)

    private fun capture(name: String) {
        val instrumentation = androidx.test.platform.app.InstrumentationRegistry.getInstrumentation()
        val bitmap = instrumentation.uiAutomation.takeScreenshot()
        java.io.File(instrumentation.targetContext.filesDir, "$name.png").outputStream().use {
            bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it)
        }
    }

    private fun show(a: CardEntity, others: List<CardEntity>) {
        compose.setContent { MaterialTheme {
            ComparisonSheet(a, DataState.Ready(others.map(::preview)), { id -> others.firstOrNull { it.id == id } }, onDismiss = {})
        } }
        try {
            compose.waitUntil(10_000) { compose.onAllNodesWithTag("comparison_table").fetchSemanticsNodes().isNotEmpty() }
        } catch (error: Exception) {
            val instrumentation = androidx.test.platform.app.InstrumentationRegistry.getInstrumentation()
            val bitmap = instrumentation.uiAutomation.takeScreenshot()
            java.io.File(instrumentation.targetContext.filesDir, "comparison-test-failure.png").outputStream().use {
                bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it)
            }
            val tree = compose.onAllNodes(SemanticsMatcher("All") { true }, useUnmergedTree = true)
                .fetchSemanticsNodes().joinToString("\n") { it.config.toString() + " bounds=" + it.boundsInRoot }
            throw AssertionError("Comparison screen did not show a table:\n$tree", error)
        }
        compose.onNodeWithTag("comparison_table").performScrollToNode(hasTestTag("comparison_0_left"))
    }

    @Test fun candidatesLoadingDoesNotFetchFullCards() {
        var fullCardLoads = 0
        compose.setContent { MaterialTheme {
            ComparisonSheet(card("A", "| Цвет | Красный |"), DataState.Loading,
                { fullCardLoads++; null }, onDismiss = {})
        } }
        compose.onNodeWithText("Загружаем карточки для сравнения…").assertIsDisplayed()
        compose.onNodeWithTag("comparison_choose").assertDoesNotExist()
        compose.runOnIdle { assertEquals(0, fullCardLoads) }
        capture("comparison-options-loading")
    }

    @Test fun candidatesFailureCanRetryAndReachTheTable() {
        val a = card("A", "| Цвет | Красный |")
        val b = card("B", "| Цвет | Синий |")
        var retries = 0
        compose.setContent { MaterialTheme {
            var options by remember { mutableStateOf<DataState<List<CardPreview>>>(DataState.Error) }
            ComparisonSheet(a, options, { b }, onRetryOptions = {
                retries++
                options = DataState.Ready(listOf(preview(b)))
            }, onDismiss = {})
        } }
        compose.onNodeWithText("Не удалось загрузить список карточек.").assertIsDisplayed()
        capture("comparison-options-error")
        compose.onNodeWithText("Повторить").performClick()
        compose.waitUntil(10_000) { compose.onAllNodesWithTag("comparison_table").fetchSemanticsNodes().isNotEmpty() }
        compose.runOnIdle { assertEquals(1, retries) }
        compose.onNodeWithTag("comparison_header_1").assertIsDisplayed()
        capture("comparison-options-retry-ready")
    }

    @Test fun emptyCandidatesExplainWhyThereIsNoComparison() {
        var fullCardLoads = 0
        compose.setContent { MaterialTheme {
            ComparisonSheet(card("A", "| Цвет | Красный |"), DataState.Ready(emptyList()),
                { fullCardLoads++; null }, onDismiss = {})
        } }
        compose.onNodeWithText("В этой категории нет других карточек.").assertIsDisplayed()
        compose.onNodeWithTag("comparison_choose").assertIsNotEnabled()
        compose.runOnIdle { assertEquals(0, fullCardLoads) }
        capture("comparison-options-empty")
    }

    @Test fun reversedFieldOrderAlignsAndSelectionRecomputesRows() {
        val a = card("A", "| Цвет | Красный |\n| Высота | 10 см |")
        val b = card("B", "| Высота | 20 см |\n| Цвет | Синий |")
        val c = card("C", "| Ширина | 5 см |")
        show(a, listOf(b, c))
        compose.onNodeWithTag("comparison_0_left").assertTextEquals("Красный")
        compose.onNodeWithTag("comparison_0_right").assertTextEquals("Синий")
        val left = compose.onNodeWithTag("comparison_0_left").fetchSemanticsNode().boundsInRoot
        val right = compose.onNodeWithTag("comparison_0_right").fetchSemanticsNode().boundsInRoot
        assertEquals(left.top, right.top, 0.5f)
        compose.onNodeWithTag("comparison_choose").performClick()
        compose.onNodeWithTag("comparison_option_B").performClick()
        compose.onNodeWithTag("comparison_option_C").performClick()
        compose.onNodeWithTag("comparison_apply").performClick()
        compose.waitUntil(10_000) { compose.onAllNodesWithText("Нет данных в карточке").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithTag("comparison_0_right").assertTextEquals("Нет данных в карточке")
        compose.onNodeWithTag("comparison_table").performScrollToNode(hasTestTag("comparison_2_right"))
        compose.onNodeWithTag("comparison_2_right").assertTextEquals("5 см")
    }

    @Test fun allFieldsRemainReachableInALongComparison() {
        val rows = (1..40).joinToString("\n") { "| Поле $it | Значение $it |" }
        val a = card("A", rows)
        val b = card("B", rows)
        assertEquals(40, ru.dlyasvoih.app.ui.content.ComparisonContent.table(listOf(a.body,b.body)).size)
        show(a, listOf(b))
        val top = compose.onNodeWithTag("comparison_header_0").fetchSemanticsNode().boundsInRoot.top
        compose.onNodeWithTag("comparison_table").performScrollToNode(hasTestTag("comparison_39_left"))
        compose.onNodeWithTag("comparison_39_left").assertTextEquals("Значение 40").assertIsDisplayed()
        compose.onNodeWithTag("comparison_39_right").assertTextEquals("Значение 40").assertIsDisplayed()
        compose.onNodeWithTag("comparison_header_0").assertIsDisplayed()
        assertEquals(top, compose.onNodeWithTag("comparison_header_0").fetchSemanticsNode().boundsInRoot.top, 0.5f)
    }

    @Test fun threeColumnsAlignAndAThirdCandidateCannotBeAdded() {
        val a = card("A", "| Цвет | Красный |")
        val b = card("B", "| Цвет | Синий |")
        val c = card("C", "| Цвет | Зелёный |")
        val d = card("D", "| Цвет | Белый |")
        show(a, listOf(b,c,d))
        compose.onNodeWithTag("comparison_choose").performClick()
        compose.onNodeWithTag("comparison_option_C").performClick()
        compose.onNodeWithTag("comparison_option_D").assertIsNotEnabled()
        compose.onNodeWithTag("comparison_apply").performClick()
        compose.waitUntil(10_000) { compose.onAllNodesWithTag("comparison_0_third").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithTag("comparison_0_left").assertTextEquals("Красный")
        compose.onNodeWithTag("comparison_0_right").assertTextEquals("Синий")
        compose.onNodeWithTag("comparison_0_third").assertTextEquals("Зелёный")
        val left = compose.onNodeWithTag("comparison_0_left").fetchSemanticsNode().boundsInRoot
        val right = compose.onNodeWithTag("comparison_0_right").fetchSemanticsNode().boundsInRoot
        assertEquals(left.top, right.top, 0.5f)
        compose.onNodeWithTag("comparison_columns").performTouchInput { swipeLeft() }
        compose.onNodeWithTag("comparison_header_2").assertIsDisplayed()
        compose.onNodeWithTag("comparison_0_third").assertIsDisplayed()
        compose.onNodeWithTag("comparison_label_0").assertTextEquals("Цвет").assertIsDisplayed()
        compose.onNodeWithTag("comparison_remove_2").performClick()
        compose.waitUntil(10_000) { compose.onAllNodesWithTag("comparison_header_2").fetchSemanticsNodes().isEmpty() }
    }

    @Test fun searchReachesTheWholeCategoryAndFiltersMismatchedPreviews() {
        val a = card("A", "| Цвет | Красный |")
        val options = (1..26).map { card("Z$it", "| Цвет | Синий |") }
        val wrong = card("Wrong", "| Цвет | Белый |").copy(categoryId = "Other")
        show(a, options + wrong)
        compose.onNodeWithTag("comparison_choose").performClick()
        compose.onNodeWithTag("comparison_search").performTextReplacement("wrong")
        // Typing changes the query; the filtered list recomposes asynchronously. The empty
        // state sits behind the soft keyboard in the dialog, so assert that it is rendered
        // rather than that every pixel of it is currently on screen.
        compose.waitUntil(10_000) {
            compose.onAllNodesWithText("Карточки не найдены").fetchSemanticsNodes().isNotEmpty()
        }
        compose.onNodeWithText("Карточки не найдены").assertExists()
        compose.onNodeWithTag("comparison_search").performTextReplacement("z26")
        compose.onNodeWithTag("comparison_option_Z26").assertIsDisplayed().performClick()
        compose.onNodeWithTag("comparison_apply").performClick()
        compose.waitUntil(10_000) { compose.onAllNodesWithTag("comparison_header_2").fetchSemanticsNodes().isNotEmpty() }
    }
}
