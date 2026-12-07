# Ordre global des commits

## Objet

Ce document décrit la reconstruction d'un dépôt neuf pour le projet Alternance RAG. Le dépôt final contient tous les fichiers ; l'historique est réparti entre trois membres, dans l'ordre ci-dessous. Chaque membre crée de vrais commits sous son propre compte, en n'ajoutant que les chemins listés.

La source de l'arborescence est le dossier local final `C:\Users\vtnde\Projets\alternance-rag-source`. Le dépôt distant `https://github.com/VtnDenis/alternance-rag-source` existe déjà, mais son historique de développement n'a pas été poussé ; il peut rester un dépôt de développement séparé. Pour l'historique final, créer un dépôt privé strictement vide et ne jamais réécrire l'historique existant. Ne jamais utiliser `git push --force` sur le dépôt distant existant.

Les noms `pour_MEMBRE_1`, `pour_MEMBRE_2` et `pour_MEMBRE_3` sont des espaces réservés. Si les prénoms réels doivent apparaître, renommer les dossiers et mettre à jour les chemins dans ce document et dans le bloc 13.

## Préparation du dépôt neuf

### 1. Créer le dépôt

Créer un dépôt GitHub privé strictement vide : aucun README, aucun `.gitignore`, aucune licence. Ne pas initialiser le dépôt avec un fichier. Ajouter les deux autres membres comme collaborateurs (Settings, Collaborators).

### 2. Configurer l'identité

Chaque membre configure son identité GitHub sur sa machine :

```powershell
git config user.name "Prénom Nom"
git config user.email "adresse@exemple"
```

L'adresse doit être celle liée au compte GitHub. Vérifier avec `git config user.name` et `git config user.email`. Ne pas utiliser `--author` ni `--date` : les commits doivent porter la date et l'auteur réels.

### 3. Workflow à trois sur `main`

Le travail se fait sur `main`, dans l'ordre Membre 1 → Membre 2 → Membre 3. Ne pas travailler en parallèle sur cette branche.

1. **Membre 1** part du dépôt strictement vide, suit l'étape 4 pour copier l'arborescence finale. Avant le premier commit, vérifier la branche :
   ```powershell
   git branch --show-current
   ```
   Si la sortie n'est pas `main`, créer la branche :
   ```powershell
   git switch -c main
   ```
   Un dépôt vide cloné peut créer `master` selon la configuration Git. Cette étape garantit que `git push -u origin main` fonctionne. Il exécute ensuite les blocs 1 à 5, puis pousse :
   ```powershell
   git push -u origin main
   ```
2. **Avant chaque prise de relais**, le membre suivant clone le dépôt ou met à jour son clone :
   ```powershell
   git clone <URL_DU_NOUVEAU_DEPOT> alternance-rag-source
   # ou, dans un clone existant :
   git pull --ff-only
   ```
   Il copie ensuite toute l'arborescence finale avec la même commande qu'à l'étape 4, en excluant `.git`, `.env`, `.venv`, `__pycache__`, `.pytest_cache`, `donnees/cache`, `donnees/offres.jsonl` et tout fichier `.pdf`. Cette copie fournit les fichiers encore non suivis ; il n'ajoute que les chemins de ses propres blocs.
3. **Membre 2** exécute les blocs 6 à 8, puis `git push`.
4. **Membre 3** exécute les blocs 9 à 13, puis `git push` ; le bloc 14 conditionnel suit la même règle.

Le clone du dépôt distant initial est vide : il ne contient ni README ni code du projet. Tant que Membre 1 n'a pas poussé l'arborescence, la source des fichiers est le dossier final fourni localement. Pour les blocs suivants, `git push` simple suffit : l'upstream existe déjà.

### 4. Cloner et copier l'arborescence

```powershell
git clone <URL_DU_NOUVEAU_DEPOT> alternance-rag-source
cd alternance-rag-source
```

Copier le contenu de l'arborescence finale dans le clone, sans copier le dossier parent. Le clone doit contenir `README.md`, `app.py`, `alternance_rag/`, etc. à sa racine.

