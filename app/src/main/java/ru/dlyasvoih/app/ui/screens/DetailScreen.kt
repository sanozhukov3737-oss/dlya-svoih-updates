package ru.dlyasvoih.app.ui.screens

import android.content.Intent
import android.content.Context
import android.content.SharedPreferences
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import kotlinx.coroutines.launch
import ru.dlyasvoih.app.data.CardFamilies
import ru.dlyasvoih.app.ui.content.ReaderNavigation
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.flow.distinctUntilChanged
import ru.dlyasvoih.app.R
import ru.dlyasvoih.app.data.MainSection
import ru.dlyasvoih.app.data.local.CardEntity
import ru.dlyasvoih.app.data.local.CardPreview
import ru.dlyasvoih.app.data.local.ImageEntity
import ru.dlyasvoih.app.ui.DataState
import ru.dlyasvoih.app.ui.DetailState
import ru.dlyasvoih.app.ui.DetailViewModel
import ru.dlyasvoih.app.ui.GalleryViewModel
import ru.dlyasvoih.app.ui.content.ReferenceBodyParser
import ru.dlyasvoih.app.ui.content.ReaderContent
import kotlin.math.max

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DetailScreen(vm: DetailViewModel, onBack: () -> Unit, active: Boolean = true,
    pageNavigation: (@Composable () -> Unit)? = null, onRelated: (String) -> Unit = {}, onImage: (Int) -> Unit) {
    val state by vm.state.collectAsStateWithLifecycle()
    val busy by vm.busy.collectAsStateWithLifecycle()
    val error by vm.error.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    val ready = (state as? DetailState.Ready)?.value
    val paragraphs = (state as? DetailState.Ready)?.paragraphs.orEmpty()
    var quickOpen by remember { mutableStateOf(false) }
    var compareOpen by rememberSaveable(vm.id) { mutableStateOf(false) }
    LaunchedEffect(error) { error?.let { snackbar.showSnackbar(it); vm.clearError() } }
    val context = LocalContext.current
    val readerPrefs = remember(context) { context.getSharedPreferences("reader", Context.MODE_PRIVATE) }
    var textScale by remember { mutableFloatStateOf(readerPrefs.getFloat("text_scale", 1f).coerceIn(0.9f, 1.5f)) }
    var readerOpen by remember { mutableStateOf(false) }
    var query by rememberSaveable { mutableStateOf("") }
    var matchIndex by rememberSaveable { mutableIntStateOf(0) }
    DisposableEffect(readerPrefs) {
        val listener = SharedPreferences.OnSharedPreferenceChangeListener { prefs, key ->
            if (key == "text_scale") textScale = prefs.getFloat(key, 1f).coerceIn(0.9f, 1.5f)
        }
        readerPrefs.registerOnSharedPreferenceChangeListener(listener)
        onDispose { readerPrefs.unregisterOnSharedPreferenceChangeListener(listener) }
    }
    Scaffold(topBar = {
        Column {
            GuideBar("Карточка", onBack) {
                val shareCard = ready?.card
                if (shareCard != null) {
                    IconButton(onClick = {
                        val send = Intent(Intent.ACTION_SEND).apply {
                            type = "text/plain"
                            putExtra(Intent.EXTRA_TEXT, buildShareText(shareCard, paragraphs))
                            putExtra(Intent.EXTRA_SUBJECT, shareCard.title)
                        }
                        context.startActivity(Intent.createChooser(send, "Поделиться карточкой"))
                    }, modifier = Modifier.semantics { contentDescription = "Поделиться" }) {
                        Icon(painterResource(R.drawable.icon_ui_share), contentDescription = null)
                    }
                }
                if (ready != null) TextButton(onClick = { readerOpen = true }) { Text("Чтение") }
                if (ready != null) FavoriteButton(ready.favorite, !busy, vm::toggleFavorite)
            }
            pageNavigation?.invoke()
        }
    }, snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        when (state) {
            DetailState.Loading -> StatusPanel("Открываем карточку…", Modifier.padding(padding), loading = true)
            DetailState.Error -> StatusPanel("Не удалось открыть карточку", Modifier.padding(padding), retry = vm::retry)
            DetailState.Missing -> StatusPanel("Карточка не найдена", Modifier.padding(padding))
            is DetailState.Ready -> {
                val value = ready ?: return@Scaffold
                val card = value.card ?: return@Scaffold
                val reading = (state as DetailState.Ready).reading
                val secondaryImages = value.images.drop(1)
                val displayParagraphs = remember(paragraphs, card.categoryId) {
                    readerParagraphs(paragraphs, card.categoryId == "mortars")
                }
                val paragraphStart = 2 + secondaryImages.size
                val sourcesIndex = paragraphStart + displayParagraphs.size +
                    (if (value.related.isNotEmpty()) 1 else 0)
                val itemCount = sourcesIndex + 1
                val sections = remember(displayParagraphs) { ReaderNavigation.sections(displayParagraphs) }
                val matches = remember(displayParagraphs, query) { ReaderNavigation.matchingParagraphs(displayParagraphs, query) }
                val scope = rememberCoroutineScope()
                val listState = rememberLazyListState(reading?.itemIndex?.coerceIn(0, (itemCount - 1).coerceAtLeast(0)) ?: 0,
                    reading?.offset?.coerceIn(0, 100_000) ?: 0)
                val lifecycle = LocalLifecycleOwner.current.lifecycle
                LaunchedEffect(vm, listState, active) {
                    if (active) snapshotFlow { listState.firstVisibleItemIndex to listState.firstVisibleItemScrollOffset }
                        .distinctUntilChanged().collect { vm.position(it.first, it.second) }
                }
                DisposableEffect(vm, listState, lifecycle, active) {
                    fun flush() { vm.position(listState.firstVisibleItemIndex, listState.firstVisibleItemScrollOffset); vm.flushReading() }
                    val observer = LifecycleEventObserver { _, event -> if (active && event == Lifecycle.Event.ON_STOP) flush() }
                    lifecycle.addObserver(observer)
                    onDispose { if (active) flush(); lifecycle.removeObserver(observer) }
                }
                Column(Modifier.fillMaxSize().padding(padding)) {
                        if (query.isNotBlank()) Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Text(if (matches.isEmpty()) "«$query»: не найдено" else "«$query»: фрагмент ${matchIndex.coerceIn(matches.indices) + 1} из ${matches.size}",
                                Modifier.weight(1f), maxLines = 2, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodySmall)
                            TextButton(enabled = matches.isNotEmpty(), onClick = {
                                matchIndex = (matchIndex - 1 + matches.size) % matches.size
                                scope.launch { listState.animateScrollToItem(paragraphStart + matches[matchIndex]) }
                            }, modifier = Modifier.semantics { contentDescription = "Предыдущий результат" }) { Text("↑") }
                            TextButton(enabled = matches.isNotEmpty(), onClick = {
                                matchIndex = (matchIndex + 1) % matches.size
                                scope.launch { listState.animateScrollToItem(paragraphStart + matches[matchIndex]) }
                            }, modifier = Modifier.semantics { contentDescription = "Следующий результат" }) { Text("↓") }
                            IconButton(onClick = { query = "" }, modifier = Modifier.semantics { contentDescription = "Закрыть поиск по статье" }) {
                                Icon(painterResource(R.drawable.icon_ui_close), null)
                            }
                        }
                LazyColumn(
                    Modifier.fillMaxWidth().weight(1f).testTag("detail_list"),
                    state = listState,
                    contentPadding = PaddingValues(bottom = 28.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    item(key = "hero") { DetailHero(card, value.images.firstOrNull(), value.countries.joinToString(" · ") { it.name }) { onImage(0) } }
                    item(key = "actions") {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        OfflineModelAction(card.id, active, Modifier.padding(horizontal = 16.dp))
                        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            if (card.categoryId != "mortars") {
                                QuickAction("Быстрая сверка", R.drawable.icon_ui_focus, Modifier.weight(1f)) { quickOpen = true }
                            }
                            QuickAction("Сравнить", R.drawable.icon_ui_compare, Modifier.weight(1f)) { compareOpen = true }
                        }
                        LazyRow(contentPadding = PaddingValues(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            items(sections.take(5), key = { it.paragraphIndex }) { section ->
                                AssistChip(onClick = { scope.launch { listState.animateScrollToItem(paragraphStart + section.paragraphIndex) } },
                                    label = { Text(section.title, maxLines = 1) })
                            }
                            if (value.images.isNotEmpty()) item { AssistChip(onClick = { onImage(0) }, label = { Text("Фото · ${value.images.size}") }) }
                            item { AssistChip(onClick = { scope.launch { listState.animateScrollToItem(sourcesIndex) } }, label = { Text("Источники") }) }
                        }

                        }
                    }
                    items(secondaryImages, key = { "image_${it.id}" }, contentType = { "image" }) { picture ->
                        val originalIndex = value.images.indexOf(picture)
                        Card(onClick = { onImage(originalIndex) }, modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
                            Surface(color = Color.White) {
                                LocalGuideImage(picture.localPath, picture.caption,
                                    Modifier.fillMaxWidth().heightIn(min = 180.dp, max = 360.dp)
                                        .aspectRatio((picture.width.toFloat() / picture.height.coerceAtLeast(1)).coerceIn(0.75f, 2.2f)), fit = true)
                            }
                        }
                    }
                    items(displayParagraphs, contentType = { "paragraph" }) { paragraph ->
                        Box(Modifier.padding(horizontal = 18.dp)) { ReferenceBodyBlock(paragraph, textScale, query) }
                    }
                    if (value.related.isNotEmpty()) item(key = "related") {
                        Column(verticalArrangement = Arrangement.spacedBy(9.dp)) {
                            val family = value.related.filter { CardFamilies.sameFamily(card.id, it.id) }
                            val others = value.related.filterNot { CardFamilies.sameFamily(card.id, it.id) }
                            listOf("Другие модели семейства" to family, "Другие в категории" to others.take(6)).forEach { (title, cards) ->
                                if (cards.isNotEmpty()) {
                                    Text(title, Modifier.padding(horizontal = 18.dp), style = MaterialTheme.typography.titleLarge)
                                    LazyRow(contentPadding = PaddingValues(horizontal = 18.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                        items(cards, key = { it.id }) { related -> AtlasPreviewCard(related) { onRelated(related.id) } }
                                    }
                                }
                            }
                        }
                    }
                    item(key = "sources") { SourcesCard(value.sources, card.sourceGrade, card.verifiedAt, ReaderContent.notes(paragraphs), value.images) }
                }
                }
                if (readerOpen) {
                    var draft by remember { mutableStateOf(query) }
                    ModalBottomSheet(onDismissRequest = { readerOpen = false }) {
                        LazyColumn(Modifier.fillMaxWidth(), contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            item { Text("Чтение", style = MaterialTheme.typography.headlineSmall) }
                            item {
                                Text("Размер текста", style = MaterialTheme.typography.titleSmall)
                                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    items(listOf(0.9f, 1f, 1.15f, 1.3f, 1.5f)) { size ->
                                        FilterChip(selected = textScale == size, onClick = { readerPrefs.edit().putFloat("text_scale", size).apply() },
                                            label = { Text("${(size * 100).toInt()}%") })
                                    }
                                }
                            }
                            item {
                                OutlinedTextField(draft, { draft = it }, label = { Text("Найти в статье") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                                FilledTonalButton(onClick = {
                                    query = draft.trim(); matchIndex = 0; readerOpen = false
                                    val found = ReaderNavigation.matchingParagraphs(displayParagraphs, query)
                                    if (found.isNotEmpty()) scope.launch { listState.animateScrollToItem(paragraphStart + found.first()) }
                                }) { Text("Найти") }
                            }
                            if (sections.isNotEmpty()) item { Text("Разделы", style = MaterialTheme.typography.titleSmall) }
                            items(sections, key = { it.paragraphIndex }) { section ->
                                TextButton(onClick = { readerOpen = false; scope.launch { listState.animateScrollToItem(paragraphStart + section.paragraphIndex) } }) { Text(section.title) }
                            }
                        }
                    }
                }
            }
        }
    }
    val value = ready
    val card = value?.card
    if (quickOpen && card != null) {
        QuickRecognitionSheet(card, recognitionBlocks(paragraphs)) { quickOpen = false }
    }
    if (compareOpen && card != null) {
        val options by vm.comparisonOptions.collectAsStateWithLifecycle()
        ComparisonSheet(card, options, vm::comparisonCard, vm::retryComparison) { compareOpen = false }
    }
}

@Composable
private fun DetailHero(card: CardEntity, image: ImageEntity?, countries: String, onImage: () -> Unit) {
    Box(Modifier.fillMaxWidth().heightIn(min = 310.dp).clip(RoundedCornerShape(
        topStart = 0.dp, topEnd = 0.dp, bottomEnd = 26.dp, bottomStart = 26.dp))) {
        if (image != null) {
            Surface(onClick = onImage, modifier = Modifier.matchParentSize(), color = Color.White) {
                LocalGuideImage(image.localPath, image.caption, Modifier.fillMaxSize(), fit = true)
            }
        } else {
            Surface(Modifier.matchParentSize(), color = MaterialTheme.colorScheme.surfaceContainerHigh) {
                CatalogMenuIcon(card.categoryId.ifBlank { card.section }, Modifier.padding(68.dp), useRepresentativePhoto = false)
            }
        }
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent, Color.Transparent, Color(0xE5101411)))))
        Column(Modifier.align(Alignment.BottomStart).padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(MainSection.fromId(card.section)?.title.orEmpty().uppercase(), style = MaterialTheme.typography.labelSmall,
                    color = Color(0xFFD5B477))
            }
            Text(card.title, style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Black,
                color = Color.White, maxLines = 4, overflow = TextOverflow.Ellipsis)
            Text(if (countries.isBlank()) "Общая памятка · без привязки к стране" else countries,
                style = MaterialTheme.typography.bodySmall, color = Color(0xFFD7DDD2))
        }
    }
}

