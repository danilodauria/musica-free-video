# Video Musica Free — Danilo D'Auria

Repository che ospita i **video musicali** generati dai brani di [Musica Free](https://danilodauria.github.io/musica-free/).
Ogni video è un *Lyric Video*: immagini generate con intelligenza artificiale, animate come riprese da un drone, con il testo che scorre in sincrono con la voce.

Sito: https://danilodauria.github.io/musica-free-video/
Galleria (hosting dei file video): https://musica-free-video-mpedde.freebuff.site/
Canale YouTube: https://www.youtube.com/@Danilo-A6Zero

## Primo video

- **La ferita del rifiuto** — Musica Free, brano 02 (2026) — Lyric Video ufficiale (versione drone)
  - YouTube: https://youtu.be/z244GwC3-eQ
  - Testo in PDF: `testi/la-ferita-del-rifiuto.pdf`
  - Sottotitoli: `sottotitoli/la-ferita-del-rifiuto.srt`

## Licenze

- **Testi**: Creative Commons BY-NC-ND 4.0 (autore Danilo D'Auria). Download e condivisione gratuiti citando l'autore. Vietato l'uso commerciale e la modifica del testo senza autorizzazione scritta.
- **Musica e arrangiamento**: Suno AI (piano gratuito, uso non commerciale).
- **Scene**: immagini generate con intelligenza artificiale.
- **Codice del sito**: MIT (vedi `LICENZA-CODICE-MIT.txt`).

Dettagli: `LICENZA-CONTENUTI.md`.

## Come aggiungere un video

1. Genera il video e il kit (MP4, locandina, SRT, testi per YouTube).
2. Carica i file grandi (MP4, kit ZIP) sul sito di hosting.
3. Aggiungi una voce in `catalogo-video.json` e una scheda in `index.html`.
4. Aggiungi il PDF del testo in `testi/` e i sottotitoli in `sottotitoli/`.

Il catalogo è un file JSON leggibile da tutti: `catalogo-video.json`.
