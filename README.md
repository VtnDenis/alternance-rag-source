# alternance-rag-source

Assistant local de recherche d'alternances en machine learning et data : chargement d'un CV PDF, collecte d'offres via La bonne alternance, puis, dans les tranches suivantes, RAG hybride, agent à trois outils, reranking et évaluation N0–N3.

## Périmètre de cette tranche

Cette première tranche fournit :

- un socle Python 3.12 et une configuration centralisée ;
- un client de l'endpoint de recherche de La bonne alternance, avec normalisation en JSONL ;
- un mode snapshot hors ligne, un corpus d'exemples fictif et un corpus réel figé ;
- l'extraction du texte d'un CV PDF avec `pypdf` ;
- des tests pytest entièrement hors ligne.

Le RAG, l'agent, l'interface Gradio et l'évaluation ne sont pas encore implémentés.

## Installation

Python 3.12 est requis.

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

Copier `.env.example` vers `.env`, puis renseigner les clés localement. `.env` est ignoré par Git.

| Variable | Rôle | Valeur par défaut |
| --- | --- | --- |
| `LBA_API_KEY` | Clé de l'API La bonne alternance, obligatoire pour le mode live | vide |
| `OPENAI_API_KEY` | Clé fournie par l'utilisateur pour OpenCode Go | vide |
| `OPENAI_BASE_URL` | Endpoint de chat compatible OpenAI | `https://opencode.ai/inference/go/v1` |
| `OPENAI_EMBEDDING_BASE_URL` | Endpoint des embeddings OpenCode Go | `https://opencode.ai/inference/go/openai/v1` |
| `OPENAI_CHAT_MODEL` | Modèle de chat | `deepseek-v4.1-flash` |
| `OPENAI_EMBEDDING_MODEL` | Modèle d'embedding pour le futur RAG | `text-embedding-3-small` |

Le projet utilisera DeepSeek V4.1 Flash avec l'effort `low` via OpenCode Go. La clé `OPENAI_API_KEY` doit être fournie par l'utilisateur ; aucun secret n'est versionné. L'effort `low` sera configuré dans une tranche ultérieure.

Une clé de production de l'API La bonne alternance a été créée pour ce projet et réside uniquement dans le `.env` local, sous `LBA_API_KEY`. Elle n'est ni versionnée, ni recopiée dans la documentation ou les données.

## Commandes

Lancer les tests hors ligne :

```powershell
python -m pytest -q
```

Réutiliser le corpus synthétique versionné, sans réseau ni clé :

```powershell
python collecter_offres.py --snapshot donnees/exemples/offres.jsonl --sortie donnees/offres.jsonl
```

Réutiliser le corpus réel figé (18 offres collectées le 3 décembre 2026), sans réseau ni clé :

```powershell
python collecter_offres.py --snapshot donnees/exemples/offres_reelles.jsonl --sortie donnees/offres.jsonl
```

Interroger l'API en mode live (nécessite `LBA_API_KEY`) :

```powershell
python collecter_offres.py --romes M1805,M1802 --sortie donnees/offres.jsonl
python collecter_offres.py --longitude 2.35 --latitude 48.85 --radius 30 --sortie donnees/offres.jsonl
```

La collecte nationale sur les codes ROME M1805 et M1802 a été exécutée le 3 décembre 2026 : 18 offres réelles ont été écrites, aucune provenant du corpus synthétique. Le même filtre restreint à l'Île-de-France ne renvoie que 5 offres, d'où le choix d'un snapshot national pour conserver le domaine informatique.

Options disponibles : `--romes`, `--departements`, `--niveau-diplome` (3 à 7), `--longitude`, `--latitude`, `--radius` (0 à 200 km), `--snapshot`, `--sortie`.

Extraire le texte d'un CV PDF depuis Python :

```powershell
python -c "from alternance_rag.cv import extraire_texte_cv; print(extraire_texte_cv('mon_cv.pdf'))"
```

