# Membre 3 — commits

Espace réservé : renommer le dossier et ce titre si le prénom réel doit apparaître. Si le dossier est renommé, mettre à jour les chemins dans `ORDRE_GLOBAL.md` et dans le bloc 13.

## Avant de commencer

1. Lire `ORDRE_GLOBAL.md` en entier.
2. Cloner le dépôt après le dernier commit du Membre 2 :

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

Le dépôt distant ne contient aucun README initial. Après la copie, `README.md` et les fichiers des blocs 9 à 14 sont non suivis : `git status --short` les affiche en `??`, et c'est normal. `README.md` ne sera ajouté qu'au bloc 13 ; ne pas le committer avant. Les fichiers des blocs 1 à 8 sont déjà suivis : ne pas les modifier, et `git status --short` ne doit pas les afficher comme modifiés.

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
- Ajouter uniquement les chemins listés. Ne jamais faire `git add .`, `git add -A` ou `git commit -a`.
- Contrôler `git diff --cached --name-only` avant de committer.
- Vérifier qu'aucun `.env`, `.pdf`, `donnees/offres.jsonl`, `donnees/cache/` ni fichier de résultats partiel n'est indexé.
- Message à l'impératif, moins de 72 caractères, sans « wip », sans `Co-authored-by`, sans mention d'outil.
- Pousser après chaque commit avec `git push`.
- La déclaration d'usage d'assistants IA est dans `README.md`, pas dans les messages de commit.

Si un fichier indésirable est indexé :

```powershell
git restore --staged <chemin>
```

Ne pas utiliser `git reset --hard`, `git clean -f`, `git checkout .` ni `git restore .`.

## Bloc 9 — Assistant N0 à N3

**Message** : `Implémente l'assistant N0 à N3`

**Fichiers** :
- `alternance_rag/assistant.py`
- `tests/test_assistant.py`

**Contenu** : stratégies N0, N1 et N3, prompt commun, vivier N1, reranking N3 avec repli RRF et citations.

**À lire** : `alternance_rag/assistant.py` et `tests/test_assistant.py`. Vérifier que N0 n'envoie aucune offre, que N1 utilise le top 5, que N3 reranke le même vivier et que le repli RRF est couvert.

**Vérification** :

```powershell
python -m pytest -q tests/test_assistant.py
```

**Commandes** :

```powershell
git add alternance_rag/assistant.py tests/test_assistant.py
git diff --cached --name-only
git commit -m "Implémente l'assistant N0 à N3"
git push
```

La sortie de `git diff --cached --name-only` doit contenir exactement les deux fichiers ci-dessus. Ne pas ajouter `alternance_rag/` ni `tests/` en entier.

## Bloc 10 — Agent N2

**Message** : `Ajoute l'agent N2 à trois outils`

**Fichiers** :
- `alternance_rag/agent.py`
- `tests/test_agent.py`

**Contenu** : agent N2, trois outils locaux (`rechercher_offres`, `filtrer_offres`, `comparer_offres`), boucle bornée à six appels.

**À lire** : `alternance_rag/agent.py` et `tests/test_agent.py`. Vérifier que les outils sont locaux, que la boucle est bornée et qu'un dépassement produit un avertissement plutôt qu'une boucle infinie.

**Vérification** :

```powershell
python -m pytest -q tests/test_agent.py
```

**Commandes** :

```powershell
git add alternance_rag/agent.py tests/test_agent.py
git diff --cached --name-only
git commit -m "Ajoute l'agent N2 à trois outils"
git push
```

## Bloc 11 — Interface Gradio

**Message** : `Ajoute l'interface Gradio`

**Fichiers** :
- `app.py`
- `tests/test_app.py`

**Contenu** : interface Gradio, CV PDF ou synthétique, choix du niveau, affichage des sources et masquage des erreurs techniques.

**À lire** : `app.py` et `tests/test_app.py`. Vérifier que le CV PDF est optionnel, que le niveau N1 est le défaut, que `OFFRES_JSONL` est prioritaire et que les erreurs techniques ne sont pas affichées telles quelles.

**Vérification** :

```powershell
python -m pytest -q tests/test_app.py
```

Vérification manuelle facultative : lancer `python app.py` avec une clé, poser une question N1 et vérifier les sources. Ne pas committer le cache créé dans `donnees/cache/`.

**Commandes** :

```powershell
git add app.py tests/test_app.py
git diff --cached --name-only
git commit -m "Ajoute l'interface Gradio"
git push
```

## Bloc 12 — Script d'évaluation

**Message** : `Ajoute le script d'évaluation N0 à N3`

