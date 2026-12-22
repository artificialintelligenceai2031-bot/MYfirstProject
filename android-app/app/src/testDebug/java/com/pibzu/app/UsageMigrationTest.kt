package com.pibzu.app

import android.content.Context
import androidx.room.Room
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], application = android.app.Application::class)
class UsageMigrationTest {
    @Test fun deletingOneFamilyPreservesOtherScreenTimeLimits() {
        val db = Room.inMemoryDatabaseBuilder(RuntimeEnvironment.getApplication(), LocalDb::class.java).build()
        try {
            runBlocking {
                val dao = db.usage()
                for (id in listOf("a", "b", "other")) {
                    dao.save(Usage(id, "2026-03-01", 12000))
                    dao.save(Usage(id, "2026-03-02", 34000))
                }
                dao.removeProfiles(listOf("a", "b"))
                assertEquals(null, dao.millis("a", "2026-03-01"))
                assertEquals(null, dao.millis("b", "2026-03-02"))
                assertEquals(34000L, dao.millis("other", "2026-03-02"))
            }
        } finally {
            db.close()
        }
    }

    @Test fun existingTotalsSurviveUpgradeAndAcceptPartialSeconds() {
        val context = RuntimeEnvironment.getApplication()
        val name = "upgrade.db"
        context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null).use {
            it.execSQL("CREATE TABLE Usage (profile TEXT NOT NULL, day TEXT NOT NULL, seconds INTEGER NOT NULL, PRIMARY KEY(profile, day))")
            it.execSQL("INSERT INTO Usage VALUES ('a','2026-03-01',59), ('b','2026-03-01',4)")
            it.version = 1
        }
        val db = Room.databaseBuilder(context, LocalDb::class.java, name)
            .addMigrations(usageMigration).build()
        try {
            runBlocking {
                val dao = db.usage()
                val day = "2026-03-01"
                val previous = checkNotNull(dao.millis("a", day))
                assertEquals(59000L, previous)
                dao.save(Usage("a", day, previous + 315))
                assertEquals(59315L, dao.millis("a", day))
                assertEquals(4000L, dao.millis("b", day))
            }
        } finally {
            db.close()
        }
    }
}