Exclure impérativement :

- `.git` ;
- `.env` ;
- `.venv` ;
- `__pycache__` et `.pytest_cache` ;
- `donnees/cache` ;
- `donnees/offres.jsonl` ;
- tout fichier `.pdf` (un vrai CV ne doit jamais être versionné).

Exemple avec `robocopy` sous Windows :

```powershell
robocopy "CHEMIN_SOURCE" . /E /XD .git .venv __pycache__ .pytest_cache "donnees\cache" /XF .env "donnees\offres.jsonl" *.pdf
```

Remplacer `CHEMIN_SOURCE` par le dossier qui contient l'arborescence finale. Un code de sortie 1 à 7 de `robocopy` indique une copie réussie ; 8 ou plus indique une erreur.

### 5. Vérifier les fichiers exclus

```powershell
git status --short
git check-ignore -v .env
git check-ignore -v un-cv.pdf
git check-ignore -v donnees/exemples/offres.jsonl
git check-ignore -v donnees/offres.jsonl
git ls-files '*.pdf'
Get-ChildItem -Recurse -File -Filter *.pdf
```

`git status --short` affiche de nombreux fichiers non suivis : c'est normal, ils seront ajoutés bloc par bloc. Si `.env` existe, `git check-ignore -v .env` doit afficher la règle du `.gitignore` ; sinon la commande ne renvoie rien. `git check-ignore -v un-cv.pdf` doit afficher la règle `*.pdf`. `git check-ignore -v donnees/exemples/offres.jsonl` ne doit rien afficher et renvoyer le code de sortie 1 : le corpus d'exemples doit rester versionnable. `git check-ignore -v donnees/offres.jsonl` doit afficher la règle `donnees/offres.jsonl`. Les PDF sont désormais ignorés par `*.pdf` ; `Get-ChildItem` peut donc en trouver localement, mais `git ls-files '*.pdf'` ne doit lister aucun PDF réel. Si un PDF a été forcé dans l'index, le retirer avant de continuer.

Créer `.env` localement à partir de `.env.example` et renseigner les clés. Il reste ignoré par Git.

### 6. Installer l'environnement

Sous Windows PowerShell :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

Sous Linux ou macOS :

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

Attendu : `129 passed`. Cette exécution locale est verte parce que tous les fichiers sont déjà présents, y compris ceux qui ne sont pas encore commités.

## Pourquoi tous les fichiers sont présents dès le départ

Les fichiers sont copiés en une fois pour que chaque membre puisse lire, tester et comprendre l'ensemble avant de committer sa tranche. Les commits n'ajoutent donc pas de code au fil de l'eau : ils officialisent chacun une partie déjà présente localement.

Conséquence : dans le dossier de travail, `python -m pytest -q` peut être vert à tout moment. Sur le dépôt distant, un commit intermédiaire ne contient que les fichiers déjà poussés : la suite complète n'est garantie qu'au dernier commit. C'est normal. Ne pas contourner ce point avec `git add .`.

## Règles communes

- Lire chaque fichier listé avant de le committer.
- Lancer la vérification indiquée. Si elle échoue, corriger ou demander de l'aide ; ne pas committer en silence.
- Ajouter uniquement les chemins listés avec `git add <chemins>`.
- Contrôler `git diff --cached --name-only` : la sortie doit correspondre exactement à la liste du bloc.
- Vérifier qu'aucun `.env`, `.pdf`, `donnees/offres.jsonl`, `donnees/cache/` ni fichier de résultats partiel n'est indexé.
- Message à l'impératif, moins de 72 caractères, sans « wip ».
- Pas de `--author`, `--date`, `GIT_AUTHOR_DATE`, `GIT_COMMITTER_DATE`, `Co-authored-by`, ni mention d'outil dans le message.
- Si un fichier indésirable est indexé : `git restore --staged <chemin>`, puis recommencer.
- Pousser après chaque commit : `git push` (la première fois `git push -u origin main`).
- La déclaration d'usage d'assistants IA est dans `README.md`, pas dans les messages de commit.

