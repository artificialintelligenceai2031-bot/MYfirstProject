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
    var reported by mutableStateOf(emptySet<String>())
        private set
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
                    categories = demoLessons.map { it.category }.distinct().map { Topic(it,it) }
                    languages = listOf(Topic("en","English"))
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
    private fun sourceKey(id: String) = stringPreferencesKey("time_source_$id")
    private data class Checkpoint(val local: ScreenTime, val otherMs: Long, val breakRequired: Boolean)
    private val shared = mutableMapOf<String, Checkpoint>()
    private fun otherMillis(id: String, date: String) = shared[id]?.takeIf { it.local.day == date }?.otherMs ?: 0L

    private suspend fun sample(child: Profile) = totals.withLock {
        check(child.id !in erasedProfiles)
        val date = day(child)
        val key = sourceKey(child.id)
        val stored = prefs.data.first()[key]
        val source = if (stored != null && stored.startsWith("$date/")) stored.substringAfter('/')
        else java.util.UUID.randomUUID().toString().replace("-", "").also { value ->
            prefs.edit { it[key] = "$date/$value" }
        }
        ScreenTime(date, source, usage.millis(child.id, date) ?: 0L)
    }

    // Never use the final response to authorize playback or change the active profile.
    fun finishViewing(child: Profile) {
        val generation = changed
        viewModelScope.launch {
            // Let player disposal enqueue its last fractional sample before taking the lock.
            yield()
            try {
                withTimeoutOrNull(8_000) {
                    val previous = shared[child.id]?.local ?: return@withTimeoutOrNull
                    if (generation != changed || profile != child) return@withTimeoutOrNull
                    val report = sample(child)
                    if (report.elapsed_ms == 0L || report == previous) return@withTimeoutOrNull
                    val headers = adult()
                    if (generation == changed && profile == child && child.id !in erasedProfiles) {
                        api.syncTime(headers, child.id, report)
                    }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                // The next verified session sends the cumulative total again.
            }
        }
    }

    suspend fun refreshChild(child: Profile) {
        val generation = changed
        val headers = adult()
        var report = sample(child)
        var result = api.syncTime(headers, child.id, report)
        check(result.profile.id == child.id)
        if (result.other_ms == null && result.profile.settings.timezone != child.settings.timezone) {
            report = sample(result.profile)
            result = api.syncTime(headers, child.id, report)
        }
        val latest = result.profile
        val other = checkNotNull(result.other_ms)
        val acknowledged = result.own_ms ?: report.elapsed_ms
        check(acknowledged in report.elapsed_ms..90_000_000L && result.day == report.day)
        check(latest.id == child.id && result.day == day(latest) && other >= 0)
        val rest = totals.withLock {
            if (generation != changed || profile != child || child.id in erasedProfiles) return
            // A restored Room database can lag the server. Keep newer playback recorded in flight.
            val stored = usage.millis(child.id, result.day) ?: 0L
            val local = maxOf(stored, acknowledged)
            if (local > stored) usage.save(Usage(child.id, result.day, local))
            currentCoroutineContext().ensureActive()
            if (generation != changed || profile != child) return
            shared[child.id] = Checkpoint(report.copy(elapsed_ms = acknowledged), other, result.break_required)
            result.break_required || latest.settings.restTime() || local + other >= latest.settings.daily_minutes * 60_000L
        }
        if (latest != child) {
            saved = emptyMap()
            profile = latest
        }
        breakTime = rest
    }
    suspend fun refreshParent() {
        val headers = adult()
        val me = api.me(headers)
        profiles = if (me.canConsent && me.consent) repo.all { api.profiles(headers, it) } else emptyList()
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
    fun enter(activity: Activity, complete: () -> Unit) = perform(
        if (AccountMode.usb) "Check the USB connection and test server, then retry."
        else "Google sign-in didn't finish. Please ask a parent to try again.") {
        repo.signIn(activity)
        refreshParent()
        sessionStarted = android.os.SystemClock.elapsedRealtime()
        complete()
    }
    suspend fun switch(child: Profile?) {
        prefs.edit { if (child == null) it.remove(selected) else it[selected] = child.id }
        profile = child
        saved = emptyMap()
        reported = emptySet()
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
            shared.remove(id)
            prefs.edit { it.remove(sourceKey(id)) }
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
                ids.forEach { shared.remove(it) }
                prefs.edit { values -> ids.forEach { values.remove(sourceKey(it)) } }
                ids.chunked(200).forEach { usage.removeProfiles(it) }
            }
        } finally {
            signOut()
        }
    }
    private fun day(p: Profile) = LocalDate.now(ZoneId.of(p.settings.timezone)).toString()
    suspend fun today(p: Profile) = totals.withLock {
        val date = day(p)
        (((usage.millis(p.id, date) ?: 0L) + otherMillis(p.id, date)) / 1000).toInt()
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
            if (profile == p) {
                breakTime = shared[p.id]?.breakRequired == true || p.settings.restTime() ||
                    total + otherMillis(p.id, day(p)) >= p.settings.daily_minutes * 60_000L
            }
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
        val endpoint = "videos/${video.id}/$path"
        if (path == "report") {
            val generation = changed
            val identity = headers()
            deliverReport(identity) { account ->
                if (generation != changed) throw CancellationException()
                api.post(account, endpoint, payload)
            }
            if (generation != changed) return@perform
            if (payload["urgent"] == true) reported = reported + video.id
        } else api.post(headers(), endpoint, payload)
        if (path == "bookmark") saved = saved + (video.id to (payload["saved"] == true))
        message = feedback
    }
}

// Preserve the same identity and request ID if the response was lost after the
// server accepted the report. Do not retry permission or validation failures.
internal suspend fun deliverReport(identity: HeadersMap, post: suspend (HeadersMap) -> Unit) {
    val headers = identity + ("Idempotency-Key" to java.util.UUID.randomUUID().toString())
    try {
        post(headers)
        return
    } catch (error: retrofit2.HttpException) {
        if (error.code() !in setOf(408, 500, 502, 503, 504)) throw error
    } catch (_: java.io.IOException) {
        currentCoroutineContext().ensureActive()
    }
    delay(300)
    post(headers)
}
