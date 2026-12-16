package eu.stgm.lectio.lettore

import android.app.PendingIntent
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.ViewConfiguration
import androidx.annotation.OptIn
import androidx.core.content.IntentCompat
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.ForwardingPlayer
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.CommandButton
import androidx.media3.session.DefaultMediaNotificationProvider
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import eu.stgm.lectio.LectioApp
import eu.stgm.lectio.MainActivity
import eu.stgm.lectio.R
import java.io.File

/**
 * Chi suona davvero: ExoPlayer in un MediaSessionService, così la lezione va avanti a schermo spento, con i comandi in
 * notifica, nella schermata di blocco e dagli auricolari.
 *
 * Fermate, domande e punto di ascolto stanno nella pagina (pc/ui/lettore.js), che riceve il tempo cinque volte al secondo
 * anche quando non si vede. I comandi che arrivano da fuori (notifica, auricolari) passano quindi dalla pagina, come i
 * tasti multimediali sul computer: play a una domanda la salta o la ripete, non prosegue oltre.
 */
@OptIn(UnstableApi::class)
class ServizioLettore : MediaSessionService() {
    private lateinit var exo: ExoPlayer
    private var sessione: MediaSession? = null
    private val principale = Handler(Looper.getMainLooper())

    /** L'apertura, l'ultimo salto e l'ultimo play/pausa chiesti dalla pagina: tornano indietro con ogni evento. */
    private var giro = 0
    private var salto = 0
    private var comando = 0
    private var annunciata = false

    private val battito = object : Runnable {
        override fun run() {
            if (!exo.isPlaying) return
            manda("passo")
            principale.postDelayed(this, PASSO_MS)
        }
    }

    val staSuonando: Boolean get() = exo.isPlaying

