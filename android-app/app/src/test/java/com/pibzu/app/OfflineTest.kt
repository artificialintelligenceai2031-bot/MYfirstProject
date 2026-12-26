package com.pibzu.app

import org.junit.Assert.*
import org.junit.Test

class OfflineTest {
    private val lessons = listOf("Moon","Whale","Rainbow","Bee","Balloons").map { name ->
        Video(name,name,null,if (name == "Whale") "Animals" else "Science",
            "file:///android_asset/$name.mp4",null,null,null,20.0,"demo","Pibzu","en",null,null,null,false)
    }

    @Test fun selectedLessonPlaysFirstAndKeepsEverySwipe() {
        for (lesson in lessons) {
            val feed = offlineFeed(lessons,lesson.id)
            assertEquals(lesson,feed.first())
            assertEquals(5,feed.size)
            assertEquals(lessons.toSet(),feed.toSet())
        }
        assertEquals(lessons,offlineFeed(lessons,"unknown"))
    }

    @Test fun offlineSearchAndSessionBookmarks() {
        assertEquals(5,offlinePage(lessons, emptyMap(),null).total)
        val filters = mapOf("q" to " WhALe ", "category" to "Animals")
        assertEquals("Whale",offlinePage(lessons,filters,null).items.single().id)
        assertEquals(0,offlinePage(lessons,filters + ("language" to "fr"),null).total)
        assertEquals(0,offlinePage(lessons,filters,emptyMap()).total)
        assertEquals(1,offlinePage(lessons,filters,mapOf("Whale" to true)).total)
        assertEquals(0,offlinePage(lessons,filters,mapOf("Whale" to false)).total)
    }
}
