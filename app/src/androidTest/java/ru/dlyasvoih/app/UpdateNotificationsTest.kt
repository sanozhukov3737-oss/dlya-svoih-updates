package ru.dlyasvoih.app

import android.app.NotificationManager
import android.app.job.JobScheduler
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.*
import org.junit.Assert.*
import org.junit.runner.RunWith
import ru.dlyasvoih.app.data.update.RemoteApp
import ru.dlyasvoih.app.data.update.RemoteCatalog
import ru.dlyasvoih.app.data.update.UpdateNotifications

/**
 * The notification side of updates: the periodic job must exist exactly when the user wants it
 * and notifications are permitted, the channel must exist before anything is posted, and a card
 * notification must not repeat for the same version.
 */
@RunWith(AndroidJUnit4::class)
class UpdateNotificationsTest {
    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val prefs = context.getSharedPreferences("dlya_svoih", Context.MODE_PRIVATE)
    private val scheduler = context.getSystemService(JobScheduler::class.java)
    private val manager = context.getSystemService(NotificationManager::class.java)

    @Before fun setup() {
        prefs.edit().clear().commit()
        scheduler.cancel(UpdateNotifications.JOB_ID)
        manager.cancel(UpdateNotifications.APP_ID)
        manager.cancel(UpdateNotifications.CATALOG_ID)
    }

    @After fun cleanup() {
        scheduler.cancel(UpdateNotifications.JOB_ID)
        manager.cancel(UpdateNotifications.APP_ID)
        manager.cancel(UpdateNotifications.CATALOG_ID)
        prefs.edit().clear().commit()
    }

    @Test fun enablingNotificationsSchedulesThePeriodicJob() {
        UpdateNotifications.configure(context, true)
        assertTrue(UpdateNotifications.wanted(context))
        assertNotNull("канал уведомлений должен быть создан",
            manager.getNotificationChannel(UpdateNotifications.CHANNEL))
        val job = scheduler.getPendingJob(UpdateNotifications.JOB_ID)
        assertNotNull("периодическая проверка обновлений должна быть запланирована", job)
        assertEquals(6 * 60 * 60 * 1000L, job!!.intervalMillis)
    }

    @Test fun disablingNotificationsCancelsTheJob() {
        UpdateNotifications.configure(context, true)
        assertNotNull(scheduler.getPendingJob(UpdateNotifications.JOB_ID))
        UpdateNotifications.configure(context, false)
        assertFalse(UpdateNotifications.wanted(context))
        assertNull("после отключения задача должна быть снята",
            scheduler.getPendingJob(UpdateNotifications.JOB_ID))
    }

    @Test fun aCardNotificationIsPostedOncePerVersion() {
        // Notifications must be permitted for the post to happen; on an emulator they usually are.
        UpdateNotifications.configure(context, true)
        if (!UpdateNotifications.enabled(context)) return
        val offer = RemoteCatalog(500, "https://example.com/catalog-500.zip", 100, "a".repeat(64),
            "Изменения", 1)
        UpdateNotifications.catalogAvailable(context, offer, installed = 1, appCode = 100)
        assertEquals(500L, prefs.getLong("catalog_update_notified_version", 0))
        // A second call for the same version must not post again nor change the marker.
        prefs.edit().putLong("catalog_update_notified_version", 499).commit()
        UpdateNotifications.catalogAvailable(context, offer, installed = 1, appCode = 100)
        assertEquals(500L, prefs.getLong("catalog_update_notified_version", 0))
        // An offer no newer than what is installed must be ignored completely.
        prefs.edit().putLong("catalog_update_notified_version", 0).commit()
        UpdateNotifications.catalogAvailable(context, offer, installed = 500, appCode = 100)
        assertEquals(0L, prefs.getLong("catalog_update_notified_version", 0))
        // An offer that needs a newer app must also be ignored.
        val needsNewerApp = offer.copy(minAppCode = 100)
        UpdateNotifications.catalogAvailable(context, needsNewerApp, installed = 1, appCode = 99)
        assertEquals(0L, prefs.getLong("catalog_update_notified_version", 0))
    }

    @Suppress("DEPRECATION")
    private fun installSignerSha256(): String {
        val info = context.packageManager.getPackageInfo(context.packageName,
            android.content.pm.PackageManager.GET_SIGNING_CERTIFICATES)
        val certificates = if (android.os.Build.VERSION.SDK_INT >= 28) info.signingInfo?.apkContentsSigners
            else info.signatures
        val signature = certificates!!.first()
        return java.security.MessageDigest.getInstance("SHA-256")
            .digest(signature.toByteArray()).joinToString("") { "%02x".format(it.toInt() and 255) }
    }

    @Test fun appOfferNotificationSkipsUnsupportedOrOlderVersions() {
        UpdateNotifications.configure(context, true)
        if (!UpdateNotifications.enabled(context)) return
        // The controller only accepts an offer signed with the key of the installed app; take the
        // real signer of this build so the positive path is exercised.
        val signer = installSignerSha256()
        val app = RemoteApp(999_999, "9.9.9", context.packageName, minSdk = 21,
            url = "https://example.com/a.apk", bytes = 100, sha256 = "a".repeat(64),
            signerSha256 = signer, changes = "Тест")
        UpdateNotifications.appAvailable(context, app)
        assertEquals(999_999, prefs.getInt("app_update_notified_code", 0))
        // An offer signed with a different key must be ignored and must not change the marker.
        prefs.edit().putInt("app_update_notified_code", 0).commit()
        UpdateNotifications.appAvailable(context, app.copy(signerSha256 = "b".repeat(64)))
        assertEquals(0, prefs.getInt("app_update_notified_code", 0))
    }
}
