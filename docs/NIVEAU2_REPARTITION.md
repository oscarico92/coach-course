# Niveau 2 : répartition du travail

> Document historique (semaine 3). Tout ce qui est listé ci-dessous a été fait : les outils sont implémentés
> dans `src/tools/impl.py` et plus aucun n'est marqué `@todo`.

## Déjà fait (Oscar)

| Fichier | Contenu |
|---|---|
| `src/tools/__init__.py` | **Contrat** : schémas JSON des 5 outils vus par le LLM, classement par effet (lecture / écriture) |
| `src/levels/level2_agent.py` | Boucle de l'agent sans framework : bornée (étapes et tokens), erreurs d'outils renvoyées au modèle, confirmation avant écriture |
| `src/rules.py` | Règles du club R1, R2, R5, R6 vérifiées par du code avant toute écriture |
| `tests/test_agent_loop.py` | 8 tests de la boucle avec un LLM simulé (sans Ollama) |
| `eval.py` | Contexte reproductible pour les tâches : date, météo et calendrier simulés, confirmation simulée |

## Fait (binôme) : `src/tools/impl.py`

Remplacer chaque `raise NotImplementedError` et retirer le décorateur `@todo`. Le contrat exact
(arguments et retours) est dans la docstring de chaque fonction.

| Fonction | Effet | Notes |
|---|---|---|
| `calcul_allures` | lecture | zones de `guide_allures.md` ; allure = 60 / vitesse ; demi-Cooper : VMA = distance / 100 |
| `meteo` | lecture | en évaluation, AUCUN appel réseau (`ctx["weather"]`, sinon `ctx["weather_default"]`) ; sinon Open-Meteo |
| `lire_calendrier` | lecture | bibliothèque `icalendar` ; calendrier absent = liste vide |
| `ajouter_seances` | **écriture** | n'est appelée qu'après règles et confirmation ; stocker type et km pour la relecture |
| `init_calendrier` | (évaluation) | crée le calendrier de départ d'une tâche |

`rechercher_corpus` est déjà implémenté (réutilise le niveau 1).

## Vérifier

```bash
python tests/test_agent_loop.py                 # boucle avec outils simulés : 8/8
python tests/test_agent_loop.py --vrais-outils  # même chose avec vos implémentations
python eval.py --levels 2 --limit 5             # le niveau 2 devient disponible quand plus aucun outil n'est @todo
```

## Évaluation des tâches (Oscar, fait)

- `src/task_checks.py` : vérifie par du code l'état final de chaque tâche (calendrier relu dans le .ics,
  allures dans la réponse) selon le champ `check` de `tests.jsonl`.
- `tests/test_task_checks.py` : pour les 12 tâches, une bonne exécution est acceptée et une mauvaise rejetée (24/24).
- pass^3 : `python eval.py --levels 2 --pass-k 3` relance les 12 tâches 3 fois (graines 1 à 3, température 0,7) ;
  une tâche compte seulement si les 3 essais réussissent.
