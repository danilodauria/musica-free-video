# Musica Free · Video — Danilo D'Auria

I video musicali dei brani di **Musica Free**: le scene nascono dal testo, il testo
è sincronizzato con la voce, ogni video ha titolo, crediti e licenza in sovrimpressione
ed è pronto per essere pubblicato su YouTube.

- **Galleria online e download:** https://musica-free-video-mpedde.freebuff.site
- **Musica Free (brani e testi):** https://danilodauria.github.io/musica-free/
- **Canale YouTube:** https://www.youtube.com/@Danilo-A6Zero

## Crediti legali e licenze

**Testi originali scritti e ideati da Danilo D'Auria.**

**Musica e arrangiamento realizzati con il supporto di strumenti di Intelligenza
Artificiale (Suno AI — piano gratuito, uso non commerciale).**

**Scene: immagini generate con intelligenza artificiale** (Freebuff e Pollinations)
a partire dal testo del brano. Non sono fotografie né disegni di persone reali.
I prompt sono in [`catalogo-video.json`](catalogo-video.json).

I testi di questi video sono distribuiti sotto licenza
**Creative Commons Attribuzione — Non commerciale — Non opere derivate 4.0
Internazionale (CC BY-NC-ND 4.0)**, la stessa licenza di Musica Free.

**È consentito il download e la condivisione gratuita citando l'autore. È vietato
qualsiasi uso commerciale o la modifica del testo senza autorizzazione scritta.**

Il codice del progetto (script, workflow) è distribuito con **licenza MIT**.

Dettagli completi: [`LICENZA-CONTENUTI.md`](LICENZA-CONTENUTI.md) e
[`LICENZA-CODICE-MIT.txt`](LICENZA-CODICE-MIT.txt).

## Video disponibili

| Brano | Durata | Video | Materiali per YouTube |
| --- | --- | --- | --- |
| 01 · Cielo d'acciaio (Riflessioni e Società, 2026) | 3:09 | [Guarda e scarica l'MP4](https://musica-free-video-mpedde.freebuff.site/#video) | [Kit ZIP](https://musica-free-video-mpedde.freebuff.site/download/kit-youtube-cielo-d-acciaio.zip) · [Release GitHub](https://github.com/danilodauria/musica-free-video/releases) |

Per ogni brano il video è pubblicato in tre modi:

1. nella **galleria online** (riproduzione, download MP4, immagini delle scene, testo);
2. come **Release GitHub** (`video-<id>`), con MP4, sottotitoli `.srt`, locandina
   1280×720 e file di testo per YouTube. La Release viene creata dal workflow
   [`.github/workflows/video.yml`](.github/workflows/video.yml);
3. i file pesanti (MP4 e immagini) non stanno nel repository: il repository contiene
   tutto il necessario per ricrearli.

## Come nasce un video

Lo script [`script/crea_video.py`](script/crea_video.py) fa tutto da solo:

1. legge il catalogo ufficiale di Musica Free (testo, tempi misurati, link all'MP3);
2. allinea ogni riga del testo al suo tempo: la riga corrente e quella successiva
   compaiono in basso, la sezione (Strofa, Ritornello, Bridge…) in alto;
3. monta le scene di [`catalogo-video.json`](catalogo-video.json) con movimento
   lento (zoom o panoramica) e dissolvenze;
4. aggiunge la scheda titolo, il marchio "Musica Free" e la scheda finale con
   crediti e licenza;
5. esporta in MP4 Full HD 1920×1080 (H.264 + AAC), più sottotitoli `.srt`,
   locandina 1280×720 e titolo/descrizione/tag per YouTube.

I tempi sono gli stessi del karaoke di Musica Free: niente è inventato.

## Pubblicare su YouTube

La guida completa è in [`youtube/cielo-d-acciaio/guida-rapida.txt`](youtube/cielo-d-acciaio/guida-rapida.txt).
In breve:

1. scarica l'MP4 dalla galleria e caricalo su YouTube Studio;
2. incolla **titolo, descrizione e tag** da
   [`youtube/cielo-d-acciaio/testi-per-youtube.txt`](youtube/cielo-d-acciaio/testi-per-youtube.txt)
   (la descrizione contiene già i capitoli con i tempi);
3. carica i **sottotitoli** `.srt` (sono nel kit ZIP) e la **locandina** 1280×720;
4. nella sezione "Allineamento" dichiara **"Contenuto modificato o sintetico"**:
   immagini e musica sono generate con AI;
5. **non monetizzare**: testo CC BY-NC-ND 4.0 e musica Suno AI (piano gratuito,
   uso non commerciale). Niente annunci né abbonamenti a pagamento.

## Creare un nuovo video

1. **Aggiungi il brano** in `catalogo-video.json` (i campi sono spiegati da soli:
   titolo, numero, anno, tipologia, `mp3`, `outro_da`, e 16 scene con `file`,
   `da`, `a`, `moto`, `descrizione`, `prompt`).
2. **Prepara le immagini** delle scene (16:9, nomi `scena-01.jpg` …), generate
   con AI dai prompt del catalogo, e mettile sul sito della galleria in
   `immagini/<id>/` (oppure in una cartella locale).
3. **Avvia il workflow** da GitHub (Actions → Video musicale → Run workflow,
   inserisci l'id del brano): il video viene creato e allegato a una nuova Release.

Per provarlo sul tuo computer:

```bash
pip install pillow imageio-ffmpeg
python script/crea_video.py --brano cielo-d-acciaio --immagini-dir /percorso/immagini/cielo-d-acciaio
```

Lo script scarica da solo MP3, catalogo e caratteri (Young Serif e Atkinson
Hyperlegible, SIL Open Font License 1.1). Per riusare le clip già create:
`--solo-finale`. Per cambiare qualità o dimensione: `--crf 28` (più alto =
file più piccolo).

## Struttura del repository

```text
musica-free-video/
├── README.md                     # questo file
├── LICENZA-CONTENUTI.md          # CC BY-NC-ND 4.0, crediti e uso non commerciale
├── LICENZA-CODICE-MIT.txt        # licenza MIT del codice
├── catalogo-video.json           # brani configurati: scene, tempi, prompt, link
├── script/
│   └── crea_video.py             # crea MP4, SRT, locandina e testi YouTube
├── youtube/
│   └── cielo-d-acciaio/
│       ├── testi-per-youtube.txt # titolo, descrizione, capitoli, tag
│       └── guida-rapida.txt      # come caricare il video su YouTube
└── .github/
    └── workflows/
        └── video.yml             # crea il video e pubblica la Release
```

## Note tecniche

- Video: 1920×1080, 24 fps, H.264 (yuv420p, `faststart`), audio AAC 160 kbps.
- Nessuna telemetria, nessun account, nessun server: tutto statico.
- I caratteri sono scaricati da Google Fonts al momento della creazione e non
  sono inclusi nel repository.
- Progetto della famiglia **Tecnologia Gentile**: https://danilodauria.github.io/
