# Membre 2 — commits

Espace réservé : renommer le dossier et ce titre si le prénom réel doit apparaître. Si le dossier est renommé, mettre à jour les chemins dans `ORDRE_GLOBAL.md` et dans le bloc 13.

## Avant de commencer

1. Lire `ORDRE_GLOBAL.md` en entier.
2. Cloner le dépôt après le dernier commit du Membre 1 :

```powershell
git clone <URL_DU_NOUVEAU_DEPOT> alternance-rag-source
cd alternance-rag-source
```

Vérifier que le clone est sur `main` :

```powershell
git branch --show-current
```

La sortie doit être `main`. Sinon, se placer sur la branche :

```powershell
git switch main
```

3. Copier l'arborescence finale sans `.git`, `.env`, `.venv`, `__pycache__`, `.pytest_cache`, `donnees/cache`, `donnees/offres.jsonl` et tout fichier `.pdf`.

Le dépôt distant ne contient aucun README initial. Après la copie, `README.md` et les fichiers des blocs 6 à 14 sont non suivis : `git status --short` les affiche en `??`, et c'est normal. `README.md` ne sera ajouté qu'au bloc 13 ; ne pas le committer avant. Les fichiers des blocs 1 à 5 sont déjà suivis : ne pas les modifier, et `git status --short` ne doit pas les afficher comme modifiés.

4. Vérifier l'identité Git :

```powershell
git config user.name
git config user.email
```

Les valeurs doivent correspondre au compte GitHub du membre.

5. Installer l'environnement et vérifier la suite locale :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

Attendu : `129 passed`. Tous les fichiers sont présents localement, même ceux qui ne sont pas encore commités.

## Règles pour chaque bloc

- Lire les fichiers listés avant de les committer.
- Lancer la vérification du bloc.
- Ajouter uniquement les deux fichiers du bloc. Ne jamais faire `git add .`, `git add -A` ou `git commit -a`.
- Contrôler `git diff --cached --name-only` avant de committer.
- Vérifier qu'aucun `.env`, `.pdf`, `donnees/offres.jsonl`, `donnees/cache/` ni fichier de résultats n'est indexé.
- Message à l'impératif, moins de 72 caractères, sans « wip », sans `Co-authored-by`, sans mention d'outil.
- Pousser après chaque commit avec `git push`.
- La déclaration d'usage d'assistants IA est dans `README.md`, pas dans les messages de commit.

Si un fichier indésirable est indexé :

```powershell
git restore --staged <chemin>
```

Ne pas utiliser `git reset --hard`, `git clean -f`, `git checkout .` ni `git restore .`.

## Bloc 6 — Client des modèles et des embeddings

**Message** : `Ajoute le client des modèles et des embeddings`

**Fichiers** :
- `alternance_rag/modeles.py`
- `tests/test_modeles.py`

**Contenu** : clients chat et embeddings OpenCode Go, `reasoning_effort=low`, appels d'outils, usage et erreurs HTTP explicites.

**À lire** : `alternance_rag/modeles.py` et `tests/test_modeles.py`. Vérifier que les erreurs 401 et 429 sont explicites, que la clé n'apparaît dans aucun message et que les tests utilisent des doublures plutôt que le réseau.

**Vérification** :

```powershell
python -m pytest -q tests/test_modeles.py
```

**Commandes** :

```powershell
git add alternance_rag/modeles.py tests/test_modeles.py
git diff --cached --name-only
git commit -m "Ajoute le client des modèles et des embeddings"
git push
```

La sortie de `git diff --cached --name-only` doit contenir exactement les deux fichiers ci-dessus. Ne pas ajouter `alternance_rag/` ni `tests/` en entier.

## Bloc 7 — Recherche hybride

**Message** : `Ajoute la recherche hybride BM25 et embeddings`

**Fichiers** :
- `alternance_rag/recherche.py`
- `tests/test_recherche.py`

**Contenu** : découpage en passages, BM25, Chroma, fusion RRF, cache persistant et tests avec des embeddings factices.

**À lire** : `alternance_rag/recherche.py` et `tests/test_recherche.py`. Vérifier que le cache est bien placé sous `donnees/cache/chroma`, que le nombre de candidats est plafonné et que les tests n'écrivent pas dans le cache du dépôt.

**Vérification** :

```powershell
python -m pytest -q tests/test_recherche.py
```

**Commandes** :

```powershell
git add alternance_rag/recherche.py tests/test_recherche.py
git diff --cached --name-only
git commit -m "Ajoute la recherche hybride BM25 et embeddings"
git push
```

## Bloc 8 — Métriques d'évaluation

**Message** : `Ajoute les métriques d'évaluation N0 à N3`

**Fichiers** :
- `alternance_rag/metriques.py`
- `tests/test_metriques.py`

**Contenu** : Recall@5, pass^3, abstentions, précision des citations, fidélité et agrégation par niveau.

**À lire** : `alternance_rag/metriques.py` et `tests/test_metriques.py`. Vérifier que les divisions par zéro sont gérées et que les noms de métriques correspondent au protocole `EVALUATION.md`.

**Vérification** :

```powershell
python -m pytest -q tests/test_metriques.py
```

**Commandes** :

```powershell
git add alternance_rag/metriques.py tests/test_metriques.py
git diff --cached --name-only
git commit -m "Ajoute les métriques d'évaluation N0 à N3"
git push
```

## Vérification de fin pour le Membre 2

```powershell
python -m pytest -q
git status --short
git log --oneline -8
```

Attendu : `129 passed` localement, aucun fichier interdit dans `git status`, et huit commits visibles (cinq du Membre 1, trois du Membre 2). Les blocs 9 à 14 ne sont pas encore commités : la suite complète sur le distant ne sera garantie qu'après le dernier bloc.
