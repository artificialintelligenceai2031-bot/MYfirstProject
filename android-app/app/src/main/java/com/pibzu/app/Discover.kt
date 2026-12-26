package com.pibzu.app

import android.content.Intent
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.*
import androidx.compose.foundation.shape.*
import androidx.compose.foundation.text.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.*
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.*
import kotlinx.coroutines.CancellationException
import java.time.LocalDate

val reactions = listOf("Loved It!", "So Funny!", "I Learned Something!", "Amazing!", "Now I Understand!", "Watch Again!")
val comments = listOf("Great Story!", "I Loved This Video!", "Thank You!", "I Learned Something New!", "More Videos Like This, Please!", "That Was Fun!")

@Composable
fun MoviePanel(vm: Family, v: Video, section: String, select: (String) -> Unit) {
    val p = vm.profile
    val context = LocalContext.current
    val close = { select("") }
    AlertDialog(onDismissRequest = close, confirmButton = { TextButton(onClick = close) { Text("Close") } },
        title = { Text(if (section == "More") v.title else section, style = MaterialTheme.typography.titleLarge) },
        text = {
            Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()), Arrangement.spacedBy(10.dp)) {
                when (section) {
                    "Quiz" -> v.quiz?.let { QuizCard(it) }
                    "Report" -> {
                        Text("Tell us what went wrong.")
                        listOf("Scary or unsafe", "Hurtful words", "Not for kids", "Something else").forEach { reason ->
                            OutlinedButton(enabled = !vm.busy, onClick = {
                                vm.send(v,"report",mapOf("reason" to reason, "urgent" to (reason == "Scary or unsafe")),"Thank you for telling us!")
                                close()
                            }) { Text(reason) }
                        }
                    }
                    "Reactions", "Comments" -> {
                        val chat = section == "Comments"
                        (if (chat) comments else reactions).forEach { choice ->
                            OutlinedButton(onClick = {
                                if (chat) vm.send(v,"comment",mapOf("text" to choice),"Comment sent")
                                else vm.send(v,"react",mapOf("reaction" to choice),"Thank you!")
                                close()
                            }) { Text(choice) }
                        }
                        if (chat) {
                            val notes by produceState<List<Comment>>(emptyList(),v.id) {
                                try { value = vm.api.comments(vm.headers(),v.id).items }
                                catch (e: CancellationException) { throw e }
                                catch (_: Exception) { vm.message = "Comments are unavailable." }
                            }
                            notes.forEach { Text(it.text) }
                        }
                    }
                    else -> {
                        v.objective?.takeIf { it.isNotBlank() }?.let { Text(it) }
                        if (v.quiz != null) Action("Fun Quiz",Icons.Rounded.School) { select("Quiz") }
                        if (p != null && !p.little) {
                            Action("React",Icons.Rounded.Mood) { select("Reactions") }
                            if (p.settings.comments && vm.config.comments_enabled && p.age_group in listOf("9-12","13-17"))
                                Action("Comments",Icons.Rounded.ChatBubble) { select("Comments") }
                            if (p.settings.sharing && vm.config.sharing_enabled && p.age_group in listOf("9-12","13-17")
                                && !BuildConfig.LINK_HOST.endsWith(".invalid")) {
                                Action("Share",Icons.Rounded.Share) {
                                    val send = Intent(Intent.ACTION_SEND).apply {
                                        type = "text/plain"
                                        putExtra(Intent.EXTRA_TEXT,"https://${BuildConfig.LINK_HOST}/v/${v.id}")
                                    }
                                    context.startActivity(Intent.createChooser(send,"Share video"))
                                    close()
                                }
                            }
                        }
                        TextButton(onClick = { select("Report") }) { Icon(Icons.Rounded.Flag,null); Text("Report video") }
                    }
                }
            }
        })
}

@Composable
fun QuizCard(quiz: Quiz) {
    var answer by remember(quiz) { mutableIntStateOf(-1) }
    Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp), Alignment.CenterHorizontally) {
        if (answer >= 0) Pibu(76)
        Text(quiz.question, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        quiz.options.forEachIndexed { i, label ->
            OutlinedButton(onClick = { answer = i }, modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                colors = ButtonDefaults.outlinedButtonColors(containerColor = if (answer == i) Mint else Color.White)) { Text(label) }
        }
        if (answer >= 0) {
            val success = answer == quiz.answer
            Text(stringResource(if (success) R.string.quiz_success else R.string.quiz_try),style = MaterialTheme.typography.titleLarge)
            if (success) quiz.explanation?.let { Text(it) }
        }
    }
}