@Composable
private fun QuickAction(label: String, icon: Int, modifier: Modifier = Modifier, enabled: Boolean = true, onClick: () -> Unit) {
    val haptics = LocalHapticFeedback.current
    FilledTonalButton(onClick = {
        haptics.performHapticFeedback(HapticFeedbackType.LongPress)
        onClick()
    }, modifier = modifier, enabled = enabled, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 12.dp)) {
        Icon(painterResource(icon), contentDescription = null, Modifier.size(19.dp))
        Spacer(Modifier.width(7.dp))
        Text(label, maxLines = 1, style = MaterialTheme.typography.labelMedium)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun QuickRecognitionSheet(card: CardEntity, blocks: List<String>, onDismiss: () -> Unit) {
    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, bottom = 28.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("БЫСТРАЯ СВЕРКА", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
            Text(card.title, style = MaterialTheme.typography.headlineSmall)
            if (blocks.isEmpty()) Text(card.summary, style = MaterialTheme.typography.bodyLarge)
            else blocks.forEach { Text(it, style = MaterialTheme.typography.bodyLarge) }
            Text("Используйте полную карточку и источники для проверки контекста.", style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

private fun readerParagraphs(paragraphs: List<String>, mortar: Boolean): List<String> =
    ReaderContent.article(paragraphs, mortar)

private fun recognitionBlocks(paragraphs: List<String>): List<String> {
    val start = paragraphs.indexOfFirst { it.trim().startsWith("Признаки распознавания", ignoreCase = true) }
    if (start < 0) return emptyList()
    return paragraphs.drop(start + 1).takeWhile {
        ReferenceBodyParser.parseBlock(it).kind != ReferenceBodyParser.Kind.HEADING
    }.filter { it.isNotBlank() }.take(5)
}

// Same slice-a-section technique as recognitionBlocks, anchored on the "## При обнаружении" heading
// instead: that section is the one piece of a card most worth carrying into a share, since it is
// the actual safety instruction rather than identification detail.
private fun findingsSection(paragraphs: List<String>): String? {
    val start = paragraphs.indexOfFirst {
        val block = ReferenceBodyParser.parseBlock(it)
        block.kind == ReferenceBodyParser.Kind.HEADING && block.text.equals("При обнаружении", ignoreCase = true)
    }
    if (start < 0) return null
    val body = paragraphs.drop(start + 1).takeWhile {
        ReferenceBodyParser.parseBlock(it).kind != ReferenceBodyParser.Kind.HEADING
    }.filter { it.isNotBlank() }
    return body.joinToString("\n\n").trim().takeIf { it.isNotEmpty() }
}

// Plain text only: the share target may be SMS, a messenger, or a radio operator reading it aloud,
// none of which can be assumed to render Markdown. No link is included because the app is offline
// by design and has nothing to link to.
private fun buildShareText(card: CardEntity, paragraphs: List<String>): String = buildString {
    append(card.title)
    if (card.summary.isNotBlank()) { append("\n\n"); append(card.summary) }
    findingsSection(paragraphs)?.let { append("\n\nПри обнаружении:\n"); append(it) }
    append("\n\nОфлайн-справочник «ДЛЯ СВОИХ». Отправлено без интернета — прямой ссылки на карточку нет.")
}

@Composable
private fun SourcesCard(sources: List<ru.dlyasvoih.app.data.local.SourceEntity>, sourceGrade: String, verifiedAt: String?, notes: List<String>, images: List<ImageEntity> = emptyList()) {
    var expanded by remember(sources, notes, images) { mutableStateOf(false) }
    val uriHandler = LocalUriHandler.current
    OutlinedCard(Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Источники", style = MaterialTheme.typography.titleMedium)
                    Text(if (images.isEmpty()) "${sources.size} ссылок и документов"
                         else "${sources.size} ссылок и документов · ${images.size} иллюстраций", style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    // Уровень источника и дата проверки хранятся в каталоге, но до этой правки
                    // читателю не показывались: он видел список ссылок и не мог судить, насколько
                    // карточке можно доверять.
                    Text(
                        listOfNotNull(
                            "Уровень источника: ${sourceGradeLabel(sourceGrade)}",
                            verifiedAt?.takeIf { it.isNotBlank() }?.let { "Проверено: $it" }
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                TextButton(onClick = { expanded = !expanded }) { Text(if (expanded) "Свернуть" else "Показать") }
            }
            // Подписи к снимкам держим здесь, а не под каждой фотографией: в карточке нужен
            // внешний вид изделия, а авторство, лицензия и оговорки — это сведения об источнике.
            if (expanded && images.isNotEmpty()) {
                Text("Иллюстрации", style = MaterialTheme.typography.titleSmall)
                images.forEach { image ->
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(imageKindLabel(image.caption), style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary)
                        Text(image.caption, style = MaterialTheme.typography.bodySmall)
                        Text(imageRightsLabel(image.caption), style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                HorizontalDivider()
            }
            if (expanded) sources.forEachIndexed { index, source ->
                if (index > 0) HorizontalDivider()
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(source.title, style = MaterialTheme.typography.bodyMedium)
                    val url = source.url
                    if (url != null) {
                        TextButton(onClick = { uriHandler.openUri(url) }, contentPadding = PaddingValues(0.dp)) {
                            Text("Открыть источник", style = MaterialTheme.typography.bodySmall)
                        }
                    } else {
                        // Part of the catalog rests on documents that are not published on the web.
                        // Saying so is honest; an entry that merely looks like a dead link is not.
                        Text("Офлайн-источник: ссылки нет, сверяйте по самому документу",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    source.accessedAt?.let { Text("Проверено: $it", style = MaterialTheme.typography.labelSmall) }
                }
            }
            if (expanded && notes.isNotEmpty()) {
                HorizontalDivider()
                Text("Примечания к документам", style = MaterialTheme.typography.titleSmall)
                notes.forEach { ReferenceBodyBlock(it) }
            }

        }
    }
}

private fun sourceGradeLabel(value: String): String = when (value) {
    "A" -> "A — первичный или официальный документ"
    "B" -> "B — профильный справочник"
    else -> "архивная редакционная запись, без повторной сверки"
}

@Composable
private fun ReaderText(text: String, textScale: Float, query: String, modifier: Modifier = Modifier,
    style: TextStyle = MaterialTheme.typography.bodyLarge, color: Color = Color.Unspecified,
    textAlign: TextAlign? = null) {
    val highlight = MaterialTheme.colorScheme.primaryContainer
    val foreground = MaterialTheme.colorScheme.onPrimaryContainer
    val annotated = remember(text, query, highlight, foreground) {
        buildAnnotatedString {
            append(text)
            ReaderNavigation.ranges(text, query).forEach { range ->
                addStyle(SpanStyle(background = highlight, color = foreground), range[0], range[1])
            }
        }
    }
    Text(annotated, modifier, color = color,
        textAlign = textAlign ?: TextAlign.Unspecified,
        style = style.copy(fontSize = style.fontSize * textScale, lineHeight = style.lineHeight * textScale))
}

/** Parsing changes presentation only: each old paragraph still occupies one lazy item. */
@Composable
private fun ReferenceBodyBlock(paragraph: String, textScale: Float = 1f, query: String = "") {
    val block = remember(paragraph) { ReferenceBodyParser.parseBlock(paragraph) }
    SelectionContainer {
        when (block.kind) {
            ReferenceBodyParser.Kind.HEADING -> ReaderText(block.text, textScale, query, modifier = Modifier.fillMaxWidth().semantics { heading() },
                style = MaterialTheme.typography.titleLarge)
            ReferenceBodyParser.Kind.TABLE -> ReferenceTable(block, textScale, query)
            else -> ReaderText(block.text, textScale, query, style = MaterialTheme.typography.bodyLarge)
        }
    }
}

@Composable
private fun ReferenceTable(block: ReferenceBodyParser.Block, textScale: Float, query: String) {
    val fontScale = LocalDensity.current.fontScale
    Surface(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)),
        color = MaterialTheme.colorScheme.surface
    ) {
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val stacked = maxWidth / (fontScale * textScale) < 340.dp
            Column(Modifier.fillMaxWidth()) {
                // Accent header band: the only strong colour, so the block reads as a unit.
                Row(
                    Modifier.fillMaxWidth()
                        .background(MaterialTheme.colorScheme.primaryContainer)
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    TableCellText(block.header.label, textScale, query, Modifier.weight(1f),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onPrimaryContainer)
                    if (!stacked) {
                        TableCellText(block.header.value, textScale, query, Modifier.weight(1f),
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onPrimaryContainer, alignEnd = true)
                    }
                }
                block.rows.forEachIndexed { index, row ->
                    val background = if (index % 2 == 0) Color.Transparent
                        else MaterialTheme.colorScheme.onSurface.copy(alpha = 0.04f)
                    val padding = Modifier.fillMaxWidth().background(background)
                        .padding(horizontal = 14.dp, vertical = 10.dp)
                    if (stacked) {
                        Column(padding, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            TableCellText(row.label, textScale, query,
                                style = MaterialTheme.typography.titleSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                            TableValue(row.value, textScale, query, Alignment.Start)
                        }
                    } else {
                        Row(padding, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            TableCellText(row.label, textScale, query, Modifier.weight(1f),
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                            TableValue(row.value, textScale, query, Alignment.End, Modifier.weight(1f))
                        }
                    }
                }
            }
        }
    }
}

/** A table value split into a leading word, a number and a unit, when it looks like one. */
private data class TableMeasure(val raw: String) {
    private val match: List<String>? = MEASURE.matchEntire(raw.trim())?.groupValues
    private val simple: List<String>? = if (match == null)
        SIMPLE_MEASURE.matchEntire(raw.trim())?.groupValues else null
    val isQuantity get() = match != null || simple != null
    val prefix get() = (match?.getOrNull(1) ?: simple?.getOrNull(1) ?: "").trim()
    val number get() = (match?.getOrNull(2) ?: simple?.getOrNull(2) ?: "").trim()
    val unit get() = (match?.getOrNull(3) ?: simple?.getOrNull(3) ?: "").trim()
}

private val MEASURE = Regex(
    "^(до|свыше|более|около|не менее|не более)?\\s*([-\\d.,]+\\s*[–—-]\\s*[-\\d.,]+|[-\\d.,]+)\\s*([^\\d\\s][^\\d]*)$",
    RegexOption.IGNORE_CASE
)
private val SIMPLE_MEASURE = Regex(
    "^([-\\d.,]+\\s*[–—-]\\s*[-\\d.,]+|[-\\d.,]+)\\s*([^\\d\\s][^\\d]*)$"
)

@Composable
private fun TableCellText(text: String, textScale: Float, query: String, modifier: Modifier = Modifier,
    style: TextStyle, color: Color, alignEnd: Boolean = false) {
    ReaderText(text, textScale, query,
        if (alignEnd) modifier.fillMaxWidth() else modifier,
        style = style, color = color, textAlign = if (alignEnd) TextAlign.End else null)
}

/** A number is the point of the row, so it is larger and tinted; the unit stays quiet. */
@Composable
private fun TableValue(raw: String, textScale: Float, query: String,
    align: Alignment.Horizontal, modifier: Modifier = Modifier) {
    val measure = remember(raw) { TableMeasure(raw) }
    if (!measure.isQuantity) {
        ReaderText(raw, textScale, query, modifier,
            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface,
            textAlign = if (align == Alignment.End) TextAlign.End else null)
        return
    }
    val scheme = MaterialTheme.colorScheme
    Row(
        modifier,
        horizontalArrangement = if (align == Alignment.End) Arrangement.End else Arrangement.Start,
        verticalAlignment = Alignment.Bottom
    ) {
        if (measure.prefix.isNotEmpty()) {
            Text(measure.prefix + " ", style = MaterialTheme.typography.bodySmall,
                color = scheme.onSurfaceVariant)
        }
        Text(measure.number, style = MaterialTheme.typography.titleMedium,
            color = scheme.primary, maxLines = 1, overflow = TextOverflow.Ellipsis)
        if (measure.unit.isNotEmpty()) {
            Text(" " + measure.unit, style = MaterialTheme.typography.labelSmall,
                color = scheme.onSurfaceVariant)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GalleryScreen(vm: GalleryViewModel, initialIndex: Int, onBack: () -> Unit) {
    val state by vm.state.collectAsStateWithLifecycle()
    val images = (state as? DataState.Ready<List<ImageEntity>>)?.value.orEmpty()
    var detailsOpen by remember { mutableStateOf(false) }
    Scaffold(topBar = { GuideBar("Изображения", onBack) }) { padding ->
        when {
            state == DataState.Loading -> StatusPanel("Открываем изображения…", Modifier.padding(padding), loading = true)
            state == DataState.Error -> StatusPanel("Не удалось загрузить изображения", Modifier.padding(padding), retry = vm::retry)
            images.isEmpty() -> StatusPanel("Изображений нет", Modifier.padding(padding))
            else -> {
                val pager = rememberPagerState(initialPage = initialIndex.coerceIn(images.indices)) { images.size }
                val zoomed = remember { mutableStateMapOf<String, Boolean>() }
                val scope = rememberCoroutineScope()
                val current = pager.currentPage.coerceIn(images.indices)
                val picture = images[current]
                Column(Modifier.fillMaxSize().padding(padding)) {
                    HorizontalPager(pager, userScrollEnabled = zoomed[picture.id] != true,
                        modifier = Modifier.weight(1f), key = { images[it].id }) { index ->
                        ZoomableGuideImage(images[index], Modifier.fillMaxSize().padding(10.dp)) { zoomed[images[index].id] = it }
                    }
                    if (images.size > 1) LazyRow(contentPadding = PaddingValues(horizontal = 18.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(images, key = { it.id }) { image ->
                            Surface(onClick = { scope.launch { pager.animateScrollToPage(images.indexOf(image)) } },
                                modifier = Modifier.size(70.dp).clip(RoundedCornerShape(10.dp)).border(
                                    if (image.id == picture.id) 2.dp else 0.dp, MaterialTheme.colorScheme.primary, RoundedCornerShape(10.dp)), color = Color.White) {
                                LocalGuideImage(image.localPath, "Изображение ${images.indexOf(image) + 1}", Modifier.fillMaxSize(), fit = true)
                            }
                        }
                    }
                    Row(Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("${current + 1} / ${images.size} · ${imageKindLabel(picture.caption)}", style = MaterialTheme.typography.bodyMedium)
                            Text("Щипок и двойное касание — масштаб", style = MaterialTheme.typography.bodySmall)
                        }
                        TextButton(onClick = { detailsOpen = true }) { Text("Подпись") }
                    }
                }
                if (detailsOpen) ModalBottomSheet(onDismissRequest = { detailsOpen = false }) {
                    LazyColumn(contentPadding = PaddingValues(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        item { Text("Изображение ${current + 1}", style = MaterialTheme.typography.titleLarge) }
                        item { SelectionContainer { Text(picture.caption, style = MaterialTheme.typography.bodyLarge) } }
                        item { Text(imageRightsLabel(picture.caption), style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
        }
    }
}

private fun imageKindLabel(caption: String): String {
    val text = caption.lowercase()
    return when {
        "3d" in text || "макет" in text -> "Учебный макет / реконструкция"
        "иллюстрац" in text || "схем" in text || "рисунок" in text -> "Техническая иллюстрация"
        "семейн" in text || "ориентир" in text -> "Семейный визуальный ориентир"
        else -> "Справочная фотография"
    }
}

private fun imageRightsLabel(caption: String): String {
    val text = caption.lowercase()
    return when {
        "public domain" in text || "общественн" in text && "достояни" in text -> "Права: Public Domain / общественное достояние"
        "cc by-sa 4" in text -> "Лицензия: CC BY-SA 4.0"
        "cc by 4" in text -> "Лицензия: CC BY 4.0"
        "cc by-sa 3" in text -> "Лицензия: CC BY-SA 3.0"
        "cc by 3" in text -> "Лицензия: CC BY 3.0"
        "предоставлен" in text && "пользовател" in text -> "Права: предоставлено пользователем для проекта"
        else -> "Права: сверяйте условия в указанном источнике"
    }
}

@Composable
private fun ZoomableGuideImage(image: ImageEntity, modifier: Modifier = Modifier, onZoomChanged: (Boolean) -> Unit) {
    var scale by remember(image.id) { mutableFloatStateOf(1f) }
    var offsetX by remember(image.id) { mutableFloatStateOf(0f) }
    var offsetY by remember(image.id) { mutableFloatStateOf(0f) }
    var size by remember(image.id) { mutableStateOf(IntSize.Zero) }
    val haptics = LocalHapticFeedback.current
    LaunchedEffect(scale > 1f) { onZoomChanged(scale > 1f) }
    fun clampOffsets() {
        val maxX = max(0f, (scale - 1f) * size.width / 2f)
        val maxY = max(0f, (scale - 1f) * size.height / 2f)
        offsetX = offsetX.coerceIn(-maxX, maxX)
        offsetY = offsetY.coerceIn(-maxY, maxY)
    }
    Box(modifier.clip(RoundedCornerShape(16.dp)).background(Color.Black), contentAlignment = Alignment.Center) {
        LocalGuideImage(image.localPath, image.caption,
            Modifier.fillMaxSize().onSizeChanged { size = it; clampOffsets() }
                .pointerInput(image.id) {
                    detectTapGestures(onDoubleTap = {
                        scale = if (scale > 1f) 1f else 2.5f
                        clampOffsets()
                        haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                    })
                }
                .pointerInput(image.id) {
                    awaitEachGesture {
                        awaitFirstDown(requireUnconsumed = false)
                        do {
                            val event = awaitPointerEvent()
                            // At 1x, leave one-finger drags to the gallery pager.
                            // Consume pinch/pan only while manipulating the enlarged image.
                            if (event.changes.count { it.pressed } > 1 || scale > 1f) {
                                val pan = event.calculatePan()
                                scale = (scale * event.calculateZoom()).coerceIn(1f, 4f)
                                offsetX += pan.x; offsetY += pan.y; clampOffsets()
                                event.changes.forEach { it.consume() }
                            }
                        } while (event.changes.any { it.pressed })
                    }
                }
                .graphicsLayer { scaleX = scale; scaleY = scale; translationX = offsetX; translationY = offsetY }, fit = true)
        Surface(Modifier.align(Alignment.BottomCenter).padding(12.dp), shape = RoundedCornerShape(24.dp), color = MaterialTheme.colorScheme.surface.copy(alpha = 0.9f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(enabled = scale > 1f, onClick = { scale = (scale - 0.5f).coerceAtLeast(1f); clampOffsets() },
                    modifier = Modifier.semantics { contentDescription = "Уменьшить изображение" }) { Text("−") }
                TextButton(onClick = { scale = 1f; clampOffsets() }, modifier = Modifier.semantics { contentDescription = "Сбросить масштаб" }) { Text("${(scale * 100).toInt()}%") }
                TextButton(enabled = scale < 4f, onClick = { scale = (scale + 0.5f).coerceAtMost(4f); clampOffsets() },
                    modifier = Modifier.semantics { contentDescription = "Увеличить изображение" }) { Text("+") }
            }
        }
    }
}