Le travail est séquentiel : Membre 1 pousse ses cinq blocs, puis Membre 2, puis Membre 3. Ne pas commencer un bloc avant que le précédent soit poussé. Chaque membre clone ou met à jour le dépôt, puis copie l'arborescence finale pour disposer des fichiers des autres blocs (voir la section 3).

## Ordre des blocs

### Bloc 1 — Membre 1

**Message** : `Ajoute le socle Python et la configuration`

**Chemins** :
- `.env.example`
- `.gitignore`
- `requirements.txt`
- `pyproject.toml`
- `alternance_rag/__init__.py`
- `alternance_rag/configuration.py`
- `tests/test_configuration.py`

**Contenu** : socle Python 3.12, dépendances, configuration centralisée sans secret, règles d'exclusion Git et tests de configuration.

**Vérification** :

```powershell
python -m pytest -q tests/test_configuration.py
```

Guide : `pour_MEMBRE_1/COMMITS.md`, bloc 1.

### Bloc 2 — Membre 1

**Message** : `Ajoute la collecte LBA et le snapshot réel`

**Chemins** :
- `alternance_rag/client_lba.py`
- `alternance_rag/offres.py`
- `collecter_offres.py`
- `tests/fixtures/reponse_lba.json`
- `tests/test_client_lba.py`
- `tests/test_offres.py`
- `donnees/exemples/offres_reelles.jsonl`

**Contenu** : client de l'API La bonne alternance, normalisation, validation et déduplication JSONL, CLI live ou snapshot, fixture de réponse et snapshot réel figé de 18 offres (3 décembre 2026).

**Vérification** :

```powershell
python -m pytest -q tests/test_client_lba.py tests/test_offres.py
```

Guide : `pour_MEMBRE_1/COMMITS.md`, bloc 2.

### Bloc 3 — Membre 1

**Message** : `Ajoute le corpus synthétique et le CV de démonstration`

**Chemins** :
- `donnees/exemples/offres.jsonl`
- `donnees/exemples/cv_synthetique.txt`
- `tests/test_snapshot.py`

**Contenu** : 12 offres fictives, CV synthétique et tests du corpus et du CLI snapshot.

**Vérification** :

```powershell
python -m pytest -q tests/test_snapshot.py
```

Guide : `pour_MEMBRE_1/COMMITS.md`, bloc 3.

### Bloc 4 — Membre 1

**Message** : `Ajoute l'extraction de texte des CV PDF`

**Chemins** :
- `alternance_rag/cv.py`
- `tests/test_cv.py`

**Contenu** : extraction `pypdf`, nettoyage du texte et erreurs explicites pour un PDF absent, non PDF, illisible ou sans couche texte.

**Vérification** :

```powershell
python -m pytest -q tests/test_cv.py
```

Guide : `pour_MEMBRE_1/COMMITS.md`, bloc 4.

### Bloc 5 — Membre 1

**Message** : `Fige le protocole et le jeu de cas d'évaluation`

**Chemins** :
- `EVALUATION.md`
- `donnees/evaluation/cas.json`
- `tests/test_cas_evaluation.py`

**Contenu** : protocole N0–N3, 40 cas (20 `reponse_documents`, 10 `multi_etapes`, 5 `sans_reponse`, 5 `ambigus`) et tests de validation du jeu de cas.

**Vérification** :

```powershell
python -m pytest -q tests/test_cas_evaluation.py
```

Guide : `pour_MEMBRE_1/COMMITS.md`, bloc 5.

### Bloc 6 — Membre 2

**Message** : `Ajoute le client des modèles et des embeddings`

**Chemins** :
- `alternance_rag/modeles.py`
- `tests/test_modeles.py`

**Contenu** : clients chat et embeddings OpenCode Go, `reasoning_effort=low`, appels d'outils, usage et erreurs HTTP explicites.

**Vérification** :

