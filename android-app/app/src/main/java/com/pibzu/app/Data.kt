package com.pibzu.app

import android.app.Activity
import android.app.Application
import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.datastore.preferences.preferencesDataStore
import androidx.room.*
import androidx.work.*
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.firebase.FirebaseApp
import com.google.firebase.appcheck.FirebaseAppCheck
import com.google.firebase.appcheck.playintegrity.PlayIntegrityAppCheckProviderFactory
import com.google.firebase.FirebaseOptions
import com.google.firebase.auth.FirebaseAuth
import com.google.firebase.auth.GoogleAuthProvider
import dagger.hilt.android.HiltAndroidApp
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.tasks.await
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*
import retrofit2.http.Query
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

data class DeletionReceipt(val deleted_profile_ids: List<String>? = null)
data class Page<T>(val items: List<T>, val total: Int, val next_offset: Int? = null)
data class Config(
    val guest_limit: Int = 5, val comments_enabled: Boolean = false,
    val sharing_enabled: Boolean = false, val maintenance: Boolean = false,
    val welcome: String = "Little Videos. Big Wonders.", val theme: String = "sky",
    val video_quality: Int = 720
)
data class Quiz(val question: String, val options: List<String>, val answer: Int, val explanation: String?)
data class Video(
    val id: String, val title: String, val description: String?, val category: String,
    val video_url: String, val hls_url: String?, val subtitle_url: String?, val thumbnail_url: String?,
    val duration_seconds: Double, val creator_id: String, val creator_name: String?,
    val language: String, val quiz: Quiz?, val objective: String?, val grade: Int?, val saved: Boolean
)
data class Topic(val id: String, val name: String, val active: Boolean = true)
data class Parent(
    val uid: String, val adult_verified: Boolean, val consent: Boolean,
    val guardian_verified: Boolean = false, val family_enabled: Boolean = false,
    val consent_recorded: Boolean = false, val consent_version: String? = null, val consent_scope: String? = null
) {
    val canConsent get() = adult_verified && guardian_verified && family_enabled &&
        consent_version == "family-2" && !consent_scope.isNullOrBlank()
    fun consentRequest(): Map<String, Any> {
        check(canConsent)
        return mapOf("accepted" to true, "version" to checkNotNull(consent_version), "scope" to checkNotNull(consent_scope))
    }
}
data class ScreenTime(val day: String, val source: String, val elapsed_ms: Long)
data class SharedTime(val profile: Profile, val day: String, val other_ms: Long?, val own_ms: Long?, val break_required: Boolean = false)
data class Profile(
    val nickname: String, val age_group: String, val avatar: String,
    val grade: Int?, val languages: List<String>, val topics: List<String>,
    val id: String, val settings: Rules
) {
    val little get() = age_group == "3-5"
    val teen get() = age_group == "13-17"
}
data class Rules(
    val daily_minutes: Int = 30, val bedtime: String = "20:00", val wake_time: String = "07:00",
    val timezone: String = ZoneId.systemDefault().id, val comments: Boolean = false,
    val sharing: Boolean = false, val autoplay: Boolean = false,
    val blocked_creators: List<String> = emptyList(), val blocked_categories: List<String> = emptyList()
) {
    fun restTime(now: ZonedDateTime = ZonedDateTime.now(ZoneId.of(timezone))): Boolean {
        val time = now.toLocalTime().toString().take(5)
        return when {
            bedtime > wake_time -> time >= bedtime || time < wake_time
            bedtime < wake_time -> time >= bedtime && time < wake_time
            else -> false
        }
    }
}
data class Comment(val id: String, val text: String)
typealias HeadersMap = Map<String, String>

