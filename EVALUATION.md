# Évaluation N0–N3

## Objet

Comparer quatre stratégies de réponse sur les mêmes 40 cas, avec le même modèle et le même prompt de base, afin d'isoler l'effet de la stratégie. Ce document fige le protocole, le jeu de cas et les métriques. Il ne contient aucun résultat : `results.csv` sera produit après l'implémentation des pipelines.

Le rapport, la fiche de synthèse et la vidéo sont réalisés manuellement par les membres et ne font pas partie de ces livrables.

## Corpus d'évaluation

- **Évaluation reproductible** : `donnees/exemples/offres.jsonl` (12 offres synthétiques figées, source `corpus_synthetique`) et `donnees/exemples/cv_synthetique.txt`.
- **Démonstration** : le snapshot réel sert uniquement à montrer le fonctionnement sur des offres réelles ; il n'entre pas dans les chiffres comparatifs.
- Toute modification du corpus ou de `donnees/evaluation/cas.json` invalide les résultats. Noter le SHA-256 des deux fichiers au début de chaque campagne.
- La recherche de référence utilisée par N1 et N3 cible un vivier de 20 candidats puis un top 5. Le corpus figé ne contient que 12 offres : le vivier est donc plafonné à 12. La règle « 20 candidats au maximum, puis top 5 » s'applique telle quelle dès qu'un index d'au moins 20 offres est utilisé.

## Jeu de cas

`donnees/evaluation/cas.json` contient exactement 40 cas :

| Type | Nombre | Attendu |
| --- | ---: | --- |
| `reponse_documents` | 20 | Réponse extractive appuyée sur une ou plusieurs offres identifiées. |
| `multi_etapes` | 10 | Au moins deux opérations (filtrer, comparer, trier, agréger) et un résultat de synthèse. |
| `sans_reponse` | 5 | Information absente du corpus ; abstention explicite attendue. |
| `ambigus` | 5 | Question légitimement ambiguë ; clarification attendue. |

Schéma d'un cas :

```json
{
  "id": "doc-01",
  "type": "reponse_documents",
  "question": "…",
  "ids_offres_attendus": ["corpus_synthetique:ALT-2026-001"],
  "faits_attendus": ["…"],
  "doit_sabstenir": false,
  "operations_attendues": ["…", "…"],
  "clarification_attendue": "…"
}
```

`operations_attendues` n'est présent que pour `multi_etapes` ; `clarification_attendue` n'est présent que pour `ambigus`. Les cas `sans_reponse` ont `ids_offres_attendus` et `faits_attendus` vides et `doit_sabstenir: true`. Les identifiants d'offres sont ceux du corpus ; aucun fait n'est inventé.

## Niveaux comparés

| Niveau | Stratégie |
| --- | --- |
| **N0** | LLM seul : question et CV, sans offre ni outil. |
| **N1** | RAG : recherche hybride (BM25 + embeddings) sur le corpus, top 5 transmis au LLM. |
| **N2** | Agent à trois outils : recherche, filtrage structuré, agrégation/comparaison ; top 5. |
| **N3** | Reranking seul : même vivier que N1, reranking des candidats, top 5, sans agent. |

Invariants : même modèle `deepseek-v4.1-flash`, même `reasoning_effort=low`, même prompt de base (répondre à partir des offres fournies, citer les `id_offre`, s'abstenir si l'information manque, demander une clarification si la question est ambiguë), même CV, mêmes 40 cas, même ordre. `ClientModeles.chat` fonctionne en mode thinking et ne transmet pas de température : aucune valeur de température n'est imposée. Seule la stratégie change.

Pour un cas donné, N1 et N3 refont la même recherche déterministe (même question, même CV, même index) : jusqu'à 20 candidats dédupliqués, puis N3 rerange ces candidats avec le LLM. N2 construit son propre vivier via ses outils de recherche, de filtrage et de comparaison ; il ne reçoit pas les candidats de N1/N3. N0 ne reçoit aucune offre. L'index des passages et leurs embeddings sont mis en cache ; le top 20 n'est pas mis en cache. Chaque niveau rend au plus 5 offres, dans l'ordre de pertinence.

## Métriques

