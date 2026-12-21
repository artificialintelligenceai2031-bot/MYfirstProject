@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.pibzu.app

import android.content.Intent
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.pager.*
import androidx.compose.foundation.shape.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.*
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.withResumed
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.media3.common.*
import androidx.media3.datasource.okhttp.OkHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.PlayerView
import coil.*
import coil.compose.AsyncImage
import coil.request.*
import kotlinx.coroutines.*
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import java.io.IOException

// Apply credentials per request, including HLS child playlists, never across origins.
fun mediaClient(headers: HeadersMap): OkHttpClient {
    val origin = BuildConfig.API.toHttpUrl()
    return OkHttpClient.Builder().followRedirects(false).addInterceptor { chain ->
        val source = chain.request()
        val url = source.url
        val internal = url.scheme == origin.scheme && url.host == origin.host && url.port == origin.port
        if (!internal && !url.isHttps) throw IOException("Unsafe media URL")
        val request = source.newBuilder()
        if (internal) headers.forEach { (name, value) -> request.header(name,value) }
        chain.proceed(request.build())
    }.build()
}

@Composable
fun Artwork(vm: Family, video: Video, modifier: Modifier) {
    val context = LocalContext.current
    val loader by produceState<ImageLoader?>(null,vm.profile) {
        try {
            val imageLoader = ImageLoader.Builder(context).okHttpClient(mediaClient(vm.headers())).build()
            value = imageLoader
            awaitDispose { imageLoader.shutdown() }
        } catch (e: CancellationException) { throw e } catch (_: Exception) { value = null }
    }
    loader?.let {
        val request = remember(video.thumbnail_url) {
            ImageRequest.Builder(context).data(video.thumbnail_url).diskCachePolicy(CachePolicy.DISABLED)
                .error(R.drawable.pibu).fallback(R.drawable.pibu).build()
        }
        AsyncImage(request, null, it, modifier, contentScale = ContentScale.Crop)
    }
}

internal fun shouldStartClip(previous: Int?, settled: Int) =
    previous != settled

