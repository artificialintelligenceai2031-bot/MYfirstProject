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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.core.view.WindowCompat
import androidx.media3.ui.AspectRatioFrameLayout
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
import androidx.media3.ui.SubtitleView
import androidx.media3.common.text.Cue
import androidx.media3.common.text.CueGroup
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
    var after by remember { mutableStateOf<String?>(null) }
    var offset by remember { mutableIntStateOf(0) }
    var more by remember { mutableStateOf(true) }
    var regionBlocked by remember { mutableStateOf(false) }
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
    LaunchedEffect(nearEnd,retry,offset,after) {
        if (!nearEnd || !more || error) return@LaunchedEffect
        try {
            if (BuildConfig.PHONE_DEMO) {
                clips.addAll(offlineFeed(vm.demoLessons, initial))
                consume()
                more = false
                return@LaunchedEffect
            }
            val headers = vm.headers()
            if (offset == 0 && initial != null && clips.isEmpty()) {
                consume()
                try { clips += vm.api.video(headers, initial) }
                catch (_: retrofit2.HttpException) { vm.message = "This video is taking a break." }
            }
            val filters = buildMap {
                if (vm.profile == null) put("language", "en")
                after?.let { put("after", it) }
            }
            val batch = vm.api.list(headers,"feed",filters,offset)
            clips.addAll(batch.items.filterNot { v -> clips.any { it.id == v.id } })
            // A shared lesson may already be present outside this page.
            offset = batch.next_offset ?: (offset + batch.items.size)
            after = batch.items.lastOrNull()?.id
            more = batch.items.isNotEmpty() && offset < batch.total
        } catch (e: CancellationException) { throw e }
        catch (e: Exception) {
            regionBlocked = e is retrofit2.HttpException && e.code() == 451
            error = true
            if (regionBlocked) {
                clips.clear()
                after = null
                offset = 0
            }
        }
    }
    LaunchedEffect(page, pager.isScrollInProgress) {
        if (pager.isScrollInProgress) return@LaunchedEffect
        if (page > 0 && vm.showHint) vm.toggle("hint",true)
    }
    val active = clips.getOrNull(page)
    when {
        active == null && error -> Landing(if (regionBlocked) "Viewing is unavailable in this region." else stringResource(R.string.offline)) {
            if (regionBlocked) TextButton(onClick = { go("login") }) { Text("Ask a Parent") }
            Action("Try Again") { error = false; retry++ }
        }
        active == null && !more -> Landing("New videos are on the way!", "Let's find another topic.") {
            Action("Explore") { go("explore") }
            TextButton(onClick = { vm.load() }) { Text("Refresh") }
        }
        active == null -> Landing(stringResource(R.string.loading))
        else -> {
            val view = LocalView.current
            val window = (LocalContext.current as? android.app.Activity)?.window
            DisposableEffect(window, view) {
                val bars = window?.let { WindowCompat.getInsetsController(it, view) }
                val status = bars?.isAppearanceLightStatusBars
                val navigation = bars?.isAppearanceLightNavigationBars
                bars?.isAppearanceLightStatusBars = false
                bars?.isAppearanceLightNavigationBars = false
                onDispose {
                    bars?.isAppearanceLightStatusBars = status ?: false
                    bars?.isAppearanceLightNavigationBars = navigation ?: false
                }
            }
            VerticalPager(pager, Modifier.fillMaxSize().background(Color.Black), key = { clips[it].id }) { index ->
                val clip = clips[index]
                val locked = vm.profile == null && !canWatch(clip.id, vm.guestSeen, vm.config.guest_limit)
                if (clip.id in vm.reported) {
                    Landing("This video is taking a break.") {
                        TextButton(onClick = { go("explore") }) { Text("Explore") }
                    }
                } else if (locked) {
                    LaunchedEffect(page, clip.id) { if (page == index) go("login") }
                } else BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    // Keep the same Coil request when an adjacent page settles.
                    val poster = remember(clip, vm.profile?.id) {
                        movableContentOf { Artwork(vm, clip, Modifier.fillMaxSize()) }
                    }
                    if (index != page) poster()
                    else Movie(vm, clip, go, automatic, muted, poster) {
                        if (!BuildConfig.PHONE_DEMO && page == clips.lastIndex) when {
                            error -> TextButton(onClick = { error = false; retry++ }) { Text("Retry", color = Aqua) }
                            more -> CircularProgressIndicator(Modifier.size(22.dp), color = Aqua)
                            else -> TextButton(onClick = { go("explore") }) { Text("Explore", color = Aqua) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun DelayedBuffering(indicator: @Composable () -> Unit) {
    var visible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        delay(300)
        visible = true
    }
    if (visible) indicator()
}

internal val FeedBarHeight = 62.dp
internal val Aqua = Color(0xff65f5da)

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
    failed: () -> Unit,
    verify: (suspend () -> Boolean)? = null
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
            // A fully buffered lesson may loop without another media request.
            if (verify != null) {
                while (isActive && active === player) {
                    delay(15_000)
                    lifecycle.withResumed { }
                    val available = withTimeoutOrNull(8_000) { verify() } == true
                    ensureActive()
                    check(available)
                }
            }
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
private fun BoxWithConstraintsScope.Movie(
    vm: Family, clip: Video, go: (String) -> Unit, automatic: Boolean,
    muteState: MutableState<Boolean>, poster: @Composable () -> Unit, endAction: @Composable () -> Unit
) {
    val ctx = LocalContext.current
    val profile = vm.profile
    var player by remember { mutableStateOf<Player?>(null) }
    var playing by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var cues by remember { mutableStateOf(emptyList<Cue>()) }
    var buffering by remember { mutableStateOf(false) }
    var rendered by remember { mutableStateOf(false) }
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
                override fun onRenderedFirstFrame() {
                    if (player === exo) rendered = true
                }
                override fun onCues(cueGroup: CueGroup) {
                    if (player === exo) cues = cueGroup.cues
                }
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
            rendered = false
            cues = emptyList()
            playing = false
        },
        failed = { failed = true; buffering = false },
        verify = if (BuildConfig.PHONE_DEMO) null else suspend {
            vm.api.video(vm.headers(), clip.id).id == clip.id
        }
    )
    LaunchedEffect(player, vm.subtitles, vm.dataSaver, vm.config.video_quality) {
        player?.applyViewingPreferences(vm.subtitles, vm.dataSaver, vm.config.video_quality)
    }
    LaunchedEffect(player) {
        var ticks = 0
        while (isActive && player != null) {
            delay(200)
            val p = player ?: break
            position = (p.currentPosition.toFloat()/p.duration.coerceAtLeast(1L)).coerceIn(0f,1f)
            if (++ticks % 5 == 0) sample(p.isPlaying, periodic = true)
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
    val accent = when (vm.config.theme) { "sunset" -> Sun; "mint" -> Mint; else -> Aqua }
    val bottom = FeedBarHeight
    val portrait = maxHeight > maxWidth
    val compact = maxHeight < 560.dp
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        if (player != null) {
            AndroidView(factory = { PlayerView(it).apply { useController = false; keepScreenOn = true } },
                update = {
                    it.resizeMode = if (portrait) AspectRatioFrameLayout.RESIZE_MODE_ZOOM else AspectRatioFrameLayout.RESIZE_MODE_FIT
                    // Render cues outside the zoomed video so the crop cannot cut off text.
                    it.subtitleView?.visibility = android.view.View.GONE
                    it.player = player
                }, modifier = Modifier.fillMaxSize())
        }
        if (!rendered && !failed) poster()
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
            0f to Color(0x99040817), .21f to Color.Transparent, .55f to Color.Transparent,
            .86f to Color(0xb3091020), 1f to Color(0xf5070a15)
        )).clickable(onClickLabel = if (playing) "Pause" else "Play",onClick = toggle))
        when {
            failed -> Surface(shape = Round, modifier = Modifier.padding(24.dp)) {
                Column(Modifier.verticalScroll(rememberScrollState()).padding(20.dp),
                    Arrangement.spacedBy(10.dp), Alignment.CenterHorizontally) {
                    Text(stringResource(R.string.unavailable), style = MaterialTheme.typography.titleMedium)
                    Action("Try Again",Icons.Rounded.Replay,click = toggle)
                    TextButton(onClick = { (ctx as? android.app.Activity)?.moveTaskToBack(true) }) { Text("Take a Break") }
                }
            }
            buffering -> DelayedBuffering { CircularProgressIndicator(color = accent) }
            !playing && rendered -> FilledIconButton(onClick = toggle,modifier = Modifier.size(if (profile?.little == true) 86.dp else 70.dp),
                colors = IconButtonDefaults.filledIconButtonColors(containerColor = Color.Black.copy(.48f),contentColor = Color.White)) {
                Icon(Icons.Rounded.PlayArrow,"Play",Modifier.size(46.dp))
            }
        }
        if (!failed) {
            Box(Modifier.fillMaxSize().safeDrawingPadding().padding(bottom = bottom)) {
                Row(Modifier.align(Alignment.TopStart).fillMaxWidth().padding(start = 18.dp, end = 10.dp, top = 6.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Image(painterResource(R.drawable.logo), stringResource(R.string.brand),
                        Modifier.width(86.dp).aspectRatio(2.59f), colorFilter = ColorFilter.tint(Color.White))
                    Spacer(Modifier.weight(1f))
                    Floating(Icons.Rounded.Search,"Search") { go("search") }
                    Floating(if (muted) Icons.AutoMirrored.Rounded.VolumeOff else Icons.AutoMirrored.Rounded.VolumeUp,if (muted) "Unmute" else "Mute") {
                        muted = !muted
                        player?.volume = if (muted) 0f else 1f
                    }
                    if (clip.subtitle_url != null || player?.currentTracks?.containsType(C.TRACK_TYPE_TEXT) == true) {
                        Floating(Icons.Rounded.ClosedCaption,"Toggle subtitles",vm.subtitles) { vm.toggle("captions",!vm.subtitles) }
                    }
                }
                Column(Modifier.align(Alignment.BottomEnd).padding(end = 10.dp, bottom = 20.dp)
                    .padding(top = 58.dp).verticalScroll(rememberScrollState()), Arrangement.spacedBy(8.dp)) {
                    if (profile != null && !profile.little) Floating(Icons.Rounded.Favorite,"Like") {
                        vm.send(clip,"react",mapOf("reaction" to "Loved It!"),"Loved it!")
                    }
                    Floating(if (bookmarked) Icons.Rounded.Bookmark else Icons.Rounded.BookmarkBorder,
                        if (bookmarked) "Remove from Saved" else "Save",bookmarked) {
                        if (BuildConfig.PHONE_DEMO) {
                            vm.saved = vm.saved + (clip.id to !bookmarked)
                            vm.message = if (bookmarked) "Removed from Saved" else "Saved for this session"
                        } else if (profile == null) go("login")
                        else vm.send(clip,"bookmark",mapOf("saved" to !bookmarked),if (bookmarked) "Removed" else "Saved!")
                    }

                    if (!BuildConfig.PHONE_DEMO) Floating(Icons.Rounded.MoreHoriz,"More") { player?.pause(); panel = "More" }
                }
                Column(Modifier.align(Alignment.BottomStart).padding(start = 18.dp, end = 66.dp, bottom = 17.dp)) {
                    if (vm.subtitles && cues.isNotEmpty()) {
                        AndroidView(factory = { context -> SubtitleView(context).apply {
                            setUserDefaultStyle()
                            setFixedTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 17f)
                            setBottomPaddingFraction(.08f)
                        } }, update = { it.setCues(cues) },
                            modifier = Modifier.fillMaxWidth().height(if (compact) 64.dp else 96.dp))
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        Box(Modifier.size(7.dp).background(accent, CircleShape))
                        Text(clip.category.uppercase(), color = accent, letterSpacing = 1.4.sp,
                            style = MaterialTheme.typography.labelSmall, maxLines = 1)
                        if (BuildConfig.PHONE_DEMO) Text("·  Offline demo", color = Color.White, style = MaterialTheme.typography.labelSmall)
                    }
                    Text(clip.title, style = if (compact) MaterialTheme.typography.titleLarge else MaterialTheme.typography.headlineSmall,
                        color = Color.White, maxLines = if (compact) 1 else 2, overflow = TextOverflow.Ellipsis)
                    if (!compact) Row(Modifier.padding(top = 5.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        Box(Modifier.background(Color.White, CircleShape).clip(CircleShape)) { Pibu(26) }
                        Text(listOfNotNull(clip.creator_name, "AI Animation").joinToString("  ·  "),
                            color = Color.White, maxLines = 1, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.labelMedium)
                    }
                    Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        if (clip.quiz != null) FilledTonalButton(onClick = { player?.pause(); panel = "Quiz" },
                            colors = ButtonDefaults.filledTonalButtonColors(containerColor = accent, contentColor = Navy),
                            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp)) {
                            Icon(Icons.Rounded.School, null, Modifier.size(19.dp))
                            Spacer(Modifier.width(7.dp))
                            Text("Fun Quiz", style = MaterialTheme.typography.labelMedium)
                        }
                        if (!compact && vm.showHint) {
                            TextButton(onClick = { vm.toggle("hint", true) }) {
                                Icon(Icons.Rounded.KeyboardDoubleArrowUp, null, Modifier.size(18.dp), tint = accent)
                                Text("Swipe up", color = Color.White, style = MaterialTheme.typography.labelMedium)
                            }
                        } else endAction()
                    }
                }
                LinearProgressIndicator(progress = { position }, modifier = Modifier.align(Alignment.BottomCenter)
                    .fillMaxWidth().height(3.dp), color = accent, trackColor = Color.White.copy(.3f))
            }
        }
    }
    if (panel.isNotEmpty()) MoviePanel(vm,clip,panel) { panel = it }
}

@Composable
fun Floating(icon: ImageVector, name: String, selected: Boolean = false, click: () -> Unit) {
    IconButton(onClick = click,modifier = Modifier.size(48.dp)) {
        Box(Modifier.size(41.dp).background(Color(0x66050a19), CircleShape)
            .border(1.dp, Color.White.copy(.23f), CircleShape), contentAlignment = Alignment.Center) {
            Icon(icon,name,Modifier.size(24.dp),tint = if (selected) Aqua else Color.White)
        }
    }
}
