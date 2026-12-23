#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
crea_video.py — crea un video musicale di Musica Free a partire da un MP3 e dal testo.

Prende il brano dal catalogo ufficiale di Musica Free (testo + tempi misurati),
le scene da catalogo-video.json, l'MP3 ufficiale e le immagini delle scene.
Genera:
  - video MP4 1080p con testo sincronizzato, titolo, crediti e licenza
  - sottotitoli SRT per YouTube
  - locandina 1280x720
  - descrizione YouTube (titolo, testo, capitoli, crediti, licenza, tag)

Licenze:
  - Testi: Danilo D'Auria — CC BY-NC-ND 4.0
  - Musica: Suno AI (piano gratuito, uso non commerciale)
  - Codice: MIT
"""

import argparse
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import textwrap
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Utilita' generali
# ---------------------------------------------------------------------------

def log(*a):
    print(*a, flush=True)


def scarica(url, dest, tentativi=3, timeout=120):
    """Scarica un file (HTTP o percorso locale) e lo salva in dest."""
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    if re.match(r"^https?://", url):
        ultimo = None
        for i in range(tentativi):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "musica-free-video/1.0"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    dati = r.read()
                with open(dest, "wb") as f:
                    f.write(dati)
                return dest
            except Exception as e:  # noqa: BLE001
                ultimo = e
                log(f"  download fallito ({i + 1}/{tentativi}): {url} -> {e}")
        raise RuntimeError(f"Download non riuscito: {url} ({ultimo})")
    # percorso locale o file://
    percorso = url[7:] if url.startswith("file://") else url
    shutil.copyfile(percorso, dest)
    return dest


def ffmpeg_bin():
    """Usa ffmpeg di sistema se c'e', altrimenti quello incluso in imageio-ffmpeg."""
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    sistema = shutil.which("ffmpeg")
    if sistema:
        return sistema
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("ffmpeg non trovato. Installa ffmpeg oppure 'pip install imageio-ffmpeg'.") from e


def esegui(cmd, cwd=None, env=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode != 0:
        log(r.stdout[-4000:])
        raise RuntimeError(f"Comando fallito ({r.returncode}): {' '.join(cmd[:6])} ...")
    return r.stdout


def durata_audio(ffmpeg, mp3):
    out = subprocess.run([ffmpeg, "-hide_banner", "-i", mp3], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if not m:
        raise RuntimeError("Durata dell'MP3 non leggibile")
    h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mi * 60 + s


# ---------------------------------------------------------------------------
# Testo, tempi e sezioni
# ---------------------------------------------------------------------------

def righe_e_tempi(brano):
    """Restituisce (righe, tempi): una riga per ogni voce, comprese le intestazioni [Sezione]."""
    fisiche = [r.strip() for r in str(brano.get("testo", "")).split("\n") if r.strip()]
    tempi = list(brano.get("tempi") or [])
    # Unisce le continuazioni che iniziano con minuscola (testo andato a capo)
    righe = []
    for r in fisiche:
        if r.startswith("["):
            righe.append(r)
            continue
        if righe and not righe[-1].startswith("[") and re.match(r"^[a-zàèéìòù]", r):
            righe[-1] = righe[-1] + " " + r
        else:
            righe.append(r)
    if len(tempi) != len(fisiche) and len(tempi) == len(righe):
        fisiche = righe
    if len(tempi) != len(fisiche):
        raise RuntimeError(
            f"Il brano '{brano.get('id')}' ha {len(fisiche)} righe e {len(tempi)} tempi: non combaciano. "
            "Controlla il catalogo di Musica Free."
        )
    return fisiche, tempi


def leggi_sezioni(righe, tempi, durata, fine_ultima):
    sezioni = []
    for i, r in enumerate(righe):
        if r.startswith("["):
            sezioni.append({"indice": i, "titolo": r.strip("[]").strip(), "inizio": tempi[i]})
    for k, s in enumerate(sezioni):
        s["fine"] = sezioni[k + 1]["inizio"] if k + 1 < len(sezioni) else durata
    return sezioni


def leggi_versi(righe, tempi, durata, fine_ultima):
    """Righe cantate (senza intestazioni) con inizio e fine."""
    versi = []
    for i, r in enumerate(righe):
        if r.startswith("["):
            continue
        inizio = tempi[i]
        fine = tempi[i + 1] if i + 1 < len(tempi) else durata
        if i + 1 < len(tempi) and righe[i + 1].startswith("["):
            fine = tempi[i + 1]
        versi.append({"indice": i, "testo": r, "inizio": inizio, "fine": min(fine, durata)})
    if versi:
        versi[-1]["fine"] = min(max(versi[-1]["fine"], versi[-1]["inizio"] + 1.0), fine_ultima)
    return versi


def fmt_ass(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def fmt_srt(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_mmss(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def a_capo(testo, larghezza):
    righe = textwrap.wrap(testo, width=larghezza, break_long_words=False, break_on_hyphens=False)
    return "\\N".join(righe) if righe else testo


# ---------------------------------------------------------------------------
# Disegno: sfondi, scrim, locandina
# ---------------------------------------------------------------------------

def genera_scrim(percorso, W, H):
    """PNG trasparente: scurisce alto e basso per rendere leggibile il testo."""
    from PIL import Image
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    for y in range(H):
        for x in range(W):
            a = 0
            if y < 200:
                a = int(175 * (1 - y / 200.0) ** 1.5)
            elif y > 560:
                k = min(1.0, (y - 560) / 270.0)
                a = int(242 * (k ** 1.15))
            if a > 0:
                px[x, y] = (6, 11, 16, a)
    img.save(percorso)


def genera_card(percorso, W, H):
    """PNG per le schede (titolo e crediti): velo scuro con vignettatura."""
    from PIL import Image
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    cx, cy = W / 2.0, H / 2.0
    maxd = math.hypot(cx, cy)
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - cx, y - cy) / maxd
            a = int(150 + 85 * (d ** 1.6))
            px[x, y] = (7, 13, 18, min(255, a))
    img.save(percorso)


def font_ttf(percorso, dim):
    from PIL import ImageFont
    return ImageFont.truetype(percorso, dim)


def genera_locandina(immagine, cfg, out, font_titolo, font_testo, font_grassetto, W=1280, H=720):
    """Locandina 1280x720 per YouTube."""
    from PIL import Image, ImageDraw, ImageFilter

    im = Image.open(immagine).convert("RGB")
    # riempie 16:9 e scala a 1280x720
    r = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * r + 0.5), int(im.height * r + 0.5)), Image.LANCZOS)
    left = (im.width - W) // 2
    top = (im.height - H) // 2
    im = im.crop((left, top, left + W, top + H)).convert("RGBA")

    # velo scuro da sinistra e in basso
    velo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(velo)
    for x in range(W):
        k = max(0.0, 1.0 - x / (W * 0.72))
        a = int(215 * (k ** 1.25))
        d.line([(x, 0), (x, H)], fill=(6, 11, 16, a))
    for y in range(H):
        k = max(0.0, (y - H * 0.70) / (H * 0.30))
        a = int(140 * k)
        d.line([(0, y), (W, y)], fill=(6, 11, 16, a))
    im = Image.alpha_composite(im, velo)

    dr = ImageDraw.Draw(im)
    oro = (242, 179, 61, 255)
    bianco = (245, 247, 248, 255)
    tenue = (196, 208, 216, 255)

    # piccola etichetta in alto
    dr.text((70, 60), "M U S I C A   F R E E", font=font_grassetto.font_variant(size=24), fill=oro)
    # titolo su due righe
    titolo = cfg["titolo"].upper()
    parole = titolo.split()
    righe = [titolo]
    if len(titolo) > 11 and len(parole) > 1:
        meta = len(parole) // 2
        righe = [" ".join(parole[:meta]), " ".join(parole[meta:])]
    y = 196
    for riga in righe:
        f = font_titolo.font_variant(size=112 if len(riga) <= 12 else 92)
        dr.text((68, y + 4), riga, font=f, fill=(0, 0, 0, 180))
        dr.text((66, y), riga, font=f, fill=bianco)
        y += 122 if len(riga) <= 12 else 102
    dr.rectangle([70, y + 12, 270, y + 17], fill=oro)
    dr.text((70, y + 36), "Danilo D'Auria", font=font_grassetto.font_variant(size=44), fill=bianco)
    dr.text((70, y + 94), "Lyric Video ufficiale", font=font_testo.font_variant(size=28), fill=tenue)

    # pastiglia in basso a destra
    testo_pill = "MUSICA FREE 2026"
    f = font_grassetto.font_variant(size=22)
    tw = dr.textlength(testo_pill, font=f)
    x0, y0 = W - tw - 92, H - 70
    dr.rounded_rectangle([x0, y0, W - 44, y0 + 44], radius=22, fill=(7, 13, 18, 215), outline=oro, width=2)
    dr.text((x0 + 24, y0 + 9), testo_pill, font=f, fill=oro)

    im.convert("RGB").save(out, "JPEG", quality=90, optimize=True)


# ---------------------------------------------------------------------------
# Sottotitoli ASS e SRT
# ---------------------------------------------------------------------------

def genera_ass(percorso, cfg, sezioni, versi, durata, outro_da):
    """Sottotitoli con grafica: titolo, crediti, sezione, riga corrente e successiva."""
    W, H = 1920, 1080
    oro = "&H003DB3F2"      # #F2B33D
    bianco = "&H00F8F7F5"   # #F5F7F8
    tenue = "&H00C8BCA9"    # #A9BCC8
    scuro = "&H00100A08"

    def style(nome, font, size, colore, bold=-1, outline=0, shadow=0, spacing=0, back="&H00000000", outline_col=scuro):
        return (f"Style: {nome},{font},{size},{colore},&H000000FF,{outline_col},{back},"
                f"{bold},0,0,0,100,100,{spacing},0,1,{outline},{shadow},2,120,120,60,1")

    righe = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {W}",
        f"PlayResY: {H}",
        "ScaledBorderAndShadow: yes",
        "WrapStyle: 2",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        style("Brand", "Atkinson Hyperlegible", 26, oro, bold=-1, spacing=4, outline=1),
        style("BrandSub", "Atkinson Hyperlegible", 22, tenue, bold=0, spacing=1, outline=1),
        style("Section", "Atkinson Hyperlegible", 26, oro, bold=-1, spacing=5, outline=2),
        style("Lyric", "Atkinson Hyperlegible", 56, bianco, bold=-1, outline=2, shadow=1, back="&H99000000"),
        style("Next", "Atkinson Hyperlegible", 30, "&H00B0A38F", bold=0, outline=2),
        style("TitSmall", "Atkinson Hyperlegible", 30, oro, bold=-1, spacing=6, outline=1),
        style("TitBig", "Young Serif", 136, bianco, bold=0, outline=0, shadow=2, back="&H80000000"),
        style("TitAuthor", "Atkinson Hyperlegible", 48, bianco, bold=-1, outline=2),
        style("TitMeta", "Atkinson Hyperlegible", 27, tenue, bold=0, outline=1),
        style("OutBig", "Young Serif", 92, bianco, bold=0, outline=0, shadow=2, back="&H80000000"),
        style("OutAuthor", "Atkinson Hyperlegible", 44, bianco, bold=-1, outline=2),
        style("OutLine", "Atkinson Hyperlegible", 28, tenue, bold=0, outline=1),
        style("OutGold", "Atkinson Hyperlegible", 28, oro, bold=-1, outline=1),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def ev(start, end, stile, testo):
        if end <= start:
            return
        righe.append(f"Dialogue: 0,{fmt_ass(start)},{fmt_ass(end)},{stile},,0,0,0,,{testo}")

    # ---- scheda titolo (0 -> inizio primo verso) ----
    fine_titolo = versi[0]["inizio"] if versi else 8.0
    ev(0.25, fine_titolo - 0.1, "TitSmall", "{\\an2\\pos(960,368)\\fad(700,500)}MUSICA FREE · 2026")
    ev(0.55, fine_titolo - 0.1, "TitBig", "{\\an2\\pos(960,452)\\fad(800,600)}" + cfg["titolo"])
    ev(0.75, fine_titolo - 0.1, "TitBig",
       "{\\an7\\pos(860,522)\\p1\\1c&H3DB3F2&\\1a&H10&\\fad(800,600)}m 0 0 l 200 0 200 4 0 4{\\p0}")
    ev(0.90, fine_titolo - 0.1, "TitAuthor", "{\\an2\\pos(960,578)\\fad(700,600)}Danilo D'Auria")
    ev(1.10, fine_titolo - 0.1, "TitMeta",
       "{\\an2\\pos(960,668)\\fad(800,600)}Testo originale di Danilo D'Auria · Musica Suno AI (uso non commerciale)")

    # ---- marchio in alto a sinistra ----
    ev(fine_titolo + 0.05, outro_da - 0.2, "Brand", "{\\an7\\pos(72,44)\\fad(500,300)}MUSICA FREE")
    ev(fine_titolo + 0.05, outro_da - 0.2, "BrandSub",
       "{\\an7\\pos(72,80)\\fad(500,300)}" + cfg["titolo"] + " · Danilo D'Auria")

    # ---- etichette di sezione ----
    for s in sezioni:
        inizio = max(s["inizio"], fine_titolo + 0.05)
        fine = min(s["fine"], outro_da - 0.1)
        etichetta = s["titolo"].upper()
        ev(inizio, fine, "Section", "{\\an7\\pos(72,116)\\fad(300,200)}" + etichetta)

    # ---- versi ----
    for k, v in enumerate(versi):
        inizio = v["inizio"]
        fine = min(v["fine"], outro_da)
        if fine <= inizio:
            continue
        testo = a_capo(v["testo"], 44)
        ev(inizio, fine, "Lyric", "{\\an2\\pos(960,880)\\fad(220,180)}" + testo)
        # riga successiva (solo se e' un verso, non una sezione)
        if k + 1 < len(versi):
            nxt = versi[k + 1]
            if nxt["testo"]:
                nt = nxt["testo"]
                if len(nt) > 64:
                    nt = nt[:61].rstrip() + "..."
                nt = nt.replace("{", "(").replace("}", ")")
                ev(inizio, fine, "Next", "{\\an2\\pos(960,962)\\fad(350,200)}" + nt)

    # ---- scheda finale (crediti e licenza) ----
    ev(outro_da + 0.05, durata, "OutBig", "{\\an2\\pos(960,378)\\fad(500,400)}Musica Free")
    ev(outro_da + 0.15, durata, "OutBig",
       "{\\an7\\pos(860,420)\\p1\\1c&H3DB3F2&\\1a&H10&\\fad(500,400)}m 0 0 l 200 0 200 4 0 4{\\p0}")
    ev(outro_da + 0.20, durata, "OutAuthor",
       "{\\an2\\pos(960,468)\\fad(500,400)}" + cfg["titolo"] + " · Danilo D'Auria")
    ev(outro_da + 0.30, durata, "OutLine",
       "{\\an2\\pos(960,548)\\fad(500,400)}Testo: Danilo D'Auria — CC BY-NC-ND 4.0")
    ev(outro_da + 0.35, durata, "OutLine",
       "{\\an2\\pos(960,592)\\fad(500,400)}Musica: Suno AI (piano gratuito, uso non commerciale)")
    ev(outro_da + 0.40, durata, "OutLine",
       "{\\an2\\pos(960,636)\\fad(500,400)}Scene: immagini generate con AI")
    ev(outro_da + 0.45, durata, "OutGold",
       "{\\an2\\pos(960,706)\\fad(500,400)}Ascolta e scarica: danilodauria.github.io/musica-free")

    with open(percorso, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def genera_srt(percorso, versi, durata):
    out = []
    n = 1
    for v in versi:
        fine = min(v["fine"], durata)
        if fine <= v["inizio"]:
            continue
        out.append(str(n))
        out.append(f"{fmt_srt(v['inizio'])} --> {fmt_srt(fine)}")
        out.append(v["testo"])
        out.append("")
        n += 1
    with open(percorso, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


# ---------------------------------------------------------------------------
# Video
# ---------------------------------------------------------------------------

def crea_clip(ffmpeg, immagine, durata, moto, out, fps=24, env=None):
    """Crea una clip 1080p con movimento Ken Burns (zoom o panoramica) e dissolvenza."""
    N = max(2, int(round(durata * fps)))
    if moto == "zoom-in":
        z, x, y = f"1+0.085*on/{N}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif moto == "zoom-out":
        z, x, y = f"1.085-0.085*on/{N}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif moto == "pan-right":
        z, x, y = "1.07", f"(iw-iw/zoom)*on/{N}", "(ih-ih/zoom)/2"
    elif moto == "pan-left":
        z, x, y = "1.07", f"(iw-iw/zoom)*(1-on/{N})", "(ih-ih/zoom)/2"
    elif moto == "pan-up":
        z, x, y = "1.07", "(iw-iw/zoom)/2", f"(ih-ih/zoom)*(1-on/{N})"
    else:
        z, x, y = f"1+0.085*on/{N}", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    d = N / float(fps)
    fade = 0.30
    vf = (
        "scale=2880:1620:force_original_aspect_ratio=increase:flags=lanczos,crop=2880:1620,"
        f"zoompan=z='{z}':x='{x}':y='{y}':d={N}:s=1920x1080:fps={fps},"
        f"unsharp=5:5:0.5:5:5:0.0,format=yuv420p,"
        f"fade=t=in:st=0:d={fade},fade=t=out:st={max(0.0, d - fade):.3f}:d={fade}"
    )
    esegui([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", immagine, "-vf", vf, "-frames:v", str(N), "-r", str(fps),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", out,
    ], env=env)


def crea_descrizione(cfg, sezioni, versi, durata, url_repo, url_video):
    titolo_yt = f"{cfg['titolo']} \u2014 Danilo D'Auria (Lyric Video ufficiale)"
    righe = [
        titolo_yt,
        "",
        "\u201c" + cfg["titolo"] + "\u201d \u2014 Musica Free, brano " + cfg["numero"] + " (" + cfg["anno"] + ")",
        "",
        "Testo originale: Danilo D'Auria",
        "Musica e arrangiamento: Suno AI (piano gratuito, uso non commerciale)",
        "Scene: immagini generate con intelligenza artificiale",
        "",
        "Testo e musica: Creative Commons BY-NC-ND 4.0 \u2014 puoi condividere il video citando l'autore, senza uso commerciale e senza modificare il testo.",
        "Ascolta e scarica gratis il brano e il testo PDF: https://danilodauria.github.io/musica-free/",
        "",
        "Capitoli:",
    ]
    for s in sezioni:
        righe.append(f"{fmt_mmss(s['inizio'])} {s['titolo']}")
    righe += [
        "",
        "Testo:",
    ]
    for s in sezioni:
        righe.append("")
        righe.append(f"[{s['titolo']}]")
        for v in versi:
            if s["inizio"] <= v["inizio"] < s["fine"]:
                righe.append(v["testo"])
    righe += [
        "",
        "\u2014\u2014\u2014",
        "Informazioni sul contenuto generato con AI: le immagini delle scene, la musica e l'arrangiamento sono realizzati con strumenti di intelligenza artificiale. Il testo \u00e8 originale e scritto da Danilo D'Auria.",
        "Questo video \u00e8 pubblicato senza scopo di lucro.",
        "",
        "Codice e progetto: " + url_repo,
        "Video: " + url_video,
        "",
        "#MusicaFree #DaniloDAuria #CieloDAcciaio #LyricVideo #MusicaItaliana",
    ]
    tag = ["Musica Free", "Danilo D'Auria", cfg["titolo"], "lyric video", "musica italiana", "canzone italiana",
           "testo e musica", "Suno AI", "musica AI", "video musicale", "CC BY-NC-ND 4.0", cfg["tipologia"]]
    return titolo_yt, "\n".join(righe) + "\n", ", ".join(tag)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    base_repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description="Crea il video musicale di un brano di Musica Free.")
    ap.add_argument("--brano", default="cielo-d-acciaio", help="id del brano (es. cielo-d-acciaio)")
    ap.add_argument("--config", default=os.path.join(base_repo, "catalogo-video.json"))
    ap.add_argument("--out", default=os.path.join(base_repo, "dist"))
    ap.add_argument("--cache", default=os.path.join(base_repo, ".cache"), help="cartella per MP3, catalogo e immagini scaricate")
    ap.add_argument("--fonti", default=os.path.join(base_repo, "fonti"), help="cartella dei caratteri")
    ap.add_argument("--immagini-dir", default=None, help="cartella locale con le immagini delle scene (sostituisce il download)")
    ap.add_argument("--immagini-base", default=os.environ.get("IMMAGINI_BASE", ""), help="URL base da cui scaricare immagini/<brano>/scena-XX.jpg")
    ap.add_argument("--mp3", default=None, help="percorso locale dell'MP3 (altrimenti usa il link del catalogo)")
    ap.add_argument("--forza", action="store_true", help="rifai tutte le clip anche se esistono")
    ap.add_argument("--crf", type=int, default=26)
    ap.add_argument("--video-kbps", type=int, default=0, help="limite massimo video in kbps (0 = solo CRF)")
    ap.add_argument("--solo-finale", action="store_true", help="riusa le clip gia' create e rifai solo il montaggio finale")
    args = ap.parse_args()

    ffmpeg = ffmpeg_bin()
    cfg_all = json.load(open(args.config, encoding="utf-8"))
    if args.brano not in cfg_all["brani"]:
        raise SystemExit("Brano non presente in catalogo-video.json: " + args.brano)
    cfg = cfg_all["brani"][args.brano]
    cfg.setdefault("titolo", args.brano)

    out_dir = os.path.abspath(args.out)
    args.out = out_dir
    args.fonti = os.path.abspath(args.fonti)
    args.cache = os.path.abspath(args.cache)
    if args.immagini_dir:
        args.immagini_dir = os.path.abspath(args.immagini_dir)
    work = os.path.join(out_dir, "work", args.brano)
    os.makedirs(work, exist_ok=True)
    os.makedirs(args.fonti, exist_ok=True)
    os.makedirs(args.cache, exist_ok=True)

    # fontconfig per libass: usa solo i caratteri del progetto
    fc_conf = os.path.join(args.fonti, "fonts.conf")
    with open(fc_conf, "w", encoding="utf-8") as f:
        f.write("<?xml version=\"1.0\"?>\n<!DOCTYPE fontconfig SYSTEM \"fonts.dtd\">\n<fontconfig>\n"
                f"  <dir>{args.fonti}</dir>\n  <cachedir>{os.path.join(args.cache, 'fcache')}</cachedir>\n"
                "</fontconfig>\n")
    env_ff = dict(os.environ)
    env_ff["FONTCONFIG_FILE"] = fc_conf

    # --- fonti: catalogo ufficiale, MP3, caratteri ---
    log("== Fonti ==")
    catalogo_cache = os.path.join(args.cache, "catalogo-musica-free.json")
    scarica(cfg_all.get("catalogo_musica_free", "https://raw.githubusercontent.com/danilodauria/musica-free/main/catalogo.json"), catalogo_cache)
    catalogo = json.load(open(catalogo_cache, encoding="utf-8"))
    brano = next((b for b in catalogo["brani"] if b["id"] == args.brano), None)
    if brano is None:
        raise SystemExit("Brano non trovato nel catalogo di Musica Free: " + args.brano)

    if args.mp3:
        mp3 = os.path.abspath(args.mp3)
        if not os.path.exists(mp3):
            raise SystemExit("MP3 non trovato: " + mp3)
        else:
            pass
    else:
        mp3 = os.path.join(args.cache, os.path.basename(urllib.parse.urlparse(cfg["mp3"]).path))
        scarica(cfg["mp3"], mp3)
    durata = durata_audio(ffmpeg, mp3)
    log(f"Brano: {brano['titolo']} — durata {durata:.2f}s")

    fonti_url = cfg_all.get("fonti_url", {})
    font_titolo_p = os.path.join(args.fonti, "YoungSerif-Regular.ttf")
    font_testo_p = os.path.join(args.fonti, "AtkinsonHyperlegible-Regular.ttf")
    font_grassetto_p = os.path.join(args.fonti, "AtkinsonHyperlegible-Bold.ttf")
    scarica(fonti_url.get("titolo", "https://github.com/google/fonts/raw/main/ofl/youngserif/YoungSerif-Regular.ttf"), font_titolo_p)
    scarica(fonti_url.get("testo", "https://github.com/google/fonts/raw/main/ofl/atkinsonhyperlegible/AtkinsonHyperlegible-Regular.ttf"), font_testo_p)
    scarica(fonti_url.get("grassetto", "https://github.com/google/fonts/raw/main/ofl/atkinsonhyperlegible/AtkinsonHyperlegible-Bold.ttf"), font_grassetto_p)

    # --- immagini delle scene ---
    immagini = []
    for sc in cfg["scenes"]:
        if args.immagini_dir:
            percorso = os.path.join(args.immagini_dir, sc["file"])
            if not os.path.exists(percorso):
                raise SystemExit("Immagine mancante: " + percorso)
        else:
            base = (args.immagini_base or cfg_all.get("immagini_base", "")).rstrip("/")
            if base:
                percorso = os.path.join(args.cache, "immagini", args.brano, sc["file"])
                scarica(f"{base}/{args.brano}/{sc['file']}", percorso)
                # verifica che sia davvero un'immagine (non una pagina di errore)
                try:
                    from PIL import Image
                    Image.open(percorso).verify()
                except Exception:  # noqa: BLE001
                    os.remove(percorso)
                    raise SystemExit("Il download dell'immagine non e' valido: " + sc["file"])
            else:
                raise SystemExit("Indica --immagini-dir oppure --immagini-base (o IMMAGINI_BASE).")
        immagini.append(percorso)

    # --- testo, tempi, sezioni ---
    righe, tempi = righe_e_tempi(brano)
    outro_da = float(cfg.get("outro_da", max(0.0, durata - 5.0)))
    sezioni = leggi_sezioni(righe, tempi, durata, outro_da)
    versi = leggi_versi(righe, tempi, durata, outro_da)
    log(f"Righe cantate: {len(versi)} — sezioni: {len(sezioni)} — scheda finale da {outro_da:.1f}s")

    # --- controlli sulle scene ---
    scenes = cfg["scenes"]
    prev = 0.0
    for sc in scenes:
        if abs(sc["da"] - prev) > 0.05:
            log(f"  attenzione: la scena {sc['file']} parte da {sc['da']} invece di {prev:.2f}")
        prev = sc["a"]
    if abs(prev - durata) > 0.6:
        log(f"  attenzione: le scene finiscono a {prev:.2f}s, il brano a {durata:.2f}s")

    # --- sottotitoli e grafica ---
    ass_path = os.path.join(work, "testo.ass")
    genera_ass(ass_path, cfg, sezioni, versi, durata, outro_da)
    srt_path = os.path.join(out_dir, f"{args.brano}.srt")
    genera_srt(srt_path, versi, durata)

    scrim = os.path.join(work, "scrim.png")
    card = os.path.join(work, "card.png")
    if not os.path.exists(scrim):
        genera_scrim(scrim, 1920, 1080)
    if not os.path.exists(card):
        genera_card(card, 1920, 1080)

    # --- clip di scena ---
    clips = []
    for i, sc in enumerate(scenes):
        clip = os.path.join(work, f"clip-{i + 1:02d}.mp4")
        clips.append(clip)
        if args.forza or (not args.solo_finale and not os.path.exists(clip)):
            d = sc["a"] - sc["da"]
            log(f"  scena {i + 1:02d}/{len(scenes)} {sc['file']} {sc['da']:.2f}->{sc['a']:.2f}s ({sc.get('moto', 'zoom-in')})")
            crea_clip(ffmpeg, immagini[i], d, sc.get("moto", "zoom-in"), clip, env=env_ff)
    lista = os.path.join(work, "clip.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for c in clips:
            f.write("file '" + c.replace("'", "'\\''") + "'\n")
    sfondo = os.path.join(work, "sfondo.mp4")
    esegui([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", sfondo])

    # --- montaggio finale: scrim + scheda + testo + audio ---
    finale = os.path.join(out_dir, f"{args.brano}.mp4")
    inizio_card_fine = versi[0]["inizio"] + 0.05 if versi else 8.5
    filtro = (
        "[0:v][1:v]overlay=0:0[b];"
        f"[b][2:v]overlay=0:0:enable='between(t,0,{inizio_card_fine:.2f})+between(t,{outro_da:.2f},{durata + 1:.2f})'[c];"
        f"[c]ass={os.path.basename(ass_path)}:fontsdir={args.fonti},"
        f"fade=t=in:st=0:d=0.5,fade=t=out:st={max(0.0, durata - 0.7):.2f}:d=0.7[v]"
    )
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", sfondo, "-i", scrim, "-i", card, "-i", mp3,
        "-filter_complex", filtro, "-map", "[v]", "-map", "3:a",
        "-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf), "-tune", "stillimage",
    ]
    if args.video_kbps:
        cmd += ["-maxrate", f"{args.video_kbps}k", "-bufsize", f"{args.video_kbps * 2}k"]
    cmd += ["-pix_fmt", "yuv420p", "-r", "24", "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
            "-t", f"{durata:.2f}", "-movflags", "+faststart", finale]
    log("== Montaggio finale ==")
    esegui(cmd, cwd=work, env=env_ff)

    # --- locandina e testi YouTube ---
    log("== Locandina e testi ==")
    locandina = os.path.join(out_dir, f"{args.brano}-locandina.jpg")
    idx_loc = cfg.get("locandina_scena", 1)
    fonte_cop = immagini[idx_loc - 1] if 0 < idx_loc <= len(immagini) else immagini[0]
    from PIL import ImageFont
    genera_locandina(
        fonte_cop, cfg, locandina,
        ImageFont.truetype(font_titolo_p, 112),
        ImageFont.truetype(font_testo_p, 28),
        ImageFont.truetype(font_grassetto_p, 44),
    )
    titolo_yt, descrizione, tag = crea_descrizione(
        cfg, sezioni, versi, durata,
        cfg_all.get("url_repo", "https://github.com/danilodauria/musica-free-video"),
        cfg_all.get("url_video", ""),
    )
    with open(os.path.join(out_dir, f"{args.brano}-youtube.txt"), "w", encoding="utf-8") as f:
        f.write("TITOLO\n======\n" + titolo_yt + "\n\nDESCRIZIONE\n==========\n" + descrizione +
                "\nTAG\n===\n" + tag + "\n")

    mb = os.path.getsize(finale) / (1024 * 1024)
    log(f"Fatto: {finale} ({mb:.1f} MB)")
    log(f"      {srt_path}")
    log(f"      {locandina}")
    log(f"      {os.path.join(out_dir, args.brano + '-youtube.txt')}")


if __name__ == "__main__":
    main()
