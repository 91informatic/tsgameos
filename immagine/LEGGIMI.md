# Creare l'immagine TS GameOS per balenaEtcher

Il risultato è un file `TS-GameOS-<versione>-x86_64.img.gz` da aprire con balenaEtcher e scrivere su una chiavetta o un disco (almeno 16 GB, **tutto il contenuto verrà cancellato**).
Dentro c'è Batocera per PC con TS GameOS già aggiunto: al primo avvio si installa da solo, prima che compaia il menu.

## Modo 1 – Costruzione automatica su GitHub (consigliato: non installi niente)

Il computer di GitHub scarica Batocera, aggiunge TS GameOS e ti dà il file pronto.

1. Crea un account gratuito su github.com (se non ce l'hai).
2. Crea un nuovo repository (pulsante **New**), per esempio `tsgameos`.
   Scegli **Public**: con l'account gratuito i repository privati hanno pochissimo spazio per i file prodotti (l'immagine pesa qualche GB) e la costruzione fallirebbe all'ultimo passo.
3. Nella pagina del repository: **Add file → Upload files**, trascina **tutto il contenuto** della cartella `tsgameos`, compresa la cartella `.github`, e premi **Commit changes**.
4. Apri la scheda **Actions** (se richiesto, premi il pulsante per attivarle), scegli **Crea immagine TS GameOS** → **Run workflow** → **Run workflow**.
   Lascia vuoto il campo dell'indirizzo per usare l'ultima versione stabile di Batocera.
5. Dopo circa 20–40 minuti l'esecuzione diventa verde. Aprila e, in fondo alla pagina in **Artifacts**, scarica **TS-GameOS-x86_64**.
6. Il download è un `.zip`: estrailo e otterrai `TS-GameOS-<versione>-x86_64.img.gz`.
7. Apri **balenaEtcher** → *Flash from file* → scegli il `.img.gz` → scegli la chiavetta → *Flash*.

Il file resta scaricabile per 7 giorni; per crearne uno nuovo basta ripetere il punto 4.
Tienilo per uso personale: se vuoi distribuirlo o venderlo controlla prima la licenza di Batocera.

## Modo 2 – Sul tuo computer

Serve Linux, macOS o Windows con WSL, con `python3`, `gzip` e `mtools` (`sudo apt install mtools`, oppure `brew install mtools`). Scarica l'immagine di Batocera per **PC x86_64** da batocera.org e lancia:

```sh
sh immagine/crea-immagine.sh batocera-x86_64-<versione>.img.gz
```

Non servono permessi di amministratore: lo script modifica l'immagine senza montarla.

## Modo 3 – Senza creare l'immagine

1. Scrivi con Etcher l'immagine ufficiale di Batocera per PC x86_64.
2. Togli e rimetti la chiavetta: compare un'unità **BATOCERA**. Se Windows chiede di **formattare** un'altra unità della chiavetta, premi **Annulla**.
3. Copia nella cartella principale di **BATOCERA** il file `postshare.sh` e la cartella `tsgameos` (dal pacchetto `TS-GameOS-…-chiavetta.zip`). Se c'è già un `postshare.sh`, rinominalo prima in `postshare.orig.sh`.

## Cosa succede al primo avvio

1. Batocera prepara il disco e crea la partizione dei dati.
2. Appena i dati sono pronti, Batocera esegue `postshare.sh`, che installa TS GameOS (strumenti, profili, tema TS, gestione di PS3 e Xbox 360) e imposta il tema **ts-gameos**.
3. Parte il menu, già con l'aspetto TS.

Il registro dell'installazione è in `/userdata/system/logs/tsgame-install.log`. Con una versione nuova di TS GameOS sulla chiavetta l'installazione si ripete da sola; BIOS, giochi e grafica scaricata restano.

## Dopo l'installazione

- **BIOS**: `tsgame-bios import` da una chiavetta.
- **Grafica delle console**: `tsgame-assets install <pacchetto|URL|chiavetta>`.
- **Foto e video dei giochi**: Menu → Scraper.
- **Controller**: Menu → Configura controller.
