#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp « Year in review »
===========================

Transforme l'export texte d'une conversation WhatsApp (Android ou iPhone,
avec ou sans médias, .txt ou .zip) en une série d'images verticales
1080 × 1350 façon « Wrapped », prêtes à être envoyées dans la conversation.

Tout est calculé en local : aucune donnée de la conversation ne quitte
l'ordinateur. Seules les polices (Poppins et Noto Color Emoji) sont
téléchargées une fois depuis GitHub (Google Fonts) si elles manquent.

Exemples :
    python whatsapp_year_in_review.py "Discussion WhatsApp avec Les Copains.zip"
    python whatsapp_year_in_review.py chat.txt --annee 2026 --titre "Les Copains"
    python whatsapp_year_in_review.py chat.txt --alias "+33 6 12 34 56 78=Paul" --sans-citations

Copyright (C) 2026 adrdufour — https://github.com/adrdufour/whatsapp-year-in-review

Ce programme est un logiciel libre : vous pouvez le redistribuer et/ou le modifier
selon les termes de la GNU General Public License version 3, ou (à votre choix)
toute version ultérieure, publiée par la Free Software Foundation.
Il est distribué SANS AUCUNE GARANTIE. Voir le fichier LICENSE.
"""
from __future__ import annotations

import argparse
import math
import random
import re
import statistics
import sys
import urllib.request
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    sys.exit("Pillow est nécessaire :  pip install pillow")

# --------------------------------------------------------------------------- #
#  Constantes de mise en page
# --------------------------------------------------------------------------- #
W, H = 1080, 1350          # format 4:5, affiché en entier dans une conversation
M = 84                     # marge latérale
CONTENT_W = W - 2 * M

WHITE = (255, 255, 255)
MUTED = (255, 255, 255, 190)
SOFT = (255, 255, 255, 150)

# (couleur 1, couleur 2, couleur 3, accent)
THEMES = [
    ((60, 16, 120), (176, 24, 100), (234, 88, 12), (253, 224, 71)),    # violet → orange
    ((12, 20, 48), (30, 58, 170), (8, 145, 178), (103, 232, 249)),     # nuit → cyan
    ((112, 16, 60), (205, 24, 70), (234, 100, 40), (254, 240, 138)),   # framboise
    ((4, 58, 46), (4, 120, 87), (77, 140, 10), (190, 242, 100)),       # forêt → citron
    ((40, 36, 112), (109, 40, 217), (219, 39, 119), (249, 168, 212)),  # indigo → rose
    ((100, 30, 10), (194, 65, 12), (217, 119, 6), (254, 243, 199)),    # feu
    ((14, 16, 30), (76, 24, 120), (190, 24, 93), (244, 114, 182)),     # néon sombre
    ((8, 50, 80), (3, 105, 161), (13, 148, 136), (153, 246, 228)),     # lagon
]

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.",
              "août", "sept.", "oct.", "nov.", "déc."]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
JOURS_COURT = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]

# --------------------------------------------------------------------------- #
#  Polices
# --------------------------------------------------------------------------- #
CACHE_DIR = Path.home() / ".cache" / "whatsapp_year_in_review" / "polices"
_GF = "https://github.com/google/fonts/raw/main/ofl/poppins/"
FONT_FILES = {
    "xb": ("Poppins-ExtraBold.ttf", _GF + "Poppins-ExtraBold.ttf"),
    "b": ("Poppins-Bold.ttf", _GF + "Poppins-Bold.ttf"),
    "sb": ("Poppins-SemiBold.ttf", _GF + "Poppins-SemiBold.ttf"),
    "r": ("Poppins-Regular.ttf", _GF + "Poppins-Regular.ttf"),
}
# Version « bitmap » (CBDT) de Noto Color Emoji : la seule que Pillow sait dessiner.
EMOJI_FILE = ("NotoColorEmoji.ttf",
              "https://github.com/googlefonts/noto-emoji/raw/v2.047/fonts/NotoColorEmoji.ttf")

TEXT_FALLBACKS = {
    "xb": ["DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
           "/System/Library/Fonts/Supplemental/Arial Black.ttf", "C:/Windows/Fonts/ariblk.ttf"],
    "b": ["DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"],
    "sb": ["DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
           "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"],
    "r": ["DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
          "/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf"],
}
EMOJI_FALLBACKS = [
    ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109),
    ("/usr/share/fonts/noto/NotoColorEmoji.ttf", 109),
    ("/System/Library/Fonts/Apple Color Emoji.ttc", 160),
    ("C:/Windows/Fonts/seguiemj.ttf", 109),
]


def _download(url: str, dest: Path) -> bool:
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "whatsapp-year-in-review"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(dest)
        return True
    except Exception as e:  # réseau absent, proxy…
        print(f"  ! téléchargement impossible ({url.rsplit('/', 1)[-1]}) : {e}")
        return False


class Typo:
    """Charge les polices (texte + emojis) et met en cache les glyphes."""

    def __init__(self, font_dir: Path | None, download: bool):
        dirs = [d for d in (font_dir, Path(__file__).resolve().parent / "polices", CACHE_DIR) if d]
        self.paths: dict[str, str] = {}
        missing = []
        for key, (fname, url) in FONT_FILES.items():
            p = next((d / fname for d in dirs if (d / fname).exists()), None)
            if p is None:
                missing.append((key, fname, url))
            else:
                self.paths[key] = str(p)
        emoji_p = next((d / EMOJI_FILE[0] for d in dirs if (d / EMOJI_FILE[0]).exists()), None)
        if (missing or emoji_p is None) and download:
            print("Téléchargement des polices (une seule fois, ~11 Mo) dans", CACHE_DIR)
            for key, fname, url in missing:
                if _download(url, CACHE_DIR / fname):
                    self.paths[key] = str(CACHE_DIR / fname)
            if emoji_p is None and _download(EMOJI_FILE[1], CACHE_DIR / EMOJI_FILE[0]):
                emoji_p = CACHE_DIR / EMOJI_FILE[0]
        for key in FONT_FILES:
            if key not in self.paths:
                for cand in TEXT_FALLBACKS[key]:
                    try:
                        ImageFont.truetype(cand, 10)
                        self.paths[key] = cand
                        break
                    except OSError:
                        continue
                else:
                    sys.exit("Aucune police utilisable trouvée : place Poppins dans un dossier "
                             "et passe-le avec --polices.")
                print(f"  ! Poppins absente, police de secours utilisée : {self.paths[key]}")
        self.emoji_font = None
        for cand, size in ([(str(emoji_p), 109)] if emoji_p else []) + EMOJI_FALLBACKS:
            try:
                f = ImageFont.truetype(cand, size)
                if self._render(f, "😀") is not None:
                    self.emoji_font = f
                    break
            except OSError:
                continue
        if self.emoji_font is None:
            print("  ! Aucune police d'emojis en couleur : les emojis ne seront pas dessinés.")

    @staticmethod
    def _render(font, seq):
        im = Image.new("RGBA", (int(font.size * 6), int(font.size * 1.8)), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((8, 8), seq, font=font, embedded_color=True)
        bb = im.getbbox()
        return im.crop(bb) if bb else None

    @lru_cache(maxsize=None)
    def font(self, weight: str, size: int):
        return ImageFont.truetype(self.paths[weight], int(size))

    @lru_cache(maxsize=None)
    def emoji(self, seq: str):
        if self.emoji_font is None:
            return None
        return self._render(self.emoji_font, seq)

    @lru_cache(maxsize=4096)
    def emoji_at(self, seq: str, h: int):
        g = self.emoji(seq)
        if g is None:
            return None
        w = max(1, round(g.width * h / g.height))
        return g.resize((w, h), Image.LANCZOS)


T: Typo  # initialisé dans main()

# --------------------------------------------------------------------------- #
#  Emojis, mots, rires
# --------------------------------------------------------------------------- #
_SMP = "\U0001F004-\U0001FAFF"
_BMP_EMOJI = ("\u231A\u231B\u23E9-\u23EC\u23F0\u23F3\u25FD\u25FE\u2614\u2615\u2648-\u2653"
              "\u267F\u2693\u26A1\u26AA\u26AB\u26BD\u26BE\u26C4\u26C5\u26CE\u26D4\u26EA"
              "\u26F2\u26F3\u26F5\u26FA\u26FD\u2705\u270A\u270B\u2728\u274C\u274E"
              "\u2753-\u2755\u2757\u2795-\u2797\u27B0\u27BF\u2B1B\u2B1C\u2B50\u2B55")
_BMP_TEXT = ("\u00A9\u00AE\u203C\u2049\u2122\u2139\u2194-\u2199\u21A9\u21AA\u2328\u23CF"
             "\u23ED-\u23EF\u23F1\u23F2\u23F8-\u23FA\u24C2\u25AA\u25AB\u25B6\u25C0"
             "\u25FB\u25FC\u2600-\u27BF\u2934\u2935\u2B05-\u2B07\u3030\u303D\u3297\u3299")
_MOD = "(?:\uFE0F|[\U0001F3FB-\U0001F3FF])*"
_ATOM = f"(?:[{_SMP}{_BMP_EMOJI}]{_MOD}|[{_BMP_TEXT}]\uFE0F{_MOD})"
_ATOM2 = f"(?:[{_SMP}{_BMP_EMOJI}{_BMP_TEXT}]{_MOD})"
EMOJI_RE = re.compile(
    f"[\U0001F1E6-\U0001F1FF]{{2}}|[0-9#*]\uFE0F?\u20E3|{_ATOM}(?:\u200D{_ATOM2})*")

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)
MENTION_RE = re.compile(r"@\S+")
WORD_RE = re.compile(r"[a-zà-öø-ÿœæ]+(?:'[a-zà-öø-ÿœæ]+)*")
LAUGH_RE = re.compile(
    r"(?i)\b(?:x?p?t?mdr+|ptdr+|lol+|jpp+|(?:ha){2,}h?|(?:ah){2,}h?|(?:hi){2,}|(?:he){2,}|xd+)\b"
    r"|[\U0001F602\U0001F923\U0001F606\U0001F639\U0001F605]")

ELISIONS = {"l", "d", "j", "c", "qu", "n", "s", "m", "t", "jusqu", "lorsqu", "puisqu"}
STOPWORDS = set("""
a à ai aie aient aies ait alors as au aucun aucune aujourd auquel aura aurai auraient aurais
aurait auras aurez auriez aurions aurons auront aussi autre autres aux avaient avais avait
avant avec avez aviez avions avoir avons ayant bah ben bien bon bref ça cad car ce ceci cela
celle celles celui cependant certain certes ces cet cette ceux chaque chez ci comme comment
dans de des deja déjà depuis dois doit donc dont du elle elles en encore enfin entre es est
et étaient étais était été être eu eux fait faire fais faut fois font hein ici il ils je
jusqu la là le les leur leurs lui ma mais me même mes moi moins mon ne ni non nos notre
nous oh ok okay on ont ou où ouais oui par parce pas peu peut peux plus pour pourquoi quand
que quel quelle quelles quels qui quoi sa sans se ses si soit son sont sous suis sur ta te
tes toi ton tous tout toute toutes très tu un une vers voila voilà vos votre vous vu va vais
vas vont aller rien trop genre juste vraiment après ya ptet cest jai jsp sais sait dit dis
dire avais avait été fin sinon puis truc trucs chose choses quoi bon bin mdr lol haha ahah
ouai yes nan ouep yep euh heu hum ah oh eh bah ben pis aussi comme cela celle sera serait
seront serais fera ferai ferait veux veut voir vois voit mets met mettre peux pouvoir dois
devoir aura avoir être était sont soit suis étais allez allons allé allée tes ici là-bas
vers chez donc alors très bien mal tant tellement faudrait faut doit peut-être etc ceux
the and for you that this with are was have not but what all can your just get they from
out about like there will one when how her his him she it its me my we our an to of in on
at is be do so if or no yes yeah ok im dont thats too got has had would could should
médias omis media omitted null image absente message supprimé modifié vidéo audio
""".split())

MEDIA_LABEL = {
    "photo": "📷 une photo", "video": "🎬 une vidéo", "audio": "🎙️ un message vocal",
    "sticker": "🏷️ un sticker", "gif": "🎞️ un GIF", "doc": "📄 un document",
    "media": "📎 un média", "deleted": "🗑️ un message supprimé", "poll": "📊 un sondage",
    "location": "📍 une position", "contact": "👤 un contact",
}
MEDIA_KINDS = ("photo", "video", "audio", "sticker", "gif", "doc", "media")


_EMOJI_DEFAULT_RE = re.compile(f"[{_SMP}{_BMP_EMOJI}]")


def emojis_in(text: str) -> list[str]:
    """Emojis d'un texte, normalisés (❤ et ❤️ comptent pareil) mais toujours affichables."""
    out = []
    for e in EMOJI_RE.findall(text):
        k = e.replace("\uFE0F", "")
        if not _EMOJI_DEFAULT_RE.match(k[0]) and k[0] not in "0123456789#*":
            k = k[0] + "\uFE0F" + k[1:]   # ⛰, ❤, ☀… : la variante couleur exige U+FE0F
        out.append(k)
    return out


