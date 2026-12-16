"""samename.compare_journal on hand cases (oxjob #3511): printed forms of one journal name seen in OpenAlex (NLM
catalogue title / ISO 4 pairs, merged duplicate source records, names printed on works' locations) and pairs that must
not join. Every case is checked both ways round."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import compare_journal  # noqa: E402
from samename.journal import LEVELS  # noqa: E402

CASES = [
    # 16 Dec round (tuned on #3511's judged draws D1-D5)
    ("Quaderni di filologia : XII, 2, 2019", "Quaderni di filologia", "EXACT"),                       # colon volume tail
    ("Revista de Ciencias Sociales = Journal of Social Sciences", "Revista de Ciencias Sociales", "EXACT"),  # parallel
    ("Journal of Pure and Applied Sciences", "Journal of Pure and Applied Science", "EXACT"),          # plural
    ("Bulletin of the Institute - Part III: Optics", "Bulletin of the Institute. Part 3, Optics", "EXACT"),  # roman
    ("東京大学紀要. 第三部", "東京大学紀要. 第3部", "EXACT"),                                               # kanji numeral
    ("Ciência Rural/Revista ciência rural", "Revista Ciência Rural", "EXACT"),                        # two names, '/'
    ("Estudios del Hombre (Arte y Cultura)", "Estudios del Hombre Arte y Cultura", "EXACT"),          # bracketed words
    ("Theology of Culture", "Theology and Culture", "DIFFERENT"),                                     # of / and
    ("Revista Andina SUR", "Revista Andina", "DIFFERENT"),                                            # SUR is no stop word
    ("BOTANICA - JOURNAL OF PLANT SCIENCE", "Journal of Plant Science", "DIFFERENT"),                 # caps, no acronym
    ("Medical Journal EN", "Medical Journal", "EXACT"),                                               # edition note
    # rendering: EXACT
    ("J. Am. Chem. Soc.", "Journal of the American Chemical Society", "EXACT"),                     # ISO 4
    ("Ann Otol Rhinol Laryngol", "The Annals of otology, rhinology, and laryngology", "EXACT"),       # NLM
    ("Proc Natl Acad Sci U S A", "Proceedings of the National Academy of Sciences of the United States of America",
     "EXACT"),                                                                                         # Natl, U S A
    ("Int J Mol Sci", "International Journal of Molecular Sciences", "EXACT"),
    ("Dental concepts", "Dent Concepts", "EXACT"),                                                    # word-like ISO 4
    ("Smart medicine", "Smart Med", "EXACT"),
    ("Dtsch Arztebl", "Deutsches Ärzteblatt", "EXACT"),
    ("Deutsches Ärzteblatt", "Deutsches Aerzteblatt", "EXACT"),                                       # umlaut
    ("Journal of clinical neuro-ophthalmology", "J Clin Neuroophthalmol", "EXACT"),                   # joined
    ("E-health telecommunication systems and networks", "Ehealth Telecommun Syst Netw", "EXACT"),
    ("Journal of experimental zoology. Part A, Ecological genetics and physiology", "J Exp Zool A Ecol Genet Physiol",
     "EXACT"),                                                                                         # Part dropped
    ("Journal of Physics A: Mathematical and Theoretical", "J. Phys. A: Math. Theor.", "EXACT"),
    ("Alzheimer s & Dementia", "Alzheimer's & Dementia", "EXACT"),                                    # #3431
    ("Journal of European Competition Law and Practice", "Journal of European Competition Law & Practice", "EXACT"),
    ("ChemInform", "Chem Inform", "EXACT"),
    ("Het Ziekenhuiswezen", "Ziekenhuiswezen", "EXACT"),
    ("\x98Die \x9cpharmazeutische Industrie/Pharmazeutische Industrie",
     "Die pharmazeutische Industrie/Pharmazeutische Industrie", "EXACT"),                              # #1891 marks
    # volume / issue / year tails, identifiers, conference editions
    ("DARU: Journal of Pharmaceutical Sciences, Vol 16, Iss 1, Pp 41-46 (2008)", "DARU Journal of Pharmaceutical Sciences",
     "EXACT"),
    ("International Journal of Farm Sciences; Vol 3, No 1 (2013); 164-169", "International Journal of Farm Sciences",
     "EXACT"),
    ("Neonatology, surgery and perinatal medicine; Vol. 11 No. 3(41) (2021):", "Neonatology surgery and perinatal medicine",
     "EXACT"),
    ("Rivista quadrimestrale di diritto dell'ambiente : 1, 2024", "Rivista quadrimestrale di diritto dell'ambiente", "EXACT"),
    ("Kurdiname No. 14", "Kurdiname", "EXACT"),
    ("2015 Asia-Pacific Microwave Conference (APMC)", "Asia-Pacific Microwave Conference (APMC)", "EXACT"),
    ("2026 IEEE 6th International Conference on Dielectrics (ICD)", "IEEE International Conference on Dielectrics (ICD)",
     "EXACT"),
    ("SPE Canadian Unconventional Resources Conference", "Canadian Unconventional Resources Conference", "EXACT"),
    # qualifiers and acronyms
    ("Buildings (Basel)", "Buildings", "EXACT"),
    ("Rechtsmedizin (Berlin, Germany)", "Rechtsmedizin (Berl)", "EXACT"),
    ("Journal of tropical pediatrics (London, England : 1955)", "J Trop Pediatr (Lond)", "EXACT"),
    ("Deutsche Lebensmittel-Rundschau", "Deutsche Lebensmittel-Rundschau (suspected hijacked)", "EXACT"),
    ("Jurnal Metafora Pendidikan (JMP)", "Jurnal Metafora Pendidikan", "EXACT"),
    ("PRACS: Revista Eletrônica de Humanidades do Curso de Ciências Sociais da UNIFAP",
     "Revista Eletrônica de Humanidades do Curso de Ciências Sociais da UNIFAP", "EXACT"),
    ("Acta chemica Scandinavica (Copenhagen, Denmark : 1989)", "Acta chemica Scandinavica (1947)", "DIFFERENT"),
    # subtitles
    ("Physical Review. B. Covering Condensed Matter and Materials Physics", "Physical Review B", "SUBTITLE"),
    ("IusLabor", "IUSLabor. Revista d'anàlisi de Dret del Treball", "SUBTITLE"),
    ("Espacialidades. Revista de temas contemporáneos sobre lugares, política y cultura", "Espacialidades", "SUBTITLE"),
    ("ICES journal of marine science : journal du conseil", "ICES J Mar Sci", "SUBTITLE"),
    ("Sainsmat, Vol 2, Iss 1, Pp 79-83 (2014)", "Sainsmat Jurnal Ilmiah Ilmu Pengetahuan Alam", "SUBTITLE"),
    ("Journal of Peking University", "Journal of Peking University(Health Sciences)", "SUBTITLE"),
    # one family, another section
    ("Physical Review A", "Physical Review B", "RELATED"),
    ("Journal of Physics A", "Journal of Physics B", "RELATED"),
    ("Journal of Physics", "Journal of Physics: Conference Series", "RELATED"),
    ("Fudan xuebao. Ziran Kexue ban", "Fudan xuebao. Yixue ban", "RELATED"),
    ("Alimentary Pharmacology & Therapeutics (Suppl)", "Alimentary Pharmacology & Therapeutics", "RELATED"),
    # different journals
    ("Nature", "Nature Communications", "DIFFERENT"),
    ("Nature", "Nature Reviews Drug Discovery", "DIFFERENT"),
    ("Science", "Science Advances", "DIFFERENT"),
    ("Cell", "Cells", "DIFFERENT"),
    ("Cell Biology", "Cellular Biology", "DIFFERENT"),                                                # 'Cell' is a word
    ("Chemical Reviews", "Chemical Research", "DIFFERENT"),
    ("Chem Res", "Chemical Reviews", "DIFFERENT"),
    ("Chem Rev", "Chemical Reviews", "EXACT"),
    ("Journal of Chemistry", "Journal of Chemical Physics", "DIFFERENT"),
    ("Proceedings of the National Academy of Sciences", "National Academy of Sciences", "DIFFERENT"),
    ("Plućne bolesti", "Plucne Bolesti i Tuberkuloza", "DIFFERENT"),                                  # join bug, 15 Dec
    ("Thrombosis & Haemostasis Research", "Thrombosis and haemostasis. Supplementum", "DIFFERENT"),
    ("Bulletin of School of Health Sciences Tohoku University", "東北大学医学部保健学科紀要", "DIFFERENT"),   # family 2
    # no journal name
    ("10.47134/jagpi.v1i2", "Journal of Administration, Governance, and Political Issues", "NO_NAME"),
    ("2177-6628", "PRÓ-DISCENTE", "NO_NAME"),
    ("Journal", "Journal of Physics", "NO_NAME"),
    ("\\n Volume: 1, Issue: 2\\n 47-55\\n \\n", "Usak University Journal of Engineering Sciences", "NO_NAME"),
]


@pytest.mark.parametrize("a,b,want", CASES)
def test_case(a, b, want):
    assert compare_journal(a, b).level == want, compare_journal(a, b)
    assert compare_journal(b, a).level == want, compare_journal(b, a)


def test_result_shape():
    r = compare_journal("J Am Chem Soc", "Journal of the American Chemical Society")
    assert r.level in LEVELS and isinstance(r.reasons, list) and r.lr is None   # lr: None until calibrated (Test 2)


def test_identical_and_empty():
    assert compare_journal("Nature", "Nature").level == "EXACT"
    assert compare_journal("", "Nature").level == "NO_NAME"
    assert compare_journal(None, None).level == "NO_NAME"
