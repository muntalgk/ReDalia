<div align="center">

<img src=".github/assets/banner.png" alt="ReDalia" width="720">

# ReDalia

**Un addon per Stremio** con film e serie in italiano, tramite il tuo account TorBox, Real-Debrid o AllDebrid, oppure in P2P senza abbonamento.

### [▶ Provalo sull'istanza pubblica](https://redalia.stream/configure)

[🇬🇧 Read in English](README.md) · **Italiano**

[![CI](https://github.com/muntalgk/redalia/actions/workflows/ci.yml/badge.svg)](https://github.com/muntalgk/redalia/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12+-7A1F3D)](pyproject.toml)
[![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-7A1F3D)](https://github.com/muntalgk/redalia/pkgs/container/redalia)
[![Licenza](https://img.shields.io/badge/licenza-AGPL--3.0-7A1F3D)](LICENSE)

</div>

ReDalia è un addon per [Stremio](https://www.stremio.com) basato su
[Dalia](https://github.com/muntalgk/Dalia), un indice di release italiane. Inserisci la chiave API
del tuo servizio debrid, o scegli il P2P, decidi l'aspetto dei risultati e installa il link che ottieni.

Un'istanza serve quante persone vuoi, ognuna con la propria chiave. Puoi usare
[quella pubblica](https://redalia.stream/configure) o ospitare la tua. ReDalia sta a Dalia come [Zilean](https://github.com/iPromKnight/zilean) sta alle
hashlist di Debrid Media Manager, e [altri addon possono
cercarci dentro](#usarlo-da-altri-addon) come fanno con Zilean.

```text
[TB⚡] ReDalia 2160p
📁 Fallout · S01E03
🎞️ BluRay  🎨 HDR · DV  🧬 HEVC
🎧 🇮🇹 ITA · 🇬🇧 ENG
📦 13.2 GB  🏷️ MeM.GP  🔍 Dalia
```

<img src=".github/assets/configure.it.png" alt="Pagina di configurazione: account, testo dei risultati e anteprima dal vivo">

## Per iniziare

Con [Docker](https://docs.docker.com/get-docker/):

```sh
git clone https://github.com/muntalgk/redalia
cd redalia
docker compose up -d
```

Apri <http://localhost:7166>, incolla la tua chiave API o scegli il P2P, e installa il link in Stremio. Per farlo usare
ad altri, vedi [Istanza pubblica](#istanza-pubblica).

## Funzioni

- **TorBox, Real-Debrid e AllDebrid**, con il file giusto scelto dentro stagioni, serie complete e
  raccolte di film. Quando non è sicuro quale sia, la release non viene mostrata.
- **P2P senza debrid**: nessun account e nessuna chiave, per film ed episodi singoli.
- **Il tuo testo**: quattro stili pronti, o un modello tuo con anteprima dal vivo.
- **I tuoi risultati**: risoluzioni, dimensione massima, ordine e numero.
- **Nessuna chiave salvata**: la configurazione viaggia cifrata nel link dell'addon.
- **Sempre aggiornato**: l'indice si rinnova da solo quando Dalia cambia.
- **Anime** dai cataloghi Kitsu, e speciali numerati come su IMDb.

## Le tue scelte

Si impostano nella [pagina di configurazione](https://redalia.stream/configure), e si cambiano poi dal
pulsante *Configura* dell'addon in Stremio.

| Scelta | Opzioni | All'inizio |
|---|---|---|
| Come guardare | TorBox, Real-Debrid, AllDebrid, o P2P senza debrid. Vedi [le differenze](#le-differenze-tra-i-servizi-debrid) | TorBox |
| Chiave API | Quella del tuo servizio debrid: la pagina ha il link per trovarla. Con il P2P non serve | |
| Testo dei risultati | Classico, Compatto, Completo, Essenziale o [Personalizzato](#testo-personalizzato) | Classico |
| Risoluzioni | 2160p, 1440p, 1080p, 720p, 576p, 480p, e le release che non la dicono | Tutte |
| Ordina per | Qualità o dimensione | Qualità |
| Risultati al massimo | Da 1 a 50. Un'istanza può [cambiare il limite](#configurazione) | 10 |
| Dimensione massima | In GB. Le stagioni di cui non si conoscono ancora i file compaiono sempre | Nessun limite |
| Release non in cache | Scaricarle nel tuo account quando le apri. Non con il P2P | No |
| Lingua | Italiano o inglese, per la pagina e i messaggi | Quella del browser |
| Chiaro o scuro | I colori della pagina, ricordati su ogni dispositivo | Quelli del sistema |

Dopo una modifica installa il nuovo link: quello vecchio tiene le scelte di prima.

## Come funziona

```mermaid
flowchart LR
    A["Stremio chiede<br/>un episodio"] --> B["ReDalia cerca nella<br/>sua copia di Dalia"]
    B --> C["Il servizio debrid<br/>dice cosa è in cache"]
    C --> D["Scegli<br/>un risultato"]
    D --> E["Il video va dal servizio<br/>debrid a te"]
```

Il video non passa mai dal server di ReDalia.

### Senza debrid (P2P)

Scegli *P2P - No debrid* nella pagina di configurazione: non serve nessuna chiave. ReDalia dà il
torrent a Stremio, che lo scarica dalle persone che lo condividono.

- **Il tuo indirizzo IP è visibile** a chi usa lo stesso torrent, e mentre guardi condividi anche tu.
- Serve un'app di Stremio che riproduca i torrent.

### Le differenze tra i servizi debrid

| | TorBox | Real-Debrid e AllDebrid |
|---|---|---|
| Prima del clic | Compaiono solo le release in cache (⚡) | Non dicono cosa è in cache: ⚡ indica ciò che è già nel tuo account |
| Dopo il clic | Parte | Parte se è in cache, altrimenti un breve video avvisa che non lo è e il torrent viene tolto dal tuo account |

Con l'opzione per scaricare le release non in cache, TorBox elenca anche quelle (⏳), e su tutti i
servizi il clic avvia il download nel tuo account.

AllDebrid ti manda un'email la prima volta che una chiave viene usata da un posto nuovo, come questa
istanza: autorizza l'accesso, poi riprova.

> [!NOTE]
> TorBox e AllDebrid sono provati con il servizio vero. Real-Debrid per ora solo con uno simulato: le
> [segnalazioni](https://github.com/muntalgk/redalia/issues) sono benvenute.

## Ospitarlo da sé

### Docker

Basta [quanto scritto sopra](#per-iniziare). Al primo avvio ReDalia scarica Dalia, circa 30 MB;
`http://localhost:7166/health` dice quando è pronto. Per cambiare qualcosa, copia l'esempio e riavvia:

```sh
cp .env.example .env
docker compose up -d
```

| Immagine `ghcr.io/muntalgk/redalia` | Cos'è |
|---|---|
| `latest` | Ultima versione |
| `v0.1.0` | Quella versione |
| `edge` | Ultima modifica a `main` |

La scegli con `REDALIA_VERSION` nel file `.env`. Per aggiornare, vedi [Aggiornare](#aggiornare).

### Windows

La stessa immagine funziona su Windows 10 e 11. Installa
[Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/), aprilo e scrivi in
PowerShell:

```powershell
docker run -d --name redalia --restart unless-stopped -p 7166:7166 -v redalia-data:/app/data ghcr.io/muntalgk/redalia:latest
```

Apri <http://localhost:7166>, crea il link e installalo in Stremio sullo stesso PC: gli altri
dispositivi richiedono un indirizzo HTTPS. ReDalia riparte insieme a Docker Desktop.

### Istanza pubblica

Stremio richiede HTTPS per qualsiasi indirizzo diverso dal computer locale. `compose.public.yaml`
aggiunge [Caddy](https://caddyserver.com), che pensa al certificato. Fai puntare un dominio alla
macchina, apri le porte 80 e 443 e scrivi in `.env`:

```sh
DOMAIN=redalia.example.com
```

```sh
docker compose -f compose.public.yaml up -d
```

<details>
<summary>Con un reverse proxy che hai già</summary>

Usa `compose.yaml`, pubblica la porta solo su questa macchina (`127.0.0.1:7166:7166`), inoltrale il
dominio e imposta in `.env`:

```sh
BASE_URL=https://redalia.example.com
FORWARDED_ALLOW_IPS=172.16.0.0/12
```

I link degli addon sono segreti e compaiono negli indirizzi, quindi disattiva il registro delle
richieste: con nginx, `access_log off;`.

</details>

> [!IMPORTANT]
> - Conserva una copia di `secret.key` nel volume dei dati, o imposta tu `SECRET_KEY`: senza, tutti i
>   link già installati smettono di funzionare.
> - Usa un solo processo: cache e limiti stanno nella sua memoria.
> - Real-Debrid e AllDebrid possono rifiutare le richieste dagli indirizzi di alcuni fornitori di hosting.

### Dal sorgente

Con [uv](https://docs.astral.sh/uv/):

```sh
uv run --no-dev redalia
```

### Aggiornare

Quando esce una nuova versione, la pagina di configurazione lo dice. Link e dati restano.

| Installato con | Per aggiornare |
|---|---|
| `compose.yaml` | `docker compose pull && docker compose up -d` |
| `compose.public.yaml` | `docker compose -f compose.public.yaml pull && docker compose -f compose.public.yaml up -d` |
| Windows | `docker pull ghcr.io/muntalgk/redalia:latest`, `docker rm -f redalia`, poi di nuovo il [primo comando](#windows) |
| Sorgente | `git pull`, poi riavvia ReDalia |

Se `REDALIA_VERSION` nel file `.env` indica una versione precisa, come `v0.1.0`, prima cambiala.

L'avviso lo vede chiunque apra la pagina. `UPDATE_CHECK=false` lo disattiva.

### Opzioni

Per un'istanza privata, `ACCESS_PASSWORD` chiede una password prima di creare un link.

## Configurazione

Tutte le impostazioni sono variabili d'ambiente facoltative, spiegate in
[`.env.example`](.env.example).

| Variabile | Predefinito | Scopo |
|---|---|---|
| `DOMAIN` | | Dominio per `compose.public.yaml` |
| `BASE_URL` | dalla richiesta | Indirizzo pubblico dell'istanza |
| `SECRET_KEY` | generata | Cifra i link degli addon |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Reverse proxy di cui fidarsi |
| `RATE_LIMIT` | `120` | Richieste al minuto, per account debrid o indirizzo |
| `ACCESS_PASSWORD` | | Password per creare un link |
| `DALIA_URL` | Dalia su GitHub | Indirizzo o percorso dell'indice |
| `DALIA_REFRESH_INTERVAL` | `21600` | Secondi tra i controlli di un nuovo indice |
| `ZILEAN_API_ENABLED` | `true` | Fa cercare in Dalia agli [altri addon](#usarlo-da-altri-addon), come fanno con Zilean |
| `TORZNAB_API_ENABLED` | `false` | Aggiunge il [feed Torznab](#usarlo-da-altri-addon), per AIOStreams, Prowlarr, Sonarr e Radarr |
| `METRICS_ENABLED` | `false` | Totali d'uso anonimi per Prometheus su `/metrics` |
| `UPDATE_CHECK` | `true` | Dice nella pagina di configurazione quando esce una [nuova versione](#aggiornare) |
| `ADDON_ID`, `ADDON_NAME` | `community.redalia`, `ReDalia` | Identità dell'addon |
| `MAX_RESULTS` | `50` | Massimo di risultati che un utente può chiedere |
| `HOST`, `PORT` | `0.0.0.0`, `7166` | Indirizzo di ascolto |
| `DATA_DIR` | `data` | Indice e chiave generata |
| `CACHE_TTL` | `300` | Secondi di validità di un controllo della cache |
| `HTTP_TIMEOUT` | `15` | Secondi di attesa per i servizi debrid |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warning` o `error` |

## Testo personalizzato

Scegli *Personalizzato* nella pagina di configurazione e scrivi nome e descrizione dei risultati.

- `{variabile}` viene sostituita dal suo valore.
- `[[ ... ]]` sparisce quando tutte le variabili al suo interno sono vuote.
- Anche le righe rimaste vuote spariscono.

```text
📁 {title}[[ ({year})]][[ · {episode}]]
[[🎞️ {source}  ]][[🧬 {codec}]]
```

| Variabile | Esempio |
|---|---|
| `{addon}` | ReDalia |
| `{service}`, `{service_name}` | TB, TorBox (P2P per entrambe senza debrid) |
| `{cached}` | ⚡ pronta, ⏳ da scaricare, vuota se non si sa |
| `{title}`, `{year}`, `{episode}` | Fallout, 1995 (solo film), S01E03 |
| `{resolution}`, `{source}`, `{hdr}`, `{codec}`, `{audio}` | 2160p, BluRay, HDR · DV, HEVC, Atmos · DD+ |
| `{languages}`, `{flags}` | 🇮🇹 ITA · 🇬🇧 ENG, 🇮🇹 🇬🇧 |
| `{size}` | 13.2 GB, o 45.0 GB (pack) quando il file all'interno non è ancora noto |
| `{group}` | MeM.GP |
| `{release}`, `{filename}` | Nome completo del torrent, e del file |
| `{seeders}` | 12, solo in P2P: quante persone la condividono, secondo i tracker |
| `{index}` | Dalia |

## Usarlo da altri addon

Per guardare qualcosa con ReDalia questa parte non serve: riguarda chi gestisce altri addon.

[Zilean](https://github.com/iPromKnight/zilean) è un servizio di ricerca per torrent. Addon come
Comet gli chiedono "cos'hai per questo titolo?" e ricevono un elenco. ReDalia risponde alla stessa
domanda nello stesso modo, ma cerca in Dalia. Così un addon che sa interrogare Zilean trova anche le
release italiane, senza sapere che Dalia esiste.

| Addon | Come aggiungere ReDalia |
|---|---|
| [Comet](https://github.com/g0ldyy/comet) | `SCRAPE_ZILEAN=true` e `ZILEAN_URL=https://redalia.example.com`. Accetta anche un elenco, per tenere pure Zilean: `ZILEAN_URL='["https://zilean.example.com", "https://redalia.example.com"]'` |
| [AIOStreams](https://github.com/Viren070/AIOStreams) | Serve il feed Torznab, vedi sotto. Aggiungi l'addon Zilean con `https://redalia.example.com` come URL |

Da qui passano solo nomi, dimensioni e hash di Dalia, già pubblici: nessuna chiave API viene chiesta
o mostrata. `ZILEAN_API_ENABLED=false` la disattiva.

### Torznab

Torznab è il formato con cui Prowlarr, Sonarr e Radarr cercano i torrent. Lo usa anche AIOStreams,
persino quando parla con Zilean. È spento: chi gestisce l'istanza lo accende con
`TORZNAB_API_ENABLED=true`. In Prowlarr, Sonarr o Radarr aggiungi un indexer **Generic Torznab** o
**Torznab**:

| Campo | Valore |
|---|---|
| URL | `https://redalia.example.com/torznab` |
| API Path | `/api` |
| API Key | lascia vuoto |
| Categorie | `2000` per i film, `5000` per le serie |

Dalia non ha né seeder né date. I seeder non vengono indicati, e la data mostrata è il giorno in cui
l'istanza ha scaricato l'indice, non l'età della release.

ReDalia nasce per Stremio. Da Sonarr e Radarr la ricerca funziona, ma non possono accorgersi da soli
delle nuove release: senza date, il feed non sa quali sono.

<details>
<summary>Per sviluppatori</summary>

```sh
curl "http://localhost:7166/dmm/filtered?ImdbId=tt12637874&Season=1&Episode=3"
curl "http://localhost:7166/dmm/filtered?Query=fallout"
```

`Query` cerca le parole nel nome della release, in qualsiasi ordine. Funziona anche
`POST /dmm/search` con `{"queryText": "fallout"}`. Gli altri indirizzi di Zilean, come `/imdb`, non
ci sono.

Il feed Torznab risponde a `t=caps`, `t=search`, `t=movie` e `t=tvsearch`, con `q`, `imdbid`, `season`,
`ep`, `cat`, `limit` (fino a 1000) e `offset`:

```sh
curl "http://localhost:7166/torznab/api?t=tvsearch&imdbid=tt12637874&season=1&ep=3"
```

</details>

## Privacy

Con il P2P, chi usa lo stesso torrent vede il tuo indirizzo: vedi
[Senza debrid](#senza-debrid-p2p).

L'istanza non scrive chiavi, link o indirizzi di chi guarda, né su disco né nei log. Se in un
torrent manca il file giusto, scrive nei log il torrent e l'episodio, mai chi l'ha chiesto. Chi la gestisce
potrebbe comunque leggere le chiavi che ci passano: se non ti fidi, ospita la tua. Il tuo indirizzo
viene inviato a TorBox e Real-Debrid, che lo usano per scegliere il server più vicino; AllDebrid non lo chiede. Un'istanza può contare
richieste e account attivi, ma solo come totali. Chiede a GitHub una volta al giorno se è
uscita una nuova versione: `UPDATE_CHECK=false` lo disattiva. Vedi [SECURITY.md](SECURITY.md).

## Contribuire

[CONTRIBUTING.md](CONTRIBUTING.md) spiega come eseguire i test e dove si trovano le cose. Le release
sotto il titolo sbagliato si segnalano a [Dalia](https://github.com/muntalgk/Dalia/issues).

## Avvertenza

ReDalia non ospita e non distribuisce contenuti: cerca in un indice di metadati e parla con l'account
che gli fornisci. Sei responsabile di ciò a cui accedi e del rispetto delle leggi del tuo paese e dei
termini del tuo servizio debrid. Il progetto non è affiliato a Stremio, TorBox, Real-Debrid o AllDebrid.

## Licenza

[AGPL-3.0](LICENSE). La pagina di configurazione usa
[Bricolage Grotesque](https://github.com/ateliertriay/bricolage), con licenza
[SIL Open Font License](redalia/static/font-license.txt).