@Composable
fun Feed(vm: Family, requested: String?, go: (String) -> Unit, consume: () -> Unit) {
    val initial = remember { requested }
    val clips = remember { mutableStateListOf<Video>() }
    var offset by remember { mutableIntStateOf(0) }
    var more by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf(false) }
    var retry by remember { mutableIntStateOf(0) }
    val pager = rememberPagerState { clips.size }
    val page = pager.settledPage
    val muted = remember { mutableStateOf(false) }
    var previous by remember { mutableStateOf<Int?>(null) }
    // A fresh feed has no previous page. Start on entry and after each settled swipe.
    val automatic = remember(page) { shouldStartClip(previous, page) }
    SideEffect { previous = page }
    val nearEnd = clips.size - page < 4
    LaunchedEffect(nearEnd,retry,offset) {
        if (!nearEnd || !more || error) return@LaunchedEffect
        try {
            if (BuildConfig.PHONE_DEMO) {
                clips.addAll(vm.demoLessons)
                more = false
                return@LaunchedEffect
            }
            val headers = vm.headers()
            if (offset == 0 && initial != null && clips.isEmpty()) {
                consume()
                try { clips += vm.api.video(headers, initial) }
                catch (_: retrofit2.HttpException) { vm.message = "This video is taking a break." }
            }
            val filters = if (vm.profile == null) mapOf("language" to "en") else emptyMap()
            val batch = vm.api.list(headers,"feed",filters,offset)
            clips.addAll(batch.items.filterNot { v -> clips.any { it.id == v.id } })
            offset += batch.items.size
            more = batch.items.isNotEmpty() && offset < batch.total
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { error = true }
    }
    LaunchedEffect(page, pager.isScrollInProgress) {
        if (pager.isScrollInProgress) return@LaunchedEffect
        if (page > 0 && vm.showHint) vm.toggle("hint",true)
    }
    val active = clips.getOrNull(page)
    when {
        active == null && error -> Landing(stringResource(R.string.offline)) {
            Action("Try Again") { error = false; retry++ }
        }
        active == null && !more -> Landing("New videos are on the way!", "Let's find another topic.") {
            Action("Explore") { go("explore") }
            TextButton(onClick = { vm.load() }) { Text("Refresh") }
        }
        active == null -> Landing(stringResource(R.string.loading))
        else -> Column(Modifier.fillMaxSize()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                Brand(88)
                Text(active.category, Modifier.weight(1f,false).clip(CircleShape).background(
                    when (vm.config.theme) { "sunset" -> Rose; "mint" -> Mint; else -> Sky }
                ).padding(horizontal = 15.dp, vertical = 7.dp), color = Navy, maxLines = 1,
                    style = MaterialTheme.typography.labelMedium, overflow = TextOverflow.Ellipsis)
                if (BuildConfig.PHONE_DEMO) Text("Offline demo", color = Teal, style = MaterialTheme.typography.labelMedium)
                else IconButton(onClick = { go("search") }) { Icon(Icons.Rounded.Search,"Search",Modifier.size(30.dp)) }
            }
            VerticalPager(pager, Modifier.weight(1f).fillMaxWidth().padding(horizontal = 10.dp),
                pageSpacing = 16.dp, key = { clips[it].id }) { index ->
                val clip = clips[index]
                Box(Modifier.fillMaxSize().clip(Round).background(Navy)) {
                    if (index == page) {
                        if (vm.profile == null && !canWatch(clip.id, vm.guestSeen, vm.config.guest_limit)) {
                            LaunchedEffect(clip.id) { go("login") }
                        } else Movie(vm, clip, go, automatic, muted)
                    } else Artwork(vm,clip,Modifier.fillMaxSize())
                }
            }
            if (vm.showHint) {
                Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.KeyboardDoubleArrowUp,null,tint = Teal)
                    Text(stringResource(R.string.swipe),Modifier.weight(1f),style = MaterialTheme.typography.labelMedium)
                    IconButton(onClick = { vm.toggle("hint",true) }) { Icon(Icons.Rounded.Close,"Got it") }
                }
            }
            Row(Modifier.padding(horizontal = 10.dp,vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f).padding(end = 8.dp)) {
                    Text(active.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Text(listOfNotNull("AI Animation",active.creator_name).joinToString(" • "),
                        style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                if (!BuildConfig.PHONE_DEMO && page == clips.lastIndex) when {
                    error -> Action("Retry") { error = false; retry++ }
                    more -> CircularProgressIndicator()
                    else -> Action("Explore") { go("explore") }
                }
            }
        }
    }
}

// Own one player for the settled clip. A pending load must respect panels opened
// before the player existed, and disposal must complete before a replacement plays.
@Composable
internal fun PlaybackSession(
    clipId: String,
    request: Int,
    blocked: Boolean,
    open: suspend () -> Player?,
    attach: (Player) -> Unit,
    detach: () -> Unit,
    failed: () -> Unit
) {
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val panelOpen by rememberUpdatedState(blocked)
    var active by remember(clipId, request) { mutableStateOf<Player?>(null) }
    fun close() {
        val old = active ?: return
        active = null
        detach()
        old.release()
    }
    DisposableEffect(clipId, request) { onDispose { close() } }
    LifecycleEventEffect(Lifecycle.Event.ON_PAUSE) { active?.pause() }
    LaunchedEffect(blocked) { if (blocked) active?.pause() }
    LaunchedEffect(clipId, request) {
        if (request == 0) return@LaunchedEffect
        try {
            val player = open() ?: return@LaunchedEffect
            if (!isActive) {
                player.release()
                return@LaunchedEffect
            }
            active = player
            player.repeatMode = Player.REPEAT_MODE_ONE
            attach(player)
            player.prepare()
            lifecycle.withResumed { if (!panelOpen && active === player) player.play() }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            close()
            failed()
        }
    }
}

