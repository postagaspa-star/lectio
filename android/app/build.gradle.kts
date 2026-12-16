import org.gradle.process.ExecOperations
import java.io.FileInputStream
import java.util.Properties
import javax.inject.Inject

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
}

// La chiave di firma vive FUORI dal repo e da OneDrive, la stessa per sempre:
// senza, le app già installate non si aggiornano più. Se il file manca (altra
// macchina) la release resta non firmata ma la build non si rompe.
val keystorePropsFile = file("C:/Users/andre/lectio-keys/keystore.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.exists()) {
        FileInputStream(keystorePropsFile).use { load(it) }
    }
}

/** storeFile può essere scritto relativo alla cartella delle chiavi. */
fun fileChiave(percorso: String): File {
    val f = File(percorso)
    return if (f.isAbsolute) f else File(keystorePropsFile.parentFile, percorso)
}

android {
    namespace = "eu.stgm.lectio"
    compileSdk = 35

    defaultConfig {
        applicationId = "eu.stgm.lectio"
        minSdk = 26
        targetSdk = 35
        // Nuova versione = nuovo versionCode, altrimenti l'aggiornamento
        // automatico (GET /api/versione) non la propone.
        versionCode = 10
        versionName = "2.0.1"
    }

    signingConfigs {
        if (keystorePropsFile.exists()) {
            create("release") {
                storeFile = fileChiave(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            isDebuggable = false
            signingConfig =
                if (keystorePropsFile.exists()) signingConfigs.getByName("release") else null
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions {
        jvmTarget = "11"
    }
    buildFeatures {
        buildConfig = true
    }
    packaging {
        resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

// L'interfaccia è quella del computer (pc/ui) più i pezzi del telefono (android/ui): la compone prepara.mjs dentro gli
// asset. Serve Node, come per le prove dell'interfaccia.
abstract class PreparaInterfaccia @Inject constructor(private val esegui: ExecOperations) : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sorgenti: ConfigurableFileCollection

    @get:Internal
    abstract val script: RegularFileProperty

    @get:OutputDirectory
    abstract val dove: DirectoryProperty

    @TaskAction
    fun prepara() {
        esegui.exec { commandLine("node", script.get().asFile.path, dove.get().dir("ui").asFile.path) }
    }
}

val preparaInterfaccia = tasks.register<PreparaInterfaccia>("preparaInterfaccia") {
    sorgenti.from(rootProject.file("../pc/ui"), rootProject.file("ui"))
    script.set(rootProject.file("ui/prepara.mjs"))
}

androidComponents {
    onVariants { it.sources.assets?.addGeneratedSourceDirectory(preparaInterfaccia, PreparaInterfaccia::dove) }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.ktx)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.androidx.media3.exoplayer)
    implementation(libs.androidx.media3.session)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.okhttp)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
}