data class SubjectArt(val icon: ImageVector, val tint: Color, val paper: Color)
fun illustration(name: String) = with(Icons.Rounded) {
    when (name) {
        "Space" -> SubjectArt(RocketLaunch, Color(0xff6142ac),Lilac)
        "Animals","Birds" -> SubjectArt(Pets, Color(0xffa24926),Color(0xffffedca))
        "Science" -> SubjectArt(Science, Color(0xff1655a0),Sky)
        "Mathematics" -> SubjectArt(Calculate, Teal,Mint)
        "Art and Craft","Creative Activities" -> SubjectArt(Palette,Color(0xffa03b66),Rose)
        "Environment","Geography" -> SubjectArt(Public,Teal,Mint)
        "Music" -> SubjectArt(MusicNote, Color(0xff6142ac),Lilac)
        "English","Languages" -> SubjectArt(Translate,Color(0xff1655a0),Sky)
        "Coding","Robotics","Artificial Intelligence","Computers" -> SubjectArt(SmartToy,Teal,Mint)
        "Career Guidance","Life Skills" -> SubjectArt(Work, Color(0xff1655a0),Sky)
        "Puzzles" -> SubjectArt(Extension, Color(0xff6142ac),Lilac)
        else -> SubjectArt(MenuBook,Color(0xffa03b66),Rose)
    }
}
@Composable
fun Subject(topic: Topic, little: Boolean, modifier: Modifier, click: () -> Unit) {
    val art = illustration(topic.id)
    Surface(onClick = click, color = art.paper, contentColor = Navy, shape = Round, modifier = modifier) {
        Column(Modifier.padding(14.dp), horizontalAlignment = Alignment.CenterHorizontally,verticalArrangement = Arrangement.Center) {
            Box(Modifier.background(Color.White.copy(.82f),CircleShape).padding(11.dp)) {
                Icon(art.icon,null,Modifier.size(if (little) 58.dp else 38.dp),tint = art.tint)
            }
            Spacer(Modifier.height(8.dp))
            Text(topic.name,style = MaterialTheme.typography.titleMedium,textAlign = TextAlign.Center)
        }
    }
}

@Composable
fun ClipRow(vm: Family, video: Video, open: () -> Unit) {
    Surface(onClick = open,color = Color.White, shape = Round, modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(88.dp).clip(RoundedCornerShape(18.dp)).background(Sky)) {
                Artwork(vm,video,Modifier.fillMaxSize())
            }
            Column(Modifier.weight(1f).padding(horizontal = 14.dp)) {
                Text(video.category,style = MaterialTheme.typography.labelMedium,color = Teal)
                Text(video.title,style = MaterialTheme.typography.titleMedium)
                Text(listOfNotNull(video.creator_name,"${video.duration_seconds.toInt()} s").joinToString(" • "),style = MaterialTheme.typography.bodySmall)
            }
            Icon(Icons.Rounded.PlayCircle,"Play",Modifier.size(38.dp),tint = Teal)
        }
    }
}

@Composable
fun <T> Chips(options: List<T>, current: (T) -> Boolean, label: (T) -> String, pick: (T) -> Unit) {
    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        items(options) { item ->
            FilterChip(selected = current(item),onClick = { pick(item) },shape = CircleShape,label = { Text(label(item)) },
                modifier = Modifier.heightIn(min = 48.dp))
        }
    }
}

