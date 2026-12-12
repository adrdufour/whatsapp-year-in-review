# WhatsApp — Year in review

**Ton année WhatsApp résumée en une douzaine d'images « façon Wrapped », à envoyer directement dans la conversation.**

[![Licence : GPL v3](https://img.shields.io/badge/licence-GPLv3-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)
![100 % local](https://img.shields.io/badge/donn%C3%A9es-100%25%20locales-2ea44f.svg)

🌐 **Page de présentation :** <https://adrdufour.github.io/whatsapp-year-in-review/>

![Aperçu des images générées](docs/apercu.jpg)

Un script Python lit l'export texte d'une conversation WhatsApp (groupe ou conversation à deux,
Android ou iPhone) et produit des images verticales 1080 × 1350. Ce format s'affiche en entier
dans une conversation WhatsApp ; envoyées ensemble, les images forment un album qu'on fait défiler.

> Les exemples ci-dessus et dans [`docs/exemples/`](docs/exemples) sont générés à partir de
> conversations **entièrement fictives** (voir [`exemples/generer_conversation.py`](exemples/generer_conversation.py)).

## Ce qu'il y a dedans

| Image | Contenu |
|---|---|
| Couverture | l'année, le nom du groupe, les emojis phares |
| Chiffres clés | messages, mots, médias, vocaux, emojis, jours actifs, plus longue série |
| Mois par mois | histogramme, mois record, jour record |
| Rythme | carte jour × heure, heure de pointe, jour préféré, part des messages nocturnes |
| Classement / Duel | qui écrit le plus ; à deux, un face-à-face statistique |
| Chacun son style | mots par message, médias, temps de réponse, conversations lancées, emoji fétiche |
| Emojis | l'emoji de l'année et le top 10 |
| Mots | nuage des mots de l'année et « mot signature » de chacun |
| Moments forts | jour le plus fou, post qui a fait le plus réagir, message qui a le plus fait rire, plus long monologue, premiers et derniers mots, grand retour après un silence |
| Awards | oiseau de nuit, réponse éclair, rire facile, micro d'or, paparazzi, plume d'or, lève-tôt… |
| Fin | le bilan, et rendez-vous l'année prochaine |

Les moments forts sont repérés **sans IA**, par des règles simples :

- les photos et vidéos envoyées en rafale par la même personne (moins de 3 minutes d'écart)
  comptent comme **un seul album**, pour ne pas fausser le jour le plus fou ou les monologues ;
- WhatsApp **n'exporte pas les réactions** (👍 ❤️ 😂 posés sur un message). Le script repère donc
  les réactions *écrites* (« bravo », « trop beau », « mdr », un emoji seul, un sticker…) et
  rattache chacune, dans les 3 heures, au message précédent le plus plausible : un album ou une
  photo pèse plus qu'une réplique, un message proche plus qu'un lointain, et un mot en commun
  renforce le lien. « Le post qui a fait le plus réagir » est celui qui en a reçu de plus de
  personnes différentes ; « le message qui a le plus fait rire », pareil avec les seuls rires ;
- une carte n'apparaît que si le signal est suffisant (au moins 3 réactions, de 3 personnes dans
  un groupe) : dans un groupe qui réagit surtout avec les réactions WhatsApp, elle peut manquer.

## Confidentialité

Tout est calculé **sur ton ordinateur** : le script n'envoie le contenu de la conversation nulle part.
La seule connexion réseau sert, au premier lancement, à télécharger deux polices libres
(Poppins et Noto Color Emoji, ~11 Mo) dans `~/.cache/whatsapp_year_in_review/polices`.
L'option `--hors-ligne` l'empêche.

Les images peuvent contenir des extraits de messages (moments forts) : l'option
`--sans-citations` les retire.

## Installation

```bash
git clone https://github.com/adrdufour/whatsapp-year-in-review.git
cd whatsapp-year-in-review
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt     # Windows : .venv\Scripts\pip install -r requirements.txt
```

La seule dépendance est [Pillow](https://python-pillow.org/).

## Utilisation

### 1. Exporter la conversation

- **Android** : ouvrir la conversation → ⋮ → *Plus* → *Exporter la discussion* → **Sans médias**.
- **iPhone** : ouvrir la conversation → toucher le nom en haut → *Exporter la discussion* → **Sans médias**.

On obtient un `.txt` (Android) ou un `.zip` (iPhone). Le script accepte l'un, l'autre, ou le
dossier dans lequel l'archive a été décompressée.

### 2. Générer les images

```bash
.venv/bin/python whatsapp_year_in_review.py "Discussion WhatsApp avec Les Copains.txt"
```

Les images arrivent dans `year_in_review_<année>/`, à côté de l'export :
`01_couverture.jpg`, `02_chiffres.jpg`, …

Pour essayer sans vraie conversation :

```bash
.venv/bin/python exemples/generer_conversation.py
.venv/bin/python whatsapp_year_in_review.py "exemples/conversations/Discussion WhatsApp avec Les Copains.txt"
```

### 3. Partager

Dans la conversation : trombone → *Galerie* / *Photos* → sélectionner les images **dans l'ordre**
(01, 02, …) → activer **HD** → envoyer.

## Options

| Option | Effet |
|---|---|
| `--annee 2026` | année résumée (par défaut : celle du dernier message, ou la précédente si on est en janvier) |
| `--titre "Les Copains"` | nom affiché (par défaut : déduit du nom du fichier ; « A & B » pour une conversation à deux) |
| `--alias "+33 6 39 98 12 34=Paul"` | renommer quelqu'un, par exemple un numéro non enregistré (répétable) |
| `--exclure "Paul"` | ignorer les messages d'une personne (répétable) |
| `--sans-citations` | ne recopier aucun message dans les images |
| `--format-date jma` | forcer l'ordre jour/mois/année si la détection automatique se trompe (`mja`, `amj`) |
| `--sortie DOSSIER` | dossier de sortie |
| `--png` | PNG au lieu de JPEG |
| `--polices DOSSIER` | utiliser des polices déjà présentes (Poppins-*.ttf, NotoColorEmoji.ttf) |
| `--hors-ligne` | ne rien télécharger (polices de secours, emojis non dessinés) |

## Formats reconnus

- Android et iPhone, en français, en anglais et dans la plupart des langues utilisant des chiffres
  arabes pour les dates (`12/01/2026 14:23 -`, `[1/12/26, 2:23:45 PM]`, `2026-01-12 14:23`…).
- Ordre jour/mois détecté automatiquement.
- Messages sur plusieurs lignes, messages supprimés ou modifiés, médias omis ou joints
  (photos, vidéos, vocaux, stickers, GIF, documents), messages système ignorés.

Une ligne mal reconnue ? Ouvre une *issue* avec 3 ou 4 lignes d'export **anonymisées**.

## Limites connues

- Un export Android « sans médias » ne distingue pas photos, vidéos et vocaux : tout y est
  « média omis ». Le prix « micro d'or » n'apparaît alors pas.
- WhatsApp limite l'export à environ 40 000 messages sans médias (10 000 avec médias) : pour une
  conversation très active, les mois les plus anciens peuvent manquer.
- Les réactions WhatsApp ne figurent pas dans l'export : seules les réactions écrites sont comptées.
- Les mots, les rires et les réactions sont repérés avec des listes pensées pour le français et l'anglais.

## Licence et crédits

- Code : [GNU GPL v3](LICENSE) ou ultérieure.
- Polices téléchargées à l'exécution, non redistribuées avec le code :
  [Poppins](https://github.com/itfoundry/Poppins) et
  [Noto Color Emoji](https://github.com/googlefonts/noto-emoji), sous licence SIL Open Font License 1.1.
  La page de présentation embarque Poppins avec sa [licence](docs/fonts/OFL.txt).

Projet indépendant, sans lien avec WhatsApp ni Meta. « WhatsApp » est une marque de ses détenteurs,
citée ici uniquement pour désigner le format des fichiers d'export.