```powershell
python -m pytest -q tests/test_modeles.py
```

Guide : `pour_MEMBRE_2/COMMITS.md`, bloc 6.

### Bloc 7 — Membre 2

**Message** : `Ajoute la recherche hybride BM25 et embeddings`

**Chemins** :
- `alternance_rag/recherche.py`
- `tests/test_recherche.py`

**Contenu** : découpage en passages, BM25, Chroma, fusion RRF, cache persistant et tests avec des embeddings factices.

**Vérification** :

```powershell
python -m pytest -q tests/test_recherche.py
```

Guide : `pour_MEMBRE_2/COMMITS.md`, bloc 7.

### Bloc 8 — Membre 2

**Message** : `Ajoute les métriques d'évaluation N0 à N3`

**Chemins** :
- `alternance_rag/metriques.py`
- `tests/test_metriques.py`

**Contenu** : Recall@5, pass^3, abstentions, précision des citations, fidélité et agrégation par niveau.

**Vérification** :

```powershell
python -m pytest -q tests/test_metriques.py
```

Guide : `pour_MEMBRE_2/COMMITS.md`, bloc 8.

### Bloc 9 — Membre 3

**Message** : `Implémente l'assistant N0 à N3`

**Chemins** :
- `alternance_rag/assistant.py`
- `tests/test_assistant.py`

**Contenu** : stratégies N0, N1 et N3, prompt commun, vivier N1, reranking N3 avec repli RRF et citations.

**Vérification** :

```powershell
python -m pytest -q tests/test_assistant.py
```

Guide : `pour_MEMBRE_3/COMMITS.md`, bloc 9.

### Bloc 10 — Membre 3

**Message** : `Ajoute l'agent N2 à trois outils`

**Chemins** :
- `alternance_rag/agent.py`
- `tests/test_agent.py`

**Contenu** : agent N2, trois outils locaux (`rechercher_offres`, `filtrer_offres`, `comparer_offres`), boucle bornée à six appels.

**Vérification** :

```powershell
python -m pytest -q tests/test_agent.py
```

Guide : `pour_MEMBRE_3/COMMITS.md`, bloc 10.

### Bloc 11 — Membre 3

**Message** : `Ajoute l'interface Gradio`

**Chemins** :
- `app.py`
- `tests/test_app.py`

**Contenu** : interface Gradio, CV PDF ou synthétique, choix du niveau, affichage des sources et masquage des erreurs techniques.

**Vérification** :

```powershell
python -m pytest -q tests/test_app.py
```

Vérification manuelle facultative : lancer `python app.py` avec une clé, poser une question N1 et vérifier les sources. Ne pas committer le cache créé.

Guide : `pour_MEMBRE_3/COMMITS.md`, bloc 11.

### Bloc 12 — Membre 3

**Message** : `Ajoute le script d'évaluation N0 à N3`

**Chemins** :
- `eval.py`
- `tests/test_eval.py`

**Contenu** : matrice N0–N3, juge LLM, CSV de 21 colonnes, empreintes SHA-256 et arrêt sans écriture partielle.

**Vérification** :

```powershell
python -m pytest -q tests/test_eval.py
```

Guide : `pour_MEMBRE_3/COMMITS.md`, bloc 12.

### Bloc 13 — Membre 3

**Message** : `Rédige le README et les guides de commits`

**Chemins** :
- `README.md`
- `ORDRE_GLOBAL.md`
- `pour_MEMBRE_1/COMMITS.md`
- `pour_MEMBRE_2/COMMITS.md`
- `pour_MEMBRE_3/COMMITS.md`

**Contenu** : documentation finale, déclaration d'usage d'assistants IA et guides de commits par membre.

**Vérification** :

```powershell
python -m pytest -q
```

Attendu : `129 passed`.

Le README est committé dans son état actuel, sans résultats. Le bloc 14 le met à jour si la campagne complète est exécutée.

Guide : `pour_MEMBRE_3/COMMITS.md`, bloc 13.

### Bloc 14 — Membre 3, conditionnel

