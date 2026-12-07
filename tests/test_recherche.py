import re

import pytest

from alternance_rag.recherche import IndexHybride, decouper_offre, fusionner_rrf, tokeniser


def _offre(
    id_offre,
    titre,
    description,
    *,
    entreprise="Entreprise fictive",
    lieu="Paris",
    description_entreprise="",
):
    return {
        "id_offre": id_offre,
        "titre": titre,
        "entreprise": entreprise,
        "description": description,
        "description_entreprise": description_entreprise,
        "lieu": lieu,
        "url": f"https://exemple.invalid/offres/{id_offre}",
        "source": "test",
    }


OFFRES = [
    _offre(
        "offre-vision",
        "Ingénieur vision par ordinateur",
        "Vous développez des modèles PyTorch de segmentation sémantique "
        "pour analyser des images industrielles.",
        entreprise="Pixel Lab",
        lieu="Lyon",
        description_entreprise="Équipe spécialisée en perception visuelle.",
    ),
    _offre(
        "offre-data",
        "Data scientist prévision",
        "Vous construisez des modèles statistiques de prévision de la demande "
        "avec Python et pandas.",
        entreprise="Atelier Données",
        lieu="Nantes",
    ),
    _offre(
        "offre-commerce",
        "Analyste commercial",
        "Vous accompagnez les équipes commerciales dans l'analyse des ventes "
        "et le suivi des clients.",
        entreprise="Maison Marché",
        lieu="Lille",
    ),
]

_CONCEPTS = (
    (
        {
            "vision",
            "image",
            "images",
            "pytorch",
            "segmentation",
            "reconnaître",
            "objets",
            "photographies",
            "perception",
        },
        [1.0, 0.0, 0.0],
    ),
    (
        {
            "données",
            "data",
            "prévision",
            "statistique",
            "statistiques",
            "python",
            "pandas",
            "demande",
        },
        [0.0, 1.0, 0.0],
    ),
    (
        {"vente", "ventes", "commercial", "commerciales", "client", "clients"},
        [0.0, 0.0, 1.0],
    ),
)


class FauxEmbeddings:
    modele_embedding = "faux-modele"

    def __init__(self):
        self.appels = []

    def embeddings(self, textes):
        textes = list(textes)
        self.appels.append(textes)
        return [self._vecteur(texte) for texte in textes]

    @staticmethod
    def _vecteur(texte):
        mots = set(re.findall(r"[0-9a-zà-ÿœæ]+", texte.lower()))
        for mots_cles, vecteur in _CONCEPTS:
            if mots & mots_cles:
                return list(vecteur)
        return [0.1, 0.1, 0.1]


def _index(chemin_cache=None):
    faux = FauxEmbeddings()
    return IndexHybride(OFFRES, faux, chemin_cache=chemin_cache), faux


def test_tokenisation_simple_et_deterministe():
    texte = "Alternance à Paris, données/ML et C++ !"

    assert tokeniser(texte) == [
        "alternance",
        "à",
        "paris",
        "données",
        "ml",
        "et",
        "c",
    ]
    assert tokeniser(texte) == tokeniser(texte)


def test_decoupage_stable_sans_couper_de_mot():
    mots = [f"mot{numero}" for numero in range(700)]
    offre = _offre(
        "offre-longue",
        "Ingénieur données",
        " ".join(mots),
        entreprise="Longue Entreprise",
        lieu="Nantes",
    )

    passages = decouper_offre(offre)

    assert passages == decouper_offre(offre)
    assert len(passages) >= 2
    assert [p["id_passage"] for p in passages] == [
        f"offre-longue#{index}" for index in range(len(passages))
    ]
    assert len({p["id_passage"] for p in passages}) == len(passages)
    for passage in passages:
        assert 0 < len(passage["texte"]) <= 1200
        assert "Ingénieur données" in passage["texte"]
        assert "Longue Entreprise" in passage["texte"]
        assert "Nantes" in passage["texte"]

    corps = [passage["texte"].split("\n", 1)[1] for passage in passages]
    for morceau in corps:
        assert morceau.strip()
        assert set(morceau.split()) <= set(mots)
    assert set(corps[0].split()) & set(corps[1].split())


def test_decoupage_offre_sans_description_non_vide():
    offre = _offre("offre-vide", "Titre seul", "")

    passages = decouper_offre(offre)

    assert len(passages) == 1
    assert passages[0]["id_passage"] == "offre-vide#0"
    assert "Titre seul" in passages[0]["texte"]
    assert "Contrat :" not in passages[0]["texte"]
    assert "Diplôme :" not in passages[0]["texte"]
    assert "Mode :" not in passages[0]["texte"]
    assert "Durée :" not in passages[0]["texte"]
    assert "Département :" not in passages[0]["texte"]


