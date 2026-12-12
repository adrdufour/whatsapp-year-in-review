#!/usr/bin/env python3
"""
Génère des exports WhatsApp entièrement fictifs, pour essayer le script sans
utiliser de vraie conversation.

    python exemples/generer_conversation.py
    python whatsapp_year_in_review.py "exemples/conversations/Discussion WhatsApp avec Les Copains.txt"

Crée dans exemples/conversations/ :
  - « Discussion WhatsApp avec Les Copains.txt » : groupe de 6, format Android français ;
  - « WhatsApp Chat - Léa.zip » : conversation à deux, format iPhone anglais.
Le numéro de téléphone utilisé fait partie des plages réservées à la fiction (ARCEP).
"""
import random
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

PHRASES = [
    "On se retrouve où ce soir ?", "Grave, j'arrive dans 10 min", "Quelqu'un a vu mes clés ??",
    "Trop bien la soirée hier 🎉", "Je suis en retard désolé 😅", "Barbecue samedi chez moi 🔥",
    "Qui ramène les bières ? 🍻", "Moi je prends les chips", "Vous avez vu le match ?? ⚽",
    "Incroyable ce but", "Bon anniversaire !!! 🎂🎉", "Merci à tous ❤️", "Je suis crevé",
    "Plage demain ? ☀️", "Il pleut encore 🙄", "Ok ça marche 👍", "C'est qui qui conduit ?",
    "Rdv à la gare à 18h", "J'ai raté le train 😭", "Apéro improvisé chez Julie ?",
    "Trop drôle cette vidéo", "Je vous envoie les photos", "Vacances en Bretagne cet été ?",
    "J'ai réservé le gîte 🏡", "Il faut qu'on parle du budget", "Rando dimanche ⛰️ qui est chaud ?",
    "Je ramène la raclette 🧀", "Bonne nuit les gens 😴", "Debout là-dedans ☕",
    "Quelqu'un a un chargeur ?", "Le resto était top 👌", "Pizza ce soir ? 🍕",
]
JOKES = ["Le chat a mangé mon devoir, littéralement 🐱", "J'ai dit bonjour à un mannequin dans la vitrine",
         "Mon GPS m'a demandé si j'étais sûr de moi", "J'ai mis le sel dans le café ce matin"]
LAUGHS = ["mdr", "MDRRR", "ptdr 😂", "😂😂😂", "hahaha", "🤣🤣", "jpp", "mort de rire"]
CAPTIONS = ["Les photos du week-end 🏖️", "Souvenirs de la rando ⛰️", "Le gâteau d'anniversaire 🎂",
            "Vue depuis le gîte 😍"]
REACTIONS = ["Trop beau ❤️", "Magnifique 😍", "Waouh", "😍😍", "Trop bien !", "Bravo 👏"]
LONG = ("Bon je fais un message un peu long parce qu'il faut vraiment qu'on organise les vacances "
        "correctement cette fois, l'année dernière on s'y est pris trop tard et on a fini dans un "
        "camping sans douche. Donc je propose qu'on vote avant la fin du mois, qu'on fixe un budget "
        "maximum par personne et qu'on réserve tout de suite. Qui est partant ? Répondez vite svp.")


def generate(people, start, end, fmt, seed=42):
    rnd = random.Random(seed)
    weights = [rnd.uniform(0.5, 3) for _ in people]
    if fmt == "android":
        hdr = "{d:%d/%m/%Y %H:%M} - {who}: {txt}"
        lines = [f"{start:%d/%m/%Y %H:%M} - Les messages et les appels sont chiffrés de bout en bout.",
                 f"{start:%d/%m/%Y %H:%M} - {people[0]} a créé le groupe « Les Copains »"]
        media, deleted = "<Médias omis>", "Ce message a été supprimé"
    else:
        hdr = "[{d:%m/%d/%y, %I:%M:%S %p}] {who}: {txt}"
        lines = [f"[{start:%m/%d/%y, %I:%M:%S %p}] {people[0]}: "
                 "‎Messages and calls are end-to-end encrypted."]
        media, deleted = "‎image omitted", "‎This message was deleted."
    t = start
    while True:
        t += timedelta(minutes=rnd.choice([1, 2, 3, 5, 8]) if rnd.random() < 0.85 else rnd.randint(240, 2000))
        if rnd.random() < 0.002:
            t += timedelta(days=rnd.randint(4, 12))
        if 1 <= t.hour < 7 and rnd.random() < 0.85:
            t = t.replace(hour=7, minute=rnd.randint(0, 59))
        if t > end:
            break
        who = rnd.choices(people, weights)[0]
        r = rnd.random()
        if r < 0.04:
            txt = media if fmt == "android" or rnd.random() < 0.6 else "‎audio omitted"
        elif r < 0.05:
            txt = deleted
        elif r < 0.055:
            lines.append(hdr.format(d=t, who=who, txt=rnd.choice(JOKES)))
            for _ in range(rnd.randint(2, 5)):
                t += timedelta(seconds=rnd.randint(10, 90))
                other = rnd.choice([p for p in people if p != who])
                lines.append(hdr.format(d=t, who=other, txt=rnd.choice(LAUGHS)))
            continue
        elif r < 0.057:
            # album : plusieurs photos d'un coup, puis des réactions
            n = rnd.randint(4, 12)
            for k in range(n):
                cap = (" " + rnd.choice(CAPTIONS)) if (k == 0 and fmt == "android") else ""
                pic = f"IMG-{t:%Y%m%d}-WA{k:04d}.jpg (fichier joint){cap}" if fmt == "android" \
                    else "\u200eimage omitted"
                lines.append(hdr.format(d=t, who=who, txt=pic))
            for other in rnd.sample([p for p in people if p != who], k=min(len(people) - 1, rnd.randint(2, 4))):
                t += timedelta(seconds=rnd.randint(20, 400))
                lines.append(hdr.format(d=t, who=other, txt=rnd.choice(REACTIONS)))
            continue
        elif r < 0.059:
            txt = LONG
        elif r < 0.07:
            txt = "Regarde ça https://www.example.com/article/" + str(rnd.randint(1, 999))
        else:
            txt = rnd.choice(PHRASES)
            if rnd.random() < 0.1:
                txt += " " + rnd.choice(["😂", "❤️", "👍🏽", "🇫🇷", "🔥", "😍"])
        lines.append(hdr.format(d=t, who=who, txt=txt))
    return "\n".join(lines) + "\n"


def main():
    out = Path(__file__).resolve().parent / "conversations"
    out.mkdir(exist_ok=True)
    group = generate(["Julie", "Paul", "Maman ❤️", "+33 6 39 98 12 34", "Karim", "Sophie-Anne de la Fontaine"],
                     datetime(2025, 11, 20, 9, 0), datetime(2026, 12, 12, 23, 0), "android")
    (out / "Discussion WhatsApp avec Les Copains.txt").write_text(group, encoding="utf-8")
    duo = generate(["Léa", "Tom"], datetime(2026, 1, 1, 0, 12), datetime(2026, 12, 12, 23, 0), "ios", seed=7)
    with zipfile.ZipFile(out / "WhatsApp Chat - Léa.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("_chat.txt", duo)
    print("Conversations fictives créées dans", out)


if __name__ == "__main__":
    main()
