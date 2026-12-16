using System.Globalization;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Lectio.Nucleo;
using Lectio.Rete;
using Lectio.Sistema;

namespace Lectio.Motore;

/// <summary>Una risposta per la pagina; <see cref="DaMemoriaDel"/> = dati vecchi perché il server non risponde.</summary>
public sealed record RispostaPonte(int Stato, string Json, DateTimeOffset? DaMemoriaDel = null)
{
    /// <summary>Se c'è, la pagina riceve questi byte (una foto) al posto del JSON.</summary>
    public byte[]? Byte { get; init; }
    public string? TipoContenuto { get; init; }
}

/// <summary>Un avviso di Windows (fumetto dall'icona vicino all'orologio); <see cref="Frammento"/> = cosa apre il clic.</summary>
public sealed record Notifica(string Titolo, string Testo, string? Frammento = null);

/// <summary>
/// Il cuore del programma, senza finestre: collegamento al server (abbinamento, token protetto), richieste della
/// pagina girate al server col token, audio delle lezioni sul computer, novità e avvisi mentre una lezione è in
/// preparazione (una domanda ogni 20 secondi, §11), versioni nuove. Si prova senza Windows Forms.
///
/// Collegamento (§15.5): su un indirizzo https il token parte sempre; su un indirizzo di casa in chiaro (http) parte
/// SOLO dopo aver visto con <c>GET /api/salute</c> (senza token) che <c>server_id</c> è quello salvato
/// all'abbinamento. Se la casa non risponde o non coincide si usa l'indirizzo da fuori casa (https, Tailscale);
/// se non c'è, è come senza rete. Mai l'abbinamento cancellato per un server diverso.
/// </summary>
public sealed class Motore : IDisposable
{
    public static readonly TimeSpan IntervalloPreparazione = TimeSpan.FromSeconds(20);
    public static readonly TimeSpan IntervalloVersione = TimeSpan.FromHours(12);
    public static readonly TimeSpan TempoAbbinamento = TimeSpan.FromSeconds(30);
    public static readonly TimeSpan TempoCaricamento = TimeSpan.FromMinutes(3);

    /// <summary>La correzione di una risposta scritta passa da un modello: può metterci, si aspetta fino a 200 s.</summary>
    public static readonly TimeSpan TempoCorrezione = TimeSpan.FromSeconds(200);

    /// <summary>"Non ho capito" e le opzioni di Com'è andata passano da un modello: una risposta può metterci fino a un minuto.</summary>
    public static readonly TimeSpan TempoChiarimento = TimeSpan.FromSeconds(65);

    /// <summary>"Cambia foto" cerca un'altra immagine in rete: può metterci un paio di minuti.</summary>
    public static readonly TimeSpan TempoCambiaFoto = TimeSpan.FromMinutes(2);

    /// <summary>Un riassunto non ha un elenco da controllare: dopo averlo chiesto si guarda per un po', poi basta.</summary>
    public static readonly TimeSpan AttesaRiassunto = TimeSpan.FromMinutes(10);

    /// <summary>Quanto vale la verifica di <c>server_id</c> su un indirizzo di casa in chiaro.</summary>
    public static readonly TimeSpan DurataVerificaCasa = TimeSpan.FromMinutes(5);

    /// <summary>Le novità più vecchie di così non diventano avvisi (per esempio dopo giorni a computer spento).</summary>
    public static readonly TimeSpan EtaMassimaAvvisi = TimeSpan.FromHours(1);

    /// <summary>§6: al massimo 20 MB a file.</summary>
    public const long MassimoByteFile = 20L * 1024 * 1024;