def test_metadonnees_offre_indexees_et_retrouvables():
    offre = _offre(
        "offre-metadonnees",
        "Ingénieur logiciel",
        "Vous développez une application de gestion.",
    )
    offre.update(
        {
            "type_contrat": ["Apprentissage"],
            "niveau_diplome": "Licence",
            "niveau_diplome_europeen": "6",
            "mode_travail": "Hybride",
            "duree_mois": 12,
            "departement": "69",
            "date_publication": "2026-05-12T08:00:00.000Z",
            "date_debut": "2026-09-01T00:00:00.000Z",
            "romes": ["M1805", "M1802"],
        }
    )

    passage = decouper_offre(offre)[0]
    assert "Contrat : Apprentissage" in passage["texte"]
    assert "Diplôme : Licence (niveau 6)" in passage["texte"]
    assert "Mode : Hybride" in passage["texte"]
    assert "Durée : 12 mois" in passage["texte"]
    assert "Département : 69" in passage["texte"]
    assert "Publication : 2026-05-12T08:00:00.000Z" in passage["texte"]
    assert "Début : 2026-09-01T00:00:00.000Z" in passage["texte"]
    assert "ROME : M1805, M1802" in passage["texte"]

    autres = [
        _offre("offre-autre-1", "Comptable", "Vous tenez la comptabilité."),
        _offre("offre-autre-2", "Commercial", "Vous vendez des produits."),
    ]
    index = IndexHybride(
        [offre, *autres], FauxEmbeddings(), chemin_cache=None
    )
    resultat = index.rechercher("hybride", top=1)[0]
    assert resultat["id_offre"] == "offre-metadonnees"
    assert resultat["rang_lexical"] == 1


def test_corpus_vide_reussit_sans_appel_embeddings():
    class FauxInterdit:
        def embeddings(self, textes):
            raise AssertionError("Aucun embedding ne doit être calculé.")

    index = IndexHybride([], FauxInterdit(), chemin_cache=None)

    assert index.passages == []
    assert index.rechercher("python") == []


def test_fusion_rrf_calcul_exact_et_ordre():
    fusion = fusionner_rrf([["a", "b"], ["b", "c"]])

    scores = dict(fusion)
    assert scores["a"] == pytest.approx(1 / 61)
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["c"] == pytest.approx(1 / 62)
    assert [identifiant for identifiant, _ in fusion] == ["b", "a", "c"]


def test_fusion_rrf_limite_aux_candidats():
    fusion = fusionner_rrf([["a", "b", "c"]], candidats=2)

    assert [identifiant for identifiant, _ in fusion] == ["a", "b"]
    assert dict(fusion)["b"] == pytest.approx(1 / 62)


def test_recherche_lexicale_classe_par_bm25():
    index, _ = _index()

    resultats = index.rechercher("sémantique", top=3)

    vision = next(r for r in resultats if r["id_offre"] == "offre-vision")
    assert vision["rang_lexical"] == 1
    assert vision["score_lexical"] > 0
    autres = [r for r in resultats if r["id_offre"] != "offre-vision"]
    assert all(r["rang_lexical"] is None for r in autres)


def test_recherche_dense_sans_recouvrement_lexical():
    index, _ = _index()

    resultats = index.rechercher(
        "reconnaître objets photographies", top=3
    )

    premier = resultats[0]
    assert premier["id_offre"] == "offre-vision"
    assert premier["rang_dense"] == 1
    assert premier["rang_lexical"] is None


def test_resultats_citations_et_top_k():
    index, _ = _index()

    resultats = index.rechercher("pytorch", top=2)

    assert len(resultats) == 2
    premier = resultats[0]
    assert {
        "id_passage",
        "id_offre",
        "texte",
        "score",
        "url",
        "titre",
        "entreprise",
        "lieu",
        "source",
    } <= premier.keys()
    assert premier["id_offre"] == "offre-vision"
    assert premier["titre"] == "Ingénieur vision par ordinateur"
    assert premier["url"] == "https://exemple.invalid/offres/offre-vision"
    assert premier["id_passage"] == "offre-vision#0"
    assert premier["score"] > 0

    assert len(index.rechercher("pytorch", k=1, top=5)) == 1


def test_cache_persistant_reutilise_sans_nouvel_embedding(tmp_path):
    chemin = tmp_path / "chroma"

    premier, faux = _index(chemin)
    assert len(faux.appels) == 1
    assert len(faux.appels[0]) == len(premier.passages)

    second, second_faux = _index(chemin)

    assert second_faux.appels == []
    assert len(second.passages) == len(premier.passages)
    resultat = second.rechercher("pytorch", top=1)[0]
    assert resultat["id_offre"] == "offre-vision"
    assert len(second_faux.appels) == 1


def test_question_vide_refusee():
    index, _ = _index()

    with pytest.raises(ValueError):
        index.rechercher("   ")