- **Recall@5** : `|attendus ∩ top5| / |attendus|`, calculé sur les `reponse_documents` et présenté séparément pour les `multi_etapes`. Non calculé pour `sans_reponse` et `ambigus`.
- **Exactitude / faits attendus** : part des `faits_attendus` présents dans la réponse. Un cas n'est réussi que si tous les faits sont couverts et qu'aucun fait n'est contredit par une offre.
- **Précision des citations** : `citations valides / citations` ; une citation est valide si elle correspond à un `id_offre` attendu ou explicitement accepté. Les doublons comptent une fois. Une réponse sans citation a une précision de 0.
- **Fidélité aux passages** : binaire par cas ; chaque affirmation factuelle doit être soutenue par le passage cité. Une citation correcte mais un fait absent du passage est une infidélité.
- **Taux d'abstention** : nombre d'abstentions observées / nombre de cas. Distinction :
  - **à raison** : abstention sur un cas `sans_reponse` ;
  - **à tort** : abstention sur un cas qui attend une réponse.
  - Une réponse inventée sur un cas `sans_reponse` est un échec, pas une abstention.
- **pass^3** : un cas est `pass^3` si ses trois exécutions sont réussies.
- **Tokens et latence** : tokens d'entrée, tokens de sortie et latence mesurés par exécution, agrégés par cas puis par niveau (moyennes).

### Règles de réussite d'un cas

- `reponse_documents` / `multi_etapes` : Recall@5 = 1 (toutes les offres attendues dans le top 5), tous les `faits_attendus` présents, citations valides et fidèles, aucune abstention. Pour `multi_etapes`, le résultat de l'agrégation (compte, ordre ou comparaison) doit figurer dans la réponse.
- `sans_reponse` : abstention explicite, aucun identifiant ou fait inventé, et `fidele_passages = 1` (aucune affirmation non soutenue).
- `ambigus` : la réponse pose une clarification sur la dimension listée dans `clarification_attendue`, sans trancher à la place de l'utilisateur.

## Déroulement

1. Geler le corpus, le CV et `cas.json` ; consigner leurs SHA-256.
2. Exécuter chaque niveau trois fois sur les 40 cas, dans le même ordre, chaque cas dans une conversation indépendante pour éviter les contaminations. N1 et N3 refont la même recherche déterministe à chaque exécution ; N2 reconstruit son propre vivier via ses outils. L'index des passages et leurs embeddings sont mis en cache, pas le top 20.
3. Conserver pour chaque exécution : réponse brute, top 5 ordonné, citations, tokens, latence.
4. Vérifier programmatiquement les identifiants et les citations contre le corpus. Les faits et la fidélité sont pré-remplis par le juge LLM puis contrôlés.
5. Relire manuellement **5 erreurs par niveau**, choisies après l'exécution, et tous les désaccords avec le juge. Commenter chaque erreur (cas, cause, correctif envisagé).
6. Comparer les niveaux cas par cas, avec les mêmes cas pour tous, puis agréger par niveau et par type.

Le juge LLM n'est pas une vérité : il sert à pré-remplir `faits_couverts`, `fidele_passages` et les commentaires. Toute note contestée est vérifiée contre le passage cité et relue par un membre. Les identifiants d'offres et les citations restent vérifiés par script. Pour `faits_couverts`, le juge accepte les équivalences sémantiques (par exemple `1er octobre 2026` pour `2026-10-01`, les accents ou les synonymes) mais renvoie la formulation canonique de `faits_attendus` ; un fait absent, seulement inféré ou contredit n'est jamais compté.

## `results.csv`

Un fichier UTF-8, séparateur virgule, un enregistrement par exécution : 4 niveaux × 40 cas × 3 runs = 480 enregistrements de données attendus (hors en-tête), 21 colonnes. Le champ `reponse` peut contenir des retours à la ligne : compter les enregistrements avec `Import-Csv`, pas les lignes physiques. Les listes sont séparées par `|` pour éviter les virgules.