def tokenize(text: str) -> list[str]:
    t = URL_RE.sub(" ", text)
    t = MENTION_RE.sub(" ", t)
    t = t.lower().replace("’", "'")
    out = []
    for w in WORD_RE.findall(t):
        if "'" in w:
            head, _, tail = w.partition("'")
            if head in ELISIONS:
                w = tail
        w = re.sub(r"(.)\1{2,}", r"\1", w)          # « ouiiii » → « oui »
        if re.fullmatch(r"(?:ha|ah)+h?", w):
            w = "haha"
        out.append(w)
    return out


def keep_word(w: str) -> bool:
    return len(w) >= 3 and w not in STOPWORDS and "'" not in w


# Réactions écrites : l'export ne contient pas les réactions WhatsApp (👍 ❤️ posés sur un
# message), on repère donc les réponses courtes qui en tiennent lieu.
REACT_RE = re.compile(
    r"(?i)\b(?:bravo|f[ée]licitations?|magnifique|g[ée]nial|incroyable|superbe|splendide|sublime"
    r"|canon|wa+o+u+h?|wo+w|ou+a+h+|omg|j'adore|adore|love|[ée]norme|ouf"
    r"|dingue|chapeau|la classe|styl[ée]e?|bien jou[ée]|respect|cute|trop styl[ée]"
    r"|trop (?:beau|belle|bien|bon|bonne|mignon|mignonne|chou|cool|fort|forte|dr[ôo]le|styl[ée])"
    r"|oh+ ?l[àa] ?l[àa]|o+h+|a+w+)\b|\+1")
ALBUM_KINDS = ("photo", "video", "media", "gif")
ALBUM_GAP = timedelta(minutes=3)
REACTION_WINDOW = timedelta(hours=3)


def group_events(msgs: list) -> list:
    """Regroupe en un seul « envoi » les photos/vidéos envoyées en rafale par la même personne."""
    events: list[list] = []
    for m in msgs:
        if events:
            cur = events[-1]
            last = cur[-1]
            if (m.who == last.who and m.kind in ALBUM_KINDS and cur[0].kind in ALBUM_KINDS
                    and m.ts - last.ts <= ALBUM_GAP):
                cur.append(m)
                continue
        events.append([m])
    return events


def is_reaction(ev: list) -> bool:
    """Réponse qui tient lieu de réaction : rire, « bravo », « trop beau », emoji seul, sticker…"""
    if len(ev) > 1:
        return False
    m = ev[0]
    if m.kind in ("sticker", "gif"):
        return True
    if m.kind != "text":
        return False
    n = len(m.text.split())
    if n <= 30 and (LAUGH_RE.search(m.text) or REACT_RE.search(m.text)):
        return True
    rest = re.sub(r"[\W_]+", "", EMOJI_RE.sub("", m.text))
    return n <= 8 and bool(EMOJI_RE.search(m.text)) and not rest


def is_short_reaction(ev: list) -> bool:
    return is_reaction(ev) and (ev[0].kind != "text" or len(ev[0].text.split()) <= 8)


def can_trigger(ev: list) -> bool:
    """Un envoi qui peut « recevoir » des réactions : un album, un média, ou un vrai message."""
    m = ev[0]
    if len(ev) > 1 or m.kind in ("photo", "video", "media", "audio", "poll", "doc"):
        return True
    return m.kind == "text" and len(m.text.split()) >= 3


# --------------------------------------------------------------------------- #
#  Lecture de l'export
# --------------------------------------------------------------------------- #
INVISIBLE = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\ufeff"
HEADER_RE = re.compile(
    r"^\[?(?P<d>\d{1,4}[./-]\d{1,2}[./-]\d{1,4}),?\s+(?:à\s+|at\s+)?"
    r"(?P<t>\d{1,2}[:.h]\d{2}(?:[:.]\d{2})?)"
    r"(?:\s*(?P<ampm>[AaPp]\.?\s?[Mm]\.?))?"
    r"\]?\s*(?:[-–]\s+)?(?P<rest>.*)$")
SENDER_RE = re.compile(r"^(?P<who>[^:«»\"]{1,80}?)\s?: (?P<txt>.*)$", re.S)

DELETED_RE = re.compile(
    r"^(ce message a été supprimé|vous avez supprimé ce message|this message was deleted"
    r"|you deleted this message|message supprimé)\.?$", re.I)
EDITED_RE = re.compile(r"\s*<(ce message a été modifié|this message was edited|message modifié|edited)>\s*$",
                       re.I)
OMITTED_RE = re.compile(r"^<?\s*(médias? omis|media omitted|fichier multimédia omis|multimédia omis)\s*>?$",
                        re.I)
OMITTED_KIND_RE = re.compile(
    r"^(?P<k>image|photo|vidéo|video|audio|sticker|autocollant|gif|document|carte de contact"
    r"|contact card|message vocal|voice message)\b.{0,25}"
    r"(absente?s?|omise?s?|omitted|retirée?s?|manquante?s?)\.?$", re.I)
ATTACH_RE = re.compile(
    r"<\s*(?:pièce jointe|attached|joint|fichier joint)\s*:\s*(?P<f>[^>]+)>"
    r"|(?P<f2>\S+\.\w{2,5})\s*\((?:fichier joint|file attached|fichier attaché)\)", re.I)


def kind_from_name(name: str) -> str:
    n = name.lower()
    if "stk-" in n or "sticker" in n or n.endswith(".webp"):
        return "sticker"
    if "ptt-" in n or "audio" in n or n.endswith((".opus", ".m4a", ".mp3", ".aac", ".ogg")):
        return "audio"
    if "gif" in n:
        return "gif"
    if "vid" in n or n.endswith((".mp4", ".mov", ".3gp", ".mkv")):
        return "video"
    if "img" in n or "photo" in n or n.endswith((".jpg", ".jpeg", ".png", ".heic")):
        return "photo"
    if n.endswith(".vcf"):
        return "contact"
    return "doc"


def kind_from_word(word: str) -> str:
    w = word.lower()
    return {"image": "photo", "photo": "photo", "vidéo": "video", "video": "video",
            "audio": "audio", "message vocal": "audio", "voice message": "audio",
            "sticker": "sticker", "autocollant": "sticker", "gif": "gif", "document": "doc",
            "carte de contact": "contact", "contact card": "contact"}.get(w, "media")


