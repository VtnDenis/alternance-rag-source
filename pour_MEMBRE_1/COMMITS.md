# Membre 1 — commits

Espace réservé : renommer le dossier et ce titre si le prénom réel doit apparaître. Si le dossier est renommé, mettre à jour les chemins dans `ORDRE_GLOBAL.md` et dans le bloc 13.

## Avant de commencer

1. Lire `ORDRE_GLOBAL.md` en entier.
2. Vérifier l'identité Git :

```powershell
git config user.name
git config user.email
```

Les valeurs doivent correspondre au compte GitHub du membre. Ne pas utiliser `--author` ni `--date`.

3. Cloner le dépôt neuf, puis copier l'arborescence finale sans `.git`, `.env`, `.venv`, `__pycache__`, `.pytest_cache`, `donnees/cache`, `donnees/offres.jsonl` et tout fichier `.pdf`.
4. Avant le premier commit, vérifier la branche :

```powershell
git branch --show-current
```

Si la sortie n'est pas `main`, créer la branche :

```powershell
git switch -c main
```

Un dépôt vide cloné peut créer `master` selon la configuration Git. Cette étape garantit que `git push -u origin main` fonctionne.

5. Installer l'environnement :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

6. Vérifier que la suite locale passe avant de commencer :

```powershell
python -m pytest -q
```

Attendu : `129 passed`. Tous les fichiers sont déjà présents, même ceux des autres membres.

## Règles pour chaque bloc

- Lire les fichiers listés avant de les committer.
- Lancer la vérification du bloc.
- Ajouter uniquement les chemins listés. Ne jamais faire `git add .`, `git add -A` ou `git commit -a`.
- Contrôler `git diff --cached --name-only` avant de committer.
- Vérifier qu'aucun `.env`, `.pdf`, `donnees/offres.jsonl` ou `donnees/cache/` n'est indexé.
- Message à l'impératif, moins de 72 caractères, sans « wip », sans `Co-authored-by`, sans mention d'outil.
- Pousser après chaque commit. La première fois : `git push -u origin main`. Ensuite : `git push`.
- La déclaration d'usage d'assistants IA est dans `README.md`, pas dans les messages de commit.

Si un fichier indésirable est indexé :

```powershell
git restore --staged <chemin>
```

Ne pas utiliser `git reset --hard`, `git clean -f`, `git checkout .` ni `git restore .`.

## Bloc 1 — Socle Python et configuration

**Message** : `Ajoute le socle Python et la configuration`

**Fichiers** :
- `.env.example`
- `.gitignore`
- `requirements.txt`
- `pyproject.toml`
- `alternance_rag/__init__.py`
- `alternance_rag/configuration.py`
- `tests/test_configuration.py`

**Contenu** : socle Python 3.12, dépendances, configuration centralisée sans secret, règles d'exclusion Git et tests de configuration.

**À lire** : `.env.example`, `.gitignore`, `requirements.txt`, `pyproject.toml`, `alternance_rag/configuration.py`, `tests/test_configuration.py`. Vérifier que `.env.example` ne contient aucune clé réelle et que `.gitignore` ignore `.env`, `*.pdf`, `donnees/offres.jsonl`, `donnees/cache/` et `donnees/snapshots/`, sans ignorer `donnees/exemples/` ni `donnees/evaluation/`.

**Vérification** :

```powershell
python -m pytest -q tests/test_configuration.py
```

**Commandes** :

```powershell
git add .env.example .gitignore requirements.txt pyproject.toml alternance_rag/__init__.py alternance_rag/configuration.py tests/test_configuration.py
git diff --cached --name-only
git commit -m "Ajoute le socle Python et la configuration"
git push -u origin main
```

La sortie de `git diff --cached --name-only` doit être exactement la liste des sept fichiers ci-dessus, un chemin par ligne. Ne pas ajouter `alternance_rag/` ni `tests/` en entier : cela indexerait les fichiers des autres blocs.

## Bloc 2 — Collecte LBA et snapshot réel

**Message** : `Ajoute la collecte LBA et le snapshot réel`

**Fichiers** :
- `alternance_rag/client_lba.py`
- `alternance_rag/offres.py`
- `collecter_offres.py`
- `tests/fixtures/reponse_lba.json`
- `tests/test_client_lba.py`
- `tests/test_offres.py`
- `donnees/exemples/offres_reelles.jsonl`

