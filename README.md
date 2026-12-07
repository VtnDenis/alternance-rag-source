# Alternance RAG

Assistant local de recherche d'alternances en machine learning et data. À partir d'un CV (PDF ou CV synthétique) et d'un corpus d'offres, il répond à une question selon quatre stratégies comparables : N0 (LLM seul), N1 (RAG hybride), N2 (agent à trois outils) et N3 (reranking). Une interface Gradio permet de tester les quatre niveaux.

Le dépôt contient le code, les tests, le protocole d'évaluation et les corpus d'exemple. Aucun résultat d'évaluation n'est publié à ce jour : la campagne complète est bloquée par le quota OpenCode Go (HTTP 429). Voir la section Évaluation.

## Fonctionnalités

| Niveau | Stratégie |
| --- | --- |
| **N0** | LLM seul : la question et le CV, sans offre ni outil. |
| **N1** | RAG : recherche hybride BM25 + embeddings, 20 candidats au maximum, top 5 transmis au LLM. |
| **N2** | Agent à trois outils : recherche, filtrage structuré, comparaison/agrégation ; top 5. |
| **N3** | Reranking : même vivier que N1, reranking LLM des candidats, top 5, sans agent. |

Autres fonctionnalités :

- collecte des offres via l'API La bonne alternance, avec normalisation en JSONL et mode snapshot hors ligne ;
- extraction du texte d'un CV PDF avec `pypdf` ;
- index hybride BM25 + Chroma, fusion RRF et cache local des embeddings ;
- citations des offres par identifiant `[id_offre]` ;
- interface Gradio avec CV PDF optionnel, choix du niveau et affichage des sources ;
- évaluation N0–N3 sur 40 cas, avec juge LLM, CSV et empreintes SHA-256 ;
- 129 tests pytest hors ligne.

## Prérequis

- Python 3.12 ;
- `pip` ;
- accès réseau pour la collecte live et les appels aux modèles OpenCode Go ;
- aucun GPU n'est nécessaire.

## Installation

Sous Windows PowerShell :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Sous Linux ou macOS :

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Configuration

Copier `.env.example` vers `.env`, puis renseigner les clés localement. `.env` est ignoré par Git et ne doit jamais être versionné.

| Variable | Rôle | Valeur par défaut |
| --- | --- | --- |
| `LBA_API_KEY` | Clé de l'API La bonne alternance, obligatoire pour la collecte live | vide |
| `OPENAI_API_KEY` | Clé OpenCode Go pour le chat et les embeddings | vide |
| `OPENAI_BASE_URL` | Endpoint de chat compatible OpenAI | `https://opencode.ai/inference/go/v1` |
| `OPENAI_EMBEDDING_BASE_URL` | Endpoint des embeddings OpenCode Go | `https://opencode.ai/inference/go/openai/v1` |
| `OPENAI_CHAT_MODEL` | Modèle de chat | `deepseek-v4.1-flash` |
| `OPENAI_EMBEDDING_MODEL` | Modèle d'embedding | `text-embedding-3-small` |
| `OFFRES_JSONL` | Corpus JSONL utilisé par l'interface (facultatif) | snapshot réel s'il existe, sinon corpus synthétique |

`OPENAI_API_KEY` est nécessaire pour l'interface, l'agent et l'évaluation. `LBA_API_KEY` ne sert qu'à la collecte live. Le chat est appelé avec `reasoning_effort=low` dans `alternance_rag/modeles.py`. Aucun secret n'est stocké dans le dépôt.

## Données

| Chemin | Contenu | Usage |
| --- | --- | --- |
| `donnees/exemples/offres.jsonl` | 12 offres fictives, source `corpus_synthetique` | évaluation et repli de l'interface |
| `donnees/exemples/offres_reelles.jsonl` | 18 offres réelles figées le 3 décembre 2026 | démonstration, hors chiffres comparatifs |
| `donnees/exemples/cv_synthetique.txt` | CV fictif | repli lorsque aucun PDF n'est fourni |
| `donnees/evaluation/cas.json` | 40 cas d'évaluation | évaluation N0–N3 |
| `donnees/offres.jsonl` | sortie locale d'une collecte | ignoré par Git |
| `donnees/cache/chroma` | cache local des passages et embeddings | ignoré par Git |

Le snapshot réel provient de l'API La bonne alternance (Hellowork, France Travail, APEC, etc.). Il ne contient aucun secret. La collecte nationale sur les codes ROME M1805 et M1802 du 3 décembre 2026 a produit 18 offres ; le même filtre restreint à l'Île-de-France n'en produisait que 5, d'où le choix d'un snapshot national.

