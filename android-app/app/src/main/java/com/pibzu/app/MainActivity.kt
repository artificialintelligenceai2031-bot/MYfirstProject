package com.pibzu.app

import android.content.Context
import android.content.res.Configuration
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.*
import androidx.compose.ui.text.*
import androidx.compose.ui.text.font.*
import androidx.compose.ui.text.style.*
import androidx.compose.ui.unit.*
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.currentStateAsState
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withTimeoutOrNull
import androidx.lifecycle.Lifecycle
import androidx.navigation.compose.*
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.delay
import java.util.Locale

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    private val family: Family by viewModels()
    override fun attachBaseContext(base: Context) {
        val config = Configuration(base.resources.configuration)
        config.setLocale(Locale.ENGLISH)
        super.attachBaseContext(base.createConfigurationContext(config))
    }
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        enableEdgeToEdge()
        val link = intent.data?.let { linkId(it.host, it.scheme, it.pathSegments, BuildConfig.LINK_HOST) }
        setContent { PibzuApp(family, link) }
    }
}

val Navy = Color(0xff20304a)
val Teal = Color(0xff00695f)
val Mint = Color(0xffd2f6ed)
val Sky = Color(0xffe5f4ff)
val Lilac = Color(0xffece7ff)
val Rose = Color(0xffffe5eb)
val Sun = Color(0xffffd166)
val Cream = Color(0xfffff9ef)
val Round = RoundedCornerShape(24.dp)
@OptIn(ExperimentalTextApi::class)
val Nunito = FontFamily(
    Font(R.font.nunito),
    Font(R.font.nunito, FontWeight.Bold, variationSettings = FontVariation.Settings(FontVariation.weight(700))),
    Font(R.font.nunito, FontWeight.Black, variationSettings = FontVariation.Settings(FontVariation.weight(900)))
)

@Composable
fun PibzuTheme(contrast: Boolean = false, content: @Composable () -> Unit) {
    val text = if (contrast) Color.Black else Navy
    val colors = lightColorScheme(
        primary = if (contrast) Color.Black else Teal, onPrimary = Color.White,
        secondaryContainer = Mint, onSecondaryContainer = text, onSurface = text,
        background = if (contrast) Color.White else Cream, surface = Color.White,
        onBackground = text, onSurfaceVariant = if (contrast) Color.Black else Color(0xff42556a)
    )
    fun style(size: Int, weight: FontWeight) =
        TextStyle(fontFamily = Nunito, fontWeight = weight, fontSize = size.sp, lineHeight = (size+6).sp)
    MaterialTheme(colorScheme = colors, typography = Typography(
        headlineLarge = style(32, FontWeight.Black), headlineSmall = style(24, FontWeight.Black),
        titleLarge = style(21, FontWeight.Black), titleMedium = style(17, FontWeight.Bold),
        labelLarge = style(16, FontWeight.Bold), labelMedium = style(14, FontWeight.Bold),
        labelSmall = style(12, FontWeight.Bold), bodyLarge = style(17, FontWeight.Normal),
        bodyMedium = style(15, FontWeight.Normal), bodySmall = style(14, FontWeight.Normal)
    ), content = content)
}

@Composable
fun Pibu(size: Int = 114) {
    Image(painterResource(R.drawable.pibu), null, Modifier.size(size.dp))
}

@Composable
fun Brand(width: Int = 96) {
    Image(painterResource(R.drawable.logo), stringResource(R.string.brand), Modifier.width(width.dp).aspectRatio(2.59f))
}

@Composable
fun Landing(header: String, copy: String = "", mascot: Boolean = true, actions: @Composable ColumnScope.() -> Unit = {}) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        Arrangement.spacedBy(14.dp, Alignment.CenterVertically), Alignment.CenterHorizontally) {
        if (mascot) Pibu(145)
        Text(header, textAlign = TextAlign.Center, style = MaterialTheme.typography.headlineSmall)
        if (copy.isNotEmpty()) Text(copy, textAlign = TextAlign.Center, style = MaterialTheme.typography.bodyLarge)
        actions()
    }
}

@Composable
fun Action(label: String, icon: ImageVector? = null, enabled: Boolean = true, click: () -> Unit) {
    Button(onClick = click, enabled = enabled, modifier = Modifier.heightIn(min = 56.dp)) {
        if (icon != null) { Icon(icon,null); Spacer(Modifier.width(8.dp)) }
        Text(label)
    }
}