    /// <summary>§6: i formati che il server legge (le foto HEIC le fa diventare JPEG lui, dalla 1.3.6).</summary>
    public static readonly string[] Estensioni = { ".txt", ".md", ".pdf", ".docx", ".odt", ".rtf", ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif" };

    /// <summary>Contratto §21.1: i file che si aggiungono a una risposta della verifica di prova (foto e PDF).</summary>
    public static readonly string[] EstensioniAllegato = { ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".pdf" };

    private static readonly Regex PercorsoAmmesso = new(@"^api/[A-Za-z0-9_\-/]*$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoNuovaLezione = new(@"^api/lezioni/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoRiprovaLezione = new(@"^api/lezioni/\d+/riprova/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoRisposta = new(@"^api/lezioni/\d+/domande/\d+/risposta/?$", RegexOptions.CultureInvariant);
    // §28: anche una modifica chiesta (o ripresa dopo un errore) accende il giro; la sua stima no.
    private static readonly Regex PercorsoLavoroStudio = new(@"^api/(schemi|simulate)/?$|^api/(schemi|simulate)/\d+/riprova/?$|^api/simulate/\d+/consegna/?$|^api/modifiche/?$|^api/modifiche/\d+/riprova/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoRiassunto = new(@"^api/schemi/\d+/(riassunti|mappe)/?$|^api/(riassunti|mappe)/\d+/riprova/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoChiarimenti = new(@"^api/(chiarimenti|eventi/\d{1,12}/proposte)/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoFotoSchema = new(@"^api/schemi/(\d{1,12})/immagini/(\d{1,6})(/cambia)?/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoSchema = new(@"^api/schemi/(\d{1,12})/?$", RegexOptions.CultureInvariant);
    private static readonly Regex PercorsoPdf = new(@"^api/(schemi|simulate|riassunti)/\d{1,12}/pdf$", RegexOptions.CultureInvariant);
    private static readonly HashSet<string> StatiInLavorazione = new(StringComparer.Ordinal) { "in_coda", "in_preparazione", "in_correzione" };
    private static readonly HashSet<string> TipiFoto = new(StringComparer.OrdinalIgnoreCase) { "image/jpeg", "image/png", "image/webp" };
    private static readonly Regex ServerIdValido = new(@"^[0-9a-fA-F]{32}$", RegexOptions.CultureInvariant);
    private static readonly HashSet<string> TipiMateriale = new(StringComparer.Ordinal) { "verifica", "interrogazione", "appunti", "libro", "altro" };

    private readonly Percorsi percorsi;
    private readonly ClientLectio client;
    private readonly bool clientNostro;
    private readonly Func<DateTimeOffset> orologio;
    private readonly Memoria memoria;
    private readonly object stato = new();
    private readonly SemaphoreSlim sveglia = new(0, 1);
    private readonly SemaphoreSlim giro = new(1, 1);
    private CancellationTokenSource? fine;
    private Task? ciclo;
    private Configurazione config;
    private string? token;
    private int svegliaChiesta;
    private int preparazioneInCorso;
    private EsitoPreparazione? ultimaPreparazione;
    private bool inPreparazione;
    private bool primoGiroFatto;
    private DateTimeOffset? casaVerificataFino;
    private readonly List<DateTimeOffset> riassuntiAttesi = new();

    public Motore(Percorsi percorsi, ClientLectio? client = null, Func<DateTimeOffset>? orologio = null)
    {
        this.percorsi = percorsi;
        clientNostro = client == null;
        this.client = client ?? new ClientLectio();
        this.orologio = orologio ?? (() => DateTimeOffset.Now);
        memoria = new Memoria(percorsi.Memoria);
        config = Archivio.LeggiJson<Configurazione>(percorsi.Config) ?? new Configurazione();
        token = Dpapi.Svela(config.TokenProtetto);
        if (token == null && config.Server != null)
        {
            // Il token non si decifra (copiato da un altro utente o computer): si ricomincia dall'abbinamento.
            config = new Configurazione { TutorialVisto = config.TutorialVisto, TutorialNovitaVisto = config.TutorialNovitaVisto, NovitaViste = config.NovitaViste, Tema = config.Tema, IndirizzoFuori = config.IndirizzoFuori };
        }
        Audio = new CacheAudio(percorsi.Lezioni, this.client);
        Aggiornatore = new Aggiornatore(this.client, Versione.Codice);
        CartellaAggiornamento = percorsi.Aggiornamento;
    }

    public CacheAudio Audio { get; }
    public Aggiornatore Aggiornatore { get; }

    /// <summary>Il controllo delle versioni nuove vale solo per il programma scompattato dallo zip.</summary>
    public bool AggiornamentiAttivi { get; set; }

    /// <summary>Dove si prepara la versione nuova (<c>aggiornamento</c> nella cartella dei dati).</summary>
    public string CartellaAggiornamento { get; set; }

    /// <summary>La versione nuova scaricata, controllata e scompattata: si installa quando Lectio si chiude.</summary>
    public AggiornamentoPronto? Pronta => AggiornamentiAttivi ? Aggiornatore.Pronta(CartellaAggiornamento, Versione.Codice, orologio()) : null;

    /// <summary>Il nome della versione appena installata (primo avvio dopo l'aggiornamento), altrimenti null.</summary>
    public string? AppenaAggiornato { get; private set; }

    /// <summary>Avviato con <c>--diagnosi</c>: la pagina prova audio e invio dei file e scrive l'esito nel diario.</summary>
    public bool Diagnosi { get; set; }

    /// <summary>Solo nelle prove: un tempo massimo uguale per tutte le richieste girate al server.</summary>
    internal TimeSpan? TempoForzato { get; set; }

    public event Action<Notifica>? NuovaNotifica;

    /// <summary>Novità dal server (§11) da passare alla pagina, già in JSON.</summary>
    public event Action<string>? Novita;

    public event Action? StatoCambiato;
    public event Action? TemaCambiato;

    /// <summary>A fine preparazione della versione nuova (riuscita o no).</summary>
    public event Action<EsitoPreparazione>? PreparazioneFinita;

    public bool Abbinato
    {
        get { lock (stato) return config.Server != null && token != null; }
    }

    /// <summary>Il server non riconosce più questo computer (401).</summary>
    public bool NonRiconosciuto { get; private set; }

    /// <summary>null finché non si è provato; poi l'esito dell'ultima richiesta.</summary>
    public bool? ServerRaggiungibile { get; private set; }

    /// <summary>C'è una lezione in coda o in preparazione: si chiede al server ogni 20 secondi.</summary>
    public bool InPreparazione
    {
        get { lock (stato) return inPreparazione; }
    }

    public int GiriFatti { get; private set; }

    /// <summary>
    /// L'indirizzo da fuori casa (https): si usa quando quello di casa non risponde o non è il nostro server. Quello
    /// scritto a mano vale sopra quello mandato dal server; null = nessuno (come senza rete).
    /// </summary>
    public string? IndirizzoFuori
    {
        get { lock (stato) return config.IndirizzoFuori ?? config.IndirizzoFuoriServer; }
    }

    /// <summary>§15.5: l'indirizzo da fuori casa mandato dal server (abbinamento, salute). Solo https; null lo toglie.</summary>
    private void AdottaFuoriCasaDelServer(string? indirizzo)
    {
        string? nuovo = null;
        if (!string.IsNullOrWhiteSpace(indirizzo) && Indirizzo.Normalizza(indirizzo, out var base_, out _) && !InChiaro(base_)) nuovo = base_;
        else if (!string.IsNullOrWhiteSpace(indirizzo)) return; // un indirizzo non valido o in chiaro non si adotta
        lock (stato)
        {
            if (config.Server == null || string.Equals(config.IndirizzoFuoriServer, nuovo, StringComparison.OrdinalIgnoreCase)) return;
            config.IndirizzoFuoriServer = nuovo;
            SalvaConfig();
        }
    }

    private (string? Server, string? Token) Credenziali()
    {
        lock (stato) return (config.Server, token);
    }

    // ---------------- Collegamento: quale indirizzo, e quando il token può partire ----------------

    /// <summary>Un 502/503/504 senza la frase di Lectio viene da Tailscale o da un proxy: il server non c'è, come senza rete.</summary>
    public static bool ComeSenzaRete(Risposta r)
    {
        if (r.Rete) return true;
        if (r.Stato is not (502 or 503 or 504)) return false;
        var corpo = r.Corpo.TrimStart();
        return !corpo.StartsWith('{') || string.IsNullOrEmpty(Json.Leggi<ErroreServer>(corpo)?.Codice);
    }

    /// <summary>Il tempo massimo di una richiesta della pagina: le correzioni delle risposte possono metterci di più.</summary>
    public static TimeSpan TempoPer(string metodo, string percorso)
    {
        if (!metodo.Equals("POST", StringComparison.OrdinalIgnoreCase)) return ClientLectio.TempoMassimo;
        var p = percorso.TrimStart('/').Split('?')[0];
        if (PercorsoRisposta.IsMatch(p)) return TempoCorrezione;
        if (PercorsoChiarimenti.IsMatch(p)) return TempoChiarimento;
        var foto = PercorsoFotoSchema.Match(p);
        return foto.Success && foto.Groups[3].Success ? TempoCambiaFoto : ClientLectio.TempoMassimo;
    }

    private static bool InChiaro(string? server) => server != null && server.StartsWith("http://", StringComparison.OrdinalIgnoreCase);

    /// <summary>Il <c>server_id</c> letto da <c>GET /api/salute</c> SENZA token (null se non risponde o non lo dice).</summary>
    private async Task<string?> LeggiServerIdAsync(string server, CancellationToken annulla = default)
    {
        var r = await client.InviaAsync("GET", server, "api/salute", null, null, TimeSpan.FromSeconds(6), annulla).ConfigureAwait(false);
        if (!r.Ok) return null;
        var id = Json.Leggi<SaluteBreve>(r.Corpo)?.ServerId;
        return id != null && ServerIdValido.IsMatch(id) ? id.ToLowerInvariant() : null;
    }

    /// <summary>
    /// Dove mandare le richieste col token. https: sempre l'indirizzo salvato. http (casa): solo se <c>server_id</c>
    /// coincide (verifica valida 5 minuti); altrimenti l'indirizzo da fuori casa; se non c'è, null = come senza rete.
    /// </summary>
    public async Task<(string? Base, string? Token)> CollegamentoAsync(CancellationToken annulla = default)
    {
        var (server, tok) = Credenziali();
        if (server == null || tok == null) return (null, null);
        if (!InChiaro(server)) return (server, tok);
        string? atteso;
        lock (stato)
        {
            if (casaVerificataFino is DateTimeOffset fino && orologio() < fino) return (server, tok);
            atteso = config.ServerId;
        }
        var visto = await LeggiServerIdAsync(server, annulla).ConfigureAwait(false);
        if (atteso != null && visto != null && string.Equals(atteso, visto, StringComparison.OrdinalIgnoreCase))
        {
            lock (stato) casaVerificataFino = orologio() + DurataVerificaCasa;
            return (server, tok);
        }
        if (visto != null) Log.Avviso("all'indirizzo di casa risponde un altro server: il token non parte");
        var fuori = IndirizzoFuori;
        return fuori == null || string.Equals(fuori, server, StringComparison.OrdinalIgnoreCase) || InChiaro(fuori) ? (null, tok) : (fuori, tok);
    }

    /// <summary>Dopo un problema di rete con l'indirizzo di casa la prossima richiesta ricontrolla chi risponde.</summary>
    private void DimenticaVerifica(string? base_)
    {
        if (!InChiaro(base_)) return;
        lock (stato) casaVerificataFino = null;
    }

    // ---------------- Ciclo in sottofondo ----------------

    public void Avvia()
    {
        if (ciclo != null) return;
        if (AggiornamentiAttivi) AppenaAggiornato = Aggiornatore.LeggiFatto(CartellaAggiornamento);
        fine = new CancellationTokenSource();
        ciclo = Task.Run(() => CicloAsync(fine.Token));
    }

    /// <summary>Un giro subito (apertura della finestra, lezione appena chiesta). Più richieste insieme valgono una.</summary>
    public void Sveglia()
    {
        if (Interlocked.Exchange(ref svegliaChiesta, 1) == 1) return;
        try
        {
            sveglia.Release();
        }
        catch (SemaphoreFullException)
        {
        }
    }

    private async Task CicloAsync(CancellationToken annulla)
    {
        long primaVersione = Environment.TickCount64 + 20_000;
        long prossimaVersione = primaVersione;
        try
        {
            await Task.Delay(TimeSpan.FromSeconds(1), annulla).ConfigureAwait(false);
            while (!annulla.IsCancellationRequested)
            {
                try
                {
                    await GiroAsync(annulla).ConfigureAwait(false);
                    if (AggiornamentiAttivi && Environment.TickCount64 >= prossimaVersione && Credenziali().Server != null)
                    {
                        if (prossimaVersione == primaVersione) PulisciAggiornamento();
                        prossimaVersione = Environment.TickCount64 + (long)IntervalloVersione.TotalMilliseconds;
                        var (base_, _) = await CollegamentoAsync(annulla).ConfigureAwait(false);
                        // Lo zip non ha bisogno del token: se la casa non si verifica si prova lo stesso (lo protegge la firma).
                        var server = base_ ?? Credenziali().Server!;
                        await Aggiornatore.ControllaAsync(server, annulla).ConfigureAwait(false);
                        // Una versione nuova si scarica e si prepara subito, da sola; si installa quando Lectio si chiude.
                        var nuova = Aggiornatore.Disponibile;
                        var gia = Aggiornatore.Pronta(CartellaAggiornamento, Versione.Codice, orologio(), ancheSeFallita: true);
                        if (nuova != null && (gia?.Codice ?? 0) < nuova.Codice) AvviaPreparazione();
                    }
                }
                catch (Exception e) when (e is not OperationCanceledException)
                {
                    Log.Errore("giro in sottofondo", e);
                }
                var attesa = AttesaGiro(InPreparazione, AggiornamentiAttivi && Credenziali().Server != null, Environment.TickCount64, prossimaVersione);
                await sveglia.WaitAsync(attesa, annulla).ConfigureAwait(false);
                Interlocked.Exchange(ref svegliaChiesta, 0);
            }
        }
        catch (OperationCanceledException)
        {
        }
    }

    /// <summary>
    /// Quanto dorme il giro: §11, ogni 20 secondi mentre una lezione è in preparazione, altrimenti mezz'ora (o prima,
    /// se lo sveglia la finestra). Ma mai oltre il prossimo controllo delle versioni, che altrimenti salterebbe:
    /// Lectio di solito resta aperto meno di mezz'ora.
    /// </summary>
    internal static TimeSpan AttesaGiro(bool inPreparazione, bool aggiornamenti, long adessoMs, long prossimaVersioneMs)
    {
        var attesa = inPreparazione ? IntervalloPreparazione : TimeSpan.FromMinutes(30);
        if (!aggiornamenti) return attesa;
        var mancano = TimeSpan.FromMilliseconds(Math.Max(1000, prossimaVersioneMs - adessoMs));
        return mancano < attesa ? mancano : attesa;
    }

    /// <summary>
    /// <c>GET /api/novita?dopo_id=</c> → avvisi per le lezioni pronte o non riuscite; poi <c>GET /api/lezioni</c> per
    /// sapere se ce n'è ancora una in preparazione (e togliere dal computer l'audio delle lezioni eliminate).
    /// Al primo giro dopo l'avvio, se non c'è ancora un cursore (o è 0), si prende solo il cursore: niente avvisi
    /// vecchi. Le novità più vecchie di un'ora non diventano avvisi.
    /// </summary>
    public async Task GiroAsync(CancellationToken annulla = default)
    {
        if (!Abbinato) return;
        if (!await giro.WaitAsync(0, annulla).ConfigureAwait(false)) return;
        try
        {
            GiriFatti++;
            var primo = !primoGiroFatto;
            var (base_, tok) = await CollegamentoAsync(annulla).ConfigureAwait(false);
            if (base_ == null || tok == null)
            {
                ServerRaggiungibile = false;
                return;
            }
            long? cursore;
            lock (stato) cursore = config.CursoreNovita;
            var percorso = "api/novita?dopo_id=" + (cursore ?? 0).ToString(CultureInfo.InvariantCulture);
            var r = await client.InviaAsync("GET", base_, percorso, tok, null, annulla: annulla).ConfigureAwait(false);
            Annota(r, base_);
            if (r.Ok && Json.Leggi<List<VoceNovita>>(r.Corpo) is List<VoceNovita> voci)
            {
                primoGiroFatto = true;
                var soloCursore = cursore == null || (cursore == 0 && primo);
                var massimo = voci.Count == 0 ? cursore ?? 0 : Math.Max(cursore ?? 0, voci.Max(v => v.Id));
                var nuove = soloCursore ? new List<VoceNovita>() : voci.Where(v => v.Id > cursore).OrderBy(v => v.Id).ToList();
                if (cursore == null || massimo != cursore)
                {
                    lock (stato)
                    {
                        config.CursoreNovita = massimo;
                        SalvaConfig();
                    }
                }
                var adesso = orologio();
                foreach (var v in nuove.Where(v => Recente(v, adesso)))
                {
                    if (NotificaPer(v) is Notifica n) NuovaNotifica?.Invoke(n);
                }
                foreach (var _ in nuove.Where(v => v.Tipo is "riassunto_pronto" or "riassunto_errore" or "mappa_pronta" or "mappa_errore")) RiassuntoArrivato();
                if (nuove.Count > 0) Novita?.Invoke(Json.Scrivi(nuove));
            }
            if (ComeSenzaRete(r) || r.Stato == 401) return;

            var l = await client.InviaAsync("GET", base_, "api/lezioni", tok, null, annulla: annulla).ConfigureAwait(false);
            Annota(l, base_);
            if (l.Ok && Json.Leggi<List<LezioneBreve>>(l.Corpo) is List<LezioneBreve> lezioni)
            {
                memoria.Salva("GET api/lezioni", l.Corpo, orologio());
                ImpostaPreparazione(lezioni.Any(x => x.InLavorazione) || await StudioInLavorazioneAsync(base_, tok, annulla).ConfigureAwait(false));
                Audio.TogliAssenti(lezioni.Select(x => x.Id));
            }
        }
        finally
        {
            giro.Release();
        }
    }

    /// <summary>
    /// Uno schema, una verifica, un riassunto o una modifica (§28) in lavorazione tengono acceso il giro ogni 20 secondi,
    /// come le lezioni. Le modifiche si chiedono con <c>?attive=1</c>: un server che non le conosce (404) vale "niente".
    /// </summary>
    private async Task<bool> StudioInLavorazioneAsync(string base_, string tok, CancellationToken annulla)
    {
        if (RiassuntiInAttesa()) return true;
        foreach (var elenco in new[] { "api/schemi", "api/simulate", "api/modifiche?attive=1" })
        {
            var r = await client.InviaAsync("GET", base_, elenco, tok, null, annulla: annulla).ConfigureAwait(false);
            if (r.Ok && Json.Nodo(r.Corpo) is JsonArray righe && righe.Any(x => x is JsonObject o && StatiInLavorazione.Contains(Json.Testo(o["stato"]) ?? ""))) return true;
        }
        return false;
    }

    private bool RiassuntiInAttesa()
    {
        var adesso = orologio();
        lock (stato)
        {
            riassuntiAttesi.RemoveAll(s => s <= adesso);
            return riassuntiAttesi.Count > 0;
        }
    }

    private void RiassuntoChiesto(string corpo)
    {
        if (Json.Nodo(corpo) is not JsonObject o || !StatiInLavorazione.Contains(Json.Testo(o["stato"]) ?? "")) return;
        var scade = orologio() + AttesaRiassunto;
        lock (stato) riassuntiAttesi.Add(scade);
    }

    private void RiassuntoArrivato()
    {
        lock (stato)
        {
            if (riassuntiAttesi.Count > 0) riassuntiAttesi.RemoveAt(0);
        }
    }

    /// <summary>Una novità è recente se ha meno di un'ora; senza data si considera recente.</summary>
    public static bool Recente(VoceNovita v, DateTimeOffset adesso) =>
        !DateTimeOffset.TryParse(v.Quando, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var quando) || adesso - quando <= EtaMassimaAvvisi;

    /// <summary>
    /// Le novità che diventano un avviso di Windows; le altre (scheda aggiornata, file letto, file messo da Lectio in
    /// una cartella: <c>materiale_in_cartella</c>, aspetto §42.8) si vedono nella pagina.
    /// </summary>
    public static Notifica? NotificaPer(VoceNovita v)
    {
        var frammento = v.LezioneId is long id ? "lezione/" + id.ToString(CultureInfo.InvariantCulture) : null;
        var schemi = v.MateriaId is long m ? "materia/" + m.ToString(CultureInfo.InvariantCulture) + "/schemi" : null;
        var simulate = v.MateriaId is long n ? "materia/" + n.ToString(CultureInfo.InvariantCulture) + "/simulate" : null;
        // §28: una modifica porta alla lezione (se è di una lezione), altrimenti alla materia.
        var modifica = frammento ?? (v.MateriaId is long k ? "materia/" + k.ToString(CultureInfo.InvariantCulture) : null);
        return v.Tipo switch
        {
            "modifica_pronta" => new Notifica(Testo(v.Testo, "La modifica è pronta"), "Fai clic per aprirla.", modifica),
            "modifica_errore" => new Notifica(Testo(v.Testo, "La modifica non è riuscita"), "Fai clic per vedere cosa è successo.", modifica),
            "schema_pronto" => new Notifica(Testo(v.Testo, "Lo schema è pronto"), "Fai clic per aprirlo.", schemi),
            "schema_errore" => new Notifica(Testo(v.Testo, "Lo schema non è riuscito"), "Fai clic per vedere cosa è successo.", schemi),
            "riassunto_pronto" => new Notifica(Testo(v.Testo, "Il riassunto è pronto"), "Fai clic per aprire gli schemi.", schemi),
            "riassunto_errore" => new Notifica(Testo(v.Testo, "Il riassunto non è riuscito"), "Fai clic per aprire gli schemi.", schemi),
            "mappa_pronta" => new Notifica(Testo(v.Testo, "La mappa è pronta"), "Fai clic per aprire gli schemi.", schemi),
            "mappa_errore" => new Notifica(Testo(v.Testo, "La mappa non è riuscita"), "Fai clic per aprire gli schemi.", schemi),
            "simulata_pronta" => new Notifica(Testo(v.Testo, "La verifica di prova è pronta"), "Fai clic per aprirla.", simulate),
            "simulata_corretta" => new Notifica(Testo(v.Testo, "Ho corretto la verifica di prova"), "Fai clic per vedere com'è andata.", simulate),
            "simulata_errore" => new Notifica(Testo(v.Testo, "La verifica di prova non è riuscita"), "Fai clic per vedere cosa è successo.", simulate),
            "lezione_pronta" => new Notifica(Testo(v.Testo, "La lezione è pronta"), "Fai clic per ascoltarla.", frammento),
            "lezione_errore" => new Notifica(Testo(v.Testo, "La lezione non è riuscita"), "Fai clic per vedere cosa è successo.", frammento),
            "materiale_errore" => new Notifica(Testo(v.Testo, "Un file non si è letto"), "Fai clic per vedere cosa è successo.", null),
            "tetto_vicino" => new Notifica(Testo(v.Testo, "Hai quasi raggiunto il tetto del mese"), "Con la voce gratis le lezioni costano solo il testo.", "impostazioni"),
            _ => null,
        };

        static string Testo(string? t, string predefinito) => string.IsNullOrWhiteSpace(t) ? predefinito : t.Trim();
    }

    private void ImpostaPreparazione(bool valore)
    {
        bool cambiato;
        lock (stato)
        {
            cambiato = inPreparazione != valore;
            inPreparazione = valore;
        }
        if (cambiato) StatoCambiato?.Invoke();
    }

    private void Annota(Risposta r, string? base_)
    {
        if (ComeSenzaRete(r))
        {
            ServerRaggiungibile = false;
            DimenticaVerifica(base_);
            return;
        }
        ServerRaggiungibile = true;
        var prima = NonRiconosciuto;
        NonRiconosciuto = r.Stato == 401;
        if (prima != NonRiconosciuto) StatoCambiato?.Invoke();
    }

    // ---------------- Stato e abbinamento ----------------

    public JsonObject Stato()
    {
        Configurazione c;
        lock (stato) c = config;
        var scaricate = Audio.Elenco();
        return new JsonObject
        {
            ["abbinato"] = Abbinato,
            ["server"] = c.Server,
            ["esempio_indirizzo"] = Indirizzo.Esempio,
            ["indirizzo_fuori"] = c.IndirizzoFuori ?? c.IndirizzoFuoriServer,
            ["indirizzo_fuori_a_mano"] = c.IndirizzoFuori != null,
            ["casa_in_chiaro"] = InChiaro(c.Server),
            ["nome_dispositivo"] = c.NomeDispositivo,
            ["nome_suggerito"] = NomeSuggerito(),
            ["non_riconosciuto"] = NonRiconosciuto,
            ["raggiungibile"] = ServerRaggiungibile,
            ["in_preparazione"] = InPreparazione,
            ["versione"] = Versione.Nome,
            ["tutorial_visto"] = c.TutorialVisto,
            ["tutorial_novita_visto"] = c.TutorialNovitaVisto,
            // Visita delle cose nuove già vista, ma prima dell'ultimo giro: si mostrano solo i passi nuovi.
            ["novita_nuove"] = c.TutorialNovitaVisto && c.NovitaViste < Configurazione.GiroNovita,
            ["novita_viste"] = c.NovitaViste,
            ["tema"] = c.Tema ?? "sistema",
            ["diagnosi"] = Diagnosi,
            ["scaricate"] = new JsonArray(scaricate.Select(v => (JsonNode)JsonValue.Create(v.Id)).ToArray()),
            ["byte_scaricate"] = scaricate.Sum(v => v.Byte),
            ["aggiornamento"] = StatoAggiornamento(),
        };
    }

    /// <summary>A che punto è la versione nuova: c'è, si sta scaricando, è pronta da installare, non è riuscita.</summary>
    public JsonObject StatoAggiornamento()
    {
        var nuova = Aggiornatore.Disponibile;
        var preparata = ultimaPreparazione;
        var pronta = Pronta;
        return new JsonObject
        {
            ["attivo"] = AggiornamentiAttivi,
            ["disponibile"] = nuova?.Nome,
            ["in_corso"] = Volatile.Read(ref preparazioneInCorso) == 1,
            ["pronta"] = pronta?.Nome,
            ["errore"] = preparata?.Ok == false && pronta == null ? preparata.Errore : null,
        };
    }

    public static string NomeSuggerito()
    {
        var macchina = Environment.MachineName;
        return string.IsNullOrWhiteSpace(macchina) ? "Computer di Andrea" : "Computer " + macchina;
    }

    /// <summary><c>POST /api/abbina</c> con il codice a 8 cifre; il token si salva cifrato con DPAPI, e con lui <c>server_id</c>.</summary>
    public async Task<JsonObject> AbbinaAsync(string? indirizzo, string? codice, string? nome)
    {
        if (!Indirizzo.Normalizza(indirizzo, out var server, out var erroreIndirizzo)) return Errore(erroreIndirizzo!, "indirizzo");
        var cifre = new string((codice ?? "").Where(char.IsAsciiDigit).ToArray());
        if (cifre.Length != 8) return Errore("Il codice ha 8 cifre: controlla di averle scritte tutte.", "codice");
        var nomeDispositivo = string.IsNullOrWhiteSpace(nome) ? NomeSuggerito() : nome.Trim();
        if (nomeDispositivo.Length > 60) nomeDispositivo = nomeDispositivo[..60];

        var corpo = new JsonObject { ["codice"] = cifre, ["nome"] = nomeDispositivo, ["tipo"] = "pc" }.ToJsonString();
        var r = await client.InviaAsync("POST", server, "api/abbina", null, corpo, TempoAbbinamento).ConfigureAwait(false);
        if (ComeSenzaRete(r)) return Errore("Non riesco a raggiungere il server a questo indirizzo. Controlla l'indirizzo e la connessione a internet, poi riprova.", "rete");
        if (r.Stato == 401) return Errore("Il codice non è giusto oppure è scaduto (vale 15 minuti). Creane uno nuovo e riprova.", "codice");
        if (r.Stato == 429) return Errore("Troppi codici sbagliati di fila. Aspetta un quarto d'ora, crea un codice nuovo e riprova.", "codice");
        if (!r.Ok) return Errore(Frasi.PerRisposta(r.Stato, r.Corpo), "server");
        var risposta = Json.Leggi<RispostaAbbina>(r.Corpo);
        if (string.IsNullOrWhiteSpace(risposta?.Token)) return Errore("Il server ha risposto in modo strano: riprova, e se succede ancora va controllato il server.", "server");
        var serverId = risposta!.ServerId != null && ServerIdValido.IsMatch(risposta.ServerId) ? risposta.ServerId.ToLowerInvariant() : await LeggiServerIdAsync(server).ConfigureAwait(false);

        lock (stato)
        {
            // Tema, visita guidata e indirizzo da fuori casa sono di questo computer: restano anche ricollegandolo.
            config = new Configurazione
            {
                Server = server,
                TokenProtetto = Dpapi.Proteggi(risposta.Token!),
                DispositivoId = risposta.DispositivoId,
                NomeDispositivo = nomeDispositivo,
                AbbinatoIl = orologio(),
                ServerId = serverId,
                TutorialVisto = config.TutorialVisto,
                TutorialNovitaVisto = config.TutorialNovitaVisto,
                NovitaViste = config.NovitaViste,
                Tema = config.Tema,
                IndirizzoFuori = config.IndirizzoFuori,
            };
            token = risposta.Token;
            casaVerificataFino = InChiaro(server) && serverId != null ? orologio() + DurataVerificaCasa : null;
            primoGiroFatto = false;
            SalvaConfig();
        }
        AdottaFuoriCasaDelServer(risposta.IndirizzoFuoriCasa);
        memoria.Svuota();
        SvuotaFoto();
        NonRiconosciuto = false;
        ServerRaggiungibile = true;
        Log.Info("computer collegato al server");
        StatoCambiato?.Invoke();
        Sveglia();
        return new JsonObject { ["ok"] = true };
    }

    /// <summary>
    /// Scollega questo computer: prova a revocare il token sul server, poi dimentica collegamento, dati e lezioni
    /// scaricate. Se qualche lezione è ancora in uso e non si toglie, lo dice.
    /// </summary>
    public async Task<JsonObject> ScollegaAsync()
    {
        long? id;
        lock (stato) id = config.DispositivoId;
        bool revocato = false;
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        if (base_ != null && tok != null && id != null)
        {
            var r = await client.InviaAsync("DELETE", base_, "api/dispositivi/" + id.Value.ToString(CultureInfo.InvariantCulture), tok, null, TimeSpan.FromSeconds(8)).ConfigureAwait(false);
            revocato = r.Ok || r.Stato is 401 or 404;
        }
        lock (stato)
        {
            config = new Configurazione { TutorialVisto = config.TutorialVisto, TutorialNovitaVisto = config.TutorialNovitaVisto, NovitaViste = config.NovitaViste, Tema = config.Tema, IndirizzoFuori = config.IndirizzoFuori };
            token = null;
            inPreparazione = false;
            casaVerificataFino = null;
            riassuntiAttesi.Clear();
            SalvaConfig();
        }
        memoria.Svuota();
        SvuotaFoto();
        var rimaste = Audio.Svuota();
        NonRiconosciuto = false;
        Log.Info(revocato ? "computer scollegato" : "computer scollegato solo qui: il server non ha confermato");
        StatoCambiato?.Invoke();
        var esito = new JsonObject { ["ok"] = true, ["revocato_sul_server"] = revocato, ["lezioni_rimaste"] = rimaste };
        if (!revocato)
        {
            esito["avviso"] = "Questo computer è scollegato, ma il server di casa non ha risposto: lì risulta ancora collegato. Toglilo dal telefono, nelle impostazioni.";
        }
        else if (rimaste > 0)
        {
            esito["avviso"] = "Scollegato. Alcune lezioni scaricate non si sono tolte perché erano in uso: chiudi Lectio e riaprilo, si toglieranno dopo.";
        }
        return esito;
    }

    /// <summary>
    /// L'indirizzo da fuori casa scritto a mano (§15.5): deve essere https. Vuoto = si torna a quello che manda il server.
    /// </summary>
    public JsonObject ImpostaFuoriCasa(string? indirizzo)
    {
        if (string.IsNullOrWhiteSpace(indirizzo))
        {
            lock (stato)
            {
                config.IndirizzoFuori = null;
                SalvaConfig();
            }
            return new JsonObject { ["ok"] = true, ["indirizzo_fuori"] = IndirizzoFuori, ["indirizzo_fuori_a_mano"] = false };
        }
        if (!Indirizzo.Normalizza(indirizzo, out var base_, out var errore)) return Errore(errore!, "indirizzo");
        if (InChiaro(base_)) return Errore("L'indirizzo da fuori casa deve essere sicuro, cioè cominciare con https.", "indirizzo");
        lock (stato)
        {
            config.IndirizzoFuori = base_;
            SalvaConfig();
        }
        return new JsonObject { ["ok"] = true, ["indirizzo_fuori"] = base_, ["indirizzo_fuori_a_mano"] = true };
    }

    public JsonObject SegnaTutorialVisto()
    {
        lock (stato)
        {
            config.TutorialVisto = true;
            SalvaConfig();
        }
        return new JsonObject { ["ok"] = true };
    }

    public JsonObject SegnaTutorialNovitaVisto()
    {
        lock (stato)
        {
            config.TutorialNovitaVisto = true;
            config.NovitaViste = Configurazione.GiroNovita;
            SalvaConfig();
        }
        return new JsonObject { ["ok"] = true };
    }

    /// <summary>Il tema scelto: null = come Windows.</summary>
    public string? TemaScelto
    {
        get { lock (stato) return config.Tema; }
    }

    public JsonObject ImpostaTema(string? tema)
    {
        if (tema is not ("sistema" or "chiaro" or "scuro")) return Errore("Il tema può essere come il sistema, chiaro o scuro.", "non_valido");
        lock (stato)
        {
            config.Tema = tema == "sistema" ? null : tema;
            SalvaConfig();
        }
        TemaCambiato?.Invoke();
        return new JsonObject { ["ok"] = true, ["tema"] = tema };
    }

    // ---------------- Le richieste della pagina ----------------

    /// <summary>
    /// Gira una richiesta della pagina al server, col token. Le letture riuscite si conservano; se il server non
    /// risponde (o risponde Tailscale al posto suo), una lettura riceve l'ultima copia con la sua data. Una modifica
    /// finita col tempo scaduto ha un esito sconosciuto (504, <c>esito_sconosciuto</c>): non si dice "senza rete",
    /// così la pagina controlla prima di rimandarla. Una lezione chiesta accende il giro ogni 20 secondi.
    /// </summary>
    public async Task<RispostaPonte> InoltraAsync(string metodo, string percorso, string? query, string? corpo)
    {
        metodo = metodo.ToUpperInvariant();
        percorso = percorso.TrimStart('/');
        if (!PercorsoAmmesso.IsMatch(percorso) || percorso.Contains("//", StringComparison.Ordinal)
            || percorso.StartsWith("api/abbina", StringComparison.OrdinalIgnoreCase))
        {
            return ErrorePonte(404, Frasi.RichiestaSconosciuta, "non_trovato");
        }
        if (metodo is not ("GET" or "POST" or "PUT" or "PATCH" or "DELETE")) return ErrorePonte(405, Frasi.RichiestaSconosciuta, "non_valido");
        if (!Abbinato) return ErrorePonte(401, Frasi.NonCollegato, "non_abbinato");

        var completo = percorso + (string.IsNullOrEmpty(query) || query == "?" ? "" : (query.StartsWith('?') ? query : "?" + query));
        var chiave = "GET " + completo;
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        Risposta r;
        if (base_ == null || tok == null)
        {
            r = Risposta.SenzaRete;
        }
        else
        {
            // GET senza corpo; DELETE col corpo solo se la pagina lo manda (§4: {"conferma":true}); il resto sempre JSON.
            var corpoDaMandare = metodo switch
            {
                "GET" => null,
                "DELETE" => string.IsNullOrWhiteSpace(corpo) ? null : corpo,
                _ => string.IsNullOrWhiteSpace(corpo) ? "{}" : corpo,
            };
            r = await client.InviaAsync(metodo, base_, completo, tok, corpoDaMandare, TempoForzato ?? TempoPer(metodo, percorso)).ConfigureAwait(false);
            Annota(r, base_);
        }
        if (r.Scaduta && metodo != "GET")
        {
            return ErrorePonte(504, "Il server ci sta mettendo troppo e non so se ha ricevuto la richiesta. Controllo prima di riprovare.", "esito_sconosciuto");
        }
        if (ComeSenzaRete(r))
        {
            if (metodo == "GET" && memoria.Leggi(chiave) is Memoria.Voce voce) return new RispostaPonte(200, voce.Corpo, voce.SalvataIl);
            return ErrorePonte(503, Frasi.ServerIrraggiungibile, "rete");
        }
        if (r.Ok)
        {
            var testo = string.IsNullOrWhiteSpace(r.Corpo) ? "{}" : r.Corpo;
            if (metodo == "GET") memoria.Salva(chiave, testo, orologio());
            // §15.5: ogni salute col token porta l'indirizzo da fuori casa scelto sul server (se Andrea non ne ha scritto uno).
            if (metodo == "GET" && percorso == "api/salute" && Json.Nodo(testo) is System.Text.Json.Nodes.JsonObject salute && salute.ContainsKey("indirizzo_fuori_casa"))
            {
                AdottaFuoriCasaDelServer(Json.Testo(salute["indirizzo_fuori_casa"]));
            }
            if (metodo == "GET" && completo == "api/lezioni" && Json.Leggi<List<LezioneBreve>>(testo) is List<LezioneBreve> lezioni)
            {
                Audio.TogliAssenti(lezioni.Select(x => x.Id));
            }
            TogliFotoCambiate(metodo, percorso);
            var riassunto = metodo == "POST" && PercorsoRiassunto.IsMatch(percorso);
            if (riassunto) RiassuntoChiesto(testo);
            if (metodo == "POST" && (PercorsoNuovaLezione.IsMatch(percorso) || PercorsoRiprovaLezione.IsMatch(percorso) || PercorsoLavoroStudio.IsMatch(percorso) || riassunto))
            {
                ImpostaPreparazione(true);
                Sveglia();
            }
            return new RispostaPonte(r.Stato, testo);
        }
        return new RispostaPonte(r.Stato, ErroreLeggibile(r).ToJsonString());
    }

    // ---------------- Foto degli schemi e PDF ----------------

    /// <summary>
    /// La foto di uno schema, come byte per la pagina. Si chiede al server e se ne tiene una copia; se il server non
    /// risponde vale la copia, così uno schema già aperto si rilegge anche senza rete.
    /// </summary>
    public async Task<RispostaPonte> ImmagineSchemaAsync(long schema, int n)
    {
        if (!Abbinato) return ErrorePonte(401, Frasi.NonCollegato, "non_abbinato");
        var file = FileFoto(schema, n);
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        if (base_ != null && tok != null)
        {
            var percorso = "api/schemi/" + schema.ToString(CultureInfo.InvariantCulture) + "/immagini/" + n.ToString(CultureInfo.InvariantCulture);
            var r = await client.LeggiByteAsync(base_, percorso, tok).ConfigureAwait(false);
            var come = r.ComeRisposta;
            Annota(come, base_);
            if (r.Ok && r.Byte.Length > 0)
            {
                ConservaFoto(file, r.Byte);
                return new RispostaPonte(200, "{}") { Byte = r.Byte, TipoContenuto = r.Tipo != null && TipiFoto.Contains(r.Tipo) ? r.Tipo : "image/jpeg" };
            }
            if (!ComeSenzaRete(come) && !r.Ok)
            {
                if (r.Stato == 404) CancellaFile(file);
                return new RispostaPonte(r.Stato, ErroreLeggibile(come).ToJsonString());
            }
        }
        try
        {
            if (File.Exists(file)) return new RispostaPonte(200, "{}") { Byte = await File.ReadAllBytesAsync(file).ConfigureAwait(false), TipoContenuto = "image/jpeg" };
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            Log.Errore("foto dello schema non letta", e);
        }
        return ErrorePonte(503, Frasi.ServerIrraggiungibile, "rete");
    }

    /// <summary>I byte di un PDF del server (schema, verifica, riassunto), oppure l'errore da mostrare. Solo quei percorsi.</summary>
    public async Task<(byte[]? Dati, JsonObject? Errore)> LeggiPdfAsync(string? percorso)
    {
        if (percorso == null || !PercorsoPdf.IsMatch(percorso)) return (null, Errore(Frasi.RichiestaSconosciuta, "non_trovato"));
        if (!Abbinato) return (null, Errore(Frasi.NonCollegato, "non_abbinato"));
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        if (base_ == null || tok == null) return (null, Errore(Frasi.ServerIrraggiungibile, "rete"));
        var r = await client.LeggiByteAsync(base_, percorso, tok, TempoCaricamento).ConfigureAwait(false);
        var come = r.ComeRisposta;
        Annota(come, base_);
        if (ComeSenzaRete(come)) return (null, Errore(Frasi.ServerIrraggiungibile, "rete"));
        if (!r.Ok) return (null, ErroreLeggibile(come));
        if (r.Byte.Length == 0) return (null, Errore("Il server ha risposto in modo strano. Riprova tra poco.", "errore"));
        return (r.Byte, null);
    }

    private string FileFoto(long schema, int n) =>
        Path.Combine(percorsi.Immagini, "schema-" + schema.ToString(CultureInfo.InvariantCulture) + "-" + n.ToString(CultureInfo.InvariantCulture) + ".jpg");

    private static void ConservaFoto(string file, byte[] dati)
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);
            File.WriteAllBytes(file, dati);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            Log.Errore("foto dello schema non conservata", e);
        }
    }

    private static void CancellaFile(string file)
    {
        try
        {
            File.Delete(file);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            Log.Errore("foto dello schema non tolta", e);
        }
    }

    /// <summary>Una foto cambiata o tolta, o uno schema cancellato: la copia sul computer non vale più.</summary>
    private void TogliFotoCambiate(string metodo, string percorso)
    {
        var foto = PercorsoFotoSchema.Match(percorso);
        if (foto.Success && (metodo == "DELETE" || (metodo == "POST" && foto.Groups[3].Success)))
        {
            CancellaFile(FileFoto(long.Parse(foto.Groups[1].Value, CultureInfo.InvariantCulture), int.Parse(foto.Groups[2].Value, CultureInfo.InvariantCulture)));
            return;
        }
        var schema = PercorsoSchema.Match(percorso);
        if (metodo != "DELETE" || !schema.Success || !Directory.Exists(percorsi.Immagini)) return;
        foreach (var f in Directory.GetFiles(percorsi.Immagini, "schema-" + schema.Groups[1].Value + "-*.jpg")) CancellaFile(f);
    }

    private void SvuotaFoto()
    {
        try
        {
            if (Directory.Exists(percorsi.Immagini)) Directory.Delete(percorsi.Immagini, recursive: true);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            Log.Errore("foto degli schemi non tolte", e);
        }
    }

    /// <summary>
    /// Un file trascinato o scelto nella pagina → <c>POST /api/materie/{id}/materiale</c> in multipart (§6).
    /// La pagina manda i byte; il programma controlla formato e dimensione prima di spedire.
    /// <paramref name="cartellaId"/> (contratto §27): la cartella scelta da Andrea, mandata come testo; senza, la
    /// sceglie Lectio sul server dopo aver letto il file.
    /// </summary>
    public async Task<RispostaPonte> CaricaFileAsync(long? materiaId, string? tipo, string? titolo, string? data, string? nomeFile, byte[]? dati, long? cartellaId = null)
    {
        if (!Abbinato) return ErrorePonte(401, Frasi.NonCollegato, "non_abbinato");
        if (materiaId is not long id || id <= 0) return ErrorePonte(422, "Scegli prima la materia.", "non_valido");
        if (cartellaId is long c0 && c0 <= 0) return ErrorePonte(422, "Questa cartella non c'è nella materia.", "non_valido");
        if (dati == null || dati.Length == 0) return ErrorePonte(422, "Il file è vuoto oppure non è arrivato al programma. Riprova.", "non_valido");
        if (dati.LongLength > MassimoByteFile) return ErrorePonte(413, "Il file è troppo grande: il massimo è 20 MB.", "troppo_grande");
        var nome = Path.GetFileName((nomeFile ?? "").Trim());
        var estensione = Path.GetExtension(nome).ToLowerInvariant();
        if (nome.Length == 0 || !Estensioni.Contains(estensione))
        {
            return ErrorePonte(422, "Questo tipo di file non lo leggo. Usa PDF, Word, ODT, RTF, testo o una foto JPG, PNG, WEBP o HEIC.", "non_valido");
        }
        if (tipo != null && !TipiMateriale.Contains(tipo)) return ErrorePonte(422, "Scegli che cos'è: verifica, interrogazione, appunti o libro.", "non_valido");
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        if (base_ == null || tok == null) return ErrorePonte(503, "Il file non è arrivato al server di casa. Controlla la connessione e riprova.", "rete");

        var multipart = new MultipartFormDataContent();
        var file = new ByteArrayContent(dati);
        file.Headers.ContentType = new MediaTypeHeaderValue(TipoFile(estensione));
        multipart.Add(file, "file", nome);
        if (!string.IsNullOrWhiteSpace(tipo)) multipart.Add(new StringContent(tipo), "tipo");
        if (!string.IsNullOrWhiteSpace(titolo)) multipart.Add(new StringContent(titolo.Trim()), "titolo");
        if (!string.IsNullOrWhiteSpace(data)) multipart.Add(new StringContent(data.Trim()), "data");
        if (cartellaId is long cartella) multipart.Add(new StringContent(cartella.ToString(CultureInfo.InvariantCulture)), "cartella_id");

        var percorso = "api/materie/" + id.ToString(CultureInfo.InvariantCulture) + "/materiale";
        var r = await client.InviaContenutoAsync("POST", base_, percorso, tok, multipart, TempoForzato ?? TempoCaricamento).ConfigureAwait(false);
        Annota(r, base_);
        if (r.Scaduta) return ErrorePonte(504, "Il server ci sta mettendo troppo: guarda tra poco nel materiale se il file è arrivato prima di rimandarlo.", "esito_sconosciuto");
        if (ComeSenzaRete(r)) return ErrorePonte(503, "Il file non è arrivato al server di casa. Controlla la connessione e riprova.", "rete");
        if (r.Ok) return new RispostaPonte(r.Stato, string.IsNullOrWhiteSpace(r.Corpo) ? "{}" : r.Corpo);
        return new RispostaPonte(r.Stato, ErroreLeggibile(r).ToJsonString());
    }

    /// <summary>
    /// Contratto §21.1: una foto o un PDF aggiunto alla risposta <paramref name="domanda"/> della verifica di prova
    /// <paramref name="simulataId"/>. Va al server in multipart (<c>n</c> e <c>file</c>); i controlli che il server
    /// fa comunque (al massimo 4 per domanda, verifica non ancora consegnata) li dice lui con la sua frase.
    /// </summary>
    public async Task<RispostaPonte> CaricaAllegatoAsync(long? simulataId, int? domanda, string? nomeFile, byte[]? dati)
    {
        if (!Abbinato) return ErrorePonte(401, Frasi.NonCollegato, "non_abbinato");
        if (simulataId is not long id || id <= 0 || domanda is not int n || n <= 0) return ErrorePonte(422, "Questa domanda non c'è nella verifica.", "non_valido");
        if (dati == null || dati.Length == 0) return ErrorePonte(422, "Il file è vuoto oppure non è arrivato al programma. Riprova.", "non_valido");
        if (dati.LongLength > MassimoByteFile) return ErrorePonte(413, "Il file è troppo grande: il massimo è 20 MB.", "troppo_grande");
        var nome = Path.GetFileName((nomeFile ?? "").Trim());
        var estensione = Path.GetExtension(nome).ToLowerInvariant();
        if (nome.Length == 0 || !EstensioniAllegato.Contains(estensione))
        {
            return ErrorePonte(422, "Questo tipo di file non lo leggo. Usa una foto JPG, PNG, WEBP o HEIC, oppure un PDF.", "non_valido");
        }
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        if (base_ == null || tok == null) return ErrorePonte(503, "Il file non è arrivato al server di casa. Controlla la connessione e riprova.", "rete");

        var multipart = new MultipartFormDataContent();
        multipart.Add(new StringContent(n.ToString(CultureInfo.InvariantCulture)), "n");
        var file = new ByteArrayContent(dati);
        file.Headers.ContentType = new MediaTypeHeaderValue(TipoFile(estensione));
        multipart.Add(file, "file", nome);

        var percorso = "api/simulate/" + id.ToString(CultureInfo.InvariantCulture) + "/allegati";
        var r = await client.InviaContenutoAsync("POST", base_, percorso, tok, multipart, TempoForzato ?? TempoCaricamento).ConfigureAwait(false);
        Annota(r, base_);
        if (r.Scaduta) return ErrorePonte(504, "Il server ci sta mettendo troppo: riapri la verifica e guarda se il file è arrivato prima di rimandarlo.", "esito_sconosciuto");
        if (ComeSenzaRete(r)) return ErrorePonte(503, "Il file non è arrivato al server di casa. Controlla la connessione e riprova.", "rete");
        if (r.Ok) return new RispostaPonte(r.Stato, string.IsNullOrWhiteSpace(r.Corpo) ? "{}" : r.Corpo);
        return new RispostaPonte(r.Stato, ErroreLeggibile(r).ToJsonString());
    }

    public static string TipoFile(string estensione) => estensione switch
    {
        ".txt" => "text/plain",
        ".md" => "text/markdown",
        ".pdf" => "application/pdf",
        ".docx" => "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".odt" => "application/vnd.oasis.opendocument.text",
        ".rtf" => "application/rtf",
        ".jpg" or ".jpeg" => "image/jpeg",
        ".png" => "image/png",
        ".webp" => "image/webp",
        ".heic" => "image/heic",
        ".heif" => "image/heif",
        _ => "application/octet-stream",
    };

    // ---------------- Audio delle lezioni ----------------

    /// <summary>
    /// L'audio di una lezione sul computer, pronto per il lettore: legge la lezione (e la tiene per quando non c'è
    /// rete), scarica l'MP3 col token se manca e restituisce l'indirizzo nella cartella virtuale. Senza rete (o con
    /// Tailscale che risponde al posto del server) va bene l'audio già scaricato.
    /// </summary>
    public async Task<RispostaPonte> ScaricaLezioneAsync(long id)
    {
        if (!Abbinato) return ErrorePonte(401, Frasi.NonCollegato, "non_abbinato");
        var percorso = "api/lezioni/" + id.ToString(CultureInfo.InvariantCulture);
        var (base_, tok) = await CollegamentoAsync().ConfigureAwait(false);
        var r = base_ == null || tok == null ? Risposta.SenzaRete : await client.InviaAsync("GET", base_, percorso, tok, null).ConfigureAwait(false);
        if (base_ != null) Annota(r, base_);
        if (ComeSenzaRete(r))
        {
            if (Audio.Di(id) is VoceCache gia) return Ok(gia.Nome, gia.Byte);
            return ErrorePonte(503, "Senza rete puoi ascoltare solo le lezioni già scaricate sul computer.", "rete");
        }
        if (!r.Ok) return new RispostaPonte(r.Stato, ErroreLeggibile(r).ToJsonString());
        memoria.Salva("GET " + percorso, r.Corpo, orologio());
        var lezione = Json.Leggi<LezioneBreve>(r.Corpo);
        if (lezione == null) return ErrorePonte(502, "Il server ha risposto in modo strano. Riprova tra poco.", "errore");
        if (lezione.Stato != "pronta") return ErrorePonte(409, "Questa lezione non è ancora pronta da ascoltare.", "conflitto");
        var esito = await Audio.ScaricaAsync(base_!, tok!, id, lezione.Audio).ConfigureAwait(false);
        if (!esito.Ok)
        {
            // L'audio non arriva (rete caduta a metà, Tailscale senza server) ma ce n'è una copia: si ascolta quella.
            if (esito.Stato is 502 or 503 or 504 && Audio.Di(id) is VoceCache vecchia) return Ok(vecchia.Nome, vecchia.Byte);
            return ErrorePonte(esito.Stato, esito.Errore ?? "Non riesco a scaricare la lezione. Riprova.", esito.Stato == 503 ? "rete" : "errore");
        }
        return Ok(esito.Nome!, esito.Byte);

        static RispostaPonte Ok(string nome, long byteFile) =>
            new(200, new JsonObject { ["ok"] = true, ["url"] = CacheAudio.Url(nome), ["byte"] = byteFile }.ToJsonString());
    }

    public JsonObject StatoScaricamento(long id)
    {
        var parte = Audio.Avanzamento(id);
        var gia = Audio.Di(id);
        return new JsonObject
        {
            ["in_corso"] = parte != null,
            ["percentuale"] = parte is double p ? (int)Math.Round(p * 100) : gia != null ? 100 : 0,
            ["scaricata"] = gia != null,
        };
    }

    public JsonObject Scaricate() => new()
    {
        ["lezioni"] = new JsonArray(Audio.Elenco().Select(v => (JsonNode)new JsonObject { ["id"] = v.Id, ["byte"] = v.Byte }).ToArray()),
        ["byte"] = Audio.Totale(),
    };

    public JsonObject TogliLezione(long id) => Audio.Togli(id)
        ? new JsonObject { ["ok"] = true }
        : Errore("Non riesco a toglierla adesso: chiudi la lezione nel lettore e riprova.", "in_uso");

    // ---------------- Aggiornamento ----------------

    /// <summary>
    /// Scarica, controlla e scompatta in sottofondo la versione nuova; a fine lavoro <see cref="PreparazioneFinita"/>.
    /// Si installa poi da sola quando Lectio si chiude (Program.Main).
    /// </summary>
    public bool AvviaPreparazione()
    {
        if (Aggiornatore.Disponibile == null) return false;
        if (Interlocked.Exchange(ref preparazioneInCorso, 1) == 1) return false;
        ultimaPreparazione = null;
        _ = Task.Run(async () =>
        {
            EsitoPreparazione esito;
            try
            {
                esito = await Aggiornatore.PreparaAsync(CartellaAggiornamento, orologio()).ConfigureAwait(false);
            }
            catch (Exception e)
            {
                Log.Errore("preparazione della versione nuova", e);
                esito = new EsitoPreparazione(false, null, "Lo scaricamento non è riuscito. Riprova più tardi.");
            }
            ultimaPreparazione = esito;
            Interlocked.Exchange(ref preparazioneInCorso, 0);
            PreparazioneFinita?.Invoke(esito);
        });
        return true;
    }

    /// <summary>
    /// "Controlla" nelle Impostazioni: chiede subito al server se c'è una versione nuova, senza aspettare il giro (che
    /// guarda 20 secondi dopo l'avvio e poi ogni 12 ore). Se c'è, la scarica e la prepara come fa il giro; la pagina
    /// segue lo scaricamento e alla fine mostra "Aggiorna adesso".
    /// </summary>
    public async Task<JsonObject> ControllaAggiornamentoAsync(CancellationToken annulla = default)
    {
        if (!AggiornamentiAttivi) return Errore("Questa copia di Lectio non si aggiorna da sola.", "non_disponibile");
        var (server, _) = Credenziali();
        if (server == null) return Errore(Frasi.NonCollegato, "non_abbinato");
        var (base_, _) = await CollegamentoAsync(annulla).ConfigureAwait(false);
        // Come il giro: lo zip non ha bisogno del token, se la casa non si verifica si prova lo stesso (lo protegge la firma).
        await Aggiornatore.ControllaAsync(base_ ?? server, annulla).ConfigureAwait(false);
        if (Aggiornatore.UltimoControlloOk != true)
        {
            return Errore("Non riesco a controllare: il server di casa non risponde. Riprova tra poco.", "rete");
        }
        var nuova = Aggiornatore.Disponibile;
        var gia = Aggiornatore.Pronta(CartellaAggiornamento, Versione.Codice, orologio(), ancheSeFallita: true);
        if (nuova != null && (gia?.Codice ?? 0) < nuova.Codice) AvviaPreparazione();
        return new JsonObject { ["ok"] = true, ["aggiornamento"] = StatoAggiornamento() };
    }

    /// <summary>Al primo controllo dopo l'avvio: via quello che resta dell'aggiornamento di prima (in sottofondo, mai bloccante).</summary>
    private void PulisciAggiornamento()
    {
        try
        {
            Aggiornatore.Pulisci(CartellaAggiornamento, Versione.Codice);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            Log.Errore("pulizia dopo l'aggiornamento", e);
        }
    }

    // ---------------- Aiuti ----------------

    /// <summary>Gli errori arrivano alla pagina sempre nella stessa forma: la frase (mai un codice HTTP) e il <c>codice</c>.</summary>
    private static JsonObject ErroreLeggibile(Risposta r)
    {
        var codice = Json.Leggi<ErroreServer>(r.Corpo.TrimStart().StartsWith('{') ? r.Corpo : null)?.Codice;
        var o = new JsonObject { ["errore"] = Frasi.PerRisposta(r.Stato, r.Corpo), ["codice"] = codice ?? "errore" };
        if (Json.Nodo(r.Corpo) is JsonObject originale)
        {
            foreach (var (k, v) in originale)
            {
                if (k is "errore" or "codice") continue;
                o[k] = v?.DeepClone();
            }
        }
        return o;
    }

    private static JsonObject Errore(string frase, string codice) => new() { ["errore"] = frase, ["codice"] = codice };

    private static RispostaPonte ErrorePonte(int stato, string frase, string codice) => new(stato, Errore(frase, codice).ToJsonString());

    private void SalvaConfig()
    {
        try
        {
            Archivio.ScriviJson(percorsi.Config, config);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException)
        {
            Log.Errore("configurazione non salvata", e);
        }
    }

    public void Dispose()
    {
        try
        {
            fine?.Cancel();
        }
        catch (ObjectDisposedException)
        {
        }
        fine?.Dispose();
        if (clientNostro) client.Dispose();
    }
}