## Lancement de l'interface

```powershell
python app.py
```

Gradio affiche l'URL locale (par défaut `http://127.0.0.1:7860`). Sans PDF, le CV synthétique est utilisé. Le niveau N1 est sélectionné par défaut. Le premier appel construit l'index et peut appeler les embeddings ; le cache est écrit dans `donnees/cache/chroma`.

Pour utiliser un autre corpus, définir `OFFRES_JSONL` avant le lancement :

```powershell
$env:OFFRES_JSONL = "donnees/offres.jsonl"
python app.py
```

```bash
OFFRES_JSONL=donnees/offres.jsonl python app.py
```

Si `OFFRES_JSONL` n'est pas défini, l'application utilise `offres_reelles.jsonl` s'il existe, sinon `offres.jsonl`. L'interface démarre sans clé, mais une question échoue avec un message générique tant que `OPENAI_API_KEY` n'est pas renseignée.

## Collecte des offres

Réutiliser le corpus synthétique versionné, sans réseau ni clé :

```powershell
python collecter_offres.py --snapshot donnees/exemples/offres.jsonl --sortie donnees/offres.jsonl
```

Réutiliser le corpus réel figé, sans réseau ni clé :

```powershell
python collecter_offres.py --snapshot donnees/exemples/offres_reelles.jsonl --sortie donnees/offres.jsonl
```

Interroger l'API en mode live (nécessite `LBA_API_KEY`) :

```powershell
python collecter_offres.py --romes M1805,M1802 --sortie donnees/offres.jsonl
python collecter_offres.py --longitude 2.35 --latitude 48.85 --radius 30 --sortie donnees/offres.jsonl
```

Options disponibles : `--romes`, `--departements`, `--niveau-diplome` (3 à 7), `--longitude`, `--latitude`, `--radius` (0 à 200 km), `--snapshot`, `--sortie`.

Le mode live exige `LBA_API_KEY` ; sans clé, la commande s'arrête avec un message explicite et aucun appel réseau n'est tenté. L'endpoint de recherche ne propose pas de pagination : l'API plafonne à 450 résultats (150 par source) et à 60 appels par minute. Le client ne garantit donc pas l'exhaustivité des offres.

## Tests

```powershell
python -m pytest -q
```

Les 129 tests sont hors ligne : aucun appel réseau ni clé n'est nécessaire. La suite couvre la configuration, le client LBA et la normalisation des offres, le CLI snapshot, l'extraction PDF, le client des modèles avec des doublures, la recherche hybride avec des embeddings factices, les métriques, l'assistant, l'agent, l'interface et le script d'évaluation.

Le total peut évoluer si des tests sont ajoutés ou retirés ; mettre à jour ce README et `ORDRE_GLOBAL.md` dans ce cas.

## Évaluation

Le protocole est décrit dans `EVALUATION.md`. Le jeu de cas `donnees/evaluation/cas.json` contient 40 cas : 20 `reponse_documents`, 10 `multi_etapes`, 5 `sans_reponse` et 5 `ambigus`.

Commande complète :

```powershell
python eval.py --sortie results.csv
```

Valeurs par défaut : corpus synthétique, 40 cas, niveaux N0 à N3, 3 exécutions par cas. La matrice complète produit 4 × 40 × 3 = 480 enregistrements de données (hors en-tête), 21 colonnes.

Options : `--offres`, `--cas`, `--cv`, `--sortie`, `--executions`, `--niveaux`, `--limite`.

Le script effectue un préflight du modèle, échoue avant d'écrire en cas d'erreur, puis écrit le CSV et `<sortie>.empreintes.json`. Le fichier d'empreintes contient les SHA-256 des offres, des cas et du CV réellement utilisés :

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

Format de `results.csv` : UTF-8, séparateur virgule, un enregistrement par exécution. Le champ `reponse` peut contenir des retours à la ligne : le nombre de lignes physiques diffère du nombre d'enregistrements. Les listes sont séparées par `|`. Colonnes :

```text
niveau, cas_id, type_cas, run, reussi, reponse, recall_5, ids_retrouves,
ids_attendus, faits_attendus, faits_couverts, citations, precision_citations,
fidele_passages, abstention_observee, abstention_attendue, abstention_justifiee,
tokens_entree, tokens_sortie, latence_s, commentaire
```

L'agrégation par niveau est disponible via `alternance_rag.metriques.agreger_par_niveau`.

**État actuel :** aucun `results.csv` n'est versionné et aucun chiffre n'est publié. La campagne complète est bloquée par le quota OpenCode Go (HTTP 429) au moment de la rédaction. Le script est prêt ; les résultats seront ajoutés uniquement après une campagne réelle et complète. Ne pas créer de fichier de résultats vide ou partiel pour remplir le dépôt.

