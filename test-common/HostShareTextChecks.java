import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import ru.dlyasvoih.app.ui.content.ShareCardText;

/** Executes the exact production code used by the card screen for sharing and image labels. */
public final class HostShareTextChecks {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<String> withFindings = Arrays.asList(
            "## Описание", "Текст описания.",
            "## При обнаружении", "Не приближайтесь, не трогайте и не перемещайте предмет.",
            "## Примечания", "Служебная сноска.");
        String findings = ShareCardText.findingsSection(withFindings);
        check("Не приближайтесь, не трогайте и не перемещайте предмет.".equals(findings),
            "findingsSection: " + findings);

        // The shared text keeps the safety instruction and leaves the notes behind.
        String shared = ShareCardText.shareText("ПМН-2", "Краткая сводка.", withFindings);
        check(shared.startsWith("ПМН-2\n\nКраткая сводка."), "shareText: " + shared);
        check(shared.contains("При обнаружении:\nНе приближайтесь"), "shareText: " + shared);
        check(!shared.contains("Служебная сноска"), "shareText leaked a note: " + shared);
        check(shared.endsWith("прямой ссылки на карточку нет."), "shareText footer: " + shared);

        // A card without the section still shares the title, summary and offline footer.
        String plain = ShareCardText.shareText("X", "", Arrays.asList("## Описание", "Текст."));
        check(plain.startsWith("X\n\n"), "plain shareText: " + plain);
        check(!plain.contains("При обнаружении"), "plain shareText: " + plain);
        check(ShareCardText.findingsSection(Arrays.asList("## Описание", "Текст.")) == null,
            "findingsSection must be null without the heading");
        check(ShareCardText.findingsSection(Collections.emptyList()) == null,
            "findingsSection must be null for an empty card");
        // An empty section body must not produce an empty bullet in the share.
        check(ShareCardText.findingsSection(Arrays.asList("## При обнаружении", "## Примечания", "x"))
            == null, "empty findings section must be null");

        // Kinds and rights, as the sources block prints them.
        check("Учебный макет / реконструкция".equals(
            ShareCardText.imageKindLabel("ПМН — 3D-модель реконструкция")), "kind 3d");
        check("Техническая иллюстрация".equals(
            ShareCardText.imageKindLabel("Схема с деталями")), "kind scheme");
        check("Семейный визуальный ориентир".equals(
            ShareCardText.imageKindLabel("Семейное семейное фото")), "kind family");
        check("Справочная фотография".equals(
            ShareCardText.imageKindLabel("ПМН-2. «Инж. боеприпасы.pdf», с. 12")), "kind photo");

        check("Лицензия: CC BY-SA 4.0".equals(
            ShareCardText.imageRightsLabel("Фото: CC BY-SA 4.0")), "rights cc by-sa 4");
        check("Лицензия: CC BY-SA 4.0".equals(
            ShareCardText.imageRightsLabel("Фото: CC BY-SA 4.0")), "rights cc by-sa 4");
        check("Лицензия: CC BY 4.0".equals(
            ShareCardText.imageRightsLabel("Фото: CC BY 4.0")), "rights cc by 4");
        check("Лицензия: CC BY-SA 3.0".equals(
            ShareCardText.imageRightsLabel("CC BY-SA 3.0, автор Pedro")), "rights cc by-sa 3");
        check("Лицензия: CC BY 3.0".equals(
            ShareCardText.imageRightsLabel("CC BY 3.0")), "rights cc by 3");
        check("Права: Public Domain / общественное достояние".equals(
            ShareCardText.imageRightsLabel("Армия США; public domain (произведение правительства США)")),
            "rights public domain");
        check("Права: Public Domain / общественное достояние".equals(
            ShareCardText.imageRightsLabel("Общественное достояние")), "rights общественное достояние");
        check("Права: предоставлено пользователем для проекта".equals(
            ShareCardText.imageRightsLabel("Фото предоставлено пользователем")), "rights user");
        check("Права: сверяйте условия в указанном источнике".equals(
            ShareCardText.imageRightsLabel("Отдельная лицензия не установлена")), "rights unknown");

        // Source grades are spelled out rather than left as letters.
        check(ShareCardText.sourceGradeLabel("A").startsWith("A —"), "grade A");
        check(ShareCardText.sourceGradeLabel("B").startsWith("B —"), "grade B");
        check(ShareCardText.sourceGradeLabel("legacy").contains("архивная"), "grade legacy");
        check(ShareCardText.sourceGradeLabel(null).contains("архивная"), "grade null");

        // Plural forms of the sources counter: «3 источника · 1 иллюстрация», not «3 ссылок…».
        check("1 источник".equals(ShareCardText.sourcesSummary(1, 0)), "summary 1/0");
        check("2 источника".equals(ShareCardText.sourcesSummary(2, 0)), "summary 2/0");
        check("5 источников".equals(ShareCardText.sourcesSummary(5, 0)), "summary 5/0");
        check("11 источников".equals(ShareCardText.sourcesSummary(11, 0)), "summary 11/0");
        check("21 источник".equals(ShareCardText.sourcesSummary(21, 0)), "summary 21/0");
        check("3 источника · 1 иллюстрация".equals(ShareCardText.sourcesSummary(3, 1)), "summary 3/1");
        check("1 источник · 2 иллюстрации".equals(ShareCardText.sourcesSummary(1, 2)), "summary 1/2");
        check("10 источников · 5 иллюстраций".equals(ShareCardText.sourcesSummary(10, 5)), "summary 10/5");
        check("12 источников · 22 иллюстрации".equals(ShareCardText.sourcesSummary(12, 22)), "summary 12/22");

        System.out.println("share text checks passed");
    }
}