internal fun Player.applyViewingPreferences(captions: Boolean, saver: Boolean, quality: Int) {
    val ceiling = if (saver) minOf(480, quality) else quality
    trackSelectionParameters = trackSelectionParameters.buildUpon()
        .setTrackTypeDisabled(C.TRACK_TYPE_TEXT, !captions)
        .setMaxVideoSize(ceiling, ceiling * 16 / 9).build()
}

internal fun Player.loadLesson(clip: Video, resumeMs: Long) {
    val item = MediaItem.Builder().setUri(clip.hls_url ?: clip.video_url)
    clip.subtitle_url?.let {
        item.setSubtitleConfigurations(listOf(MediaItem.SubtitleConfiguration.Builder(android.net.Uri.parse(it))
            .setMimeType(MimeTypes.TEXT_VTT).setLanguage(clip.language)
            .setSelectionFlags(C.SELECTION_FLAG_DEFAULT).build()))
    }
    val start = if (resumeMs > 0 && resumeMs < clip.duration_seconds * 1000) resumeMs else 0L
    setMediaItem(item.build(), start)
}

@Composable
fun Movie(vm: Family, clip: Video, go: (String) -> Unit, automatic: Boolean, muteState: MutableState<Boolean>) {
    val ctx = LocalContext.current
    val profile = vm.profile
    var player by remember { mutableStateOf<Player?>(null) }
    var playing by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var buffering by remember { mutableStateOf(false) }
    var resumeMs by remember(clip.id, profile?.id) { mutableLongStateOf(0L) }
    var position by remember { mutableFloatStateOf(0f) }
    var muted by muteState
    var panel by remember { mutableStateOf("") }
    var request by remember { mutableIntStateOf(if (automatic) 1 else 0) }
    val bookmarked = vm.saved[clip.id] ?: clip.saved
    val clock = remember { PlaybackClock() }
    fun sample(active: Boolean, periodic: Boolean = false) {
        if (profile == null) return
        val elapsed = clock.sample(active, android.os.SystemClock.elapsedRealtime())
        if (elapsed > 0 || periodic) vm.recordPlayback(profile, elapsed)
    }
    PlaybackSession(clip.id, request, panel.isNotEmpty(),
        open = {
            buffering = true
            if (!vm.begin(clip)) {
                buffering = false
                if (!vm.breakTime) go("login")
                null
            } else {
                val source = if (BuildConfig.PHONE_DEMO) androidx.media3.datasource.DefaultDataSource.Factory(ctx)
                    else OkHttpDataSource.Factory(mediaClient(vm.headers()))
                ExoPlayer.Builder(ctx).setMediaSourceFactory(DefaultMediaSourceFactory(source).setLoadErrorHandlingPolicy(MediaRetry())).build().apply {
                    setAudioAttributes(AudioAttributes.DEFAULT,true)
                    setHandleAudioBecomingNoisy(true)
                }
            }
        },
        attach = { exo ->
            player = exo
            exo.applyViewingPreferences(vm.subtitles, vm.dataSaver, vm.config.video_quality)
            exo.volume = if (muted) 0f else 1f
            exo.addListener(object: Player.Listener {
                override fun onIsPlayingChanged(isPlaying: Boolean) {
                    if (player !== exo) return
                    sample(isPlaying)
                    playing = isPlaying
                }
                override fun onPlayerError(error: PlaybackException) {
                    if (player !== exo) return
                    resumeMs = exo.currentPosition
                    failed = true
                    buffering = false
                }
                override fun onPlaybackStateChanged(state: Int) {
                    if (player === exo) buffering = state == Player.STATE_BUFFERING
                }
            })
            exo.loadLesson(clip, resumeMs)
        },
        detach = {
            sample(false)
            player = null
            playing = false
        },
        failed = { failed = true; buffering = false }
    )
    LaunchedEffect(player, vm.subtitles, vm.dataSaver, vm.config.video_quality) {
        player?.applyViewingPreferences(vm.subtitles, vm.dataSaver, vm.config.video_quality)
    }
    LaunchedEffect(player) {
        while (isActive && player != null) {
            delay(1000)
            val p = player ?: break
            position = (p.currentPosition.toFloat()/p.duration.coerceAtLeast(1L)).coerceIn(0f,1f)
            sample(p.isPlaying, periodic = true)
        }
    }
    val toggle: () -> Unit = {
        val exo = player
        when {
            exo == null || failed -> { failed = false; request++ }
            playing -> exo.pause()
            else -> exo.play()
        }
    }
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        if (player != null) {
            AndroidView(factory = { PlayerView(it).apply { useController = false; keepScreenOn = true } },
                update = { it.player = player },modifier = Modifier.fillMaxSize())
        } else Artwork(vm,clip,Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().clickable(onClickLabel = if (playing) "Pause" else "Play",onClick = toggle))
        when {
            failed -> Surface(shape = Round, modifier = Modifier.padding(24.dp)) {
                Column(Modifier.verticalScroll(rememberScrollState()).padding(20.dp),
                    Arrangement.spacedBy(10.dp), Alignment.CenterHorizontally) {
                    Text(stringResource(R.string.unavailable), style = MaterialTheme.typography.titleMedium)
                    Action("Try Again",Icons.Rounded.Replay,click = toggle)
                    TextButton(onClick = { (ctx as? android.app.Activity)?.moveTaskToBack(true) }) { Text("Take a Break") }
                }
            }
            buffering -> CircularProgressIndicator(color = Sun)
            !playing -> FilledIconButton(onClick = toggle,modifier = Modifier.size(if (profile?.little == true) 86.dp else 70.dp),
                colors = IconButtonDefaults.filledIconButtonColors(containerColor = Sun,contentColor = Navy)) {
                Icon(Icons.Rounded.PlayArrow,"Play",Modifier.size(46.dp))
            }
        }
        if (!failed) {
            Row(Modifier.align(Alignment.TopStart).padding(8.dp)) {
                Floating(if (muted) Icons.AutoMirrored.Rounded.VolumeOff else Icons.AutoMirrored.Rounded.VolumeUp,if (muted) "Unmute" else "Mute") {
                    muted = !muted
                    player?.volume = if (muted) 0f else 1f
                }
                if (clip.subtitle_url != null || player?.currentTracks?.containsType(C.TRACK_TYPE_TEXT) == true) {
                    Floating(Icons.Rounded.ClosedCaption,"Toggle subtitles",vm.subtitles) { vm.toggle("captions",!vm.subtitles) }
                }
            }
            Column(Modifier.align(Alignment.CenterEnd).padding(8.dp), Arrangement.spacedBy(8.dp)) {
                if (profile != null && !profile.little) Floating(Icons.Rounded.Favorite,"Like") {
                    vm.send(clip,"react",mapOf("reaction" to "Loved It!"),"Loved it!")
                }
                if (!BuildConfig.PHONE_DEMO) Floating(if (bookmarked) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder,
                    if (bookmarked) "Remove from Saved" else "Save",bookmarked) {
                    if (profile == null) go("login")
                    else vm.send(clip,"bookmark",mapOf("saved" to !bookmarked),if (bookmarked) "Removed" else "Saved!")
                }
                if (clip.quiz != null) Floating(Icons.Rounded.School,"Fun Quiz") { player?.pause(); panel = "Quiz" }
                if (!BuildConfig.PHONE_DEMO) Floating(Icons.Rounded.MoreHoriz,"More") { player?.pause(); panel = "More" }
            }
        }
        LinearProgressIndicator(progress = { position }, modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth(),
            color = Sun,trackColor = Color.White.copy(.25f))
    }
    if (panel.isNotEmpty()) MoviePanel(vm,clip,panel) { panel = it }
}

@Composable
fun Floating(icon: ImageVector, name: String, selected: Boolean = false, click: () -> Unit) {
    IconButton(onClick = click,modifier = Modifier.size(48.dp).background(Navy.copy(.81f),CircleShape)) {
        Icon(icon,name,Modifier.size(26.dp),tint = if (selected) Sun else Color.White)
    }
}
