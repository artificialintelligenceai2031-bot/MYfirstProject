package com.pibzu.app

import android.app.Activity
import androidx.compose.runtime.*
import androidx.datastore.preferences.core.*
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first
import java.time.Instant
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.time.LocalDate
import java.time.ZoneId
import javax.inject.Inject

private val selected = stringPreferencesKey("profile")
private val seen = stringSetPreferencesKey("guest_seen")
private val hint = booleanPreferencesKey("welcome")
private val contrast = booleanPreferencesKey("contrast")
private val motion = booleanPreferencesKey("motion")
private val captions = booleanPreferencesKey("captions")
private val economy = booleanPreferencesKey("economy")

fun canWatch(id: String, viewed: Set<String>, limit: Int) = id in viewed || viewed.size < limit
fun safeQuery(q: String) = q.length <= 80 && !Regex("""[@:/]|\d(?:[\s.-]*\d){5}|www\.""", RegexOption.IGNORE_CASE).containsMatchIn(q)
fun linkId(host: String?, scheme: String?, path: List<String>, expectedHost: String): String? =
    path.lastOrNull()?.takeIf { scheme == "https" && expectedHost == host &&
        path.size == 2 && path[0] == "v" && it.matches(Regex("[a-zA-Z0-9_-]{1,128}")) }

@HiltViewModel
class Family @Inject constructor(val repo: Repository) : ViewModel() {
    private val prefs = repo.context.prefs
    private val totals = Mutex()
    // Prevent late playback samples from recreating erased Room rows.
    private val erasedProfiles = mutableSetOf<String>()
    private val usage = (repo.context as Pibzu).usage
    val api = repo.api
    var demoLessons = emptyList<Video>()
        private set
    var config by mutableStateOf(Config())
    var profile by mutableStateOf<Profile?>(null)
        private set
    var parent by mutableStateOf<Parent?>(null)
    var profiles by mutableStateOf(emptyList<Profile>())
    var categories by mutableStateOf(emptyList<Topic>())
    var languages by mutableStateOf(emptyList<Topic>())
    var guestSeen by mutableStateOf(emptySet<String>())
    var showHint by mutableStateOf(false)
    var highContrast by mutableStateOf(false)
    var reduceMotion by mutableStateOf(false)
    var subtitles by mutableStateOf(true)
    var dataSaver by mutableStateOf(false)
    var message by mutableStateOf<String?>(null)
    var ready by mutableStateOf(false)
    var failed by mutableStateOf(false)
    var busy by mutableStateOf(false)
    var breakTime by mutableStateOf(false)
    var changed by mutableIntStateOf(0)
    var saved by mutableStateOf(emptyMap<String,Boolean>())
    var sessionStarted by mutableLongStateOf(0L)
    private var startup: Job? = null

