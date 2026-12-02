"""Local release invariants: versions, packaged database, navigation features.

Version expectations are read from app/build.gradle.kts so this file does not
need editing on every release."""

from pathlib import Path
import json
import re
import sqlite3
import unittest


ROOT = Path(__file__).resolve().parents[1]
GRADLE = ROOT / "app/build.gradle.kts"


def gradle_version():
    text = GRADLE.read_text(encoding="utf-8")
    return (re.search(r'versionName = "([^"]+)"', text).group(1),
            int(re.search(r'versionCode = (\d+)', text).group(1)))


class ReleaseV043Test(unittest.TestCase):
    def test_version_and_build_scripts(self):
        version_name, version_code = gradle_version()
        self.assertRegex(version_name, r"^\d+\.\d+\.\d+$")
        self.assertGreater(version_code, 0)
        bata = (ROOT / "MAKE_APK.bat").read_text(encoding="utf-8")
        self.assertIn("DLYA_SVOIH_v", bata)
        self.assertIn("-debug.apk", bata)

    def test_only_production_database_is_packaged(self):
        database = ROOT / "app/src/main/assets/database"
        self.assertEqual(["guide-v29.db"], sorted(path.name for path in database.glob("*.db")))
        writer_version = int.from_bytes((database / "guide-v29.db").read_bytes()[96:100], "big")
        self.assertLessEqual(writer_version, 3045001)
        with sqlite3.connect(database / "guide-v29.db") as db:
            self.assertEqual(("ok",), db.execute("PRAGMA integrity_check").fetchone())
            self.assertEqual([], db.execute("PRAGMA foreign_key_check").fetchall())

    def test_catalog_and_database_are_synchronized(self):
        catalog = json.loads((ROOT / "content/catalog.json").read_text(encoding="utf-8"))
        with sqlite3.connect(ROOT / "app/src/main/assets/database/guide-v29.db") as db:
            self.assertEqual(len(catalog["cards"]), db.execute("SELECT COUNT(*) FROM cards").fetchone()[0])
            self.assertEqual(sum(len(card["images"]) for card in catalog["cards"]),
                db.execute("SELECT COUNT(*) FROM images").fetchone()[0])
            self.assertEqual(str(catalog["contentVersion"]),
                db.execute("SELECT value FROM metadata WHERE key='content_version'").fetchone()[0])

    def test_android_compatible_database_validation_is_used(self):
        updater = (ROOT / "app/src/main/java/ru/dlyasvoih/app/data/update/ContentUpdater.kt").read_text(encoding="utf-8")
        self.assertIn('output.fd.sync()', updater)
        self.assertNotIn('rawQuery("PRAGMA integrity_check"', updater)
        self.assertNotIn('rawQuery("PRAGMA quick_check', updater)
        self.assertIn('SELECT * FROM cards', updater)

    def test_requested_navigation_features_are_present(self):
        query = (ROOT / "app/src/main/java/ru/dlyasvoih/app/data/SearchQuery.kt").read_text(encoding="utf-8")
        navigation = (ROOT / "app/src/main/java/ru/dlyasvoih/app/DlyaSvoihApp.kt").read_text(encoding="utf-8")
        detail = (ROOT / "app/src/main/java/ru/dlyasvoih/app/ui/screens/DetailScreen.kt").read_text(encoding="utf-8")
        for marker in ("WITH_PHOTO", "WITHOUT_PHOTO", "CatalogStatus.VERIFIED", "JOIN reading history"):
            self.assertIn(marker, query)
        self.assertIn('HISTORY("history_tab", "Недавние"', navigation)
        comparison = (ROOT / "app/src/main/java/ru/dlyasvoih/app/ui/screens/ComparisonSheet.kt").read_text(encoding="utf-8")
        self.assertIn("ComparisonContent", comparison)
        self.assertIn("imageRightsLabel", detail)

    def test_android_test_card_count_matches_the_catalog(self):
        """PackagedDatabaseTest asserts exact row counts; they drifted for many releases."""
        source = (ROOT / "app/src/androidTest/java/ru/dlyasvoih/app/PackagedDatabaseTest.kt").read_text(encoding="utf-8")
        catalog = json.loads((ROOT / "content/catalog.json").read_text(encoding="utf-8"))
        checks = [
            (r"assertEquals\((\d+)L, cursor\.getLong\(0\)\)", len(catalog["cards"]), "cards"),
            (r"assertEquals\((\d+), db\.guideDao\(\)\.countries\(\)\.first\(\)\.size\)",
             len(catalog["countries"]), "countries"),
        ]
        for pattern, expected, label in checks:
            found = re.search(pattern, source)
            self.assertIsNotNone(found, f"{label} assertion not found in PackagedDatabaseTest")
            self.assertEqual(int(found.group(1)), expected,
                             f"PackagedDatabaseTest expects a stale {label} count")

    def test_release_request_matches_the_build(self):
        """build-apk.yml reads content/releases/app-<versionName>.json before publishing.

        The request describes the catalog bundled with that app release, so a later
        catalog-only update legitimately moves content/catalog.json past it: the request may
        name an older catalog, but never a newer one, and when it names the current catalog
        its card and image counts must agree with it.
        """
        version_name, version_code = gradle_version()
        request_path = ROOT / f"content/releases/app-{version_name}.json"
        self.assertTrue(request_path.is_file(),
                        f"missing release request: {request_path.name}")
        request = json.loads(request_path.read_text(encoding="utf-8"))
        self.assertEqual(version_name, request["versionName"])
        self.assertEqual(version_code, request["versionCode"])
        catalog = json.loads((ROOT / "content/catalog.json").read_text(encoding="utf-8"))
        self.assertLessEqual(request["contentVersion"], catalog["contentVersion"],
                             "release request names a catalog newer than the sources")
        if request["contentVersion"] == catalog["contentVersion"]:
            self.assertEqual(len(catalog["cards"]), request["cards"])
            self.assertEqual(sum(len(card["images"]) for card in catalog["cards"]),
                             request["images"])
        self.assertTrue(request["changes"].strip())
        self.assertLessEqual(request["minAppCode"], version_code)

    def test_no_emergency_call_feature_was_added(self):
        manifest = (ROOT / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertNotIn("CALL_PHONE", manifest)
        sources = "\n".join(path.read_text(encoding="utf-8") for path in
            (ROOT / "app/src/main/java").rglob("*.kt"))
        self.assertNotIn("ACTION_CALL", sources)


if __name__ == "__main__":
    unittest.main()
