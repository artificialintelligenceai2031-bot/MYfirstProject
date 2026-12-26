package com.pibzu.app

import android.app.Activity
import android.app.KeyguardManager
import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.*
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.*

@Composable
fun Form(content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        Arrangement.spacedBy(15.dp),content = content)
}
@Composable
fun Toggle(label: String, value: Boolean, change: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).clip(RoundedCornerShape(14.dp)).background(Color.White)
        .clickable(role = Role.Switch) { change(!value) }.padding(horizontal = 16.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Text(label,Modifier.weight(1f),style = MaterialTheme.typography.titleMedium)
        Switch(value,onCheckedChange = change)
    }
}

@Composable
fun Avatar(name: String, large: Boolean = false) {
    Box(Modifier.size(if (large) 82.dp else 52.dp).clip(CircleShape).background(Mint), contentAlignment = Alignment.Center) {
        if (name == "Pibu") Pibu(if (large) 72 else 47)
        else Icon(illustration(name).icon,name,Modifier.size(if (large) 56.dp else 32.dp),tint = Teal)
    }
}

@Composable
fun ProfilePage(vm: Family, go: (String) -> Unit) = Form {
    val p = vm.profile
    TopTitle("Profile")
    Row(Modifier.fillMaxWidth().clip(Round).background(Sky).padding(18.dp),
        horizontalArrangement = Arrangement.spacedBy(14.dp),verticalAlignment = Alignment.CenterVertically) {
        Avatar(p?.avatar ?: "Pibu",true)
        Column {
            Text(p?.nickname ?: "Guest",style = MaterialTheme.typography.headlineSmall)
            Text(if (p == null) vm.config.welcome else stringResource(when (p.age_group) {
                "3-5" -> R.string.age_3
                "6-8" -> R.string.age_6
                "9-12" -> R.string.age_9
                else -> R.string.age_13
            }))
        }
    }
    Text("Viewing options",style = MaterialTheme.typography.titleLarge)
    Toggle("High contrast",vm.highContrast) { vm.toggle("contrast",it) }
    Toggle("Less motion",vm.reduceMotion) { vm.toggle("motion",it) }
    Toggle("Subtitles",vm.subtitles) { vm.toggle("captions",it) }
    if (BuildConfig.PHONE_DEMO) {
        Text("Offline demo for adults", style = MaterialTheme.typography.titleLarge)
        Text("Saved videos stay in this session. Accounts, parental controls and reporting require the connected app.")
    } else {
        Toggle("Save mobile data",vm.dataSaver) { vm.toggle("economy",it) }
        Action("Parent area",Icons.Rounded.Lock) { go("login") }
    }
}

@Suppress("DEPRECATION")
@Composable
fun Login(vm: Family, close: () -> Unit, complete: () -> Unit) {
    BackHandler { close() }
    val activity = LocalContext.current as Activity
    val manager = activity.getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager
    val unlock = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == Activity.RESULT_OK) vm.enter(activity, complete)
    }
    Landing(stringResource(R.string.login_title),stringResource(R.string.login_body)) {
        Text("Safe Videos  •  Parental Controls\nAge-Appropriate Learning  •  Privacy Protection",
            textAlign = TextAlign.Center,style = MaterialTheme.typography.bodyMedium)
        if (AccountMode.usb) Text("USB test only. Use invented profiles. No real Google account is needed.")
        if (vm.repo.auth != null) {
            Action(if (AccountMode.usb) "Unlock test family" else stringResource(R.string.google),enabled = !vm.busy) {
                val prompt = if (AccountMode.usb) "Unlock the local test family." else "Confirm your device lock before Google sign-in."
                val intent = manager.createConfirmDeviceCredentialIntent("Parent area",prompt)
                if (intent == null) vm.message = "A parent needs to set a device screen lock first."
                else unlock.launch(intent)
            }
        } else {
            Text("Google sign-in is unavailable in this build.",style = MaterialTheme.typography.bodyMedium)
        }
        TextButton(onClick = close) { Text("Back to Home") }
    }
}