@dataclass
class Msg:
    ts: datetime
    who: str
    text: str           # texte (ou légende d'un média)
    kind: str           # text, photo, video, audio, sticker, gif, doc, media, deleted, poll…
    edited: bool = False


def classify(raw: str) -> tuple[str, str, bool]:
    lrm = raw[:1] in INVISIBLE
    t = raw.strip(INVISIBLE + " \n")
    t = re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", t)  # marques de sens, mentions @
    edited = False
    m = EDITED_RE.search(t)
    if m:
        edited, t = True, t[:m.start()].rstrip()
    if DELETED_RE.match(t):
        return "deleted", "", edited
    if OMITTED_RE.match(t):
        return "media", "", edited
    m = ATTACH_RE.search(t)
    if m:
        f = m.group("f") or m.group("f2")
        caption = (t[:m.start()] + t[m.end():]).strip()
        return kind_from_name(f), caption, edited
    m = OMITTED_KIND_RE.match(t)
    if m:
        return kind_from_word(m.group("k")), "", edited
    if t.lower() == "null":
        return "other", "", edited
    if re.match(r"^(sondage|poll)\s*:", t, re.I):
        return "poll", "", edited
    if re.match(r"^(position|location|localisation)\s*:\s*https?://", t, re.I):
        return "location", "", edited
    if lrm:  # iOS : les messages système commencent par une marque invisible
        return "system", "", edited
    return "text", t, edited


def read_export(path: Path) -> tuple[list[str], str]:
    """Renvoie les lignes du fichier de conversation et un titre déduit du nom."""
    if path.is_dir():  # export déjà décompressé : on cherche le .txt dedans
        txts = sorted(path.glob("*.txt"))
        if not txts:
            sys.exit(f"Aucun fichier .txt dans le dossier {path}")
        name = next((t for t in txts if "chat" in t.name.lower() or "discussion" in t.name.lower()), txts[0])
        data = name.read_bytes()
        return data.decode("utf-8-sig", errors="replace").splitlines(), title_from_filename(path.name)
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            txts = [n for n in z.namelist() if n.lower().endswith(".txt")]
            if not txts:
                sys.exit("Aucun fichier .txt dans l'archive.")
            name = next((n for n in txts if "chat" in n.lower() or "discussion" in n.lower()), txts[0])
            data = z.read(name)
    else:
        data = path.read_bytes()
    text = data.decode("utf-8-sig", errors="replace")
    return text.splitlines(), title_from_filename(path.stem)


def title_from_filename(stem: str) -> str:
    s = re.sub(r"\s*\(\d+\)$", "", stem)
    for pat in (r"^Discussion WhatsApp avec ", r"^WhatsApp Chat with ", r"^WhatsApp Chat - ",
                r"^Conversation WhatsApp avec ", r"^WhatsApp-Chat mit ", r"^Chat de WhatsApp con "):
        s2 = re.sub(pat, "", s, flags=re.I)
        if s2 != s:
            return s2.strip()
    return "" if s.lower() in ("_chat", "chat") else s.strip()


def parse(lines: list[str], date_order: str | None) -> list[Msg]:
    raw = []
    cur = None
    for line in lines:
        clean = line.lstrip(INVISIBLE).replace("\u202f", " ").replace("\u00a0", " ")
        m = HEADER_RE.match(clean)
        if m:
            sm = SENDER_RE.match(m["rest"])
            if sm:
                cur = [m["d"], m["t"], m["ampm"], sm["who"].strip(INVISIBLE + " ~\u00a0"), sm["txt"]]
                raw.append(cur)
            else:
                cur = None  # message système Android (« X a ajouté Y »)
        elif cur is not None:
            cur[4] += "\n" + line
    if not raw:
        sys.exit("Aucun message reconnu : ce fichier ressemble-t-il bien à un export WhatsApp ?")

    order = date_order or guess_date_order([r[0] for r in raw], any(r[2] for r in raw))
    msgs = []
    for d, t, ampm, who, txt in raw:
        ts = to_datetime(d, t, ampm, order)
        if ts is None:
            continue
        kind, text, edited = classify(txt)
        if kind in ("system", "other"):
            continue
        msgs.append(Msg(ts, who, text, kind, edited))
    msgs.sort(key=lambda x: x.ts)
    return msgs


def guess_date_order(dates: list[str], has_ampm: bool) -> str:
    a = b = 0
    for d in dates:
        p = re.split(r"[./-]", d)
        if len(p[0]) == 4:
            return "amj"
        a, b = max(a, int(p[0])), max(b, int(p[1]))
    if a > 12:
        return "jma"
    if b > 12:
        return "mja"
    return "mja" if has_ampm else "jma"


def to_datetime(d: str, t: str, ampm: str | None, order: str) -> datetime | None:
    p = [int(x) for x in re.split(r"[./-]", d)]
    if order == "amj":
        y, mo, da = p
    elif order == "mja":
        mo, da, y = p
    else:
        da, mo, y = p
    if y < 100:
        y += 2000
    tp = [int(x) for x in re.split(r"[:.h]", t)]
    hh, mi = tp[0], tp[1]
    ss = tp[2] if len(tp) > 2 else 0
    if ampm:
        pm = ampm.lower().startswith("p")
        if hh == 12:
            hh = 12 if pm else 0
        elif pm:
            hh += 12
    try:
        return datetime(y, mo, da, hh, mi, ss)
    except ValueError:
        return None


# --------------------------------------------------------------------------- #
#  Statistiques
# --------------------------------------------------------------------------- #
@dataclass
class Person:
    name: str
    n: int = 0
    text_n: int = 0
    words: int = 0
    kinds: Counter = field(default_factory=Counter)
    emojis: Counter = field(default_factory=Counter)
    emoji_n: int = 0
    wordc: Counter = field(default_factory=Counter)
    laughs: int = 0
    night: int = 0
    early: int = 0
    links: int = 0
    starts: int = 0
    replies: list = field(default_factory=list)
    burst: int = 0
    burst_ts: datetime | None = None
    deleted: int = 0
    edited: int = 0

    @property
    def media(self):
        return sum(self.kinds[k] for k in MEDIA_KINDS)

    @property
    def words_per_msg(self):
        return self.words / self.text_n if self.text_n else 0

    @property
    def reply_median(self):
        return statistics.median(self.replies) if len(self.replies) >= 10 else None


@dataclass
class Stats:
    year: int
    title: str
    msgs: list
    people: dict
    ranking: list
    total: int
    words: int
    kinds: Counter
    emojis: Counter
    wordc: Counter
    months: list
    hours: list
    wdays: list
    heat: list
    days: Counter
    span_days: int
    streak: tuple
    silence: tuple
    highlights: dict
    signature: dict

    @property
    def duo(self):
        return len(self.ranking) == 2

    @property
    def media(self):
        return sum(self.kinds[k] for k in MEDIA_KINDS)


def analyse(msgs: list[Msg], year: int, title: str, export_end: date, gap_h: float = 4.0) -> Stats:
    people: dict[str, Person] = {}
    months, hours, wdays = [0] * 12, [0] * 24, [0] * 7
    heat = [[0] * 24 for _ in range(7)]
    days: Counter = Counter()
    day_words: dict[date, Counter] = defaultdict(Counter)
    gap = timedelta(hours=gap_h)
    prev = None
    for m in msgs:
        p = people.setdefault(m.who, Person(m.who))
        p.n += 1
        h, wd = m.ts.hour, m.ts.weekday()
        months[m.ts.month - 1] += 1
        hours[h] += 1
        wdays[wd] += 1
        heat[wd][h] += 1
        days[m.ts.date()] += 1
        if h < 5:
            p.night += 1
        elif h < 8:
            p.early += 1
        p.kinds[m.kind] += 1
        p.deleted += m.kind == "deleted"
        p.edited += m.edited
        if m.text:
            p.links += len(URL_RE.findall(m.text))
            es = emojis_in(m.text)
            p.emojis.update(es)
            p.emoji_n += len(es)
            toks = [w for w in tokenize(m.text) if keep_word(w)]
            p.wordc.update(toks)
            day_words[m.ts.date()].update(toks)
            if m.kind == "text":
                p.text_n += 1
                p.words += len(URL_RE.sub(" ", m.text).split())
            if LAUGH_RE.search(m.text):
                p.laughs += 1
        if prev is None or m.ts - prev.ts >= gap:
            p.starts += 1
        elif prev.who != m.who:
            p.replies.append((m.ts - prev.ts).total_seconds() / 60)
        prev = m

    # rafales de la même personne, un album comptant pour un seul envoi
    events = group_events(msgs)
    run, run_start = 0, None
    for k, ev in enumerate(events):
        if k and events[k - 1][0].who == ev[0].who:
            run += 1
        else:
            run, run_start = 1, ev[0]
        p = people[ev[0].who]
        if run > p.burst:
            p.burst, p.burst_ts = run, run_start.ts

    ranking = sorted(people.values(), key=lambda p: -p.n)
    kinds, emojis, wordc = Counter(), Counter(), Counter()
    for p in ranking:
        kinds.update(p.kinds)
        emojis.update(p.emojis)
        wordc.update(p.wordc)

    start = max(date(year, 1, 1), msgs[0].ts.date() if msgs[0].ts.date().year == year else date(year, 1, 1))
    end = min(date(year, 12, 31), max(export_end, msgs[-1].ts.date()))
    span = (end - start).days + 1

    # plus longue série de jours consécutifs, plus long silence
    ds = sorted(days)
    best = (1, ds[0], ds[0])
    cur_start = ds[0]
    for a, b in zip(ds, ds[1:]):
        if (b - a).days != 1:
            cur_start = b
        if (b - cur_start).days + 1 > best[0]:
            best = ((b - cur_start).days + 1, cur_start, b)
    silence = (0, None, None)
    for a, b in zip(ds, ds[1:]):
        if (b - a).days - 1 > silence[0]:
            silence = ((b - a).days - 1, a, b)

    st = Stats(year, title, msgs, people, ranking, len(msgs), sum(p.words for p in ranking), kinds,
               emojis, wordc, months, hours, wdays, heat, days, span, best, silence, {}, {})
    st.highlights = find_highlights(st, day_words, events)
    st.signature = signature_words(ranking, wordc)
    return st


