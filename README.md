# TS GameOS 0.3

Strato per **Batocera (x86_64)** che fa girare i giochi **PS3** e **Xbox 360** nel modo più leggero possibile anche su PC datati.
Menu, impostazioni, temi, controller e tutte le altre console restano quelli di Batocera: TS GameOS cambia solo come vengono avviati i giochi PS3 e 360.

*Developed by Tommaso Anello — TS Software*

---

## Come funziona

A ogni avvio di un gioco PS3 o 360, `tsgame-launch`:

1. **rileva l'hardware** (CPU, AVX/AVX2, thread, RAM, GPU, Vulkan) e assegna una fascia:

   | Fascia | Requisiti indicativi | Cosa fa |
   |---|---|---|
   | `minimal` | almeno 2 thread, niente AVX o niente Vulkan | risoluzione al 50%, 30 fps, tutte le patch lite; consigliato lo streaming |
   | `low` | 4+ thread, AVX, Vulkan | risoluzione al 75%, 30 fps, patch lite |
   | `mid` | 8+ thread, AVX2 | risoluzione nativa, salta solo le intro |
   | `high` | 12+ thread, AVX2, 16 GB | risoluzione aumentata |

2. **identifica il gioco**: seriale PS3 letto da `PARAM.SFO` (cartelle e ISO), Title ID Xbox 360 dal nome del file (`Gioco [4D5307E6].iso`) oppure da un file `Gioco.iso.titleid` accanto al gioco;
3. **sceglie la strada migliore**:
   - **port ricompilato** nativo, se c'è in `data/recomp_registry.json`: il più leggero in assoluto;
   - **emulatore + profilo lite**: scrive la configurazione *per gioco* (RPCS3 `custom_configs/config_<SERIALE>.yml`, Xenia `config/<TITLEID>.config.toml`) e accende le patch della community che alleggeriscono il gioco (30 fps, niente motion blur, profondità di campo o bloom, salto delle intro);
   - **emulatore standard**, se il gioco non viene identificato;
4. **passa il controllo a `emulatorlauncher` di Batocera**, che gestisce controller, schermo e tutto il resto come sempre.

I file dei giochi **non vengono mai modificati**: le patch agiscono in memoria e la configurazione globale di Batocera resta intatta.

### Forzare una fascia
File `/userdata/system/tsgame/overrides.json`:
```json
{ "global": "low", "BLES00932": "minimal" }
```

## BIOS

**Il sistema non contiene BIOS**: sono codice protetto da copyright dei produttori (anche Batocera non li include). Vanno estratti dalle proprie console. TS GameOS li gestisce così:

```sh
tsgame-bios check                    # cosa manca, console per console
tsgame-bios import /media/USB        # copia nella cartella giusta i BIOS trovati sulla chiavetta (controllo su nome e dimensione)
tsgame-bios ps3-firmware PS3UPDAT.PUP   # installa il firmware PS3 in RPCS3
```

- **PS3**: il firmware `PS3UPDAT.PUP` si scarica gratis dal sito ufficiale PlayStation.
- **Xbox 360**: Xenia non richiede BIOS.
- **Alternative open source già incluse negli emulatori**: GBA (mGBA), Nintendo DS (FreeBIOS di melonDS), Dreamcast (HLE di Flycast), PS1 (HLE di PCSX-ReARMed), Saturn (HLE, compatibilità ridotta).
- Elenco completo e dimensioni attese in `data/bios.json`; si estende aggiungendo voci.

## Grafica delle console (loghi e video del menu)

TS GameOS non contiene loghi o video delle console: sono marchi e opere dei rispettivi proprietari. Come in Batocera, si scaricano da un pacchetto grafico della community scelto da te; prima di usarne uno controllane la licenza.

```sh
tsgame-assets add-source NOME https://.../pacchetto.zip --license "licenza del pacchetto"
tsgame-assets install NOME                 # scarica e installa
tsgame-assets install /media/USB/Grafica   # oppure da chiavetta o da un .zip locale
tsgame-assets install NOME --systems ps3,xbox360 --dry-run   # solo alcune console, senza toccare nulla
tsgame-assets status                       # cosa c'è per ogni console e da dove arriva
tsgame-assets remove ps3                   # torna alla grafica TS
```

- Il pacchetto viene analizzato da solo: per ogni console si sceglie il logo migliore (prima SVG, poi PNG), il video e l'immagine di sfondo, riconoscendo anche i nomi alternativi (`playstation3`, `x360`, `genesis`...; elenco in `data/systems.json`).
- I file vanno in `/userdata/themes/ts-gameos/systems/<console>/` e provenienza e licenza vengono registrate in `systems/credits.json`.
- Un file che hai messo tu a mano non viene sovrascritto (salvo `--force`); un file `.keep` in una cartella la blocca del tutto.
- Le console senza video mostrano l'animazione TS (`data/fallback_video.mp4`); quelle senza logo mostrano il nome scritto.
- Si scaricano solo archivi `.zip` via HTTPS e si estraggono soltanto immagini e video, senza mai uscire dalla cartella del tema.

## Foto e anteprime video dei giochi

