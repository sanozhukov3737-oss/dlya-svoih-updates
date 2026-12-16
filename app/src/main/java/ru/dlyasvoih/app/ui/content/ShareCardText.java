package ru.dlyasvoih.app.ui.content;

import java.util.ArrayList;
import java.util.List;

/**
 * Text of a shared card and the labels of its illustrations.
 *
 * Everything here is pure string work over the card's paragraphs, kept in Java so the host tests
 * (`test-common/HostShareTextChecks.java`, run by `tools/test_java_features.py`) can execute the
 * exact production code. The card screen calls these methods instead of carrying its own copies.
 */
public final class ShareCardText {
    private static final String FINDINGS = "При обнаружении";
    private static final String FOOTER =
            "Офлайн-справочник «ДЛЯ СВОИХ». Отправлено без интернета — прямой ссылки на карточку нет.";

    private ShareCardText() {}

    /**
     * Body of the «При обнаружении» section: everything after that heading up to the next heading.
     * This is the one piece of a card most worth carrying into a share — the actual safety
     * instruction rather than identification detail.
     */
    public static String findingsSection(List<String> paragraphs) {
        if (paragraphs == null) return null;
        int start = -1;
        for (int index = 0; index < paragraphs.size(); index++) {
            ReferenceBodyParser.Block block = ReferenceBodyParser.parseBlock(paragraphs.get(index));
            if (block.getKind() == ReferenceBodyParser.Kind.HEADING
                    && block.getText().equalsIgnoreCase(FINDINGS)) {
                start = index;
                break;
            }
        }
        if (start < 0) return null;
        List<String> body = new ArrayList<>();
        for (int index = start + 1; index < paragraphs.size(); index++) {
            ReferenceBodyParser.Block block = ReferenceBodyParser.parseBlock(paragraphs.get(index));
            if (block.getKind() == ReferenceBodyParser.Kind.HEADING) break;
            String text = paragraphs.get(index);
            if (!text.trim().isEmpty()) body.add(text);
        }
        String joined = String.join("\n\n", body).trim();
        return joined.isEmpty() ? null : joined;
    }

    /**
     * Plain text only: the share target may be SMS, a messenger, or a radio operator reading it
     * aloud, none of which can be assumed to render Markdown. No link is included because the app
     * is offline by design and has nothing to link to.
     */
    public static String shareText(String title, String summary, List<String> paragraphs) {
        StringBuilder text = new StringBuilder(title == null ? "" : title);
        if (summary != null && !summary.trim().isEmpty()) text.append("\n\n").append(summary);
        String findings = findingsSection(paragraphs);
        if (findings != null) text.append("\n\n").append(FINDINGS).append(":\n").append(findings);
        text.append("\n\n").append(FOOTER);
        return text.toString();
    }

    /** Short kind label shown above an illustration in the sources block. */
    public static String imageKindLabel(String caption) {
        String text = lower(caption);
        if (text.contains("3d") || text.contains("макет")) return "Учебный макет / реконструкция";
        if (text.contains("иллюстрац") || text.contains("схем") || text.contains("рисунок"))
            return "Техническая иллюстрация";
        if (text.contains("семейн") || text.contains("ориентир")) return "Семейный визуальный ориентир";
        return "Справочная фотография";
    }

    /** Rights line for an illustration, derived from its caption. */
    public static String imageRightsLabel(String caption) {
        String text = lower(caption);
        if (text.contains("public domain")
                || (text.contains("общественн") && text.contains("достояни")))
            return "Права: Public Domain / общественное достояние";
        if (text.contains("cc by-sa 4")) return "Лицензия: CC BY-SA 4.0";
        if (text.contains("cc by 4")) return "Лицензия: CC BY 4.0";
        if (text.contains("cc by-sa 3")) return "Лицензия: CC BY-SA 3.0";
        if (text.contains("cc by 3")) return "Лицензия: CC BY 3.0";
        if (text.contains("предоставлен") && text.contains("пользовател"))
            return "Права: предоставлено пользователем для проекта";
        return "Права: сверяйте условия в указанном источнике";
    }

    /**
     * Level of the source card, spelled out for a reader who has never seen the internal letters.
     * `legacy` is not a fault: it marks a card written before the grading existed.
     */
    public static String sourceGradeLabel(String value) {
        if ("A".equals(value)) return "A — первичный или официальный документ";
        if ("B".equals(value)) return "B — профильный справочник";
        return "архивная редакционная запись, без повторной сверки";
    }

    /**
     * Russian plural form for a count: 1 ссылка, 2 ссылки, 5 ссылок. The screen used to print
     * «3 ссылок и документов · 1 иллюстраций», which reads as a mistake to a Russian speaker.
     */
    public static String plural(long count, String one, String few, String many) {
        long lastTwo = Math.abs(count) % 100;
        long last = lastTwo % 10;
        if (lastTwo >= 11 && lastTwo <= 14) return many;
        if (last == 1) return one;
        if (last >= 2 && last <= 4) return few;
        return many;
    }

    /** Counter line of the sources block: «3 источника · 1 иллюстрация». */
    public static String sourcesSummary(int sources, int images) {
        String links = sources + " " + plural(sources, "источник", "источника", "источников");
        if (images <= 0) return links;
        return links + " · " + images + " "
                + plural(images, "иллюстрация", "иллюстрации", "иллюстраций");
    }

    private static String lower(String value) {
        return value == null ? "" : value.toLowerCase(java.util.Locale.ROOT);
    }
}