def signature_words(ranking: list[Person], total: Counter) -> dict[str, str]:
    """Mot le plus caractéristique de chaque personne (sur-représenté par rapport aux autres)."""
    out = {}
    n_all = sum(total.values()) or 1
    for p in ranking:
        n_p = sum(p.wordc.values())
        if n_p < 30:
            continue
        n_o = max(1, n_all - n_p)
        best, score = None, 0.0
        for w, c in p.wordc.items():
            if c < 4:
                continue
            other = total[w] - c
            s = (c / n_p) / ((other + 1) / n_o) * math.log(1 + c)
            if s > score:
                best, score = w, s
        if best:
            out[p.name] = best
    return out


def find_highlights(st: Stats, day_words: dict, events: list) -> dict:
    hl = {}
    texts = [ev for ev in events if ev[0].kind == "text" and ev[0].text.strip()]
    hl["first"] = texts[0] if texts else events[0]
    hl["last"] = texts[-1] if texts else events[-1]

    # jour le plus intense, en envois (un album = 1), et ses mots-clés (tf-idf sur les jours)
    ev_days = Counter(ev[0].ts.date() for ev in events)
    day, n_ev = ev_days.most_common(1)[0]
    n_media = sum(1 for m in st.msgs if m.ts.date() == day and m.kind in ALBUM_KINDS)
    df = Counter()
    for c in day_words.values():
        df.update(c.keys())
    nd = len(day_words) or 1
    scores = {w: c * math.log(nd / df[w]) for w, c in day_words.get(day, Counter()).items()
              if c >= 2 and df[w] < nd}
    hl["busiest"] = {"day": day, "msgs": st.days[day], "media": n_media,
                     "kw": [w for w, _ in sorted(scores.items(), key=lambda x: -x[1])[:3]]}

    # réactions : chaque réponse-réaction (mdr, bravo, félicitations, ❤️, sticker…) est rattachée
    # à l'envoi précédent le plus plausible d'une autre personne, dans les 3 heures :
    # un album ou un média pèse plus qu'une réplique, un envoi proche plus qu'un lointain,
    # et un mot en commun (« naissance », « gâteau »…) renforce le lien.
    react = [is_reaction(ev) for ev in events]
    short = [is_short_reaction(ev) for ev in events]
    toks = [{w for m in ev if m.text for w in tokenize(m.text) if keep_word(w)} for ev in events]
    credits: dict[int, list] = defaultdict(list)
    for r, ev in enumerate(events):
        if not react[r]:
            continue
        m = ev[0]
        best_k, best_w, dist = None, 0.0, 0
        for k in range(r - 1, max(-1, r - 80), -1):
            if events[k][-1].ts < m.ts - REACTION_WINDOW:
                break
            if short[k]:
                continue
            dist += 1
            cand = events[k]
            if cand[0].who == m.who or not can_trigger(cand):
                continue
            c0 = cand[0]
            prior = 3.0 if (len(cand) > 1 or c0.kind != "text") else \
                (2.0 if len(c0.text.split()) >= 12 else 1.0)
            weight = prior * math.exp(-(dist - 1) / 6) * (2.0 if toks[r] & toks[k] else 1.0)
            if weight > best_w:
                best_k, best_w = k, weight
        if best_k is not None:
            credits[best_k].append((m.who, bool(m.text and LAUGH_RE.search(m.text))))

    others = max(1, len(st.ranking) - 1)   # à deux, une seule personne peut réagir

    def pick(laughs_only: bool, exclude=None):
        best, best_score = None, 0
        min_people = min(2 if laughs_only else 3, others)
        for k, cr in credits.items():
            if k == exclude:
                continue
            who = [w for w, laugh in cr if laugh or not laughs_only]
            people = len(set(who))
            if people < min_people or len(who) < 3:
                continue  # trop peu de réactions pour en faire un moment fort
            score = 2 * people + len(who)
            if score > best_score:
                best, best_score = (k, len(who), people), score
        return best

    reacted = pick(False)
    if reacted:
        hl["reacted"] = (events[reacted[0]], reacted[1], reacted[2])
    funniest = pick(True, exclude=reacted[0] if reacted else None)
    if funniest:
        hl["funniest"] = (events[funniest[0]], funniest[1], funniest[2])

    # plus long monologue (un album compte pour un envoi)
    p = max(st.ranking, key=lambda x: x.burst)
    hl["burst"] = (p.name, p.burst, p.burst_ts)

    # plus long message
    longest = max((m for m in st.msgs if m.kind == "text"), key=lambda m: len(m.text.split()), default=None)
    if longest is not None and len(longest.text.split()) >= 30:
        hl["longest"] = longest

    # le grand retour après le plus long silence
    if st.silence[0] >= 3:
        d = st.silence[2]
        hl["comeback"] = (st.silence[0], next(ev for ev in events if ev[0].ts.date() == d))
    return hl


# --------------------------------------------------------------------------- #
#  Mise en forme des valeurs
# --------------------------------------------------------------------------- #
def fnum(n: float) -> str:
    return f"{int(round(n)):,}".replace(",", "\u00a0")


def fdate(d, weekday=True) -> str:
    if isinstance(d, datetime):
        d = d.date()
    day = "1er" if d.day == 1 else str(d.day)
    s = f"{day} {MOIS[d.month - 1]}"
    return f"{JOURS[d.weekday()]} {s}" if weekday else s


def fdur(minutes: float) -> str:
    if minutes < 1:
        return "moins d'une minute"
    if minutes < 60:
        return f"{round(minutes)}\u00a0min"
    h, mi = divmod(round(minutes), 60)
    return f"{h}\u00a0h\u00a0{mi:02d}" if mi else f"{h}\u00a0h"


def plural(n, one, many=None):
    return one if n == 1 else (many or one + "s")


# --------------------------------------------------------------------------- #
#  Rendu : texte mêlant police normale et emojis
# --------------------------------------------------------------------------- #
def runs(s: str):
    out, pos = [], 0
    for m in EMOJI_RE.finditer(s):
        if m.start() > pos:
            out.append((False, s[pos:m.start()]))
        out.append((True, m.group()))
        pos = m.end()
    if pos < len(s):
        out.append((False, s[pos:]))
    return out


def emoji_h(size):
    return max(8, round(size * 1.0))


def text_width(s: str, weight: str, size: int) -> float:
    w = 0.0
    f = T.font(weight, size)
    for is_e, r in runs(s):
        if is_e:
            g = T.emoji_at(r, emoji_h(size))
            if g is not None:
                w += g.width + size * 0.08
        else:
            w += f.getlength(r)
    return w


def ellipsize(s: str, weight: str, size: int, maxw: float) -> str:
    if text_width(s, weight, size) <= maxw:
        return s
    while s and text_width(s + "…", weight, size) > maxw:
        s = s[:-1]
    return s.rstrip() + "…"


def wrap(s: str, weight: str, size: int, maxw: float, maxlines: int | None = None) -> list[str]:
    lines: list[str] = []
    for para in s.split("\n"):
        cur = ""
        for word in para.split(" "):
            cand = word if not cur else cur + " " + word
            if text_width(cand, weight, size) <= maxw:
                cur = cand
                continue
            if cur:
                lines.append(cur)
            cur = word
            while text_width(cur, weight, size) > maxw and len(cur) > 1:  # mot trop long (URL)
                k = len(cur)
                while k > 1 and text_width(cur[:k], weight, size) > maxw:
                    k -= 1
                lines.append(cur[:k])
                cur = cur[k:]
        lines.append(cur)
    lines = [l for l in lines if l.strip()] or [""]
    if maxlines and len(lines) > maxlines:
        lines = lines[:maxlines]
        lines[-1] = ellipsize(lines[-1] + " …", weight, size, maxw) if \
            text_width(lines[-1] + " …", weight, size) > maxw else lines[-1] + " …"
    return lines


def fit_size(s: str, weight: str, size: int, maxw: float, min_size: int = 22) -> int:
    while size > min_size and text_width(s, weight, size) > maxw:
        size -= 2
    return size


def blend(c1, c2, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2))