**Message** : `Ajoute les résultats de l'évaluation`

**Chemins** :
- `results.csv`
- `results.csv.empreintes.json`
- `README.md`

**Contenu** : résultats réels d'une campagne complète, avec les empreintes des fichiers utilisés, et mise à jour du README avec l'état final.

**Condition** : ne pas exécuter ce bloc tant que l'évaluation est bloquée par le quota OpenCode Go (HTTP 429). Ne pas créer de fichiers vides ou partiels. Un essai avec `--limite` ne doit pas être committé comme résultat final.

**Vérification** :

```powershell
(Import-Csv results.csv).Count   # 480
(Get-Content results.csv -TotalCount 1).Split(',').Count   # 21
Get-Content results.csv.empreintes.json
python -m pytest -q tests/test_eval.py
```

Attendu : 480 enregistrements de données (hors en-tête), 21 colonnes, trois empreintes SHA-256 correspondant aux offres, aux cas et au CV, et un test d'évaluation vert. Le README indique l'état final et la date d'exécution si elle est connue.

**Commandes** :

```powershell
git add results.csv results.csv.empreintes.json README.md
git diff --cached --name-only
git commit -m "Ajoute les résultats de l'évaluation"
git push
```

La sortie de `git diff --cached --name-only` doit contenir exactement ces trois fichiers.

Guide : `pour_MEMBRE_3/COMMITS.md`, bloc 14.

## Vérification finale

Après le dernier bloc :

```powershell
python -m pytest -q
```

Attendu : `129 passed`.

```powershell
git status --short
```

Attendu : aucune sortie.

```powershell
git log --format='%h %an <%ae> %s' -20
```

Attendu : 13 commits (5 pour le Membre 1, 3 pour le Membre 2, 5 pour le Membre 3), plus éventuellement 1 commit de résultats. Les auteurs sont les comptes des membres. Les messages font moins de 72 caractères.

```powershell
git rev-list --count HEAD
```

Attendu : 13, ou 14 avec les résultats.

```powershell
git log --format='%s' | ForEach-Object { if ($_.Length -ge 72) { $_ } }
```

Attendu : aucune sortie.

```powershell
git ls-files | Select-String -Pattern '^\.env$|\.pdf$|^donnees/offres\.jsonl$|^donnees/cache/'
```

Attendu : aucune sortie. `results.csv` n'est autorisé qu'au bloc 14, après une campagne complète.

Sur un clone du dernier commit, `python -m pytest -q` doit passer. Sur un commit intermédiaire, la suite peut échouer : tous les fichiers ne sont pas encore versionnés. C'est pourquoi la vérification finale se fait après le dernier commit.

## En cas de problème

- **Un test échoue** : lire l'erreur, corriger le fichier concerné, relancer la vérification. Ne pas committer un test désactivé ou supprimé.
- **Un fichier d'un autre membre est indexé** : `git restore --staged <chemin>`, puis reprendre le `git add` explicite.
- **Un commit est déjà poussé et contient une erreur** : ne pas réécrire l'historique partagé. Prévenir le groupe et ajouter un commit de correction avec un message explicite.
- **Conflit** : travailler en séquence pour l'éviter. En cas de conflit, résoudre, relancer les tests, puis committer.
- **HTTP 429** : ne pas inventer de résultats ni fabriquer de CSV. Activer Extra Usage dans OpenCode Console ou fournir une clé disposant de quota, puis relancer la campagne complète.
- Ne pas utiliser `git push --force`, `git reset --hard`, `git clean -f`, `git checkout .` ni `git restore .` : ces commandes détruisent du travail non commité.

## Correspondance avec les guides

| Membre | Blocs | Guide |
| --- | --- | --- |
| Membre 1 | 1 à 5 | `pour_MEMBRE_1/COMMITS.md` |
| Membre 2 | 6 à 8 | `pour_MEMBRE_2/COMMITS.md` |
| Membre 3 | 9 à 14 | `pour_MEMBRE_3/COMMITS.md` |