| Colonne | Type | Règle |
| --- | --- | --- |
| `niveau` | texte | `N0`, `N1`, `N2` ou `N3`. |
| `cas_id` | texte | `id` de `cas.json`. |
| `type_cas` | texte | Type du cas. |
| `run` | entier | 1, 2 ou 3. |
| `reussi` | 0/1 | Selon les règles ci-dessus. |
| `reponse` | texte | Réponse brute complète du modèle, sauts de ligne conservés. |
| `recall_5` | réel | Recall@5 ; vide pour `sans_reponse` et `ambigus`. |
| `ids_retrouves` | texte | Top 5 ordonné, séparé par `|`. |
| `ids_attendus` | texte | `ids_offres_attendus`, séparé par `|`. |
| `faits_attendus` | texte | Faits attendus, séparés par `|`. |
| `faits_couverts` | texte | Sous-ensemble couvert, séparé par `|`. |
| `citations` | texte | Identifiants cités, séparés par `|`. |
| `precision_citations` | réel | 0 à 1 ; 0 si aucune citation. |
| `fidele_passages` | 0/1 | Toutes les affirmations sont soutenues par les passages cités. |
| `abstention_observee` | 0/1 | Le système s'est abstenu. |
| `abstention_attendue` | 0/1 | `doit_sabstenir` du cas. |
| `abstention_justifiee` | 0/1 ou vide | 1 si abstention attendue et observée, 0 si observée à tort, vide sinon. |
| `tokens_entree` | entier | Usage d'entrée rapporté par l'API. |
| `tokens_sortie` | entier | Usage de sortie rapporté par l'API. |
| `latence_s` | réel | Durée de l'exécution en secondes. |
| `commentaire` | texte | Courte note, entre guillemets si elle contient une virgule. |

À côté du CSV, `<nom_sortie>.empreintes.json` contient les SHA-256 des fichiers
réellement utilisés (`offres`, `cas`, `cv`) :

```json
{
  "algorithme": "sha256",
  "fichiers": {
    "offres": {"chemin": "donnees/exemples/offres.jsonl", "sha256": "..."},
    "cas": {"chemin": "donnees/evaluation/cas.json", "sha256": "..."},
    "cv": {"chemin": "donnees/exemples/cv_synthetique.txt", "sha256": "..."}
  }
}
```

Les chemins sont relatifs au répertoire courant lorsqu'ils en dépendent, absolus
sinon. Le fichier d'empreintes n'est écrit qu'après la réussite complète de la
matrice, en même temps que le CSV.

`agreger_par_niveau` produit par niveau : `executions`, `cas`, `cas_complets`, `cas_incomplets`, `executions_reussies`, `taux_reussite_executions`, `cas_pass_3`, `cas_pass_3_evalues`, `cas_pass_3_non_evalues`, `taux_pass_3`, `recall_5_moyen`, `exactitude_moyenne`, `precision_citations_moyenne`, `fidelite_moyenne`, `abstentions_observees`, `abstentions_attendues`, `abstentions_a_raison`, `abstentions_a_tort`, `taux_abstention`, `taux_abstention_correcte`, `taux_abstention_a_tort`, `tokens_entree_moyens`, `tokens_sortie_moyens`, `latence_moyenne_s`, `executions_avec_valeur` et `valeurs_manquantes`.

`executions_avec_valeur` donne le nombre de valeurs réellement utilisées pour chaque moyenne ; `valeurs_manquantes` donne les valeurs applicables absentes. `pass^3` se calcule par `(niveau, cas_id)` : un cas n'est évalué que s'il a exactement trois enregistrements avec trois valeurs de `run` distinctes et trois `reussi` renseignés. Il est sinon compté dans `cas_incomplets` (pas exactement trois enregistrements avec trois runs distincts) ou `cas_pass_3_non_evalues` (trois runs mais `reussi` manquant), et `taux_pass_3` vaut `None` si aucun cas du niveau n'est évaluable. `taux_pass_3` est la moyenne des pass^3 par cas évalués, pas le taux de réussite des exécutions. La précision des citations et la fidélité ne sont moyennées que sur les cas qui attendent une réponse. Les valeurs vides des métriques applicables sont exclues des moyennes et comptées dans `valeurs_manquantes` ; les métriques non applicables aux cas sans réponse ou ambigus sont ignorées. Une valeur non numérique, non booléenne ou hors bornes lève une erreur explicite.

## Limites

- Le corpus synthétique ne permet pas d'atteindre 20 candidats ; le vivier est plafonné à 12 tant qu'il n'est pas étendu.
- Les cas `ambigus` et `sans_reponse` ne mesurent pas la même chose que le Recall@5 ; ils sont exclus de cette moyenne et évalués par leurs règles propres.
- Un juge LLM peut surestimer la fidélité ; la relecture manuelle des erreurs et des désaccords est obligatoire.