    override fun onCreate() {
        super.onCreate()
        exo = ExoPlayer.Builder(this)
            .setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_SPEECH).build(), true)
            .setHandleAudioBecomingNoisy(true)
            .setWakeMode(C.WAKE_MODE_LOCAL)
            .setSeekBackIncrementMs(15_000)
            .setSeekForwardIncrementMs(30_000)
            .build()
        exo.addListener(ascoltatore)
        val apri = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(MainActivity.LETTORE, true),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val indietro = CommandButton.Builder().setDisplayName("Indietro di 15 secondi").setIconResId(R.drawable.ic_meno15).setPlayerCommand(Player.COMMAND_SEEK_BACK).build()
        val avanti = CommandButton.Builder().setDisplayName("Avanti di 30 secondi").setIconResId(R.drawable.ic_piu30).setPlayerCommand(Player.COMMAND_SEEK_FORWARD).build()
        sessione = MediaSession.Builder(this, DaFuori(exo))
            .setSessionActivity(apri)
            .setCustomLayout(listOf(indietro, avanti))
            .setCallback(object : MediaSession.Callback {
                override fun onConnect(session: MediaSession, controller: MediaSession.ControllerInfo): MediaSession.ConnectionResult {
                    // Niente "precedente/successiva": una lezione alla volta, al loro posto -15 e +30.
                    val comandi = MediaSession.ConnectionResult.DEFAULT_PLAYER_COMMANDS.buildUpon()
                        .remove(Player.COMMAND_SEEK_TO_PREVIOUS).remove(Player.COMMAND_SEEK_TO_PREVIOUS_MEDIA_ITEM)
                        .remove(Player.COMMAND_SEEK_TO_NEXT).remove(Player.COMMAND_SEEK_TO_NEXT_MEDIA_ITEM)
                        .build()
                    return MediaSession.ConnectionResult.AcceptedResultBuilder(session).setAvailablePlayerCommands(comandi).build()
                }

                override fun onMediaButtonEvent(session: MediaSession, controllerInfo: MediaSession.ControllerInfo, intent: Intent): Boolean =
                    tastoAuricolari(IntentCompat.getParcelableExtra(intent, Intent.EXTRA_KEY_EVENT, KeyEvent::class.java))
            })
            .build()
        setMediaNotificationProvider(
            DefaultMediaNotificationProvider.Builder(this).setChannelId("ascolto").setChannelName(R.string.canale_ascolto).build()
                .apply { setSmallIcon(R.drawable.ic_notifica) },
        )
        attivo = this
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? = sessione

    /** L'app tolta dai recenti: se non sta suonando, il servizio si chiude (il punto è già salvato). */
    override fun onTaskRemoved(rootIntent: Intent?) {
        if (!exo.playWhenReady || exo.mediaItemCount == 0) stopSelf()
    }

    override fun onDestroy() {
        attivo = null
        principale.removeCallbacksAndMessages(null)
        sessione?.release()
        sessione = null
        exo.release()
        super.onDestroy()
    }

    // --- Dalla pagina (filo principale) ---------------------------------------------------------------

    fun apri(giro: Int, file: File?, titolo: String, sotto: String) {
        this.giro = giro
        salto = 0
        comando = 0
        annunciata = false
        if (file == null) {
            manda("errore")
            return
        }
        val dati = MediaMetadata.Builder().setTitle(titolo).setDisplayTitle(titolo).setArtist(sotto).setSubtitle(sotto).build()
        exo.playWhenReady = false
        exo.setMediaItem(MediaItem.Builder().setUri(Uri.fromFile(file)).setMediaMetadata(dati).build())
        exo.prepare()
    }

    fun vai(giro: Int, salto: Int, secondi: Double) {
        if (giro != this.giro) return
        this.salto = salto
        exo.seekTo((secondi * 1000).toLong())
    }

    fun velocita(giro: Int, v: Double) {
        if (giro == this.giro) exo.setPlaybackSpeed(v.toFloat())
    }

    fun suona(giro: Int, comando: Int) {
        if (giro != this.giro) return
        this.comando = comando
        exo.play()
    }

    fun pausa(giro: Int, comando: Int) {
        if (giro != this.giro) return
        this.comando = comando
        exo.pause()
    }

    fun chiudi(giro: Int) {
        if (giro != this.giro) return
        exo.stop()
        exo.clearMediaItems()
        stopSelf()
    }

    // --- Tasti degli auricolari ---------------------------------------------------------------------------

    private var toccoInAttesa = false
    private val unTocco = Runnable {
        toccoInAttesa = false
        js("window.lectioTasto&&window.lectioTasto('play')")
    }

    /**
     * "Successivo" e "precedente" (il doppio tocco di quasi tutti gli auricolari) saltano di +30 e -15, come sul computer.
     * Il tasto unico degli auricolari col filo: un tocco play/pausa, due avanti. false = ci pensa media3.
     */
    private fun tastoAuricolari(tasto: KeyEvent?): Boolean {
        val azione = when (tasto?.keyCode) {
            KeyEvent.KEYCODE_MEDIA_NEXT, KeyEvent.KEYCODE_MEDIA_SKIP_FORWARD -> "avanti"
            KeyEvent.KEYCODE_MEDIA_PREVIOUS, KeyEvent.KEYCODE_MEDIA_SKIP_BACKWARD -> "indietro"
            KeyEvent.KEYCODE_HEADSETHOOK -> null
            else -> return false
        }
        if (tasto.action != KeyEvent.ACTION_DOWN || tasto.repeatCount > 0) return true
        if (azione != null) {
            js("window.lectioTasto&&window.lectioTasto('$azione')")
        } else if (toccoInAttesa) {
            toccoInAttesa = false
            principale.removeCallbacks(unTocco)
            js("window.lectioTasto&&window.lectioTasto('avanti')")
        } else {
            toccoInAttesa = true
            principale.postDelayed(unTocco, ViewConfiguration.getDoubleTapTimeout().toLong())
        }
        return true
    }

    // --- Alla pagina ----------------------------------------------------------------------------------

    private fun manda(tipo: String) {
        val t = exo.currentPosition.coerceAtLeast(0) / 1000.0
        val durata = exo.duration.takeIf { it != C.TIME_UNSET && it > 0 }?.div(1000.0) ?: 0.0
        js("window.lectioAudio&&window.lectioAudio($giro,'$tipo',$salto,$comando,$t,$durata)")
    }

    private fun js(testo: String) = (application as LectioApp).pagina.esegui(testo)

    private val ascoltatore = object : Player.Listener {
        override fun onIsPlayingChanged(isPlaying: Boolean) {
            principale.removeCallbacks(battito)
            if (isPlaying) principale.post(battito)
        }

        override fun onPlayWhenReadyChanged(playWhenReady: Boolean, reason: Int) {
            // Telefonata, auricolari staccati, pausa dalla notifica. Se l'ha chiesta la pagina, lo sa già.
            if (!playWhenReady && exo.playbackState != Player.STATE_ENDED) manda("pausa")
        }

        override fun onPlaybackStateChanged(playbackState: Int) {
            if (playbackState == Player.STATE_READY && !annunciata) {
                annunciata = true
                manda("pronto")
            }
            if (playbackState == Player.STATE_ENDED) {
                manda("fine")
                exo.pause()
            }
        }

        override fun onPlayerError(error: PlaybackException) = manda("errore")
    }

    /** Il lettore visto da notifica, schermata di blocco e auricolari. */
    private inner class DaFuori(giocatore: Player) : ForwardingPlayer(giocatore) {
        override fun play() {
            if (!exo.playWhenReady || exo.playbackState == Player.STATE_ENDED) js("window.lectioTasto&&window.lectioTasto('play')")
        }

        override fun setPlayWhenReady(playWhenReady: Boolean) = if (playWhenReady) play() else pause()
        override fun seekBack() = js("window.lectioTasto&&window.lectioTasto('indietro')")
        override fun seekForward() = js("window.lectioTasto&&window.lectioTasto('avanti')")
        override fun seekTo(positionMs: Long) = js("window.lectioVaiA&&window.lectioVaiA(${positionMs / 1000.0})")
        override fun seekTo(mediaItemIndex: Int, positionMs: Long) = seekTo(positionMs)
    }

    companion object {
        private const val PASSO_MS = 200L

        /** Il servizio in funzione (stesso processo della pagina). */
        var attivo: ServizioLettore? = null
            private set
    }
}