Pour un essai rapide, limiter les cas et écrire hors du dépôt :

```powershell
python eval.py --limite 2 --niveaux N1 --executions 1 --sortie "$env:TEMP\results_essai.csv"
```

Un essai partiel ne doit pas être présenté comme le résultat final.

## Architecture

```text
alternance_rag/
  configuration.py   variables d'environnement et valeurs par défaut
  client_lba.py      appel de l'API de recherche
  offres.py          normalisation, validation, déduplication et JSONL
  cv.py              extraction du texte d'un CV PDF
  modeles.py         clients chat et embeddings OpenCode Go
  recherche.py       découpage, BM25, Chroma et fusion RRF
  metriques.py       métriques et agrégation de l'évaluation
  assistant.py       stratégies N0, N1 et N3
  agent.py           agent N2 et ses trois outils
collecter_offres.py  CLI de collecte live ou snapshot
app.py               interface Gradio
eval.py              matrice d'évaluation, juge et results.csv
donnees/exemples/    corpus synthétique, snapshot réel et CV fictif
donnees/evaluation/  jeu de 40 cas
tests/               tests hors ligne
EVALUATION.md        protocole d'évaluation
ORDRE_GLOBAL.md      reconstruction de l'historique Git
pour_MEMBRE_*/       guides de commits par membre
```

## Limites

- Le corpus d'évaluation ne contient que 12 offres : le vivier de candidats est plafonné à 12, alors que le protocole cible 20 candidats. Le top 5 reste applicable.
- Le snapshot réel de 18 offres sert à la démonstration ; le protocole d'évaluation utilise le corpus synthétique.
- L'API La bonne alternance ne pagine pas, plafonne à 450 résultats et à 60 appels par minute ; son schéma peut évoluer. Le département est déduit du code postal de l'adresse, pas fourni directement.
- Seules les alternances sont recherchées ; les stages et les emplois classiques ne sont pas traités.
- Un PDF scanné ou vide ne contient pas de texte extractible : `pypdf` ne fait pas d'OCR.
- L'évaluation complète n'a pas encore été exécutée : aucun chiffre n'est disponible et aucune conclusion comparative ne peut être tirée. Un juge LLM peut surestimer la fidélité ; la relecture manuelle prévue par le protocole reste nécessaire.
- Le reranker N3 peut renvoyer une sortie invalide ; l'ordre RRF de la recherche est alors conservé, avec un avertissement.
- L'agent N2 est limité à six appels au modèle ; il peut s'arrêter sans réponse finale, avec un avertissement.
- L'interface est prévue pour un usage local : pas d'authentification, pas de déploiement.
- Le cache Chroma est indexé par le contenu des passages et le modèle d'embedding ; changer le corpus ou le modèle déclenche une nouvelle indexation.
- Les résultats dépendent du modèle et de l'API utilisés ; ils ne sont pas comparables après un changement de modèle.

## Confidentialité

- `.env` est ignoré par Git. Aucune clé n'est versionnée ; `.env.example` ne contient que des valeurs vides.
- Seul le CV synthétique est versionné. `*.pdf` est ignoré par Git : ne jamais ajouter un vrai CV PDF au dépôt. Le PDF fourni n'est pas archivé dans le dépôt. Un PDF volontairement versionné doit être ajouté avec `git add -f`.
- Le texte du CV et la question sont envoyés à OpenCode Go pour tous les niveaux ; les offres sélectionnées le sont aussi pour N1 à N3. L'API La bonne alternance ne reçoit que les filtres de collecte, pas le CV.
- Gradio est configuré avec `analytics_enabled=False` et Chroma avec `anonymized_telemetry=False`.
- Le cache Chroma contient les passages d'offres et leurs vecteurs, pas le CV.
- `.gitignore` ignore `donnees/offres.jsonl`, `donnees/cache/` et `donnees/snapshots/` ; les fichiers de `donnees/exemples/` et de `donnees/evaluation/` restent versionnables.
- Les résultats d'évaluation peuvent contenir des extraits de réponses ; avec un vrai CV, les relire avant de les publier.

## Usage d'assistants IA

Le code de ce projet a été produit avec l'aide d'un assistant IA, puis relu, corrigé et testé par les membres du groupe. Chaque membre assume le contenu et sait expliquer les parties qu'il a relues. Cette déclaration est faite conformément à l'énoncé du projet. Les messages de commit ne mentionnent pas l'outil ; la déclaration figure dans ce README.
