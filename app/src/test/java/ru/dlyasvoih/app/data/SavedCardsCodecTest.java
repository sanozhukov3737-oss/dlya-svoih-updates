package ru.dlyasvoih.app.data;

import static org.junit.Assert.*;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Arrays;
import java.util.Collections;

import ru.dlyasvoih.app.data.local.ContinueReading;

/**
 * The plain-text backup codec for favourites and reading progress. The format exists so that a
 * person can keep that list outside the app: Android only carries these tables across a reinstall
 * when the new APK is signed with the same key. The codec avoids org.json precisely so it can run
 * here, on the host.
 */
public class SavedCardsCodecTest {
    private SavedCardsExport sample() {
        return new SavedCardsExport(
            Arrays.asList(new ContinueReading("first-aid-burn", "Термический ожог"),
                          new ContinueReading("eng-pmn-2", "ПМН-2")),
            Collections.singletonList(new ContinueReading("first-aid-burn", "Термический ожог")));
    }

    @Test public void encodeThenDecodeReturnsTheSameLists() {
        SavedCardsExport original = sample();
        String text = SavedCardsCodec.INSTANCE.encode(original, "2026-12-15");
        SavedCardsExport decoded = SavedCardsCodec.INSTANCE.decode(text);
        assertEquals(original, decoded);
        assertEquals(2, decoded.getFavorites().size());
        assertEquals(1, decoded.getReading().size());
        assertEquals("first-aid-burn", decoded.getFavorites().get(0).getCardId());
        assertEquals("Термический ожог", decoded.getFavorites().get(0).getTitle());
    }

    @Test public void headerCarriesTheFormatVersionAndTimestamp() {
        String text = SavedCardsCodec.INSTANCE.encode(sample(), "2026-12-15");
        String first = text.split("\n", 2)[0];
        assertEquals("DLYA_SVOIH_SAVED_CARDS v1", first);
        assertTrue(text.contains("# exportedAt=2026-12-15"));
        // Human-reading hints stay comments and never become entries.
        assertTrue(text.contains("[favorites]"));
        assertTrue(text.contains("[reading]"));
    }

    @Test public void emptyBackupEncodesAndDecodes() {
        SavedCardsExport empty = new SavedCardsExport(Collections.emptyList(), Collections.emptyList());
        SavedCardsExport decoded = SavedCardsCodec.INSTANCE.decode(
            SavedCardsCodec.INSTANCE.encode(empty, "2026-12-15"));
        assertTrue(decoded.getFavorites().isEmpty());
        assertTrue(decoded.getReading().isEmpty());
        assertTrue(decoded.isEmpty());
    }

    @Test public void entryWithoutATitleKeepsItsId() {
        String text = String.join("\n",
            "DLYA_SVOIH_SAVED_CARDS v1",
            "",
            "[favorites]",
            "eng-pmn-2",
            "");
        SavedCardsExport decoded = SavedCardsCodec.INSTANCE.decode(text);
        assertEquals(1, decoded.getFavorites().size());
        assertEquals("eng-pmn-2", decoded.getFavorites().get(0).getCardId());
        assertEquals("eng-pmn-2", decoded.getFavorites().get(0).getTitle());
    }

    @Test public void linesBeforeASectionAndBlankLinesAreIgnored() {
        String text = String.join("\n",
            "DLYA_SVOIH_SAVED_CARDS v1",
            "orphan-card\tБез раздела",
            "[favorites]",
            "  ",
            "eng-ts-50\tTS-50",
            "",
            "[reading]",
            "first-aid-burn\tТермический ожог",
            "");
        SavedCardsExport decoded = SavedCardsCodec.INSTANCE.decode(text);
        // The orphan line sits before any section heading, so it is skipped entirely.
        assertEquals(1, decoded.getFavorites().size());
        assertEquals("eng-ts-50", decoded.getFavorites().get(0).getCardId());
        assertEquals("TS-50", decoded.getFavorites().get(0).getTitle());
        assertEquals(1, decoded.getReading().size());
        assertEquals("first-aid-burn", decoded.getReading().get(0).getCardId());
    }

    @Test public void aForeignFileIsRejected() {
        try {
            SavedCardsCodec.INSTANCE.decode("просто текст");
            fail("файл без заголовка должен быть отклонён");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("не файл резервной копии"));
        }
    }

    @Test public void aFutureFormatVersionIsRejected() {
        try {
            SavedCardsCodec.INSTANCE.decode("DLYA_SVOIH_SAVED_CARDS v2\n[favorites]\n");
            fail("версия из будущего должна быть отклонена");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("Неподдерживаемая версия"));
        }
    }

    @Test public void anEmptyTextIsRejected() {
        try {
            SavedCardsCodec.INSTANCE.decode("");
            fail("пустой текст должен быть отклонён");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("не файл резервной копии"));
        }
    }
}