@Composable
fun Browse(vm: Family, route: String, open: (Video) -> Unit, go: (String) -> Unit, back: (() -> Unit)? = null) {
    val p = vm.profile
    val learn = route == "learn"
    val saved = route == "saved"
    val search = route == "search"
    if (saved && p == null && !BuildConfig.PHONE_DEMO) {
        Landing("Saved", stringResource(R.string.empty)) {
            Action("Explore Videos") { go("explore") }
            TextButton(onClick = { go("login") }) { Text("Ask a Parent") }
        }
        return
    }
    var category by remember { mutableStateOf<Topic?>(null) }
    var language by remember { mutableStateOf(if (search) "en" else "") }
    var grade by remember { mutableStateOf<Int?>(null) }
    var input by remember { mutableStateOf("") }
    var query by remember { mutableStateOf("") }
    val keyboard = LocalSoftwareKeyboardController.current
    val submit: () -> Unit = {
        if (safeQuery(input)) { query = input.trim(); keyboard?.hide() }
        else vm.message = "Just use a topic or a title."
    }
    val filters = buildMap {
        if (language.isNotEmpty()) put("language",language)
        category?.let { put("category",it.id) }
        grade?.let { put("grade",it.toString()) }
        if (query.isNotEmpty()) put("q",query)
    }
    val clips = remember(filters) { mutableStateListOf<Video>() }
    var total by remember(filters) { mutableIntStateOf(-1) }
    var offset by remember(filters) { mutableIntStateOf(0) }
    var retry by remember { mutableIntStateOf(0) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf(false) }
    val showTopics = !saved && !search && category == null
    val state = rememberLazyListState()
    LaunchedEffect(filters,offset,retry) {
        if (offset == 0) state.scrollToItem(0)
        if (showTopics && !learn) return@LaunchedEffect
        error = false
        loading = true
        try {
            val page = if (BuildConfig.PHONE_DEMO) {
                offlinePage(vm.demoLessons, filters, if (saved) vm.saved else null)
            } else vm.api.list(vm.headers(), if (saved) "bookmarks" else "search", filters, offset)
            clips += page.items
            total = page.total
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { error = true }
        finally { loading = false }
    }
    val heading = category?.name ?: when (route) { "learn" -> "Let's Learn"; "search" -> "Search"; "saved" -> "Saved"; else -> "Explore" }
    LazyColumn(state = state,modifier = Modifier.fillMaxSize(),contentPadding = PaddingValues(18.dp),verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { TopTitle(heading, if (category != null) ({ category = null }) else back) }
        if (showTopics) {
            if (learn && clips.isNotEmpty()) {
                val daily = clips[(LocalDate.now().toEpochDay() % clips.size).toInt()]
                item {
                    Surface(color = Lilac,shape = Round) {
                        Column(Modifier.padding(15.dp),verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                if (p?.teen != true) Pibu(58)
                                Text("Daily Discovery",style = MaterialTheme.typography.titleLarge)
                            }
                            ClipRow(vm,daily) { open(daily) }
                            if (daily.quiz != null) {
                                var show by remember { mutableStateOf(false) }
                                Action("Fun Quiz",Icons.Rounded.School) { show = true }
                                if (show) MoviePanel(vm,daily,"Quiz") { show = false }
                            }
                        }
                    }
                }
            } else if (!learn && p?.little != true) item {
                OutlinedButton(onClick = { go("search") },modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Icon(Icons.Rounded.Search,null); Spacer(Modifier.width(10.dp)); Text(stringResource(R.string.search))
                }
            }
            val priority = if (p?.teen == true) listOf("Coding","Science","Career Guidance","Life Skills","Computers")
                else listOf("Space","Animals","Science","Mathematics","Art and Craft","Environment")
            val topics = vm.categories.filterNot { it.id in p?.settings?.blocked_categories.orEmpty() }
                .sortedBy { priority.indexOf(it.id).takeIf { n -> n >= 0 } ?: 99 }
            if (learn) item { Text("School subjects & more",style = MaterialTheme.typography.titleLarge) }
            items(topics.chunked(2)) { pair ->
                Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), Arrangement.spacedBy(12.dp)) {
                    pair.forEach { topic -> Subject(topic,p?.little == true,Modifier.weight(1f).fillMaxHeight()) { category = topic } }
                    if (pair.size == 1) Spacer(Modifier.weight(1f))
                }
            }
        } else {
            if (search) {
                item { OutlinedTextField(value = input,onValueChange = { input = it.take(80) }, modifier = Modifier.fillMaxWidth(),
                    singleLine = true, placeholder = { Text(stringResource(R.string.search)) }, shape = CircleShape,
                    trailingIcon = { IconButton(onClick = { submit() }) { Icon(Icons.Rounded.Search,"Search") } },
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search), keyboardActions = KeyboardActions(onSearch = { submit() })) }
                item { Chips(listOf(Topic("","Any language")) + vm.languages,{ it.id == language }, { it.name }) { language = it.id } }
                if (!BuildConfig.PHONE_DEMO && p?.little != true) item { Chips(listOf(null) + (1..12).toList(),{ it == grade }, { if (it == null) "All grades" else "Grade $it" }) { grade = it } }
            }
            items(clips) { clip -> ClipRow(vm,clip) { open(clip) } }
            if (saved && clips.isNotEmpty()) item {
                Text("Explore your topics", style = MaterialTheme.typography.titleLarge)
                Chips(clips.map { it.category }.distinct(),{ false },{ it }) { name ->
                    clips.firstOrNull { it.category == name }?.let(open)
                }
            }
            if (total == 0 && !loading && !error) item {
                Column(Modifier.fillMaxWidth().padding(top = 16.dp),Arrangement.spacedBy(12.dp),Alignment.CenterHorizontally) {
                    Pibu()
                    Text(if (saved) stringResource(R.string.empty) else "No videos yet. Try another topic.")
                    Action("Explore Videos") { if (category != null) category = null else go("explore") }
                }
            }
            if (!loading && !error && clips.size < total) item { Action("More videos") { offset = clips.size } }
        }
        if (error) item { Action("Try Again") { retry++ } }
        if (loading) item { LinearProgressIndicator(Modifier.fillMaxWidth()) }
    }
}

// Search only the five bundled demo assets. No search history is recorded.
internal fun offlinePage(lessons: List<Video>, filters: Map<String,String>, saved: Map<String,Boolean>?): Page<Video> {
    val term = filters["q"].orEmpty().trim()
    val matches = lessons.filter { clip ->
        (saved == null || saved[clip.id] == true) &&
            (filters["category"] ?: clip.category) == clip.category &&
            (filters["language"] ?: clip.language) == clip.language &&
            listOfNotNull(clip.title,clip.category,clip.description,clip.objective).any { it.contains(term,ignoreCase = true) }
    }
    return Page(matches,matches.size)
}

internal fun offlineFeed(lessons: List<Video>, selected: String?): List<Video> {
    val start = lessons.indexOfFirst { it.id == selected }
    return if (start <= 0) lessons else lessons.drop(start) + lessons.take(start)
}
