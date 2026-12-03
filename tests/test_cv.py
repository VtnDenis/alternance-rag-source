import pytest

from alternance_rag.cv import extraire_texte_cv, nettoyer_texte


def _construire_pdf(contenu: bytes) -> bytes:
    """Construit un PDF minimal avec une page et une police Helvetica."""
    objets = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(contenu)).encode("ascii") + b" >>\nstream\n"
        + contenu
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    document = b"%PDF-1.4\n"
    decalages = [0]
    for numero, objet in enumerate(objets, start=1):
        decalages.append(len(document))
        document += f"{numero} 0 obj\n".encode("ascii") + objet + b"\nendobj\n"

    position_xref = len(document)
    document += b"xref\n0 6\n0000000000 65535 f \n"
    for decalage in decalages[1:]:
        document += f"{decalage:010d} 00000 n \n".encode("ascii")
    document += (
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"
        + str(position_xref).encode("ascii")
        + b"\n%%EOF\n"
    )
    return document


PDF_AVEC_TEXTE = _construire_pdf(
    b"BT /F1 12 Tf 72 720 Td (Camille Exemple) Tj 0 -20 Td (Data Scientist) Tj ET"
)
PDF_SANS_TEXTE = _construire_pdf(b"")


def test_nettoyage_du_texte():
    brut = "  Ligne 1  \r\n\r\n\r\n\r\nLigne 2\t \n"

    assert nettoyer_texte(brut) == "Ligne 1\n\nLigne 2"


def test_extraction_pdf_avec_texte(tmp_path):
    chemin = tmp_path / "cv.pdf"
    chemin.write_bytes(PDF_AVEC_TEXTE)

    texte = extraire_texte_cv(chemin)

    assert "Camille Exemple" in texte
    assert "Data Scientist" in texte


def test_extension_majuscule_acceptee(tmp_path):
    chemin = tmp_path / "cv.PDF"
    chemin.write_bytes(PDF_AVEC_TEXTE)

    assert "Camille Exemple" in extraire_texte_cv(chemin)


def test_refus_extension_non_pdf(tmp_path):
    chemin = tmp_path / "cv.txt"
    chemin.write_text("Camille Exemple", encoding="utf-8")

    with pytest.raises(ValueError, match="PDF"):
        extraire_texte_cv(chemin)


def test_refus_fichier_absent(tmp_path):
    with pytest.raises(FileNotFoundError, match="introuvable"):
        extraire_texte_cv(tmp_path / "absent.pdf")


def test_refus_pdf_illisible(tmp_path):
    chemin = tmp_path / "faux.pdf"
    chemin.write_bytes(b"ceci n'est pas un PDF")

    with pytest.raises(ValueError, match="illisible"):
        extraire_texte_cv(chemin)


def test_refus_pdf_sans_texte(tmp_path):
    chemin = tmp_path / "vide.pdf"
    chemin.write_bytes(PDF_SANS_TEXTE)

    with pytest.raises(ValueError, match="Aucun texte extractible"):
        extraire_texte_cv(chemin)
