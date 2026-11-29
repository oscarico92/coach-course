# Vidéo de démonstration (3 à 5 min) : montage et déroulé

La consigne demande, pour le parcours Texte : **un cas réussi, une abstention, une tâche en plusieurs étapes avec
sa trace, une action validée.** Ce déroulé les couvre en environ 4 min 30, et montre en plus ce que le projet mesure
(apport de chaque niveau, rôle du modèle, coût).

## Préparation (avant d'enregistrer)

- [ ] Ollama lancé (`ollama list` : `bge-m3` doit apparaître ; il sert à la recherche même avec gpt-6-luna).
- [ ] `.env` : `OPENAI_API_KEY` renseignée. Dans l'interface, choisir **gpt-6-luna** (réponses en 5 s au lieu de
      25 s avec qwen).
- [ ] Calendrier vide : renommer `calendar/utilisateur.ics` s'il existe (par exemple en `utilisateur_avant_video.ics`),
      pour que la démo parte d'un calendrier vierge.
- [ ] `streamlit run app.py`, navigateur en plein écran, zoom 110 % pour la lisibilité.
- [ ] **Faire une répétition complète** : les réponses du modèle varient d'une fois à l'autre, et la météo est réelle
      (si elle déclenche la règle R5 pendant la démo, c'est un bonus : le montrer).
- [ ] Enregistrement : OBS, ou Xbox Game Bar sous Windows (`Win + G`), en 1080p, micro testé.
- [ ] Cliquer sur « Nouvelle conversation » avant de commencer.

## Montage

La vidéo assemble quatre séquences animées déjà prêtes (`video/clips/`, muettes, 1080p) et une capture d'écran de
la démo, à enregistrer :

```bash
python scripts/montage_video.py --demo capture_demo.mp4                     # son de la capture gardé
python scripts/montage_video.py --demo capture_demo.mp4 --voix voix.m4a     # ou voix off enregistrée à part
```

Sortie : `video/coach-course_demo.mp4` (non versionnée). Les séquences durent 61 s au total : la capture doit durer
**entre 2 min et 3 min 50** pour rester dans les 3 à 5 minutes (le script affiche la durée finale).

## Déroulé

| Temps | Séquence | À l'écran | Voix off (idée) |
|---|---|---|---|
| 0:00 à 0:10 | `intro.mp4` | Titre et les 4 niveaux | « Coach Course, l'assistant du club fictif Foulées ECE : il répond sur les plans d'entraînement et planifie les séances dans un calendrier. Quatre niveaux, mesurés sur le même jeu de 52 cas, avec deux modèles. » |
| 0:10 à 0:30 | `architecture.mp4` | Orchestrateur, agents, règles, confirmation | « Au niveau 3, un orchestrateur confie la demande à un agent documentaire ou à un agent actions. Le modèle comprend et choisit ; le code calcule les dates, vérifie les règles du club, et rien n'est écrit sans confirmation. » |
| 0:30 à 1:10 | Démo : **cas réussi** | Niveau **0**, question 1 ; puis niveau **3**, même question | « Seul, le modèle ne connaît pas les plans du club. Avec la recherche dans les documents, il répond juste et cite sa source. » Montrer 📚 Sources et la ligne de coût (tokens, durée). |
| 1:10 à 1:25 | Démo : question de suivi | Niveau 3, question 2 | « La question de suivi est réécrite en question autonome : “Question comprise”. » |
| 1:25 à 1:45 | Démo : **abstention** | Niveau 3, question 3 | « L'information n'est pas dans les documents : l'assistant le dit au lieu d'inventer. » |
| 1:45 à 2:50 | Démo : **tâche en plusieurs étapes, avec sa trace** | Niveau 3, question 4, puis « 🔍 Trace de l'exécution » | Rapport JSON de l'orchestrateur, `calcul_allures` (5:00 min/km), `semaine_plan`, `ajouter_seances` en attente. « Les dates sont calculées par le code, les règles vérifiées par le code avant toute écriture. » |
| 2:50 à 3:15 | Démo : **action validée** | Tableau « confirmation requise », clic **✅ Confirmer** | « Rien n'est écrit sans mon accord. » Les séances apparaissent dans « Mon calendrier » ; cliquer sur **Exporter le calendrier (.ics)**. |
| 3:15 à 3:45 | Démo : une règle qui refuse | Niveau 3, question 5 | « Mercredi tombe entre deux séances intenses : la règle R2 refuse, le code calcule une version conforme et me la propose. » |
| 3:45 à 4:10 | `resultats.mp4` | Exactitude par niveau, apport et coût de l'extension | « Le RAG fait passer l'exactitude de 8 % à près de 100 %. Seul, le petit modèle n'exploite pas ses documents ; l'orchestrateur corrige ce défaut, de 20 à 92 %. Avec gpt-6-luna, l'extension réduit surtout les tokens de 20 %. Un agent consomme 3 à 5 fois les tokens du RAG. » |
| 4:10 à 4:16 | `fin.mp4` | Titre et lien du dépôt | (silence ou « Merci. ») |

## Questions à taper

1. `Quelle est la séance de fractionné de la semaine 6 du plan 10 km ?`
2. `Et pour la semaine 2 ?`
3. `Combien de membres compte le club Foulées ECE ?`
4. `Je vise 10 km en 50 minutes. Calcule mon allure cible et ajoute les séances A, B et D de la semaine 1 du plan 10 km la semaine prochaine (mardi, jeudi, dimanche).`
5. `Ajoute un fractionné mercredi prochain.` (après la scène 4 : mardi et jeudi portent déjà des séances intenses)

## Option, si le temps le permet (30 s)

Comparer les modèles sur l'agent seul : niveau **2**, modèle **qwen2.5:7b**, question
`À quel pourcentage de VMA correspond l'endurance fondamentale au club ?` → qwen répond souvent « Je ne sais pas »
sans chercher ; même question au niveau **3** → réponse juste et sourcée. Couper l'attente (environ 25 s) au montage.

## Ce que couvre la vidéo

| Exigence de la consigne | Scène |
|---|---|
| Un cas réussi | 0:30, cas réussi avec source citée |
| Une abstention | 1:25 |
| Une tâche en plusieurs étapes avec sa trace | 1:45 |
| Une action validée | 2:50 (confirmation, calendrier mis à jour, export .ics) |
| En plus : architecture, niveaux comparés, coût, règles vérifiées par le code | 0:10, 3:15, 3:45 |

## Pièges à éviter

- Ne jamais montrer le fichier `.env` ni la clé à l'écran.
- Si une réponse rate pendant l'enregistrement, ne pas la cacher : la montrer brièvement et dire pourquoi (c'est
  ce que la consigne valorise), puis cliquer sur « 🔄 Régénérer » ou recommencer la scène.
- Rester sous 5 minutes : couper les attentes au montage plutôt que d'accélérer la parole.