    init { load() }
    fun load() {
        startup?.cancel()
        startup = viewModelScope.launch {
            ready = false
            failed = false
            try {
                val p = prefs.data.first()
                showHint = p[hint] != true
                highContrast = p[contrast] == true
                reduceMotion = p[motion] == true
                subtitles = p[captions] != false
                dataSaver = p[economy] == true
                guestSeen = p[seen].orEmpty()
                if (BuildConfig.PHONE_DEMO) {
                    check(p[selected] == null)
                    demoLessons = withContext(Dispatchers.IO) {
                        repo.context.assets.open("lessons.json").bufferedReader().use {
                            com.google.gson.Gson().fromJson(it, Array<Video>::class.java).toList()
                        }
                    }
                    check(demoLessons.size in 1..config.guest_limit)
                    ready = true
                    return@launch
                }
                config = api.config()
                val active = p[selected]
                if (active != null) {
                    refreshParent()
                    profile = profiles.find { it.id == active }
                    // Never silently weaken an active child's controls if the profile is unavailable.
                    check(profile != null)
                    tick()
                }
                ready = true
                categories = repo.all { api.topics("categories", it) }.filter { it.active }
                languages = repo.all { api.topics("languages", it) }.filter { it.active }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                if (!ready) failed = true else message = "Some topics are unavailable. Please try again."
            }
        }
    }
    fun toggle(name: String, enabled: Boolean) {
        val key = when (name) {
            "contrast" -> contrast.also { highContrast = enabled }
            "motion" -> motion.also { reduceMotion = enabled }
            "captions" -> captions.also { subtitles = enabled }
            "economy" -> economy.also { dataSaver = enabled }
            else -> hint.also { showHint = !enabled }
        }
        viewModelScope.launch { prefs.edit { it[key] = enabled } }
    }
    suspend fun headers() = repo.headers(profile)
    suspend fun adult() = repo.headers(parent = true)
    suspend fun refreshChild(child: Profile) {
        val generation = changed
        val latest = api.profile(adult(), child.id)
        check(latest.id == child.id)
        val elapsed = today(latest)
        val rest = latest.settings.restTime() || elapsed >= latest.settings.daily_minutes * 60
        currentCoroutineContext().ensureActive()
        if (generation != changed || profile != child) return
        if (latest != child) {
            saved = emptyMap()
            profile = latest
        }
        breakTime = rest
    }
    suspend fun refreshParent() {
        val headers = adult()
        val me = api.me(headers)
        profiles = if (me.adult_verified && me.consent) repo.all { api.profiles(headers, it) } else emptyList()
        parent = me
    }
    fun perform(failure: String = "That didn't work. Please try again.", action: suspend () -> Unit) {
        if (busy) return
        viewModelScope.launch {
            busy = true
            try {
                action()
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                message = failure
            } finally { busy = false }
        }
    }
    fun enter(activity: Activity, complete: () -> Unit) = perform("Google sign-in didn't finish. Please ask a parent to try again.") {
        repo.signIn(activity)
        refreshParent()
        sessionStarted = android.os.SystemClock.elapsedRealtime()
        complete()
    }
    suspend fun switch(child: Profile?) {
        prefs.edit { if (child == null) it.remove(selected) else it[selected] = child.id }
        profile = child
        saved = emptyMap()
        breakTime = false
        tick()
        changed++
    }
    suspend fun signOut() {
        repo.auth?.signOut()
        parent = null
        profiles = emptyList()
        switch(null)
    }
    suspend fun remove(id: String) {
        api.delete(adult(), id)
        totals.withLock {
            erasedProfiles.add(id)
            usage.remove(id)
        }
        if (id == profile?.id) switch(null)
        refreshParent()
    }
    suspend fun removeAll() {
        val receipt = api.deleteAccount(adult())
        val ids = receipt.deleted_profile_ids ?: profiles.map { it.id }
        try {
            totals.withLock {
                erasedProfiles.addAll(ids)
                ids.chunked(200).forEach { usage.removeProfiles(it) }
            }
        } finally {
            signOut()
        }
    }
    private fun day(p: Profile) = LocalDate.now(ZoneId.of(p.settings.timezone)).toString()
    suspend fun today(p: Profile) = totals.withLock {
        ((usage.millis(p.id, day(p)) ?: 0L) / 1000).toInt()
    }

    // Finish the last partial interval even when a swipe cancels the movie composition.
    fun recordPlayback(child: Profile, elapsedMs: Long) {
        val end = Instant.now()
        viewModelScope.launch {
            try {
                tick(child, elapsedMs, end)
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                if (profile == child) failed = true
            }
        }
    }

    private suspend fun tick(child: Profile? = profile, elapsedMs: Long = 0, end: Instant = Instant.now()) {
        val p = child ?: return
        val zone = ZoneId.of(p.settings.timezone)
        totals.withLock {
            if (p.id in erasedProfiles) return
            var total = 0L
            for ((date, delta) in viewingDays(end, zone, elapsedMs)) {
                total = (usage.millis(p.id, date) ?: 0L) + delta
                if (delta > 0) usage.save(Usage(p.id, date, total))
            }
            if (profile == p) breakTime = p.settings.restTime() || total >= p.settings.daily_minutes * 60_000L
        }
    }
    suspend fun begin(v: Video): Boolean {
        if (profile != null) {
            tick()
            return !breakTime
        }
        if (!canWatch(v.id, guestSeen, config.guest_limit)) return false
        if (v.id !in guestSeen) {
            guestSeen += v.id
            prefs.edit { it[seen] = guestSeen }
        }
        return true
    }
    fun send(video: Video, path: String, payload: Map<String, Any>, feedback: String) = perform {
        api.post(headers(), "videos/${video.id}/$path", payload)
        if (path == "bookmark") saved = saved + (video.id to (payload["saved"] == true))
        message = feedback
    }
}