@Composable
fun TopTitle(title: String, back: (() -> Unit)? = null) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        if (back != null) IconButton(onClick = back) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, "Back") }
        Text(title, style = MaterialTheme.typography.headlineLarge)
    }
}

@Composable
fun Splash(vm: Family) {
    val scale = remember { Animatable(if (vm.reduceMotion) 1f else .91f) }
    LaunchedEffect(Unit) { scale.animateTo(1f, tween(360)) }
    Column(Modifier.fillMaxSize().scale(scale.value), Arrangement.Center, Alignment.CenterHorizontally) {
        Pibu(172)
        Brand(176)
        Spacer(Modifier.height(12.dp))
        Text(stringResource(R.string.tagline), style = MaterialTheme.typography.titleMedium)
    }
}

data class Tab(val route: String, val title: Int, val icon: ImageVector)
val mainTabs = listOf(
    Tab("home",R.string.home,Icons.Rounded.Home), Tab("explore",R.string.explore,Icons.Rounded.Explore),
    Tab("learn",R.string.learn,Icons.Rounded.School), Tab("saved",R.string.saved,Icons.Rounded.Bookmark),
    Tab("profile",R.string.profile,Icons.Rounded.Face)
)

@Composable
fun PibzuApp(vm: Family, link: String?) = PibzuTheme(vm.highContrast) {
    if (BuildConfig.PHONE_DEMO) {
        Surface(Modifier.fillMaxSize(), color = Cream) {
            Box(Modifier.fillMaxSize()) {
                when {
                    vm.failed -> Landing("Demo unavailable", "Reinstall the offline demo package.")
                    !vm.ready -> Splash(vm)
                    else -> Feed(vm, null, {}, {})
                }
            }
        }
        return@PibzuTheme
    }
    val nav = rememberNavController()
    val route = nav.currentBackStackEntryAsState().value?.destination?.route
    val snack = remember { SnackbarHostState() }
    val little = vm.profile?.little == true
    val tabs = if (little) listOf(mainTabs[0].copy(title = R.string.watch), mainTabs[1], mainTabs[3]) else mainTabs
    var requested by remember { mutableStateOf(link) }
    val go: (String) -> Unit = { target ->
        nav.navigate(target) {
            if (target == "home") popUpTo("home") { inclusive = true }
            else if (mainTabs.any { it.route == target }) popUpTo("home")
            launchSingleTop = true
        }
    }
    val open: (Video) -> Unit = { requested = it.id; go("home") }
    val back: () -> Unit = { if (!nav.popBackStack()) go("home") }

    LaunchedEffect(vm.message) {
        vm.message?.let { snack.showSnackbar(it); vm.message = null }
    }
    // Adult authorization is never restored from a saved navigation stack.
    var unlocked by remember { mutableStateOf(false) }
    LifecycleEventEffect(Lifecycle.Event.ON_STOP) { unlocked = false }
    LaunchedEffect(route, unlocked) {
        if (route != "parent") unlocked = false
        else if (!unlocked) go("login")
        else {
            delay(240_000)
            unlocked = false
        }
    }
    val immersive = route == "home" && vm.ready && !vm.config.maintenance && !vm.breakTime
    Scaffold(
        snackbarHost = { SnackbarHost(snack) },
        bottomBar = {
            if (vm.ready && !vm.config.maintenance && route !in listOf("login","parent")) {
                if (immersive) {
                    Row(Modifier.fillMaxWidth().background(Color.Black.copy(.50f))
                        .navigationBarsPadding().height(FeedBarHeight), verticalAlignment = Alignment.CenterVertically) {
                        tabs.forEach { tab ->
                            val selected = tab.route == route
                            val tint = if (selected) Color.White else Color.White.copy(.78f)
                            Column(Modifier.weight(1f).fillMaxHeight().clickable { if (!selected) go(tab.route) },
                                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                                Icon(tab.icon, null, Modifier.size(25.dp), tint = if (selected) Aqua else tint)
                                Text(stringResource(tab.title), color = tint, maxLines = 1, style = MaterialTheme.typography.labelSmall)
                            }
                        }
                        if (little) IconButton(onClick = { go("profile") }) { Icon(Icons.Rounded.Lock,"Parent area", tint = Color.White) }
                    }
                } else NavigationBar(containerColor = Color.White) {
                    tabs.forEach { tab ->
                        NavigationBarItem(selected = route == tab.route, onClick = { if (route != tab.route) go(tab.route) },
                            icon = { Icon(tab.icon, null, Modifier.size(if (little) 32.dp else 26.dp)) },
                            label = { Text(stringResource(tab.title), maxLines = 2, textAlign = TextAlign.Center) })
                    }
                    if (little) IconButton(onClick = { go("profile") }) { Icon(Icons.Rounded.Lock,"Parent area") }
                }
            }
        }
    ) { insets ->
        Box(Modifier.fillMaxSize().padding(if (immersive) PaddingValues(0.dp) else insets).imePadding(), contentAlignment = Alignment.TopCenter) {
            Box(Modifier.widthIn(max = if (immersive) Dp.Infinity else 720.dp).fillMaxSize()) {
                val blocked = vm.config.maintenance
                when {
                    !vm.ready && !vm.failed -> Splash(vm)
                    blocked -> Landing("We're taking a little break.") { Action("Try Again") { vm.load() } }
                    else -> NavHost(nav, startDestination = "home",
                        enterTransition = { if (vm.reduceMotion) EnterTransition.None else fadeIn(tween(150)) },
                        exitTransition = { ExitTransition.None }) {
                        composable("home") {
                            ChildScreen(vm, go) { Feed(vm, requested, go) { requested = null } }
                        }
                        composable("explore") { ChildScreen(vm, go) { Browse(vm, "explore", open, go) } }
                        composable("search") { ChildScreen(vm, go) { Browse(vm, "search", open, go, back) } }
                        composable("learn") { ChildScreen(vm, go) { Browse(vm, "learn", open, go) } }
                        composable("saved") { ChildScreen(vm, go) { Browse(vm, "saved", open, go) } }
                        composable("profile") { ChildScreen(vm, go) { ProfilePage(vm, go) } }
                        composable("login") { Login(vm, { go("home") }) {
                            nav.navigate("parent") { popUpTo("home") }
                            unlocked = true
                        } }
                        composable("parent") { if (unlocked) ParentDashboard(vm) {
                            unlocked = false
                            requested = null
                            if (vm.failed) vm.load()
                            go("home")
                        } }
                    }
                }
            }
            if (vm.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
        }
    }
}

@Composable
private fun ChildScreen(vm: Family, go: (String) -> Unit, content: @Composable () -> Unit) {
    val ask = { go("login") }
    val child = vm.profile
    when {
        vm.failed -> Landing(stringResource(R.string.offline),
            if (AccountMode.usb) "Reconnect the USB cable and run the test launcher on your computer. Then try again." else "") {
            Action("Try Again") { vm.load() }
            TextButton(onClick = ask) { Text("Ask a Parent") }
        }
        child == null -> content()
        else -> key(vm.changed, child.id) {
            VerifiedSession(ask, { vm.refreshChild(child) }, { vm.finishViewing(child) }) {
                if (vm.breakTime) Landing(stringResource(R.string.break_time)) {
                    Action("Ask a Parent", click = ask)
                    TextButton(onClick = { vm.load() }) { Text("Check time") }
                } else key(child) { content() }
            }
        }
    }
}

private enum class Access { CHECKING, READY, FAILED }

@Composable
internal fun VerifiedSession(ask: () -> Unit, verify: suspend () -> Unit, finish: () -> Unit = {}, content: @Composable () -> Unit) {
    // Leaving RESUMED disposes the player. Re-entry requires a fresh owner and consent check.
    val state by LocalLifecycleOwner.current.lifecycle.currentStateAsState()
    if (state != Lifecycle.State.RESUMED) return
    val finishSession by rememberUpdatedState(finish)
    DisposableEffect(Unit) { onDispose { finishSession() } }
    val check by rememberUpdatedState(verify)
    var attempt by remember { mutableIntStateOf(0) }
    var access by remember(attempt) { mutableStateOf(Access.CHECKING) }
    LaunchedEffect(attempt) {
        while (true) {
            val valid = try {
                withTimeoutOrNull(8_000) { check(); true } == true
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                false
            }
            access = if (valid) Access.READY else Access.FAILED
            if (!valid) break
            delay(15_000)
        }
    }
    when (access) {
        Access.CHECKING -> Landing(stringResource(R.string.loading))
        Access.READY -> content()
        Access.FAILED -> Landing("Ask a parent to check your profile.") {
            Action("Try Again") { attempt++ }
            TextButton(onClick = ask) { Text("Ask a Parent") }
        }
    }
}