@Composable
fun ParentDashboard(vm: Family, done: () -> Unit) {
    val account = vm.parent ?: return
    var edit by remember { mutableStateOf<Profile?>(null) }
    var editing by remember { mutableStateOf(false) }
    var confirmation by remember { mutableStateOf("") }
    val uri = LocalUriHandler.current
    BackHandler { if (editing) editing = false else done() }
    if (editing) {
        ProfileEditor(vm,edit) { editing = false }
        return
    }
    Form {
        TopTitle("Parent area",done)
        if (AccountMode.usb) Text("Local test family • Use invented details only")
        Text("This area locks when you leave or after four minutes.",style = MaterialTheme.typography.bodyMedium)
        if (BuildConfig.POLICY.startsWith("https://")) TextButton(onClick = { uri.openUri(BuildConfig.POLICY) }) {
            Text("Read the privacy policy")
        }
        when {
            !account.adult_verified -> {
                Text("Verify your adult status",style = MaterialTheme.typography.titleLarge)
                Text("Your Google account is connected. Independent verification is required before you can consent or add a child profile. Contact the service operator to complete verification.")
                Action("Check verification") { vm.perform { vm.refreshParent() } }
            }
            !account.canConsent -> {
                Text("Family access",style = MaterialTheme.typography.titleLarge)
                Text(when {
                    !account.guardian_verified -> "The service operator must verify your authority as a parent or guardian. Contact them to complete or renew verification."
                    !account.family_enabled -> "Child profiles are unavailable in your verified country."
                    else -> "Update Pibzu to review the current family notice."
                })
                Action("Check access") { vm.perform { vm.refreshParent() } }
            }
            !account.consent -> {
                Text("Parental consent",style = MaterialTheme.typography.titleLarge)
                Text("Pibzu uses a nickname, age band, avatar, learning preferences and optional grade to tailor videos. We keep saved videos, safe reactions, comments and settings with the profile. We share daily viewing totals and a random daily ID with Pibzu to apply the limit across devices.")
                Text("You can withdraw consent and delete data here. Do not enter a child's real name, school, address or contact details.")
                if (account.consent_recorded) Text("Review the updated notice to continue using child profiles.")
                key(account.consent_scope) { ToggleConsent { vm.perform {
                    vm.api.post(vm.adult(),"consents",account.consentRequest())
                    vm.refreshParent()
                } } }
            }
            else -> {
                Text("Child profiles", style = MaterialTheme.typography.titleLarge)
                vm.profiles.forEach { child ->
                    val seconds by produceState(0,child.id) { value = vm.today(child) }
                    Surface(shape = Round, color = Color.White) {
                        Column(Modifier.padding(14.dp),verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                Avatar(child.avatar)
                                Column(Modifier.weight(1f)) {
                                    Text(child.nickname,style = MaterialTheme.typography.titleLarge)
                                    Text("Ages ${child.age_group}  •  ${seconds / 60} of ${child.settings.daily_minutes} min today")
                                }
                            }
                            LinearProgressIndicator(progress = { (seconds / (60f*child.settings.daily_minutes.coerceAtLeast(1))).coerceAtMost(1f) },
                                modifier = Modifier.fillMaxWidth())
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Action("Watch",Icons.Rounded.PlayArrow) { vm.perform { vm.switch(child); done() } }
                                TextButton(onClick = { edit = child; editing = true }) { Text("Edit") }
                                IconButton(onClick = { edit = child; confirmation = "Delete profile" }) { Icon(Icons.Rounded.Delete,"Delete ${child.nickname}") }
                            }
                        }
                    }
                }
                Action("Add a profile",Icons.Rounded.Add) { edit = null; editing = true }
            }
        }
        if (account.consent_recorded || account.consent) {
            TextButton(onClick = { confirmation = "Withdraw consent" }) { Text("Withdraw consent") }
        }
        TextButton(onClick = { vm.perform { vm.signOut(); done() } }) { Text("Sign out") }
        TextButton(onClick = { confirmation = "Delete account" }) { Text("Delete account", color = MaterialTheme.colorScheme.error) }
    }
    if (confirmation.isNotEmpty()) AlertDialog(onDismissRequest = { confirmation = "" },
        title = { Text("$confirmation?") },
        text = { Text(when (confirmation) {
            "Delete profile" -> "This permanently removes ${edit?.nickname} and their saved videos and reactions."
            "Delete account" -> "This removes your account, all child profiles and published videos, and requests deletion of remaining data."
            else -> "Child profiles will no longer be accessible. Withdrawal does not delete stored data."
        }) },
        confirmButton = { TextButton(onClick = {
            val choice = confirmation
            confirmation = ""
            vm.perform {
                when (choice) {
                    "Delete profile" -> vm.remove(checkNotNull(edit).id)
                    "Delete account" -> { vm.removeAll(); done() }
                    else -> {
                        vm.api.post(vm.adult(),"consents",mapOf("accepted" to false))
                        vm.switch(null)
                        vm.refreshParent()
                    }
                }
            }
        }) { Text(confirmation) } },
        dismissButton = { TextButton(onClick = { confirmation = "" }) { Text("Cancel") } })
}