La fonction `extraire_texte_cv` refuse les fichiers absents ou non PDF, signale un PDF illisible ou protégé et échoue clairement lorsqu'aucun texte n'est extractible (PDF scanné ou vide).

## Format des offres

Chaque ligne de `donnees/offres.jsonl` est un objet JSON normalisé :

`id_offre`, `titre`, `entreprise`, `description`, `description_entreprise`, `lieu`, `departement`, `latitude`, `longitude`, `type_contrat`, `mode_travail`, `date_publication`, `date_debut`, `duree_mois`, `niveau_diplome`, `niveau_diplome_europeen`, `romes`, `url`, `source`, `siret`.

L'identifiant `id_offre` combine le partenaire et son identifiant d'offre, ce qui le rend stable entre deux collectes. Le département est déduit du code postal présent dans l'adresse ; les modes de travail de l'API (`onsite`, `remote`, `hybrid`) sont traduits en français.

Le corpus `donnees/exemples/offres.jsonl` contient douze offres fictives (ML, data, Python, cloud), reconnaissables à leur source `corpus_synthetique`. Le fichier `donnees/exemples/cv_synthetique.txt` est également fictif.

Le fichier `donnees/exemples/offres_reelles.jsonl` contient 18 offres réelles figées, collectées via l'API le 3 décembre 2026 (sources `Hellowork`, `France Travail`, `offres_emploi_lba`, `APEC`, etc.), avec description, URL et identifiant stables. Il sert de corpus reproductible hors ligne et ne contient aucun secret.

## Tests

Les tests couvrent la configuration, la normalisation d'une réponse inspirée du schéma officiel, les erreurs HTTP et le timeout du client, la lecture et l'écriture JSONL, la validation, le mode snapshot de la CLI et l'extraction PDF (avec un PDF synthétique minimal, y compris le cas sans texte). Aucun test ne demande de clé ni d'accès réseau.

## Limites connues

- Seules les alternances sont recherchées ; le projet ne traite pas les stages ni les emplois classiques.
- Le mode live exige une clé `LBA_API_KEY`. Sans clé, la commande s'arrête avec un message explicite et aucun appel réseau n'est tenté.
- Le filtre `--romes` est très sélectif : M1805 et M1802 ne renvoient que 18 offres en France et 5 en Île-de-France au 3 décembre 2026. Élargir les codes ROME ou retirer ce filtre augmente fortement le volume, jusqu'au plafond de 450 résultats.
- L'endpoint de recherche ne propose pas de pagination : l'API plafonne à 450 résultats (150 par source) et à 60 appels par minute. Le client ne prétend donc pas récupérer l'intégralité des offres.
- Le département est déduit de l'adresse, pas fourni directement par l'API ; les adresses sans code postal donnent un département vide.
- Le schéma de l'API peut évoluer. Les champs absents ou nuls sont tolérés et normalisés à `null`, mais les offres sans titre ou sans identifiant sont ignorées.
- Le modèle de chat est configuré mais n'est pas encore appelé. L'endpoint d'embeddings OpenCode Go a été vérifié : HTTP 200 avec `text-embedding-3-small` et des vecteurs de 1536 dimensions.

## Confidentialité

Le CV et le fichier `.env` restent locaux. `.env`, les snapshots `donnees/*.jsonl`, le cache et les environnements virtuels sont ignorés par Git ; seuls les corpus de `donnees/exemples/` (synthétique et réel figé) et le CV synthétique sont versionnés. Ne jamais committer un vrai CV ni une clé.

## Structure

```text
alternance_rag/
  configuration.py   variables d'environnement
  client_lba.py      appel de l'API de recherche
  offres.py          normalisation, validation et JSONL
  cv.py              extraction du texte d'un CV PDF
collecter_offres.py  CLI live ou snapshot
donnees/exemples/    corpus synthétique, corpus réel figé et CV synthétique
tests/               tests hors ligne
```