**Contenu** : client de l'API La bonne alternance, normalisation, validation et déduplication JSONL, CLI live ou snapshot, fixture de réponse et snapshot réel figé de 18 offres (3 décembre 2026).

**À lire** : `alternance_rag/client_lba.py`, `alternance_rag/offres.py`, `collecter_offres.py`, les deux tests et la fixture. Vérifier que le snapshot ne contient aucun secret et que les offres sont bien normalisées.

**Vérification** :

```powershell
python -m pytest -q tests/test_client_lba.py tests/test_offres.py
```

**Commandes** :

```powershell
git add alternance_rag/client_lba.py alternance_rag/offres.py collecter_offres.py tests/fixtures/reponse_lba.json tests/test_client_lba.py tests/test_offres.py donnees/exemples/offres_reelles.jsonl
git diff --cached --name-only
git commit -m "Ajoute la collecte LBA et le snapshot réel"
git push
```

`tests/test_snapshot.py` n'est pas dans ce bloc : il lit le corpus synthétique et arrive au bloc 3.

## Bloc 3 — Corpus synthétique et CV de démonstration

**Message** : `Ajoute le corpus synthétique et le CV de démonstration`

**Fichiers** :
- `donnees/exemples/offres.jsonl`
- `donnees/exemples/cv_synthetique.txt`
- `tests/test_snapshot.py`

**Contenu** : 12 offres fictives, CV synthétique et tests du corpus et du CLI snapshot.

**À lire** : `donnees/exemples/offres.jsonl`, `donnees/exemples/cv_synthetique.txt` et `tests/test_snapshot.py`. Vérifier que le CV est bien fictif et qu'aucune donnée personnelle réelle n'apparaît.

**Vérification** :

```powershell
python -m pytest -q tests/test_snapshot.py
```

**Commandes** :

```powershell
git add donnees/exemples/offres.jsonl donnees/exemples/cv_synthetique.txt tests/test_snapshot.py
git diff --cached --name-only
git commit -m "Ajoute le corpus synthétique et le CV de démonstration"
git push
```

`tests/test_snapshot.py` lit `offres.jsonl` : c'est pour cela qu'il est commité avec le corpus, et non avec la collecte.

## Bloc 4 — Extraction des CV PDF

**Message** : `Ajoute l'extraction de texte des CV PDF`

**Fichiers** :
- `alternance_rag/cv.py`
- `tests/test_cv.py`

**Contenu** : extraction `pypdf`, nettoyage du texte et erreurs explicites pour un PDF absent, non PDF, illisible ou sans couche texte.

**À lire** : `alternance_rag/cv.py` et `tests/test_cv.py`. Vérifier que les erreurs ne contiennent ni chemin sensible ni contenu de CV.

**Vérification** :

```powershell
python -m pytest -q tests/test_cv.py
```

**Commandes** :

```powershell
git add alternance_rag/cv.py tests/test_cv.py
git diff --cached --name-only
git commit -m "Ajoute l'extraction de texte des CV PDF"
git push
```

## Bloc 5 — Protocole et cas d'évaluation

**Message** : `Fige le protocole et le jeu de cas d'évaluation`

**Fichiers** :
- `EVALUATION.md`
- `donnees/evaluation/cas.json`
- `tests/test_cas_evaluation.py`

**Contenu** : protocole N0–N3, 40 cas (20 `reponse_documents`, 10 `multi_etapes`, 5 `sans_reponse`, 5 `ambigus`) et tests de validation du jeu de cas.

**À lire** : `EVALUATION.md`, `donnees/evaluation/cas.json` et `tests/test_cas_evaluation.py`. Vérifier que `EVALUATION.md` décrit le protocole et ne contient aucun résultat inventé.

**Vérification** :

```powershell
python -m pytest -q tests/test_cas_evaluation.py
```

**Commandes** :

```powershell
git add EVALUATION.md donnees/evaluation/cas.json tests/test_cas_evaluation.py
git diff --cached --name-only
git commit -m "Fige le protocole et le jeu de cas d'évaluation"
git push
```

## Vérification de fin pour le Membre 1

```powershell
python -m pytest -q
git status --short
git log --oneline -5
```

Attendu : `129 passed` localement, aucun fichier interdit dans `git status`, et cinq commits visibles. Le dépôt distant ne contient encore que les blocs 1 à 5 : les blocs 6 à 14 seront ajoutés par les autres membres. La suite complète sur le distant ne sera garantie qu'après le dernier bloc.
