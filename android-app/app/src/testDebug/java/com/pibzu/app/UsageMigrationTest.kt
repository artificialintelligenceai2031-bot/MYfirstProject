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