**Fichiers** :
- `eval.py`
- `tests/test_eval.py`

**Contenu** : matrice N0–N3, juge LLM, CSV de 21 colonnes, empreintes SHA-256 et arrêt sans écriture partielle.

**À lire** : `eval.py` et `tests/test_eval.py`. Vérifier que le préflight échoue avant toute écriture, que le CSV contient 21 colonnes et que les empreintes sont écrites après le CSV.

**Vérification** :

```powershell
python -m pytest -q tests/test_eval.py
```

**Commandes** :

```powershell
git add eval.py tests/test_eval.py
git diff --cached --name-only
git commit -m "Ajoute le script d'évaluation N0 à N3"
git push
```

## Bloc 13 — README et guides de commits

**Message** : `Rédige le README et les guides de commits`

**Fichiers** :
- `README.md`
- `ORDRE_GLOBAL.md`
- `pour_MEMBRE_1/COMMITS.md`
- `pour_MEMBRE_2/COMMITS.md`
- `pour_MEMBRE_3/COMMITS.md`

**Contenu** : documentation finale, déclaration d'usage d'assistants IA et guides de commits par membre.

**À lire** : les cinq fichiers. Vérifier que le README contient la section « Usage d'assistants IA », qu'aucun résultat d'évaluation n'est inventé et que les chemins des guides correspondent aux dossiers réels.

**Vérification** :

```powershell
python -m pytest -q
```

Attendu : `129 passed`.

**Commandes** :

```powershell
git add README.md ORDRE_GLOBAL.md pour_MEMBRE_1/COMMITS.md pour_MEMBRE_2/COMMITS.md pour_MEMBRE_3/COMMITS.md
git diff --cached --name-only
git commit -m "Rédige le README et les guides de commits"
git push
```

La sortie de `git diff --cached --name-only` doit contenir exactement les cinq fichiers ci-dessus. Si les dossiers ont été renommés, adapter les chemins.

Le README est committé dans son état actuel, sans résultats. Le bloc 14 le met à jour si la campagne complète est exécutée.

## Bloc 14 — Résultats de l'évaluation, conditionnel

**Message** : `Ajoute les résultats de l'évaluation`

**Fichiers** :
- `results.csv`
- `results.csv.empreintes.json`
- `README.md`

**Condition** : ne pas exécuter ce bloc tant que l'évaluation est bloquée par le quota OpenCode Go (HTTP 429). Ne pas créer de fichiers vides ou partiels. Un essai avec `--limite` ne doit pas être committé comme résultat final. Ce bloc met aussi à jour le README avec l'état final.

Avant de committer, vérifier que les fichiers existent réellement et proviennent d'une campagne complète :

```powershell
(Import-Csv results.csv).Count   # 480
(Get-Content results.csv -TotalCount 1).Split(',').Count   # 21
Get-Content results.csv.empreintes.json
```

Attendu : 480 enregistrements de données (hors en-tête), 21 colonnes, et trois empreintes SHA-256 correspondant aux offres, aux cas et au CV utilisés.

**README** : remplacer les mentions « aucun résultat », « aucun `results.csv` » et « bloquée par HTTP 429 » par un état final indiquant qu'une campagne complète a produit 480 enregistrements de données (hors en-tête), 21 colonnes, que les résultats sont dans `results.csv` et `results.csv.empreintes.json`, et la date d'exécution si elle est connue. Ne pas inventer de chiffres.

**Commandes** :

```powershell
git add results.csv results.csv.empreintes.json README.md
git diff --cached --name-only
git commit -m "Ajoute les résultats de l'évaluation"
git push
```

La sortie de `git diff --cached --name-only` doit contenir exactement ces trois fichiers. Si les fichiers n'existent pas ou si la campagne est partielle, ne rien committer. Le bloc 14 est sauté et le dépôt reste à 13 commits. Ne pas créer de placeholder.

## Vérification finale

```powershell
python -m pytest -q
git status --short
git log --format='%h %an <%ae> %s' -20
git rev-list --count HEAD
```

Attendu :

- `129 passed` ;
- `git status --short` sans sortie ;
- 13 commits (5 Membre 1, 3 Membre 2, 5 Membre 3), ou 14 avec les résultats ;
- auteurs correspondant aux comptes des membres ;
- messages de moins de 72 caractères.

Vérifier qu'aucun fichier interdit n'est suivi :

```powershell
git ls-files | Select-String -Pattern '^\.env$|\.pdf$|^donnees/offres\.jsonl$|^donnees/cache/'
```

Attendu : aucune sortie. `results.csv` n'est autorisé qu'au bloc 14, après une campagne complète.