internal fun signedHeaders(idToken: String, profileId: String?, appToken: String?): HeadersMap = buildMap {
    require(idToken.isNotBlank())
    put("Authorization", "Bearer $idToken")
    profileId?.let { put("X-Profile-Id", it) }
    appToken?.let {
        require(it.isNotBlank())
        put("X-Firebase-AppCheck", it)
    }
}
interface Service {
    @GET("app-config") suspend fun config(): Config
    @GET("{type}") suspend fun topics(@Path("type") type: String, @Query("offset") offset: Int): Page<Topic>
    @GET("{source}") suspend fun list(
        @HeaderMap headers: HeadersMap, @Path("source") source: String,
        @QueryMap query: Map<String, String>, @Query("offset") offset: Int
    ): Page<Video>
    @GET("videos/{id}") suspend fun video(@HeaderMap headers: HeadersMap, @Path("id") id: String): Video
    @GET("videos/{id}/comments") suspend fun comments(@HeaderMap headers: HeadersMap, @Path("id") id: String): Page<Comment>
    @GET("me") suspend fun me(@HeaderMap headers: HeadersMap): Parent
    @POST("profiles/{id}/screen-time")
    suspend fun syncTime(@HeaderMap headers: HeadersMap, @Path("id") id: String, @Body sample: ScreenTime): SharedTime
    @GET("profiles") suspend fun profiles(@HeaderMap headers: HeadersMap, @Query("offset") offset: Int): Page<Profile>
    @POST("profiles") suspend fun create(@HeaderMap headers: HeadersMap, @Body body: Map<String, @JvmSuppressWildcards Any>): Profile
    @POST("account/delete") suspend fun deleteAccount(@HeaderMap headers: HeadersMap): DeletionReceipt
    @POST suspend fun post(@HeaderMap headers: HeadersMap, @Url path: String, @Body body: Map<String, @JvmSuppressWildcards Any>)
    @PUT suspend fun put(@HeaderMap headers: HeadersMap, @Url path: String, @Body body: Map<String, @JvmSuppressWildcards Any>)
    @DELETE("profiles/{id}") suspend fun delete(@HeaderMap headers: HeadersMap, @Path("id") id: String)
}
val Context.prefs by preferencesDataStore("pibzu")
@Singleton
class Repository @Inject constructor(@ApplicationContext val context: Context) {
    val api = Retrofit.Builder().baseUrl(BuildConfig.API + "api/v1/")
        .client(OkHttpClient.Builder().followRedirects(false).build())
        .addConverterFactory(GsonConverterFactory.create()).build().create(Service::class.java)
    private val firebase: FirebaseApp? by lazy {
        if (listOf(BuildConfig.FIREBASEAPIKEY, BuildConfig.FIREBASEPROJECT, BuildConfig.FIREBASEAPPID, BuildConfig.WEBCLIENTID).any { it.isBlank() }) null
        else {
            val app = FirebaseApp.getApps(context).firstOrNull() ?: FirebaseApp.initializeApp(context,
                FirebaseOptions.Builder().setApplicationId(BuildConfig.FIREBASEAPPID)
                    .setProjectId(BuildConfig.FIREBASEPROJECT).setApiKey(BuildConfig.FIREBASEAPIKEY).build())
            if (BuildConfig.APP_CHECK) {
                FirebaseAppCheck.getInstance(app).installAppCheckProviderFactory(
                    PlayIntegrityAppCheckProviderFactory.getInstance()
                )
            }
            app
        }
    }
    val auth: FirebaseAuth? by lazy { firebase?.let { FirebaseAuth.getInstance(it) } }
    suspend fun signIn(activity: Activity) {
        val firebase = checkNotNull(auth)
        val option = GetSignInWithGoogleOption.Builder(BuildConfig.WEBCLIENTID).build()
        val credential = CredentialManager.create(activity).getCredential(
            activity, GetCredentialRequest.Builder().addCredentialOption(option).build()
        ).credential
        val google = GoogleIdTokenCredential.createFrom(credential.data)
        val token = GoogleAuthProvider.getCredential(google.idToken, null)
        firebase.currentUser?.reauthenticate(token)?.await() ?: firebase.signInWithCredential(token).await()
        firebase.currentUser?.getIdToken(true)?.await()
    }
    suspend fun headers(profile: Profile? = null, parent: Boolean = false): HeadersMap {
        if (profile == null && !parent) return emptyMap()
        val token = checkNotNull(auth?.currentUser?.getIdToken(false)?.await()?.token)
        val appToken = if (BuildConfig.APP_CHECK) {
            FirebaseAppCheck.getInstance(checkNotNull(firebase)).getAppCheckToken(false).await().token
        } else null
        return signedHeaders(token, profile?.id, appToken)
    }
    suspend fun <T> all(fetch: suspend (Int) -> Page<T>): List<T> {
        val result = mutableListOf<T>()
        do {
            val page = fetch(result.size)
            result.addAll(page.items)
        } while (page.items.isNotEmpty() && result.size < page.total)
        return result
    }
}

// Local viewing totals have no video IDs or content history. Keep only a short window.
@Entity(primaryKeys = ["profile","day"])
data class Usage(val profile: String, val day: String, val millis: Long)
@Dao interface UsageDao {
    @androidx.room.Query("SELECT millis FROM Usage WHERE profile=:id AND day=:day")
    suspend fun millis(id: String, day: String): Long?
    @Upsert suspend fun save(usage: Usage)
    @androidx.room.Query("DELETE FROM Usage WHERE day < :before")
    suspend fun purge(before: String)
    @androidx.room.Query("DELETE FROM Usage WHERE profile=:id")
    suspend fun remove(id: String)
    @androidx.room.Query("DELETE FROM Usage WHERE profile IN (:ids)")
    suspend fun removeProfiles(ids: List<String>)
}
val usageMigration = object : androidx.room.migration.Migration(1, 2) {
    override fun migrate(db: androidx.sqlite.db.SupportSQLiteDatabase) {
        db.execSQL("CREATE TABLE Usage_new (profile TEXT NOT NULL, day TEXT NOT NULL, millis INTEGER NOT NULL, PRIMARY KEY(profile, day))")
        db.execSQL("INSERT INTO Usage_new SELECT profile, day, seconds * 1000 FROM Usage")
        db.execSQL("DROP TABLE Usage")
        db.execSQL("ALTER TABLE Usage_new RENAME TO Usage")
    }
}
@Database(entities = [Usage::class], version = 2, exportSchema = false)
abstract class LocalDb: RoomDatabase() { abstract fun usage(): UsageDao }
class PruneWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        (applicationContext as Pibzu).usage.purge(LocalDate.now().minusDays(2).toString())
        return Result.success()
    }
}
@HiltAndroidApp
class Pibzu : Application() {
    val usage by lazy { Room.databaseBuilder(this, LocalDb::class.java, "totals.db").addMigrations(usageMigration).build().usage() }
    override fun onCreate() {
        super.onCreate()
        WorkManager.getInstance(this).enqueueUniquePeriodicWork("remove-old-totals",
            ExistingPeriodicWorkPolicy.KEEP, PeriodicWorkRequestBuilder<PruneWorker>(1, TimeUnit.DAYS).build())
    }
}
