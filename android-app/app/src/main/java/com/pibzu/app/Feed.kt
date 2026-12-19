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

internal fun shouldStartClip(previous: Int, settled: Int, buttonTarget: Int?) =
    previous != settled && settled != buttonTarget

@Composable
fun Feed(vm: Family, requested: String?, go: (String) -> Unit, consume: () -> Unit) {
    val initial = remember { requested }
    val clips = remember { mutableStateListOf<Video>() }
    var offset by remember { mutableIntStateOf(0) }
    var more by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf(false) }
    var retry by remember { mutableIntStateOf(0) }
    val pager = rememberPagerState { clips.size }
    val scope = rememberCoroutineScope()
    val page = pager.settledPage
    val muted = remember { mutableStateOf(false) }
    var previous by remember { mutableIntStateOf(page) }
    var buttonTarget by remember { mutableStateOf<Int?>(null) }
    // Capture intent before the pager composes the newly settled movie.
    val automatic = remember(page) { shouldStartClip(previous, page, buttonTarget) }
    SideEffect { previous = page }
    val nearEnd = clips.size - page < 4
    LaunchedEffect(nearEnd,retry,offset) {
        if (!nearEnd || !more || error) return@LaunchedEffect
        try {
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
    val move: (Int,Boolean) -> Unit = { delta, play ->
        buttonTarget = if (play) null else page + delta
        if (vm.showHint) vm.toggle("hint",true)
        scope.launch {
            if (vm.reduceMotion) pager.scrollToPage(page+delta)
            else pager.animateScrollToPage(page+delta)
        }
    }
    LaunchedEffect(page, pager.isScrollInProgress) {
        if (pager.isScrollInProgress) return@LaunchedEffect
        buttonTarget = null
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
                IconButton(onClick = { go("search") }) { Icon(Icons.Rounded.Search,"Search",Modifier.size(30.dp)) }
            }
            VerticalPager(pager, Modifier.weight(1f).fillMaxWidth().padding(horizontal = 10.dp),
                pageSpacing = 16.dp, key = { clips[it].id }) { index ->
                val clip = clips[index]
                val hasNext = page < clips.lastIndex
                Box(Modifier.fillMaxSize().clip(Round).background(Navy)) {
                    if (index == page) {
                        if (vm.profile == null && !canWatch(clip.id, vm.guestSeen, vm.config.guest_limit)) {
                            LaunchedEffect(clip.id) { go("login") }
                        } else Movie(vm, clip, go, automatic, hasNext, muted) { auto ->
                            if (hasNext) move(1,auto) else go("explore")
                        }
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
                IconButton(onClick = { move(-1,false) }, enabled = page > 0) {
                    Icon(Icons.Rounded.KeyboardArrowUp,"Previous",Modifier.size(30.dp))
                }
                Column(Modifier.weight(1f).padding(end = 8.dp)) {
                    Text(active.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Text(listOfNotNull("AI Animation",active.creator_name).joinToString(" • "),
                        style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                when {
                    page < clips.lastIndex -> Action("Next",Icons.Rounded.KeyboardArrowDown) { move(1,false) }
                    error -> Action("Retry") { error = false; retry++ }
                    more -> CircularProgressIndicator()
                    else -> Action("Explore") { go("explore") }
                }
            }
        }
    }
}

@Composable
fun Movie(vm: Family, clip: Video, go: (String) -> Unit, automatic: Boolean, hasNext: Boolean, muteState: MutableState<Boolean>, next: (Boolean) -> Unit) {
    val ctx = LocalContext.current
    val profile = vm.profile
    var player by remember { mutableStateOf<ExoPlayer?>(null) }
    var playing by remember { mutableStateOf(false) }
    var ended by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var buffering by remember { mutableStateOf(false) }
    var position by remember { mutableFloatStateOf(0f) }
    var muted by muteState
    var panel by remember { mutableStateOf("") }
    var request by remember { mutableIntStateOf(if (automatic) 1 else 0) }
    val bookmarked = vm.saved[clip.id] ?: clip.saved
    val currentNext by rememberUpdatedState(next)
    val currentHasNext by rememberUpdatedState(hasNext)
    LifecycleEventEffect(Lifecycle.Event.ON_PAUSE) { player?.pause() }
    val clock = remember { PlaybackClock() }
    fun sample(active: Boolean, periodic: Boolean = false) {
        if (profile == null) return
        val elapsed = clock.sample(active, android.os.SystemClock.elapsedRealtime())
        if (elapsed > 0 || periodic) vm.recordPlayback(profile, elapsed)
    }
    fun releasePlayer() {
        sample(false)
        player?.release()
        player = null
    }
    DisposableEffect(Unit) { onDispose { releasePlayer() } }
    LaunchedEffect(request) {
        if (request == 0) return@LaunchedEffect
        buffering = true
        try {
            if (!vm.begin(clip)) {
                if (!vm.breakTime) go("login")
                return@LaunchedEffect
            }
            releasePlayer()
            val source = OkHttpDataSource.Factory(mediaClient(vm.headers()))
            val exo = ExoPlayer.Builder(ctx).setMediaSourceFactory(DefaultMediaSourceFactory(source)).build()
            player = exo
            val item = MediaItem.Builder().setUri(clip.hls_url ?: clip.video_url)
            clip.subtitle_url?.let {
                item.setSubtitleConfigurations(listOf(MediaItem.SubtitleConfiguration.Builder(android.net.Uri.parse(it))
                    .setMimeType(MimeTypes.TEXT_VTT).setLanguage(clip.language)
                    .setSelectionFlags(C.SELECTION_FLAG_DEFAULT).build()))
            }
            exo.setAudioAttributes(AudioAttributes.DEFAULT,true)
            exo.setHandleAudioBecomingNoisy(true)
            exo.volume = if (muted) 0f else 1f
            exo.addListener(object: Player.Listener {
                override fun onIsPlayingChanged(isPlaying: Boolean) {
                    if (player !== exo) return
                    sample(isPlaying)
                    playing = isPlaying
                }
                override fun onPlayerError(error: PlaybackException) { failed = true; buffering = false }
                override fun onPlaybackStateChanged(state: Int) {
                    buffering = state == Player.STATE_BUFFERING
                    if (state == Player.STATE_ENDED) {
                        ended = true
                        if (profile != null && !profile.little && profile.settings.autoplay && currentHasNext) currentNext(true)
                    }
                }
            })
            exo.setMediaItem(item.build())
            exo.prepare()
            exo.play()
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { failed = true; buffering = false }
    }
    LaunchedEffect(player,vm.subtitles,vm.dataSaver) {
        player?.let {
            val ceiling = if (vm.dataSaver) 480 else vm.config.video_quality
            it.trackSelectionParameters = it.trackSelectionParameters.buildUpon()
                .setTrackTypeDisabled(C.TRACK_TYPE_TEXT,!vm.subtitles)
                .setMaxVideoSize(ceiling,ceiling*16/9).build()
        }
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
            else -> { if (ended) exo.seekTo(0L); ended = false; exo.play() }
        }
    }
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        if (player != null) {
            AndroidView(factory = { PlayerView(it).apply { useController = false; keepScreenOn = true } },
                update = { it.player = player },modifier = Modifier.fillMaxSize())
        } else Artwork(vm,clip,Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().clickable(onClickLabel = if (playing) "Pause" else "Play",onClick = toggle))
        when {
            failed || ended -> Surface(shape = Round, modifier = Modifier.padding(24.dp)) {
                Column(Modifier.verticalScroll(rememberScrollState()).padding(20.dp),
                    Arrangement.spacedBy(10.dp), Alignment.CenterHorizontally) {
                    Text(if (failed) stringResource(R.string.unavailable) else clip.title, style = MaterialTheme.typography.titleMedium)
                    if (!failed && clip.quiz != null) Action("Fun Quiz",Icons.Rounded.School) { panel = "Quiz" }
                    Action(if (failed) "Try Again" else "Watch Again",Icons.Rounded.Replay,click = toggle)
                    TextButton(onClick = { next(false) }) { Text(if (hasNext) "Next Video" else "Explore") }
                    TextButton(onClick = { (ctx as? android.app.Activity)?.moveTaskToBack(true) }) { Text("Take a Break") }
                }
            }
            buffering -> CircularProgressIndicator(color = Sun)
            !playing -> FilledIconButton(onClick = toggle,modifier = Modifier.size(if (profile?.little == true) 86.dp else 70.dp),
                colors = IconButtonDefaults.filledIconButtonColors(containerColor = Sun,contentColor = Navy)) {
                Icon(Icons.Rounded.PlayArrow,"Play",Modifier.size(46.dp))
            }
        }
        if (!ended && !failed) {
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
                Floating(if (bookmarked) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder,
                    if (bookmarked) "Remove from Saved" else "Save",bookmarked) {
                    if (profile == null) go("login")
                    else vm.send(clip,"bookmark",mapOf("saved" to !bookmarked),if (bookmarked) "Removed" else "Saved!")
                }
                Floating(Icons.Rounded.MoreHoriz,"More") { player?.pause(); panel = "More" }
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