Sono già incluse: è lo **scraper di Batocera** (Menu > Impostazioni > Scraper), che scarica copertine, schermate, video e descrizioni per tutte le console, PS3 e Xbox 360 compresi. TS GameOS cambia solo il comando di avvio dei giochi, quindi lo scraper funziona come sempre. Il tema TS mostra la foto e, dopo un secondo, l'anteprima video del gioco selezionato.

## Controller

La configurazione dei joystick è quella di Batocera (Menu > Configura controller) e arriva a RPCS3 e Xenia tramite `emulatorlauncher`, come sempre. Per i **port nativi ricompilati**, che partono senza Batocera, TS GameOS converte le mappature di `es_input.cfg` nel formato SDL (`SDL_GAMECONTROLLERCONFIG`): un pad configurato una volta funziona anche lì.

## Tema TS

`theme/ts-gameos/` è il tema per EmulationStation: nero, giallo e blu, logo TS. Dopo l'installazione si sceglie da Menu > Impostazioni interfaccia > Tema. I file `<console>/theme.xml` nel tema vengono generati da `tsgame-assets` in base alla grafica installata.

## Installazione

**Il modo più semplice è l'immagine pronta per balenaEtcher**: vedi `immagine/LEGGIMI.md` (costruzione automatica su GitHub, un clic, niente da installare).

### A) Su un Batocera già installato (per provarlo subito)
Copia la cartella `tsgameos` sul PC (es. in `/userdata/`), poi via SSH:
```sh
sh /userdata/tsgameos/batocera/install.sh
```
Lo script copia i file in `/userdata/system/tsgame/app` e crea `es_systems_tsgame.cfg`, prendendo i sistemi PS3/360 dal file originale di Batocera e cambiando solo il comando di avvio. Infine riavvia EmulationStation.

### B) Dentro un'immagine personalizzata (il tuo sistema operativo)
1. Clona `batocera.linux` (ramo della versione scelta) e prepara l'ambiente di build secondo la documentazione ufficiale di Batocera.
2. Copia `batocera/package/tsgameos` in `package/batocera/tsgameos/` e metti il contenuto del progetto (`tsgame/`, `data/`, `bin/`, `theme/`) in `package/batocera/tsgameos/src/`.
3. Aggiungi `source "$BR2_EXTERNAL_BATOCERA_PATH/package/batocera/tsgameos/Config.in"` al `Config.in` dei pacchetti e `BR2_PACKAGE_TSGAMEOS=y` alla configurazione x86_64.
4. Inserisci `es_systems_tsgame.cfg` (con `@TSGAME@` sostituito da `/usr/lib/tsgame`) nell'overlay del filesystem in `/usr/share/emulationstation/` oppure modifica direttamente le voci ps3/xbox360 di `es_systems.yml`.
5. Compila la build x86_64.

> Se vuoi distribuire o vendere l'immagine, controlla prima la licenza di Batocera e dei singoli emulatori.

## Cose da verificare sulla tua versione di Batocera

Alcuni dettagli cambiano tra una versione e l'altra di Batocera e degli emulatori. Sono tutti in file di configurazione, senza toccare il codice:

- `data/paths.json`: cartelle di RPCS3 e Xenia (soprattutto Xenia, che su Batocera gira tramite Wine);
- `data/profiles.json`: nomi delle chiavi di configurazione di RPCS3 (`config.yml`) e Xenia Canary (`.config.toml`);
- il supporto di Xenia Canary alle configurazioni per gioco nella cartella `config/`;
- il formato di `patch_config.yml` di RPCS3 (implementato come `hash → patch → titolo → seriale → versione → Enabled`);
- il supporto all'elemento `<video>` nella vista console del tema (`sysvideo`): se la tua versione di EmulationStation non lo mostra, logo e sfondo funzionano comunque;
- la corrispondenza dei tasti tra Batocera e SDL in `tsgame/controllers.py` (`ES_TO_SDL`), da provare con un pad reale su un port ricompilato.

Ogni percorso si può sovrascrivere anche con le variabili d'ambiente `TSGAME_<CHIAVE>` (es. `TSGAME_XENIA_DIR`).

## Comandi utili
```sh
tsgame-hw                                         # hardware rilevato e fascia
tsgame-assets status                              # grafica delle console
tsgame-launch --system ps3 --rom /userdata/roms/ps3/Gioco.ps3 --dry-run   # mostra cosa farebbe, senza avviare
cat /userdata/system/logs/tsgame.log              # registro degli avvii
python3 -m unittest discover -s tests             # test
```

## Port ricompilati
`data/recomp_registry.json` collega un Title ID o un seriale all'eseguibile di un port nativo installato (progetti basati su XenonRecomp/ReXGlue). I port richiedono i file originali del gioco forniti dall'utente: si distribuiscono solo gli strumenti, mai i giochi.

## Limiti
- Su PC senza AVX o con meno di 4 thread girano bene solo i titoli PS3 leggeri; per gli altri la soluzione è lo streaming da un PC più potente (Sunshine + Moonlight).
- Le patch lite esistono solo per i giochi per cui la community le ha scritte.
- Su Linux Xenia è ancora sperimentale.