def make_background(theme, seed: int) -> Image.Image:
    c1, c2, c3, accent = theme
    rnd = random.Random(seed)
    angle = rnd.choice([20, 35, 50, -25, -40, 145, 160])
    g = Image.linear_gradient("L").resize((W * 2, H * 2)).rotate(angle, resample=Image.BICUBIC)
    g = ImageOps.autocontrast(g.crop((W // 2, H // 2, W // 2 + W, H // 2 + H)))
    lut = []
    for v in range(256):
        t = v / 255
        lut.append(blend(c1, c2, t * 2) if t < 0.5 else blend(c2, c3, (t - 0.5) * 2))
    img = Image.merge("RGB", [g.point([c[i] for c in lut]) for i in range(3)])
    # taches de lumière floues
    small = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(small)
    for col in (c3, accent, c2, WHITE):
        r = rnd.randint(50, 110)
        x, y = rnd.randint(-20, W // 4 + 20), rnd.randint(-20, H // 4 + 20)
        alpha = 55 if col == WHITE else 110
        d.ellipse((x - r, y - r, x + r, y + r), fill=(*col[:3], alpha))
    small = small.filter(ImageFilter.GaussianBlur(28))
    img = Image.alpha_composite(img.convert("RGBA"), small.resize((W, H), Image.BICUBIC))
    # léger assombrissement pour la lisibilité du texte blanc
    img = Image.alpha_composite(img, Image.new("RGBA", (W, H), (0, 0, 0, 38)))
    # grain discret
    noise = Image.effect_noise((W // 2, H // 2), 40).resize((W, H)).convert("L")
    grain = Image.merge("RGBA", [noise, noise, noise, Image.new("L", (W, H), 10)])
    return Image.alpha_composite(img, grain).convert("RGB")


class Slide:
    def __init__(self, idx: int, name: str):
        self.theme = THEMES[idx % len(THEMES)]
        self.accent = self.theme[3]
        self.name = name
        self.img = make_background(self.theme, idx * 7919 + 13)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    # -- primitives -------------------------------------------------------
    def text(self, x, y, s, weight="r", size=36, fill=WHITE, align="l", maxw=None) -> float:
        """Dessine une ligne ; y est le haut de la ligne. Renvoie la largeur."""
        if maxw:
            s = ellipsize(s, weight, size, maxw)
        w = text_width(s, weight, size)
        if align == "c":
            x -= w / 2
        elif align == "r":
            x -= w
        base = y + size * 0.95
        f = T.font(weight, size)
        for is_e, r in runs(s):
            if is_e:
                g = T.emoji_at(r, emoji_h(size))
                if g is None:
                    continue
                if len(fill) == 4 and fill[3] < 255:
                    g = g.copy()
                    g.putalpha(g.getchannel("A").point(lambda a: a * fill[3] // 255))
                self.img.paste(g, (round(x), round(base - size * 0.84)), g)
                x += g.width + size * 0.08
            else:
                self.d.text((x, base), r, font=f, fill=fill, anchor="ls")
                x += f.getlength(r)
        return w

    def para(self, x, y, s, weight="r", size=36, fill=WHITE, maxw=CONTENT_W, maxlines=None,
             lh=1.22, align="l") -> float:
        for line in wrap(s, weight, size, maxw, maxlines):
            self.text(x, y, line, weight, size, fill, align)
            y += size * lh
        return y

    def spaced(self, x, y, s, weight="b", size=28, fill=None, spacing=3):
        f = T.font(weight, size)
        for ch in s:
            self.d.text((x, y + size * 0.95), ch, font=f, fill=fill or self.accent, anchor="ls")
            x += f.getlength(ch) + spacing

    def rrect(self, box, r=36, fill=(255, 255, 255, 34), outline=None):
        self.d.rounded_rectangle(box, r, fill=fill, outline=outline,
                                 width=2 if outline else 0)

    def emoji(self, x, y, seq, h, angle=0):
        """Dessine un emoji tenant dans un carré h × h (les emojis larges sont réduits et centrés)."""
        g = T.emoji_at(seq, h)
        if g is None:
            return 0
        if g.width > h:
            h2 = max(8, round(h * h / g.width))
            g = T.emoji_at(seq, h2)
            y += (h - h2) / 2
        if angle:
            g = g.rotate(angle, resample=Image.BICUBIC, expand=True)
        self.img.paste(g, (round(x), round(y)), g)
        return g.width

    # -- gabarit commun -----------------------------------------------------
    def header(self, kicker: str, title: str, size=68, maxlines=3) -> float:
        self.spaced(M, 104, kicker.upper())
        lines = wrap(title, "xb", size, CONTENT_W)
        while len(lines) > maxlines and size > 40:
            size -= 4
            lines = wrap(title, "xb", size, CONTENT_W)
        y = 152
        for line in lines:
            self.text(M, y, line, "xb", size)
            y += size * 1.12
        return y + 26

    def chrome(self, i: int, n: int, footer: str):
        seg = (CONTENT_W - (n - 1) * 8) / n
        for k in range(n):
            x0 = M + k * (seg + 8)
            self.d.rounded_rectangle((x0, 44, x0 + seg, 51), 4,
                                     fill=(255, 255, 255, 235 if k <= i else 70))
        self.text(M, H - 76, footer, "sb", 24, SOFT, maxw=CONTENT_W - 120)
        self.text(W - M, H - 76, f"{i + 1}/{n}", "sb", 24, SOFT, align="r")


# --------------------------------------------------------------------------- #
#  Cartes
# --------------------------------------------------------------------------- #
def card(s: Slide, y: float, icon: str | None, label: str, main: str | None = None,
         quote: str | None = None, meta: str | None = None, main_size=44, pad=34,
         quote_lines=3) -> float:
    """Carte translucide : icône emoji, étiquette, texte principal, citation, méta."""
    x_text = M + pad + (92 if icon else 0)
    tw = W - M - pad - x_text
    blocks = [(wrap(label.upper(), "b", 24, tw, 2), "b", 24, s.accent, 1.3)]
    if main:
        blocks.append((wrap(main, "xb", main_size, tw, 3), "xb", main_size, WHITE, 1.15))
    if quote:
        q = re.sub(r"\s+", " ", quote).strip()
        blocks.append((wrap(f"«\u00a0{q}\u00a0»", "r", 34, tw, quote_lines), "r", 34, WHITE, 1.3))
    if meta:
        blocks.append((wrap(meta, "r", 27, tw, 2), "r", 27, MUTED, 1.3))
    gap = 12
    h = sum(len(l) * sz * lh for l, _, sz, _, lh in blocks) + gap * (len(blocks) - 1) + 2 * pad
    h = max(h, 92 + 2 * pad if icon else 0)
    s.rrect((M, y, W - M, y + h), 34)
    if icon:
        s.emoji(M + pad, y + pad + 2, icon, 70)
    yy = y + pad
    for lines, wt, sz, col, lh in blocks:
        for line in lines:
            s.text(x_text, yy - sz * 0.12, line, wt, sz, col)
            yy += sz * lh
        yy += gap
    return y + h


def quote_of(m: Msg, quotes: bool) -> str | None:
    """Extrait d'un message ; sans citations, seuls les médias sont décrits (« une photo »)."""
    if m.kind == "text":
        if not quotes:
            return None
        return m.text if len(m.text) <= 220 else m.text[:217].rsplit(" ", 1)[0] + "…"
    lab = MEDIA_LABEL.get(m.kind, "un message")
    return lab + (f" : {m.text}" if m.text and quotes else "")


def quote_event(ev: list, quotes: bool) -> str | None:
    if len(ev) == 1:
        return quote_of(ev[0], quotes)
    c = Counter(m.kind for m in ev)
    parts = []
    if c["photo"]:
        parts.append(f"{c['photo']} {plural(c['photo'], 'photo')}")
    if c["video"]:
        parts.append(f"{c['video']} {plural(c['video'], 'vidéo')}")
    other = len(ev) - c["photo"] - c["video"]
    if other:
        parts.append(f"{other} {plural(other, 'média')}")
    cap = next((m.text for m in ev if m.text), "")
    return "📸 un album de " + " et ".join(parts) + (f" : {cap}" if cap and quotes else "")


def who_when(ev: list, with_time=False) -> str:
    m = ev[0]
    return f"{m.who}, le {fdate(m.ts, False)}" + (f" à {m.ts:%H:%M}" if with_time else "")


# --------------------------------------------------------------------------- #
#  Les diapositives
# --------------------------------------------------------------------------- #
def slide_cover(st: Stats, i, opts):
    s = Slide(i, "couverture")
    s.spaced(M, 104, "WHATSAPP · YEAR IN REVIEW")
    yr = str(st.year)
    size = fit_size(yr, "xb", 330, CONTENT_W)
    s.text(M - 8, 150, yr, "xb", size, s.accent)
    y = 150 + size * 1.08
    intro = "Notre année" if st.duo else "L'année"
    s.text(M, y, intro, "sb", 54, WHITE)
    y += 54 * 1.25
    title = st.title or "du groupe"
    y = s.para(M, y, title, "xb", fit_size(title, "xb", 96, CONTENT_W, 64), WHITE, maxlines=2, lh=1.08)
    y += 24
    sub = "" if st.duo else f"{len(st.ranking)} participants · "
    sub += f"{fnum(st.total)} messages"
    s.para(M, y, sub, "sb", 36, MUTED, maxlines=2)
    # emojis décoratifs
    top = [e for e, _ in st.emojis.most_common(3)] or ["💬", "✨", "🎉"]
    spots = [(W - 410, H - 520, 250, -12), (W - 560, H - 330, 150, 14), (W - 200, H - 300, 120, 20)]
    for e, (x, y0, h, a) in zip(top, spots):
        s.emoji(x, y0, e, h, a)
    s.text(M, H - 190, "Fais défiler 👉", "sb", 36, WHITE)
    return s


def slide_numbers(st: Stats, i, opts):
    s = Slide(i, "chiffres")
    y = s.header("Votre année en chiffres", "")
    y = 150
    size = fit_size(fnum(st.total), "xb", 220, CONTENT_W)
    s.text(M - 6, y, fnum(st.total), "xb", size, s.accent)
    y += size * 1.05
    s.text(M, y, "messages échangés", "sb", 48)
    y += 48 * 1.6
    photos = st.kinds["photo"] + st.kinds["video"] + st.kinds["gif"] + st.kinds["media"]
    photos_label = "photos & vidéos" if not st.kinds["media"] else "photos, vidéos & co"
    tiles = [
        ("✍️", fnum(st.words), "mots écrits"),
        ("📸", fnum(photos), photos_label),
        ("🎙️", fnum(st.kinds["audio"]), "messages vocaux") if st.kinds["audio"] else
        ("🔗", fnum(sum(p.links for p in st.ranking)), "liens partagés"),
        ("😀", fnum(sum(st.emojis.values())), "emojis"),
        ("📅", f"{len(st.days)}/{st.span_days}", "jours où l'on s'est écrit"),
        ("🔥", f"{st.streak[0]}\u00a0j", "d'affilée sans silence"),
    ]
    cw, ch, gap = (CONTENT_W - 24) / 2, 196, 24
    for k, (ic, val, lab) in enumerate(tiles):
        cx = M + (k % 2) * (cw + gap)
        cy = y + (k // 2) * (ch + gap)
        s.rrect((cx, cy, cx + cw, cy + ch), 30)
        s.emoji(cx + 28, cy + 26, ic, 48)
        vs = fit_size(val, "xb", 60, cw - 56)
        s.text(cx + 28, cy + 82, val, "xb", vs)
        s.para(cx + 28, cy + 82 + vs * 1.12, lab, "r", 25, MUTED, maxw=cw - 56, maxlines=2, lh=1.15)
    y += 3 * (ch + gap) + 6
    pages = st.words / 250
    if pages >= 2:
        s.para(M, y, f"📚 De quoi remplir {fnum(pages)} pages de roman.", "sb", 32, WHITE, maxlines=2)
    return s


def bar_chart(s: Slide, box, values, labels, highlight=None, value_fmt=fnum):
    x0, y0, x1, y1 = box
    n = len(values)
    gap = 14
    bw = (x1 - x0 - gap * (n - 1)) / n
    vmax = max(values) or 1
    chart_top, chart_bot = y0 + 50, y1 - 46
    for k, v in enumerate(values):
        bx = x0 + k * (bw + gap)
        h = (chart_bot - chart_top) * v / vmax
        hi = k == highlight
        col = (*s.accent, 255) if hi else (255, 255, 255, 200)
        if h > 0:
            s.d.rounded_rectangle((bx, chart_bot - max(h, 12), bx + bw, chart_bot), min(14, bw / 2), fill=col)
        s.text(bx + bw / 2, chart_bot + 12, labels[k], "sb", 24, s.accent if hi else MUTED, align="c")
        if hi:
            s.text(bx + bw / 2, chart_bot - h - 46, value_fmt(v), "xb", 30, s.accent, align="c")


def slide_months(st: Stats, i, opts):
    s = Slide(i, "mois")
    km = max(range(12), key=lambda k: st.months[k])
    y = s.header("Mois par mois", f"{MOIS[km].capitalize()}, votre mois record")
    bar_chart(s, (M, y, W - M, y + 400), st.months, [m[0].upper() for m in MOIS], km)
    y += 430
    b = st.highlights["busiest"]
    y = card(s, y, "🏆", "Le jour record", f"{fdate(b['day']).capitalize()}",
             meta=f"{fnum(b['msgs'])} messages en une journée") + 22
    ln, a, b = st.streak
    if ln >= 2:
        y = card(s, y, "🔥", "La plus longue série", f"{ln} jours d'affilée",
                 meta=f"du {fdate(a, False)} au {fdate(b, False)}") + 22
    return s


def slide_rhythm(st: Stats, i, opts):
    s = Slide(i, "rythme")
    wd, hr = max(((d, h) for d in range(7) for h in range(24)), key=lambda x: st.heat[x[0]][x[1]])
    y = s.header("Le rythme", f"Le {JOURS[wd]} vers {hr}\u00a0h, c'est l'heure de pointe")
    label_w = 78
    x0 = M + label_w
    pitch_x = (W - M - x0) / 24
    pitch_y = 54
    vmax = max(max(r) for r in st.heat) or 1
    for d in range(7):
        s.text(M, y + d * pitch_y + 8, JOURS_COURT[d], "sb", 24, MUTED)
        for h in range(24):
            v = st.heat[d][h] / vmax
            cx, cy = x0 + h * pitch_x, y + d * pitch_y
            if (d, h) == (wd, hr):
                fill = (*s.accent, 255)
            else:
                fill = (255, 255, 255, round(22 + 225 * v ** 0.6))
            s.d.rounded_rectangle((cx, cy, cx + pitch_x - 5, cy + pitch_y - 6), 7, fill=fill)
    yb = y + 7 * pitch_y + 6
    for h in (0, 6, 12, 18, 23):
        s.text(x0 + h * pitch_x + (pitch_x - 5) / 2, yb, f"{h}h", "sb", 22, MUTED, align="c")
    y = yb + 64
    hpeak = max(range(24), key=lambda h: st.hours[h])
    dfav = max(range(7), key=lambda d: st.wdays[d])
    dcalm = min(range(7), key=lambda d: st.wdays[d])
    night = sum(st.hours[:5]) / st.total * 100
    rows = [("⏰", f"Heure de pointe : {hpeak}\u00a0h – {hpeak + 1}\u00a0h"),
            ("📅", f"Jour préféré : le {JOURS[dfav]}"),
            ("😴", f"Jour le plus calme : le {JOURS[dcalm]}"),
            ("🌙", f"{night:.0f}\u00a0% des messages entre minuit et 5\u00a0h".replace(".", ","))]
    h = len(rows) * 72 + 40
    s.rrect((M, y, W - M, y + h), 34)
    for k, (ic, txt) in enumerate(rows):
        s.emoji(M + 32, y + 26 + k * 72, ic, 44)
        s.text(M + 100, y + 24 + k * 72, txt, "sb", 33, WHITE, maxw=CONTENT_W - 130)
    return s


def slide_ranking(st: Stats, i, opts):
    s = Slide(i, "classement")
    top = st.ranking[0]
    y = s.header("Qui parle le plus ?", f"{top.name} mène la danse")
    rows = [(p.name, p.n) for p in st.ranking[:8]]
    if len(st.ranking) > 8:
        rest = st.ranking[8:]
        rows[-1] = (f"Les {len(rest) + 1} autres", sum(p.n for p in rest) + st.ranking[7].n)
    vmax = rows[0][1]
    row_h = min(150, (H - 150 - y) / len(rows))
    for k, (name, n) in enumerate(rows):
        ry = y + k * row_h
        pct = n / st.total * 100
        right = f"{fnum(n)} · {pct:.0f}\u00a0%"
        rw = text_width(right, "sb", 28)
        col = s.accent if k == 0 else WHITE
        fs = 40 if row_h >= 130 else 34
        s.text(M, ry, f"{k + 1}", "xb", fs, col)
        s.text(M + 60, ry, name, "sb", fs, col, maxw=CONTENT_W - 60 - rw - 20)
        s.text(W - M, ry + fs - 30, right, "sb", 28, MUTED, align="r")
        bx0, by, bh = M + 60, ry + fs * 1.5, 24 if row_h >= 130 else 20
        s.d.rounded_rectangle((bx0, by, W - M, by + bh), bh / 2, fill=(255, 255, 255, 40))
        s.d.rounded_rectangle((bx0, by, bx0 + max(bh, (W - M - bx0) * n / vmax), by + bh), bh / 2,
                              fill=(*s.accent, 255) if k == 0 else (255, 255, 255, 220))
    return s


def slide_duel(st: Stats, i, opts):
    s = Slide(i, "duel")
    a, b = st.ranking
    y = s.header("Le duel", f"{a.name} vs {b.name}", maxlines=2)
    s.text(M, y, a.name, "xb", 34, s.accent, maxw=CONTENT_W / 2 - 40)
    s.text(W - M, y, b.name, "xb", 34, WHITE, align="r", maxw=CONTENT_W / 2 - 40)
    y += 70

    def fav(p):
        return p.emojis.most_common(1)[0][0] if p.emojis else "–"

    metrics = [
        ("Messages", a.n, b.n, fnum),
        ("Mots écrits", a.words, b.words, fnum),
        ("Mots par message", a.words_per_msg, b.words_per_msg, lambda v: f"{v:.1f}".replace(".", ",")),
        ("Médias envoyés", a.media, b.media, fnum),
        ("Emojis", a.emoji_n, b.emoji_n, fnum),
        ("Conversations lancées", a.starts, b.starts, fnum),
        ("Fous rires (mdr, haha, 😂…)", a.laughs, b.laughs, fnum),
    ]
    ra, rb = a.reply_median, b.reply_median
    row_h = 116
    for label, va, vb, fmt in metrics:
        tot = (va + vb) or 1
        s.text(W / 2, y, label, "sb", 26, MUTED, align="c")
        s.text(M, y - 4, fmt(va), "xb", 34, s.accent)
        s.text(W - M, y - 4, fmt(vb), "xb", 34, WHITE, align="r")
        by = y + 50
        split = M + CONTENT_W * va / tot
        s.d.rounded_rectangle((M, by, W - M, by + 18), 9, fill=(255, 255, 255, 215))
        s.d.rounded_rectangle((M, by, max(M + 18, split), by + 18), 9, fill=(*s.accent, 255))
        y += row_h
    extra = []
    if ra is not None and rb is not None:
        extra.append(f"Temps de réponse : {fdur(ra)} pour {a.name}, {fdur(rb)} pour {b.name}")
    extra.append(f"Emoji fétiche : {fav(a)} pour {a.name}, {fav(b)} pour {b.name}")
    for e in extra:
        y = s.para(M, y + 4, e, "sb", 28, WHITE, maxlines=2, lh=1.25)
    return s


def slide_styles(st: Stats, i, opts):
    s = Slide(i, "styles")
    y = s.header("Chacun son style", "Qui écrit comment ?")
    people = st.ranking[:8]
    cols = [("Mots/msg", lambda p: p.words_per_msg, lambda v: f"{v:.1f}".replace(".", ","), max),
            ("Médias", lambda p: p.media, fnum, max),
            ("Réponse", lambda p: p.reply_median, lambda v: fdur(v) if v is not None else "–", min),
            ("Lance", lambda p: p.starts, fnum, max),
            ("Emoji", None, None, None)]
    name_w = 268
    cw = (CONTENT_W - name_w) / len(cols)
    for k, (lab, *_r) in enumerate(cols):
        s.text(M + name_w + k * cw + cw / 2, y, lab, "sb", 23, MUTED, align="c")
    y += 50
    best = {}
    for k, (lab, get, fmt, pick) in enumerate(cols):
        if get is None:
            continue
        vals = [get(p) for p in people if get(p) is not None]
        if vals and vals.count(pick(vals)) == 1:
            best[k] = pick(vals)
    row_h = min(124, (H - 150 - y) / len(people))
    for r, p in enumerate(people):
        ry = y + r * row_h
        if r % 2 == 0:
            s.rrect((M - 16, ry - 4, W - M + 16, ry + row_h - 12), 24, fill=(255, 255, 255, 28))
        mid = ry + (row_h - 16) / 2
        s.text(M + 6, mid - 22, p.name, "sb", 30, WHITE, maxw=name_w - 20)
        for k, (lab, get, fmt, pick) in enumerate(cols):
            cx = M + name_w + k * cw + cw / 2
            if get is None:
                e = p.emojis.most_common(1)[0][0] if p.emojis else None
                if e:
                    s.emoji(cx - 21, mid - 21, e, 42)
                continue
            v = get(p)
            top = v is not None and len(people) > 1 and v == best.get(k)
            txt = fmt(v)
            s.text(cx, mid - 21, txt, "xb" if top else "sb", fit_size(txt, "sb", 29, cw - 8),
                   s.accent if top else WHITE, align="c")
    return s


def slide_emojis(st: Stats, i, opts):
    if not st.emojis:
        return None
    s = Slide(i, "emojis")
    top = st.emojis.most_common(10)
    e1, n1 = top[0]
    y = s.header(f"{fnum(sum(st.emojis.values()))} emojis envoyés", f"Votre emoji de l'année : {e1}",
                 maxlines=2)
    s.emoji(W / 2 - 115, y + 6, e1, 230)
    s.text(W / 2, y + 258, f"× {fnum(n1)}", "xb", 48, s.accent, align="c")
    y += 350
    rest = top[1:]
    cw = CONTENT_W / 3
    for k, (e, n) in enumerate(rest):
        cx = M + (k % 3) * cw + cw / 2
        cy = y + (k // 3) * 182
        s.text(cx - cw / 2 + 18, cy + 4, f"{k + 2}", "xb", 26, MUTED)
        s.emoji(cx - 55, cy, e, 110)
        s.text(cx, cy + 122, fnum(n), "sb", 30, WHITE, align="c")
    return s


def slide_words(st: Stats, i, opts):
    words = st.wordc.most_common(18 if len(st.signature) <= 2 else 14)
    if len(words) < 3:
        return None
    s = Slide(i, "mots")
    w1 = words[0][0]
    y = s.header("Les mots de l'année", f"Le mot de l'année : «\u00a0{w1}\u00a0»", maxlines=2)
    # nuage de mots en pastilles
    nmax, nmin = words[0][1], words[-1][1]
    items = []
    for k, (w, n) in enumerate(words):
        t = (math.sqrt(n) - math.sqrt(nmin)) / ((math.sqrt(nmax) - math.sqrt(nmin)) or 1)
        size = round(34 + 50 * t)
        items.append((w, n, size, k == 0))
    lines, cur, cur_w = [], [], 0
    for it in items:
        pw = text_width(it[0], "xb", it[2]) + 48
        if cur and cur_w + pw > CONTENT_W:
            lines.append((cur, cur_w - 14))
            cur, cur_w = [], 0
        cur.append((it, pw))
        cur_w += pw + 14
    if cur:
        lines.append((cur, cur_w - 14))
    for line, lw in lines:
        x = M + (CONTENT_W - lw) / 2
        lh = max(it[2] for it, _ in line) * 1.45
        for (w, n, size, first), pw in line:
            ph = size * 1.4
            py = y + (lh - ph) / 2
            s.rrect((x, py, x + pw, py + ph), ph / 2,
                    fill=(*s.accent, 255) if first else (255, 255, 255, 40))
            s.text(x + 24, py + size * 0.14, w, "xb", size, (30, 20, 40) if first else WHITE)
            x += pw + 14
        y += lh + 10
        if y > (900 if len(st.signature) <= 2 else 800):
            break
    sig = [(p.name, st.signature[p.name]) for p in st.ranking[:6] if p.name in st.signature]
    if sig:
        y += 20
        s.spaced(M, y, "MOTS SIGNATURE")
        y += 50
        cols = 2 if len(sig) > 1 else 1
        cw = (CONTENT_W - 20 * (cols - 1)) / cols
        for k, (name, w) in enumerate(sig):
            cx = M + (k % cols) * (cw + 20)
            cy = y + (k // cols) * 118
            if cy + 100 > H - 110:
                break
            s.rrect((cx, cy, cx + cw, cy + 100), 26)
            s.text(cx + 24, cy + 12, name, "sb", 24, MUTED, maxw=cw - 48)
            s.text(cx + 24, cy + 44, f"«\u00a0{w}\u00a0»", "xb", 34, WHITE, maxw=cw - 48)
    return s


def slide_moments(st: Stats, i, opts):
    s = Slide(i, "moments_forts")
    hl = st.highlights
    y = s.header("Les moments forts", "Les moments qui ont marqué l'année", maxlines=2)
    b = hl["busiest"]
    meta = f"{fnum(b['msgs'] - b['media'])} messages"
    if b["media"]:
        meta += f" et {fnum(b['media'])} photos ou vidéos"
    if b["kw"]:
        meta += " · on a parlé de : " + ", ".join(b["kw"])
    y = card(s, y, "🌋", "Le jour le plus fou", fdate(b["day"]).capitalize(), meta=meta) + 20
    for key, icon, label, what in (
            ("reacted", "🔥", "Le post qui a fait le plus réagir", "réactions"),
            ("funniest", "🤣", "Le message qui a le plus fait rire", "éclats de rire")):
        if key not in hl or y > H - 330:
            continue
        ev, n, people = hl[key]
        q = quote_event(ev, opts.quotes)
        main = None if q else who_when(ev)
        meta = (who_when(ev) + " · " if q else "") + f"{n} {what}" + \
            (f" de {people} personnes" if people > 1 else "")
        y = card(s, y, icon, label, main, quote=q, meta=meta, quote_lines=2, main_size=40) + 20
    name, nb, ts = hl["burst"]
    if nb >= 5 and y < H - 300:
        y = card(s, y, "🎤", "Le plus long monologue", f"{name} : {nb} messages d'affilée",
                 meta=f"le {fdate(ts)}", main_size=40) + 20
    return s


def slide_moments2(st: Stats, i, opts):
    s = Slide(i, "premier_dernier")
    hl = st.highlights
    y = s.header("Du premier au dernier message", "Une année de A à Z", maxlines=2)
    ql = 2

    def event_card(y, icon, label, ev, with_time=True, main_alt=None):
        q = quote_event(ev, opts.quotes)
        m = ev[0]
        when = f"{fdate(m.ts)}" + (f" à {m.ts:%H:%M}" if with_time else "")
        return card(s, y, icon, label, None if q else (main_alt or m.who), quote=q, quote_lines=ql,
                    meta=f"{m.who} · {when}" if q else when, main_size=40) + 20

    y = event_card(y, "🎬", "Les premiers mots de l'année", hl["first"])
    if "comeback" in hl:
        days, ev = hl["comeback"]
        y = event_card(y, "🔁", f"Le grand retour après {days} jours de silence", ev, False,
                       f"{ev[0].who} a relancé la conversation")
    if "longest" in hl and y < H - 420:
        m = hl["longest"]
        nw = len(m.text.split())
        y = card(s, y, "📜", "Le plus long message", f"{m.who} : {nw} mots",
                 meta=f"le {fdate(m.ts)}", main_size=40) + 20
    if y < H - 330:
        y = event_card(y, "🏁", "Les derniers mots (pour l'instant)", hl["last"])
    return s


def compute_awards(st: Stats) -> list[tuple[str, str, str, str]]:
    total = st.total
    min_n = 1 if st.duo else max(10, round(total * 0.02))
    el = [p for p in st.ranking if p.n >= min_n]
    if len(el) < 2:
        return []
    aw = []

    def best(key, cond=lambda p: True, low=False):
        cands = [p for p in el if cond(p) and key(p) is not None]
        if not cands:
            return None
        return (min if low else max)(cands, key=key)

    p = best(lambda p: p.night / p.n, lambda p: p.night >= 5)
    if p:
        aw.append(("🦉", "Oiseau de nuit", p.name,
                   f"{p.night / p.n * 100:.0f}\u00a0% de ses messages entre minuit et 5\u00a0h"))
    p = best(lambda p: p.reply_median, lambda p: p.reply_median is not None and len(p.replies) >= 20, low=True)
    if p:
        aw.append(("⚡", "Réponse éclair", p.name, f"répond en {fdur(p.reply_median)} en général"))
    p = best(lambda p: p.laughs / p.n, lambda p: p.laughs >= 5)
    if p:
        aw.append(("🤣", "Rire facile", p.name, f"{fnum(p.laughs)} messages avec mdr, haha ou 😂"))
    if st.kinds["audio"]:
        p = best(lambda p: p.kinds["audio"], lambda p: p.kinds["audio"] >= 3)
        if p:
            aw.append(("🎙️", "Micro d'or", p.name, f"{fnum(p.kinds['audio'])} messages vocaux"))
    p = best(lambda p: p.kinds["photo"] + p.kinds["video"] + p.kinds["media"])
    if p and p.media >= 5:
        n = p.kinds["photo"] + p.kinds["video"] + p.kinds["media"]
        aw.append(("📸", "Paparazzi", p.name,
                   f"{fnum(n)} {'médias' if st.kinds['media'] else 'photos et vidéos'}"))
    p = best(lambda p: p.words_per_msg, lambda p: p.text_n >= 20)
    if p:
        aw.append(("✒️", "Plume d'or", p.name, f"{p.words_per_msg:.1f} mots par message".replace(".", ",")))
    p = best(lambda p: p.starts)
    if p and p.starts >= 3:
        aw.append(("🚀", "Lanceur de conversations", p.name, f"a lancé {fnum(p.starts)} conversations"))
    p = best(lambda p: p.early / p.n, lambda p: p.early >= 5)
    if p:
        aw.append(("🐓", "Lève-tôt", p.name, f"{fnum(p.early)} messages entre 5\u00a0h et 8\u00a0h"))
    p = best(lambda p: p.burst)
    if p and p.burst >= 8:
        aw.append(("🔫", "Mitraillette", p.name, f"{p.burst} messages d'affilée sans réponse"))
    p = best(lambda p: p.emoji_n / p.n, lambda p: p.emoji_n >= 10)
    if p:
        aw.append(("🤩", "Accro aux emojis", p.name,
                   f"{p.emoji_n / p.n:.1f} emoji par message".replace(".", ",")))
    p = best(lambda p: p.links, lambda p: p.links >= 5)
    if p:
        aw.append(("🔗", "Veille internet", p.name, f"{fnum(p.links)} liens partagés"))
    p = best(lambda p: p.deleted, lambda p: p.deleted >= 3)
    if p:
        aw.append(("🫣", "Gomme magique", p.name, f"{fnum(p.deleted)} messages supprimés"))
    p = best(lambda p: p.edited, lambda p: p.edited >= 3)
    if p:
        aw.append(("✏️", "Perfectionniste", p.name, f"{fnum(p.edited)} messages modifiés"))
    return aw[:8]


def slide_awards(st: Stats, i, opts, awards, part, parts):
    s = Slide(i, f"awards_{part + 1}")
    title = "Et les awards sont attribués à…" if part == 0 else "La cérémonie continue…"
    y = s.header(f"Les awards {st.year}" + (f" · {part + 1}/{parts}" if parts > 1 else ""), title,
                 maxlines=2)
    n = len(awards)
    avail = H - 120 - y
    gap = 20
    ch = min(212, (avail - gap * (n - 1)) / max(n, 1))
    for k, (ic, lab, who, detail) in enumerate(awards):
        cy = y + k * (ch + gap)
        s.rrect((M, cy, W - M, cy + ch), 34)
        eh = min(104, ch - 60)
        s.emoji(M + 30, cy + (ch - eh) / 2, ic, eh)
        tx = M + 30 + eh + 30
        tw = W - M - 30 - tx
        s.text(tx, cy + 26, lab.upper(), "b", 24, s.accent, maxw=tw)
        ns = fit_size(who, "xb", 50, tw, 34)
        s.text(tx, cy + 62, who, "xb", ns, WHITE, maxw=tw)
        s.para(tx, cy + 70 + ns * 1.15, detail, "r", 26, MUTED, maxw=tw, maxlines=2, lh=1.2)
    return s


def slide_outro(st: Stats, i, opts):
    s = Slide(i, "fin")
    s.spaced(M, 104, "C'EST TOUT… POUR CETTE ANNÉE")
    ems = sum(st.emojis.values())
    big = wrap(f"Vivement {st.year + 1}\u00a0!", "xb", 130, CONTENT_W)
    txt = f"{fnum(st.total)} messages, {fnum(ems)} emojis et {len(st.days)} jours à se parler."
    small = wrap(txt, "sb", 50, CONTENT_W)
    thanks = "Merci d’être là\u00a0❤️" if st.duo else "Merci à tous d’être là\u00a0❤️"
    top = [e for e, _ in st.emojis.most_common(5)]
    h = len(big) * 130 * 1.05 + 50 + len(small) * 50 * 1.25 + 30 + 60 * 1.2 + (170 if top else 0)
    y = max(200, (H - h) / 2 - 20)
    for line in big:
        s.text(M, y, line, "xb", 130, s.accent)
        y += 130 * 1.05
    y += 50
    y = s.para(M, y, txt, "sb", 50, WHITE, lh=1.25) + 30
    s.text(M, y, thanks, "xb", 60, WHITE)
    y += 60 * 1.2 + 50
    x = M
    for e in top:
        x += s.emoji(x, y, e, 120) + 28
    return s


# --------------------------------------------------------------------------- #
#  Programme principal
# --------------------------------------------------------------------------- #
def choose_year(msgs: list[Msg]) -> int:
    last = msgs[-1].ts
    years = {m.ts.year for m in msgs}
    if last.month == 1 and last.year - 1 in years:
        return last.year - 1
    return last.year


def build(st: Stats, opts) -> list[Slide]:
    builders = [slide_cover, slide_numbers, slide_months, slide_rhythm]
    builders.append(slide_duel if st.duo else slide_ranking)
    if not st.duo and len(st.ranking) >= 3:
        builders.append(slide_styles)
    builders += [slide_emojis, slide_words, slide_moments, slide_moments2]
    awards = compute_awards(st)
    chunks = [awards[k:k + 4] for k in range(0, len(awards), 4)]
    slides: list[Slide] = []
    i = 0
    for b in builders:
        sl = b(st, i, opts)
        if sl is not None:
            slides.append(sl)
            i += 1
    for k, ch in enumerate(chunks):
        slides.append(slide_awards(st, i, opts, ch, k, len(chunks)))
        i += 1
    slides.append(slide_outro(st, i, opts))
    footer = f"{st.title} · {st.year}" if st.title else f"Year in review {st.year}"
    for k, sl in enumerate(slides):
        sl.chrome(k, len(slides), footer)
    return slides


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Crée un « Year in review » en images à partir d'un export WhatsApp.")
    ap.add_argument("export", type=Path, help="fichier .txt ou .zip exporté depuis WhatsApp")
    ap.add_argument("--annee", type=int, help="année à résumer (par défaut : la dernière de l'export)")
    ap.add_argument("--titre", help="nom affiché (par défaut : déduit du nom du fichier)")
    ap.add_argument("--sortie", type=Path, help="dossier des images (par défaut : à côté de l'export)")
    ap.add_argument("--alias", action="append", default=[], metavar="ANCIEN=NOUVEAU",
                    help="renommer quelqu'un, ex. --alias \"+33 6 12 34 56 78=Paul\" (répétable)")
    ap.add_argument("--exclure", action="append", default=[], metavar="NOM",
                    help="ignorer les messages d'une personne (répétable)")
    ap.add_argument("--sans-citations", dest="quotes", action="store_false",
                    help="ne recopier aucun message dans les images")
    ap.add_argument("--format-date", choices=["jma", "mja", "amj"],
                    help="ordre des dates de l'export si la détection automatique se trompe")
    ap.add_argument("--polices", type=Path, help="dossier contenant Poppins et NotoColorEmoji.ttf")
    ap.add_argument("--hors-ligne", action="store_true", help="ne jamais télécharger de police")
    ap.add_argument("--png", action="store_true", help="enregistrer en PNG plutôt qu'en JPEG")
    opts = ap.parse_args(argv)

    if not opts.export.exists():
        hint = ""
        near = [q for q in Path.cwd().glob("*/*.txt") if q.name == opts.export.name]
        if near:
            hint = f"\nIl se trouve peut-être ici : \"{near[0].parent}\" (passe ce dossier au script)."
        sys.exit(f"Fichier introuvable : {opts.export}{hint}")
    lines, guessed_title = read_export(opts.export)
    msgs = parse(lines, opts.format_date)
    alias = dict(a.split("=", 1) for a in opts.alias if "=" in a)
    excl = set(opts.exclure)
    for m in msgs:
        m.who = alias.get(m.who, m.who)
    msgs = [m for m in msgs if m.who not in excl]
    if not msgs:
        sys.exit("Aucun message après filtrage.")
    export_end = msgs[-1].ts.date()
    year = opts.annee or choose_year(msgs)
    ym = [m for m in msgs if m.ts.year == year]
    if not ym:
        years = sorted({m.ts.year for m in msgs})
        sys.exit(f"Aucun message en {year}. Années présentes : {', '.join(map(str, years))}")
    title = opts.titre if opts.titre is not None else guessed_title

    global T
    T = Typo(opts.polices, download=not opts.hors_ligne)

    st = analyse(ym, year, title, export_end)
    if st.duo and opts.titre is None:
        st.title = f"{st.ranking[0].name} & {st.ranking[1].name}"
    print(f"{fnum(st.total)} messages de {len(st.ranking)} personnes en {year} "
          f"({', '.join(p.name for p in st.ranking[:6])}{'…' if len(st.ranking) > 6 else ''})")
    slides = build(st, opts)

    out = opts.sortie or opts.export.resolve().parent / f"year_in_review_{year}"
    out.mkdir(parents=True, exist_ok=True)
    ext = "png" if opts.png else "jpg"
    known = {"couverture", "chiffres", "mois", "rythme", "classement", "duel", "styles", "emojis",
             "mots", "moments_forts", "premier_dernier", "awards_1", "awards_2", "fin"}
    for old in out.glob(f"[0-9][0-9]_*.{ext}"):   # images d'un précédent passage uniquement
        if old.stem[3:] in known:
            old.unlink()
    for k, sl in enumerate(slides, 1):
        p = out / f"{k:02d}_{sl.name}.{ext}"
        if opts.png:
            sl.img.save(p, compress_level=6)
        else:
            sl.img.save(p, quality=92, subsampling=0)
    print(f"{len(slides)} images créées dans : {out}")
    print("Pour les partager : dans WhatsApp, joindre les images dans l'ordre, "
          "en qualité HD de préférence.")


if __name__ == "__main__":
    main()
