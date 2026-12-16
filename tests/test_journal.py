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
    # 16 Dec, round 2 (tuned on D6-D9)
    ("Yıl: 2019 Sayı: 3", "Türk Eğitim Dergisi", "NO_NAME"),                                          # a volume line
    ("ark:/12345/abc.v1i2", "Revista de Historia", "NO_NAME"),                                        # ARK id
    ("Studi Danteschi : nuova serie : V, 2, 2018.", "Studi Danteschi", "EXACT"),                      # new series note
    ("Revista Ciència. Núm. 12 (1990)", "Revista Ciència", "EXACT"),
    ("Journal of Urban Geographies", "Journal of Urban Geography", "EXACT"),                          # -ies
    ("Bulletin of Mining Researches", "Bulletin of Mining Research", "EXACT"),                        # -es
    ("Jurnal Ilmu Hukum | Journal of Legal Studies", "Jurnal Ilmu Hukum", "EXACT"),                   # parallel after |
    ("Jurnal Ilmu Sosial (JIS Journal)", "Jurnal Ilmu Sosial", "EXACT"),                              # acronym + Journal
    ("Taruna", "JURNAL TARUNA", "EXACT"),                                                             # generic word
    ("Physics", "Journal of Physics", "DIFFERENT"),                                                   # not for common words
    ("Journal of Marine Geo-sciences", "Marine Geosciences", "DIFFERENT"),                           # 'Journal of' kept
    ("Food Safety Journal", "Food Safety", "DIFFERENT"),                                              # words not rare
    ("Universität Hamburg - Journal of Law", "Universität Hamburg - Journal of Medicine", "DIFFERENT"),
    ("Annals of Warsaw University. Botany", "Annals of Warsaw University. Zoology", "RELATED"),        # one title family
    ("SINERGI Jurnal Ilmu Ekonomi", "Sinergi - Jurnal Teknik Mesin", "RELATED"),                      # brand family
    ("Asian Journal of Chemistry", "Asian Journal of Physics", "DIFFERENT"),
    ("Biology and Social Science", "Biology of the Social Sciences", "DIFFERENT"),                    # and / of + plural
    ("مجلة الدراسات الإسلامیة", "مجلة الدراسات الإسلامية", "EXACT"),                                    # Persian ye
    ("鉄道ファン-ジャ-ナル", "鉄道ファンジャーナル", "EXACT"),
    ("Etudes francaises (Periodical)", "Etud Fr", "SUBTITLE"),                                         # abbr, not plural
    ("Premier Journal of Law", "Premier Journal of Medicine", "DIFFERENT"),                            # 'Journal of'
    ("Volume 3: Heat Transfer; Fluids Engineering", "Volume 3: Pipelines; Risers", "DIFFERENT"),        # titled volumes
    ("Rassegna : nuova serie di «Studi storici»", "Rassegna", "RELATED"),                             # not stripped inside
    # 16 Dec, round 3 (tuned on D10-D13)
    ("Lentera : Jurnal Sosial Budaya", "Lentera Jurnal Sosial dan Budaya", "EXACT"),                   # Indonesian 'dan'
    ("Harmoni: Jurnal Pendidikan Seni dan Budaya", "Harmoni Jurnal Seni dan Budaya", "EXACT"),        # one word dropped
    ("Atti della Società Ligure : terza serie", "Atti della Società Ligure", "EXACT"),                # ordinal series
    ("Historia - Legal Studies, Iss Hs 12, Pp 1-9 (2010)", "Historia - Legal Studies", "EXACT"),     # 'Iss Hs 12'
    ("Studi medievali n. 12 (2001)", "Studi medievali", "EXACT"),                                     # 'n. 12'
    ("Ágora/Agora. Revista de Filosofía", "Ágora: Revista de Filosofía", "EXACT"),                   # word printed twice
    ("Zeitschrift für Klinische Psychologie K&P", "Zeitschrift für Klinische Psychologie", "EXACT"),       # trailing initials
    ("Proceedings of the 4th Pacific Rim Workshop", "Pacific Rim Workshop (PRW)", "EXACT"),          # 'the 4th' kept
    ("Irish Theol Q", "The Irish theological quarterly", "EXACT"),                                    # not a volume tail
    ("Bulletin of X Society, Series 2", "Bulletin of X Society, Series 3", "RELATED"),                # numbered series stay
    # 16 Dec, round 4 (tuned on D14-D17)
    ("Revista Estudios Andinos", "Estudios Andinos", "EXACT"),                                       # leading 'Revista'
    ("Revista Medicina", "Medicina", "DIFFERENT"),                                                    # one common word
    ("فصلنامه مطالعات مالی", "مطالعات مالی", "EXACT"),                                                  # 'quarterly'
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


def test_registry(tmp_path):
    """family 2: names a registry gives one source become EXACT; no registry, a one-key match or a crowded name changes nothing"""
    import gzip
    from samename.journal import load_registry, registry_key
    rows = [("Meitan Xuebao", "S1"), ("煤炭学报", "S1"), ("Justice and Law", "S2"),
            ("Chimica Acta", "S3"), ("Revue de Chimie", "S4"), ("Revue de Chimie", "S5"), ("Revue de Chimie", "S6"),
            ("Revue de Chimie", "S7"), ("Chimica Acta", "S4"), ("Chimica Acta", "S5"), ("Chimica Acta", "S6")]
    keys = {}
    for name, sid in rows:
        keys.setdefault(registry_key(name), set()).add(sid)
    p = tmp_path / "reg.tsv.gz"
    with gzip.open(p, "wt", encoding="utf-8") as f:
        for k, ids in keys.items():
            f.write(f"{k}\t{','.join(sorted(ids))}\n")
    reg = load_registry(str(p))
    assert compare_journal("Meitan Xuebao", "煤炭学报").level == "DIFFERENT"               # strings alone: unchanged
    r = compare_journal("Meitan Xuebao", "煤炭学报", registry=reg)
    assert r.level == "EXACT" and "known titles of one source (registry)" in r.reasons
    assert compare_journal("Justice and Law", "Justice for Law", registry=reg).level == "DIFFERENT"   # one key: no evidence
    assert compare_journal("Chimica Acta", "Revue de Chimie", registry=reg).level == "DIFFERENT"   # both on 4 sources
    assert compare_journal("Nature", "Nature Communications", registry=reg).level == "DIFFERENT"   # not in the registry
