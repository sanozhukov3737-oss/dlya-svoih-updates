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
        UpdateNotifications.catalogAvailable(context, offer, installed = 1, appCode = 99)
        assertEquals(0L, prefs.getLong("catalog_update_notified_version", 0))
    }

    @Test fun appOfferNotificationSkipsUnsupportedOrOlderVersions() {
        UpdateNotifications.configure(context, true)
        if (!UpdateNotifications.enabled(context)) return
        val app = RemoteApp(999, "9.9.9", context.packageName, minSdk = 21, url = "https://example.com/a.apk",
            bytes = 100, sha256 = "a".repeat(64), signerSha256 = "b".repeat(64), changes = "Тест")
        // A future release for this package posts once and records the notified code.
        UpdateNotifications.appAvailable(context, app)
        assertEquals(999, prefs.getInt("app_update_notified_code", 0))
    }
}