@Composable
fun ToggleConsent(accept: () -> Unit) {
    var approved by remember { mutableStateOf(false) }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Checkbox(approved,{ approved = it })
        Text("I am the parent or legal guardian and agree to this use of information.")
    }
    Action("Give consent",enabled = approved,click = accept)
}

fun List<String>.flip(id: String) = if (id in this) this-id else this+id
fun validTime(time: String) = Regex("([01][0-9]|2[0-3]):[0-5][0-9]").matches(time)
fun validName(name: String) = name.trim().matches(Regex("""[\p{L} '\-]{1,24}"""))

@Composable
fun ProfileEditor(vm: Family, child: Profile?, close: () -> Unit) {
    var name by remember { mutableStateOf(child?.nickname.orEmpty()) }
    var avatar by remember { mutableStateOf(child?.avatar ?: "Pibu") }
    var ages by remember { mutableStateOf(child?.age_group ?: "3-5") }
    var grade by remember { mutableStateOf(child?.grade) }
    var languages by remember { mutableStateOf(child?.languages ?: listOf("en")) }
    var topics by remember { mutableStateOf(child?.topics ?: emptyList()) }
    var rules by remember { mutableStateOf(child?.settings ?: Rules()) }
    var minutes by remember { mutableStateOf(rules.daily_minutes.toString()) }
    var creators by remember { mutableStateOf(emptyList<Video>()) }
    val canInteract = ages in listOf("9-12","13-17")
    LaunchedEffect(child) {
        try {
            creators = vm.api.list(vm.repo.headers(child),"feed",emptyMap(),0).items.distinctBy { it.creator_id }
        } catch (e: kotlinx.coroutines.CancellationException) { throw e }
        catch (_: Exception) { vm.message = "Creator options are unavailable." }
    }
    Form {
        TopTitle(if (child == null) "Add a profile" else "Edit profile",close)
        OutlinedTextField(name,{ name = it.take(24) },label = { Text("Nickname only") },singleLine = true,
            isError = name.isNotBlank() && !validName(name),modifier = Modifier.fillMaxWidth())
        Text("Pick an avatar",style = MaterialTheme.typography.titleMedium)
        Row(Modifier.horizontalScroll(rememberScrollState()),Arrangement.spacedBy(8.dp)) {
            listOf("Pibu","Space","Animals","Art and Craft","Robotics").forEach { option ->
                Box(Modifier.clip(CircleShape).border(if (avatar == option) 3.dp else 0.dp,
                    if (avatar == option) Teal else Color.Transparent,CircleShape).clickable(onClickLabel = option) { avatar = option }.padding(5.dp)) {
                    Avatar(option)
                }
            }
        }
        Text("Age group",style = MaterialTheme.typography.titleMedium)
        Chips(listOf("3-5","6-8","9-12","13-17"),{ it == ages },{ it }) { ages = it }
        Text("Grade (optional)",style = MaterialTheme.typography.titleMedium)
        Chips(listOf(null) + (1..12).toList(),{ it == grade },{ it?.toString() ?: "None" }) { grade = it }
        Text("Preferred video languages", style = MaterialTheme.typography.titleMedium)
        Chips(vm.languages,{ it.id in languages },{ it.name }) { languages = languages.flip(it.id) }
        Text("Favourite topics",style = MaterialTheme.typography.titleMedium)
        Chips(vm.categories,{ it.id in topics },{ it.name }) { topics = topics.flip(it.id) }
        Text("Viewing controls",style = MaterialTheme.typography.titleLarge)
        OutlinedTextField(minutes,{ minutes = it.filter(Char::isDigit).take(4) },label = { Text("Daily minutes (0–1440)") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),modifier = Modifier.fillMaxWidth())
        Text("Quiet hours • ${rules.timezone}",style = MaterialTheme.typography.titleMedium)
        Row(Modifier.fillMaxWidth(),Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(rules.bedtime,{ rules = rules.copy(bedtime = it.take(5)) },Modifier.weight(1f),label = { Text("Bedtime") },
                isError = !validTime(rules.bedtime),singleLine = true)
            OutlinedTextField(rules.wake_time,{ rules = rules.copy(wake_time = it.take(5)) },Modifier.weight(1f),label = { Text("Wake time") },
                isError = !validTime(rules.wake_time),singleLine = true)
        }
        Text("Use 24-hour times such as 20:00 and 07:00. Set both to the same time to turn quiet hours off.")
        if (canInteract && vm.config.comments_enabled) Toggle("Safe comments",rules.comments) { rules = rules.copy(comments = it) }
        if (canInteract && vm.config.sharing_enabled && !BuildConfig.LINK_HOST.endsWith(".invalid"))
            Toggle("Share video links",rules.sharing) { rules = rules.copy(sharing = it) }
        Text("Blocked categories",style = MaterialTheme.typography.titleMedium)
        Chips(vm.categories,{ it.id in rules.blocked_categories },{ it.name }) { rules = rules.copy(blocked_categories = rules.blocked_categories.flip(it.id)) }
        val names = creators.associate { it.creator_id to (it.creator_name ?: it.creator_id) }
        if (names.isNotEmpty() || rules.blocked_creators.isNotEmpty()) {
            Text("Blocked creators",style = MaterialTheme.typography.titleMedium)
            Chips((names.keys + rules.blocked_creators).toList(),{ it in rules.blocked_creators },{ names[it] ?: it }) {
                rules = rules.copy(blocked_creators = rules.blocked_creators.flip(it))
            }
        }
        Action("Save profile",Icons.Rounded.Check,
            enabled = !vm.busy && validName(name) && languages.isNotEmpty() && minutes.toIntOrNull() in 0..1440 &&
                validTime(rules.bedtime) && validTime(rules.wake_time)) {
            vm.perform("Please check the profile and sign in again if needed.") {
                val data = mutableMapOf<String,Any>("nickname" to name.trim(),"age_group" to ages,
                    "avatar" to avatar,"languages" to languages,"topics" to topics)
                grade?.let { data["grade"] = it }
                val headers = vm.adult()
                val id = if (child == null) vm.api.create(headers,data).id
                else { vm.api.put(headers,"profiles/${child.id}",data); child.id }
                vm.api.put(headers,"parent/settings",mapOf("profile_id" to id,
                    "daily_minutes" to minutes.toInt(), "bedtime" to rules.bedtime, "wake_time" to rules.wake_time,
                    "timezone" to rules.timezone, "comments" to (canInteract && rules.comments), "sharing" to (canInteract && rules.sharing),
                    "autoplay" to false,"blocked_categories" to rules.blocked_categories,
                    "blocked_creators" to rules.blocked_creators))
                vm.refreshParent()
                if (vm.profile?.id == id) vm.switch(vm.profiles.first { it.id == id })
                close()
            }
        }
    }
}
