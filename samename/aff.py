"""compare_aff: are two printed (raw) affiliation strings the same affiliation? (oxjob #3107)

    from samename import compare_aff
    r = compare_aff("Dept. of Physics, Univ. of Vienna, Austria", "Department of Physics, University of Vienna")
    r.level, r.lr, r.reasons   # 'EXACT', <likelihood ratio>, ['abbreviations', 'address added or dropped']

Scope (Nick, 9 Dec 2026): EXACT means the same affiliation, i.e. the same place however it is printed (punctuation,
case, abbreviations, word order, an added or dropped address / city / postcode / country, an acronym, a translation).
Strings only (Nick, 9 Dec 2026: no hints; compare_aff should one day replace the affiliation matcher, so the
matcher's institution ids are a baseline to beat, never an input). What it knows about institutions comes from the
bundled ROR / OpenAlex tables. Levels agreed 9 Dec: EXACT, NESTED (one string is inside the other), SAME_INSTITUTION
(other unit or other campus of one institution), RELATED (different institutions under one parent: two CAS institutes,
two UC campuses; its own level, Nick 9 Dec), DIFFERENT (look-alike names in another place included), NO_ORG.

Rule families (each measured on #3107's Opus-labelled gold pairs before it is used):
  1. rendering: identical, #1911's letters-and-digits key, abbreviations (Univ. / Dept. / Inst. and any word cut short
     with a full stop), word order, stop words, an address part added or dropped (cities, regions, countries from ROR,
     postcodes, streets, state codes), an acronym of the other words added or dropped, a one-letter spelling slip in a
     long word, Cyrillic look-alike letters inside Latin words. A city that is part of an organisation's ROR name
     ("University of California, Los Angeles") is name, not address.
  2. institutions: the institutions a string prints, found as runs of words that are a ROR label or alias (a common
     name such as 'Institute of Botany' only when its OpenAlex parent is printed too), or as words of
     institution-rank parts (university / hospital / academy ...) both strings print. One institution in common:
     NESTED when only one string adds unit parts, SAME_INSTITUTION when both do, RELATED when each string names a
     different child institution of the shared one. No institution in common: NESTED if one is the other's OpenAlex
     ancestor, RELATED if they share one, else DIFFERENT. The same name with a different city or country: DIFFERENT.
Zero LLM calls.
"""
import collections
import csv
import functools
import gzip
import html
import os
import re
import unicodedata

from .text import DATA, fold

LEVELS = ["EXACT", "NESTED", "SAME_INSTITUTION", "RELATED", "DIFFERENT", "NO_ORG"]   # agreed 9 Dec (#3107)
# lr: likelihood ratio of "same affiliation" (EXACT is the same-affiliation level); lr_inst: likelihood ratio of "same
# institution" (EXACT, NESTED or SAME_INSTITUTION), Nick 15 Dec 2026: for author matching a move between units of one
# institution is still evidence. Both measured on the same Opus-labelled pairs (build/calibrate_aff.py).
AffResult = collections.namedtuple("AffResult", "level lr reasons lr_inst")

FEATURES = {
    "abbreviations": True,      # Univ. / Dept. / any word cut short with a full stop
    "address": True,            # an address part added or dropped
    "acronym": True,            # an acronym of the other words added or dropped
    "typo": True,               # one-letter slip in a word of 6+ letters, same first letter
    "ror_names": True,          # a city in an organisation's ROR name is name, not address
    "levels": True,             # an intermediate level (Department of Internal Medicine) added or dropped
    "several": True,            # one string lists more affiliations (parts between ;) than the other: never EXACT
    "place_conflict": True,     # both name a city (or a country) and none is shared: never EXACT (GSK Mumbai / Wavre)
    "unit_word": True,          # 'Department' printed on one side only
    "ror_relations": True,      # ROR parent / related links beside OpenAlex lineage (15 Dec, #3107)
    "ror_runs": True,           # a ROR name anywhere inside a part, one-word names, acronyms of any case (15 Dec)
    "same_part": True,          # both print one institution part, ROR or not (15 Dec, #3107)
    "scripts": True,            # words in any script are words (Cyrillic, Greek, Han ...), not dropped (15 Dec, #3107)
    "one_site": True,           # same unit, one ROR institution, another city: SAME_INSTITUTION (15 Dec, #3107)
    "acronym_place": True,      # an acronym's ROR bodies must fit the printed country (16 Dec, #3107)
    "joint_body": True,         # a body with 2+ ROR parents (VIB-UGent, NIFE) beside one parent: RELATED (16 Dec)
    "hospital_unit": True,      # a hospital printed in one string only, one institution in common: RELATED (16 Dec)
    "translate": True,          # subject and unit words in es / pt / it / fr / de -> English (16 Dec, #3107)
    "unit_acronym": True,       # both print one unit acronym (CyPS, DIST, INAMOL): the units are one (16 Dec, #3107)
    "unit_fuzzy": True,         # units whose distinctive words differ by a subset or one stem: one unit (16 Dec)
    "unit_in_faculty": False,   # a department beside the faculty / school its subject names: NESTED. OFF (16 Dec,
                                # 2,680 judged pairs: with institutes / centres 6 right, 22 wrong; faculty vs
                                # department only 1 right, 3 wrong: belonging needs knowledge strings don't carry)
    "street_units": True,       # a part with a street or campus word ('Campus Drive') is no unit (16 Dec)
    "ror_clean": True,          # no ROR name that shrinks to places only or to one word ('AT&T (Netherlands)') (16 Dec)
    "hospital_named": True,     # a hospital whose name holds the other's university name: RELATED (16 Dec)
    "hospital_sites": False,        # two hospitals under one hospital body: SAME_INSTITUTION. OFF (16 Dec, 3,064
                                    # judged pairs): 1 right, 2 wrong (a spurious shared 'University Hospital')
    "de_inflect": True,             # German adjective -en forms to -e (Technischen -> Technische) (16 Dec)
    "next_prefix": True,            # a part's ending + the next part's first words make a ROR name (16 Dec)
    "inverted_univ": True,          # 'Minnesota Univ.' / 'Liege University' read as 'University of X' (16 Dec)
    "trailing_acronym": True,       # a ROR name followed only by acronyms in capitals ('KIT ITIV') (16 Dec)
    "wd_owned": False,              # Wikidata: one body is owned by or a subsidiary of the other (P749 / P127 / P355 /
                                    # P1830). OFF (16 Dec, 3,504 judged pairs): 6 right, 5 wrong at any chain depth
                                    # (CHOP / Penn, Odense UH / SDU); 'part of' 2 / 5 and 'affiliation' 2 / 21 worse.
                                    # Wikidata rarely holds the hospital ties Opus wants (Kochi, Prince of Wales / CUHK)
    "wd_part": False,               # Wikidata 'part of' / 'has part' (P361 / P527) as well
    "wd_affiliated": False,         # Wikidata 'affiliation' (P1416) as well
    "hospital_named_rel": True,     # the university's name words in the hospital's, any order, and a ROR tie
    "hospital_ror_related": False,  # a hospital ROR lists as 'related' to a university, and that university:
                                    # SAME_INSTITUTION. OFF (16 Dec, rubric v4, 3,064 judged pairs): 5 right, 32 wrong;
                                    # ROR's 'related' also ties universities to hospitals that are separate bodies
    "own_hospital": True,       # a university's own hospital is part of it: the hospital rules say SAME_INSTITUTION, not
                                # RELATED (Nick, 16 Dec 2026, rubric v4: 'Department of Medicine, X University Hospital'
                                # vs 'Department of Physics, X University' is SAME_INSTITUTION; the function is a feature
                                # for AER seat matching)
    "unit_only": False,         # a unit printed without its institution: OFF (D1_O, 9 Dec: 2 right, 3 wrong, e.g.
                                # 'Department of Chemistry, Isfahan' / '..., Shiraz University')
}

# --- words -------------------------------------------------------------------------------------------------------
ABBR = {   # printed short forms -> one canonical word (both sides are mapped, so the canonical spelling is arbitrary)
    "univ": "university", "uni": "university", "universidad": "university", "dept": "department", "dep": "department",
    "depts": "department", "departments": "department", "depto": "department", "inst": "institute",
    "institutes": "institute", "lab": "laboratory", "labs": "laboratory", "laboratories": "laboratory",
    "lab.": "laboratory", "sch": "school", "coll": "college", "hosp": "hospital", "natl": "national",
    "nat": "national", "ctr": "center", "cntr": "center", "centre": "center", "centro": "center", "fac": "faculty",
    "sci": "science", "sciences": "science", "scis": "science", "technol": "technology", "tech": "technology",
    "med": "medicine", "medical": "medicine", "res": "research", "eng": "engineering", "engn": "engineering",
    "engg": "engineering", "acad": "academy", "assoc": "association", "chem": "chemistry", "chemical": "chemistry",
    "phys": "physics", "biol": "biology", "biological": "biology", "math": "mathematics", "maths": "mathematics",
    "mathematical": "mathematics", "comput": "computer", "environ": "environment", "environmental": "environment",
    "agric": "agriculture", "agricultural": "agriculture", "intl": "international", "int": "international",
    "mgmt": "management", "educ": "education", "hlth": "health", "pharm": "pharmacy", "psychol": "psychology",
    "econ": "economics", "economic": "economics", "polytech": "polytechnic", "div": "division", "grp": "group",
    "programme": "program", "organisation": "organization", "organisations": "organization", "st": "saint",
    "ste": "sainte", "mt": "mount", "ft": "fort", "gen": "general", "hosps": "hospital", "hospitals": "hospital",
    "corp": "corporation", "corpn": "corporation", "clin": "clinical", "surg": "surgery", "surgical": "surgery", "eye": "eye", "ctr.": "center",
    "behaviour": "behavior", "behavioural": "behavior", "behavioral": "behavior", "labour": "labor",
    "colour": "color", "fibre": "fiber", "theatre": "theater", "tumour": "tumor", "paediatrics": "pediatrics",
    "paediatric": "pediatrics", "pediatric": "pediatrics", "anaesthesia": "anesthesia", "anaesthesiology":
    "anesthesiology", "haematology": "hematology", "gynaecology": "gynecology", "orthopaedics": "orthopedics",
    "orthopaedic": "orthopedics", "orthopedic": "orthopedics", "oesophageal": "esophageal", "aluminium": "aluminum",
    "and": "", "&": "",
    # organisation-type words in other languages (the name words themselves are left to a translation family)
    "universitas": "university", "universidade": "university", "universite": "university",
    "universitat": "university", "universita": "university", "universiteit": "university",
    "universitet": "university", "uniwersytet": "university", "univerzita": "university", "universiti": "university",
    "univerzitet": "university", "universitatea": "university", "instituto": "institute", "institut": "institute",
    "istituto": "institute", "instytut": "institute", "departamento": "department", "departement": "department",
    "dipartimento": "department", "departament": "department", "facultad": "faculty", "faculdade": "faculty",
    "faculte": "faculty", "fakultat": "faculty", "facolta": "faculty", "laboratorio": "laboratory",
    "laboratoire": "laboratory", "laboratorium": "laboratory", "escuela": "school", "ecole": "school",
    "escola": "school", "zentrum": "center", "centrum": "center", "hopital": "hospital", "ospedale": "hospital",
    "klinikum": "hospital", "academia": "academy", "akademie": "academy", "akademia": "academy",
    "nacional": "national", "nazionale": "national", "nationale": "national",
    "grupo": "group", "gruppe": "group", "divisao": "division",
    # 15 Dec 2026 (#3107): more organisation words in other languages, so a translated name meets its English one
    # ('Ankara Sehir Hastanesi' / 'Ankara City Hospital', 'Rize Devlet Hastanesi' / 'Rize State Hospital')
    "universitesi": "university", "hastanesi": "hospital", "fakultesi": "faculty", "enstitusu": "institute",
    "bolumu": "department", "yuksekokulu": "school", "devlet": "state", "sehir": "city", "arastirma": "research",
    "egitim": "education", "merkezi": "center", "ospedaliera": "hospital", "ospedaliero": "hospital",
    "estatal": "state", "statale": "state", "universitario": "university", "universitaria": "university",
    "universitaire": "university", "rumah": "hospital", "sakit": "", "politecnica": "polytechnic",
    "politecnico": "polytechnic", "uniwersytetu": "university", "instytutu": "institute",
    "университет": "university", "университета": "university", "институт": "institute", "института": "institute",
    "академия": "academy", "академии": "academy", "больница": "hospital", "факультет": "faculty",
    "кафедра": "department", "лаборатория": "laboratory", "центр": "center", "государственныи": "state",
    "государственного": "state", "национальныи": "national", "исследовательскии": "research",
    "техническии": "technical", "медицинскии": "medicine",
}
STOP = {"of", "the", "and", "for", "in", "at", "on", "de", "del", "della", "delle", "degli", "dei", "di", "des", "du",
        "la", "le", "les", "l", "d", "y", "e", "et", "und", "fur", "der", "die", "das", "do", "da", "dos", "an", "a",
        "to", "with", "van", "voor", "en", "i"}
CONNECT = {"of", "de", "di", "du", "at", "in", "des", "del", "della", "do", "da", "dos", "das", "fur", "der", "-", "y",
           "and", "the", "&", "e", "la", "le", "van"}
ORG = {"university", "universidade", "universite", "universitat", "universita", "universiteit", "universitet",
       "uniwersytet", "univerzita", "univerzitet", "universiti", "universitas", "universitatea", "egyetem", "yliopisto",
       "college", "hospital", "hopital", "ospedale", "hospitalario", "klinikum", "klinik", "clinic", "clinics",
       "clinica", "academy", "akademie", "academia", "akademia", "institute", "institut", "instituto", "istituto",
       "instytut", "center", "laboratory", "laboratorio", "laboratoire", "company", "corporation", "corp", "inc",
       "ltd", "llc", "gmbh", "foundation", "fundacion", "fondazione", "ministry", "ministerio", "agency",
       "council", "observatory", "museum", "polytechnic", "politecnico", "hochschule", "school", "ecole", "escuela",
       "escola", "faculty", "facultad", "faculdade", "faculte", "fakultat", "department", "departamento",
       "departement", "dipartimento", "division", "section", "unit", "group", "program", "chair", "team", "service",
       "branch", "office", "society", "association", "consortium", "network", "organization", "agency", "authority",
       "trust", "board", "commission", "institution", "survey", "station", "centre", "zentrum", "centrum", "csic", "cnrs", "inserm",
       "nih", "cas", "ras", "nasa", "kfa", "kek", "cern", "embl", "lab", "labs", "gymnasium", "seminary",
       "conservatory", "polyclinic", "infirmary", "sanatorium", "dispensary", "pharma", "pharmaceuticals", "bank",
       "museo", "musee", "biobank", "registry", "consultancy", "consulting", "ngo", "plc", "srl", "spa", "bv",
       "nv", "oy", "kk",
       # organisation words in other languages, folded (Turkish, Polish, Czech, Russian / Ukrainian transliterated,
       # Hungarian, Indonesian / Malay, Japanese, Korean and Chinese romanized)
       "universitesi", "fakultesi", "bolumu", "enstitusu", "hastanesi", "yuksekokulu", "anabilim", "meslek",
       "wydzial", "zaklad", "katedra", "fakulta", "ustav", "fakultet", "kafedra", "otdel", "laboratoriya", "institut",
       "universitet", "tanszek", "intezet", "klinika", "fakultas", "jurusan", "sekolah", "politeknik", "rumah",
       "daigaku", "gakubu", "kenkyusho", "byoin", "daehak", "daehakgyo", "xueyuan", "daxue", "yiyuan", "yanjiusuo",
       "campus", "hospitalar", "hospitalier", "chu", "chru", "irccs", "umr", "inra", "inrae", "cnr"}
TITLE = {"professor", "prof", "doctor", "dr", "phd", "ph", "student", "candidate", "researcher", "lecturer", "md",
         "msc", "bsc", "ma", "mba", "associate", "assistant", "senior", "junior", "postdoctoral", "postdoc",
         "fellow", "head", "director", "dean", "emeritus", "visiting", "chief", "resident", "intern", "nurse",
         "physician", "consultant", "engineer", "scientist", "corresponding", "author", "member", "graduate",
         "undergraduate", "master", "masters", "doctoral", "docent", "reader", "chairman", "president",
         "pracownikiem", "sedzia", "kandidat", "aspirant", "dsc", "habil", "mph", "rn", "facs", "frcs"}
STREET = {"street", "st", "road", "rd", "avenue", "ave", "av", "avda", "avenida", "blvd", "boulevard", "lane", "ln",
          "drive", "dr", "way", "place", "pl", "square", "sq", "ul", "ulica", "via", "viale", "piazza", "rue", "strasse",
          "str", "strabe", "weg", "platz", "calle", "carrera", "rua", "ave", "box", "po", "p", "o", "bp", "cp", "cep",
          "no", "nr", "building", "bldg", "floor", "room", "suite", "campus", "cedex", "highway", "hwy", "km", "zip",
          "postal", "code", "postcode", "district", "dist", "town", "city", "province", "state", "prefecture", "oblast",
          "county", "region", "republic", "laan", "gade", "vej", "gatan", "vagen", "tie", "katu", "utca", "ut",
          "prospekt", "pr", "shosse", "pereulok", "nab", "pl", "sector", "block", "plot", "phase", "nagar", "marg",
          "chome", "ku", "shi", "cho", "gu", "dong", "si", "lu", "jie", "hao", "qu", "xian", "zhen", "cun"}
STREET_WORD = {"street", "road", "rd", "avenue", "ave", "av", "avda", "avenida", "blvd", "boulevard", "lane", "ul",
               "ulica", "via", "viale", "piazza", "rue", "strasse", "str", "weg", "platz", "calle", "carrera", "rua",
               "box", "bp", "cp", "cep", "no", "nr", "building", "bldg", "floor", "room", "suite", "highway", "km",
               "prospekt", "pr", "drive", "way", "place", "square", "laan", "gade", "vej", "gatan", "katu", "utca",
               "marg", "nagar", "chome", "sector", "block", "plot", "saint"}
CYR_LOOK = str.maketrans("іІоОаАеЕсСрРхХуКкМТНВ", "iIoOaAeEcCpPxXyKkMTHB")


@functools.lru_cache(maxsize=1)
def _places():
    """folded place n-grams -> kinds {'city', 'region', 'country', 'state_code'}"""
    out = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(DATA, "aff_places.tsv"), encoding="utf-8"), delimiter="\t"):
        if r["name"] not in ORG and r["name"] not in ABBR:
            out[r["name"]].add(r["kind"])
    return out


@functools.lru_cache(maxsize=1)
def _ror_names():
    """folded ROR names (every language, aliases, acronyms of 3+ letters) -> ROR ids"""
    out = collections.defaultdict(set)
    with gzip.open(os.path.join(DATA, "aff_ror_names.tsv.gz"), "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if "acronym" in r["types"] and len(r["key"]) < 3:
                continue
            out[r["key"]].add(r["ror"])
    return out


# words of other languages that name a subject -> the English word (not unit words such as 'Groupe': in English
# they make a ROR name look like 'Department of Urology', which the ROR lookup skips) (16 Dec 2026, #3107: one unit
# printed in two languages, 'Dipartimento di Scienze della Vita' / 'Department of Life Sciences'; ~15 of 91 judged
# pairs called SAME_INSTITUTION that are the same affiliation). Accents are folded before lookup.
_TR = {
    "science": "ciencias ciencia ciencies ciencies scienze scienza wissenschaften wissenschaft",
    "physics": "fisica physique physik fizika", "chemistry": "quimica chimica chimie chemie kemia",
    "mathematics": "matematica matematicas mathematiques mathematik matematika matematicas",
    "biology": "biologia biologie", "engineering": "ingenieria ingegneria ingenierie engenharia ingenieurwesen",
    "medicine": "medicina medecine medizin", "life": "vita vida vie", "health": "salud salute sante saude gesundheit",
    "economics": "economia economie okonomie", "agriculture": "agraria agricultura agricoltura",
    "agronomy": "agronomia agronomie", "technology": "tecnologia technologie tecnologias tecnologie",
    "history": "historia storia histoire geschichte", "geography": "geografia geographie",
    "geology": "geologia geologie", "psychology": "psicologia psychologie", "philosophy": "filosofia philosophie",
    "law": "derecho diritto droit direito", "education": "educacion educazione educacao",
    "environmental": "ambientale ambientali ambiental ambientales environnemental environnementale environnementales",
    "environment": "ambiente environnement umwelt", "analytical": "analytische analitica analitico analytique",
    "applied": "aplicada aplicadas aplicado applicata applicate applicato appliquee appliquees angewandte",
    "molecular": "molecolare moleculaire molekulare", "cellular": "celular cellulare cellulaire",
    "organic": "organica organique organische", "surgery": "cirugia chirurgia chirurgie cirurgia",
    "pharmacy": "farmacia pharmacie", "pharmacology": "farmacologia pharmacologie pharmakologie",
    "pediatrics": "pediatria pediatrie padiatrie", "cardiology": "cardiologia cardiologie kardiologie",
    "neurology": "neurologia neurologie", "oncology": "oncologia oncologie onkologie",
    "radiology": "radiologia radiologie", "nephrology": "nefrologia nephrologie",
    "ophthalmology": "oftalmologia ophtalmologie", "microbiology": "microbiologia microbiologie mikrobiologie",
    "pathology": "patologia pathologie", "psychiatry": "psiquiatria psichiatria psychiatrie",
    "anatomy": "anatomia anatomie", "physiology": "fisiologia physiologie",
    "biochemistry": "bioquimica biochimica biochimie biochemie", "genetics": "genetica genetique genetik",
    "ecology": "ecologia ecologie okologie", "botany": "botanica botanique botanik", "zoology": "zoologia zoologie",
    "statistics": "estadistica statistica statistique statistik",
    "electronics": "elettronica electronica electronique elektronik", "electrical": "electrica elettrica electrique",
    "mechanical": "mecanica meccanica mecanique", "materials": "materiales materiali materiaux werkstoffe",
    "food": "alimentos alimenti", "energy": "energia energie", "information": "informacion informazione informacao",
    "communication": "comunicacion comunicazione comunicacao", "social": "sociales sociali sociaux soziale",
    "political": "politicas politiche politiques", "natural": "naturales naturali naturelles",
    "nursing": "enfermeria infermieristica enfermagem", "architecture": "arquitectura architettura architektur",
    "public": "publica pubblica publique", "research": "investigacion investigaciones ricerca ricerche recherche "
    "recherches forschung pesquisa pesquisas", "development": "desarrollo sviluppo developpement entwicklung "
    "desenvolvimento", "innovation": "innovacion innovazione", "experimental": "sperimentale experimentale",
    "advanced": "avanzados avanzadas avanzati avancees", "studies": "estudios studi etudes studien estudos",
    "geosciences": "geociencias geoscienze geosciences geowissenschaften",
    "biotechnology": "biotecnologia biotecnologias biotecnologie biotechnologie",
    "translational": "traslazionale traslacional translacional translationnelle",
    "otolaryngology": "otorhinolaryngology otorrinolaringologia otorinolaringoiatria",
    "veterinary": "veterinaria veterinaire veterinarmedizin", "dentistry": "odontologia odontoiatria",
}
TRANSLATE = {w: en for en, ws in _TR.items() for w in ws.split()}
TRANSLATE.update({w: "medicine" for w in ("mediche", "medici", "medicas", "medicos", "medicales", "medizinische")})


# --- parsing -----------------------------------------------------------------------------------------------------
Tok = collections.namedtuple("Tok", "w raw abbr conn")     # canonical word, printed word, printed with a full stop,
                                                           # follows a connector (of / de / at ...)
Seg = collections.namedtuple("Seg", "toks kind")           # kind: org / address / title / other


def _clean(s):
    s = unicodedata.normalize("NFKC", html.unescape(s or ""))
    s = re.sub(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b", " ", s)                       # emails
    s = re.sub(r"https?://ror\.org/0[a-z0-9]{6}[0-9]{2}", " ", s)              # a ROR link glued to the name
    s = re.sub(r"(https?://|www\.)\S+", " ", s)
    s = re.sub(r"\belectronic address\b.*$", " ", s, flags=re.I)
    s = s.replace("#R##N#", ", ")
    s = re.sub(r"(?<=\w)\s*\(([A-Z][A-Z0-9&-]{1,11})\)", lambda m: ", \x00" + m.group(1), s)   # "(IWM)" right after a name: an acronym
    s = re.sub(r"\b(e-?mail|tel|phone|fax|telephone|orcid)\b\.?\s*:?[\s\d()+./-]*", " ", s, flags=re.I)
    s = re.sub(r"^\s*(\(?\d{1,2}\)|\d{1,2}[.)]?\s+|[a-z][).]\s+|\([a-z]\)\s*|[*†‡§#]+\s*)", "", s)   # leading marker
    s = re.sub(r"^\d{1,2}(?=[A-Z][a-z])", "", s)                                 # "1University of ..."
    s = " ".join(w.translate(CYR_LOOK) if re.search(r"[A-Za-z]", w) and re.search(r"[Ѐ-ӿ]", w) else w
                 for w in s.split())                                             # Podіlskyi (Cyrillic і)
    return s.strip(" .,;:")


def _de_inflect(w):
    """a German adjective's -en form to its -e form: technischen -> technische, tierarztlichen -> tierarztliche"""
    if w == "freien":
        return "freie"
    return w[:-1] if re.fullmatch(r"[a-z]{2,}(isch|lich)en", w) else w


def _tokens(seg):
    out = []
    seg = re.sub(r"(?<=\w)['’ʼ`´](?=\w)", "", seg)
    prev = ""
    for m in re.finditer(r"[^\W_]+(\.)?", seg):
        raw = m.group(0).rstrip(".")
        for part in re.split(r"[\W_]+" if FEATURES["scripts"] else r"[^a-z0-9]+", fold(raw)):
            if not part:
                continue
            if FEATURES["de_inflect"]:      # 'der Technischen Universität' -> technische ('Technischen Universität
                part = _de_inflect(part)     # München' found LMU, not TUM: #3107 AER sample, 16 Dec)
            w = ABBR.get(part, part) if FEATURES["abbreviations"] else part
            if FEATURES["translate"] and w not in ORG:     # 'groupe' stays an organisation word
                w = TRANSLATE.get(w, w)
            conn, prev = prev in CONNECT, part
            if w == "" or w in STOP or (len(w) == 1 and not w.isdigit()):
                continue
            out.append(Tok(w, raw, bool(m.group(1)) and len(part) >= 2 and not part.isdigit(), conn))
    return out


def _is_addr_tok(t):
    if any(c.isdigit() for c in t.w):
        return True
    if t.w in STREET:
        return True
    pk = _places().get(t.w, ())
    if "state_code" in pk:
        return t.raw.isupper() and len(t.raw) <= 3
    return bool(pk)


def _place_spans(toks):
    """indices of tokens covered by a place n-gram (up to 4 words: 'sao paulo', 'new york')"""
    covered = set()
    words = [t.w for t in toks]
    i = 0
    while i < len(words):
        for n in (4, 3, 2):
            if i + n <= len(words) and " ".join(words[i:i + n]) in _places():
                covered.update(range(i, i + n))
                i += n - 1
                break
        i += 1
    return covered


def _addr_flags(toks):
    multi = _place_spans(toks)
    return [i in multi or _is_addr_tok(t) for i, t in enumerate(toks)]


def _ror_key(raw_seg):
    return re.sub(r"[^a-z0-9]+", " ", fold(raw_seg)).strip()


def parse(s):
    """[Seg]: the string cut at , ; ( ) | and spaced dashes; each part kind org / address / title / other. Trailing
    address words of an org part ('Chinese Academy of Sciences Sanya China') become an address part."""
    s = _clean(s)
    raws = [p.strip() for p in re.split(r"[,;()\[\]|]|\s[-–—/]\s|·", s) if p.strip()]
    if FEATURES["ror_names"]:   # 'University of California', 'Los Angeles' -> one part when ROR knows the joined name
        merged, i = [], 0
        while i < len(raws):
            if i + 1 < len(raws) and _ror_key(raws[i] + " " + raws[i + 1]) in _ror_names() \
                    and _ror_key(raws[i]) in _ror_names():
                merged.append(raws[i] + ", " + raws[i + 1])
                i += 2
            else:
                merged.append(raws[i])
                i += 1
        raws = merged
    segs = []
    for raw in raws:
        if raw.startswith("\x00"):
            segs.append(Seg(_tokens(raw[1:]), "acronym"))
            continue
        toks = _tokens(raw)
        if not toks:
            continue
        words = {t.w for t in toks}
        flags = _addr_flags(toks)
        digit = any(c.isdigit() for t in toks for c in t.w)
        street = any(t.w in STREET_WORD for t in toks) and digit
        if digit and len(toks) <= 3 and words & ORG <= {"section", "unit", "division", "branch", "office", "station",
                                                         "block", "building"}:
            words = words - ORG                  # 'Section 4' in an address
        if words & ORG or (_ror_key(raw) in _ror_names() and not all(flags)):
            if FEATURES["address"]:   # 'Hospital in Lodz Ul. Pomorska 251': cut at a street word followed by a number
                j = next((j for j in range(1, len(toks)) if toks[j].w in STREET_WORD and toks[j].w != "saint"
                          and any(t.w in ORG for t in toks[:j]) and any(c.isdigit() for t in toks[j:] for c in t.w)),
                         None)
                if j:
                    toks, rest = toks[:j], toks[j:]
                    flags = flags[:j]
                    segs.append(Seg(toks, "org"))
                    segs.append(Seg(rest, "address"))
                    continue
            if FEATURES["address"] and _ror_key(raw) not in _ror_names():
                k = len(toks)        # strip trailing address words, not one that follows 'of' / 'at' (University of Bath)
                while k > 1 and flags[k - 1] and not toks[k - 1].conn and any(t.w in ORG for t in toks[:k - 1]):
                    k -= 1
                if k < len(toks):
                    segs.append(Seg(toks[:k], "org"))
                    segs.append(Seg(toks[k:], "address"))
                    continue
            segs.append(Seg(toks, "org"))
        elif words <= TITLE | {"of", "and"} or (words & TITLE and not any(flags)):
            segs.append(Seg(toks, "title"))
        elif FEATURES["address"] and (all(flags) or street):
            segs.append(Seg(toks, "address"))
        elif FEATURES["address"] and sum(flags) >= 1 and sum(1 for f in flags if not f) <= 1 and len(toks) <= 3 \
                and any(sg.kind == "org" for sg in segs):
            segs.append(Seg(toks, "address"))    # 'Sariyer/Istanbul' after a name; not 'Computational Media' before one
        else:
            segs.append(Seg(toks, "other"))
    orgw = {t.w for sg in segs if sg.kind == "org" for t in sg.toks}
    last_org = max((i for i, sg in enumerate(segs) if sg.kind == "org"), default=len(segs))
    if FEATURES["address"]:
        # a part repeating the org's own words ('Kamianets-Podilsky ... University, Kamianets-Podilsky'), a part with a
        # number, and any part after the last organisation part is address
        segs = [Seg(sg.toks, "address") if sg.kind == "other" and (
                    all(t.w in orgw for t in sg.toks) or any(c.isdigit() for t in sg.toks for c in t.w)
                    or (i > last_org and 2 * sum(_addr_flags(sg.toks)) >= len(sg.toks)))
                else sg for i, sg in enumerate(segs)]
    return segs


def _content(segs):
    return collections.Counter(t.w for sg in segs if sg.kind in ("org", "other") for t in sg.toks)


def _key1911(s):
    """#1911's walden dedupe key: lower case, letters and digits of any script only"""
    return re.sub(r"[\W_]+", "", (s or "").lower())


def _acronyms(segs, other_segs):
    """{acronym: (canonical words it stands for, spelled out in the same string)} for printed capitalised tokens that
    are the initials of a run of words in either string (UPS = Universidad Politecnica Salesiana; NAS = National
    Academy of Sciences; FATS = Faculty of Advanced Techno-Surgery)"""
    runs = {}
    for own, group in ((True, segs), (False, other_segs)):
        for sg in group:
            if sg.kind not in ("org", "other"):
                continue
            ws = [fold(t.raw) for t in sg.toks]
            for i in range(len(ws)):
                for j in range(i + 2, min(len(ws), i + 8) + 1):
                    k = "".join(w[0] for w in ws[i:j] if w)
                    if k not in runs or (own and not runs[k][1]):
                        runs[k] = ([t.w for t in sg.toks[i:j]], own)
    out = {}
    for sg in segs:
        for t in sg.toks:
            if sg.kind in ("org", "other") and 2 <= len(t.w) <= 8 and t.raw.isupper() and t.w in runs:
                out[t.w] = runs[t.w]
    return out


def _damerau1(x, y):
    if abs(len(x) - len(y)) > 1 or x == y:
        return x == y
    if len(x) == len(y):
        d = [i for i in range(len(x)) if x[i] != y[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and x[d[0]] == y[d[1]] and x[d[1]] == y[d[0]])
    if len(x) > len(y):
        x, y = y, x
    return any(y[:i] + y[i + 1:] == x for i in range(len(y)))


GENERIC = ORG | {"national", "state", "federal", "central", "general", "medicine", "science", "research",
                 "technology", "engineering", "health", "public", "private", "royal", "new", "higher", "studies",
                 "advanced", "applied", "international", "regional", "city", "republic"}


def _pair_off(ea, eb, abbr_a, abbr_b, reasons):
    """pair leftover words: a word cut short with a full stop vs a word it starts; a one-letter slip"""
    for x in list(ea.elements()):
        if FEATURES["abbreviations"] and x in abbr_a and len(x) >= 3:
            y = next((y for y in eb if eb[y] and y.startswith(x) and y != x), None)
            if y:
                ea[x] -= 1; eb[y] -= 1
                reasons.add("abbreviations")
    for y in list(eb.elements()):
        if FEATURES["abbreviations"] and y in abbr_b and len(y) >= 3 and eb[y]:
            x = next((x for x in ea if ea[x] and x.startswith(y) and x != y), None)
            if x:
                ea[x] -= 1; eb[y] -= 1
                reasons.add("abbreviations")
    if FEATURES["typo"]:
        for x in list((+ea).elements()):
            if not ea[x] or len(x) < 5 or x.isdigit():
                continue
            y = next((y for y in eb if eb[y] and len(y) >= 5 and y[0] == x[0] and _damerau1(x, y)), None)
            if y:
                ea[x] -= 1; eb[y] -= 1
                reasons.add("one-letter spelling difference")
    return +ea, +eb


def _intermediate(longer, extra, shorter):
    """the extra words fill whole organisation parts of the longer string that are neither its first (smallest unit)
    nor its last (institution) organisation part, and both strings start with the same unit: 'Division of
    Rheumatology, [Department of Internal Medicine,] Faculty of Medicine, Uludag University'"""
    orgs = [sg for sg in longer if sg.kind in ("org", "other")]
    sorgs = [sg for sg in shorter if sg.kind in ("org", "other")]
    if len(orgs) < 3 or len(sorgs) < 2:
        return False
    if collections.Counter(t.w for t in orgs[0].toks) != collections.Counter(t.w for t in sorgs[0].toks):
        return False
    left = collections.Counter(extra)
    r0, prev, removed = _rank(orgs[0]), 0, 0
    for sg in orgs[1:]:
        c = collections.Counter(t.w for t in sg.toks)
        rk = _rank(sg) or prev                  # an unranked part continues the one before ('Faculty of Commerce,
        prev = rk                               # Banking and Business Administration')
        if not c - left and r0 < rk:            # only a level above the first unit: never 'Division of Trauma' after
            left -= c                           # 'Department of Surgery' (printed order is not always smallest first)
            removed += 1
    return not left and len(orgs) - removed >= 2 and len(sorgs) >= 2


RANK = {**{w: 2 for w in ("bolumu", "anabilim", "katedra", "zaklad", "kafedra", "tanszek", "jurusan", "otdel")},
        **{w: 3 for w in ("fakultesi", "enstitusu", "yuksekokulu", "wydzial", "fakulta", "ustav", "fakultet", "intezet",
                          "fakultas", "sekolah", "xueyuan", "yanjiusuo", "gakubu", "kenkyusho")},
        **{w: 4 for w in ("universitesi", "hastanesi", "daigaku", "daehak", "daehakgyo", "daxue", "yiyuan", "egyetem",
                          "yliopisto", "politeknik", "byoin", "universitatea")},
        **{w: 1 for w in ("group", "team", "laboratory", "laboratorio", "laboratoire", "unit", "section", "division",
                          "chair", "program", "service", "lab")},
        **{w: 2 for w in ("department", "departamento", "departement", "dipartimento", "clinic", "clinica")},
        **{w: 3 for w in ("school", "faculty", "facultad", "faculdade", "faculte", "fakultat", "college", "institute",
                          "institut", "instituto", "istituto", "center", "centre", "zentrum", "ecole", "escuela")},
        **{w: 4 for w in ("university", "universidade", "universite", "universitat", "universita", "universiteit",
                          "hospital", "academy", "akademie", "academia", "ministry", "agency", "council", "company",
                          "institution",
                          "corporation", "foundation", "polytechnic", "hochschule")}}


def _rank(sg):
    """level of an organisation part from its first organisation word: 1 group / lab / division, 2 department,
    3 school / faculty / institute / centre, 4 university / hospital / academy; 0 unknown"""
    return next((RANK[t.w] for t in sg.toks if t.w in RANK), 0)


def _rank_max(sg):
    return max((RANK[t.w] for t in sg.toks if t.w in RANK), default=0)


def _unit_only(longer, shorter):
    """the shorter string is exactly the longer one's first organisation part (its smallest unit), and that unit has a
    distinctive word: 'Multiphase Chemistry Department' / '..., Max Planck Institute for Chemistry, Mainz'"""
    orgs = [sg for sg in longer if sg.kind in ("org", "other")]
    sorgs = [sg for sg in shorter if sg.kind in ("org", "other")]
    if len(sorgs) != 1 or len(orgs) < 2:
        return False
    first = collections.Counter(t.w for t in orgs[0].toks)
    return first == collections.Counter(t.w for t in sorgs[0].toks) and any(w not in GENERIC for w in first)


def _n_affs(s):
    """affiliations in one string: parts between semicolons that name an organisation"""
    return sum(1 for part in re.split(r";", _clean(s)) if {t.w for t in _tokens(part)} & ORG) or 1


def _place_set(segs):
    """{'city': {...}, 'country': {...}} named in the string's address parts (countries as ISO codes)"""
    out = {"city": set(), "country": set()}
    for sg in segs:
        if sg.kind != "address":
            continue
        ws = [t.w for t in sg.toks]
        for n in (4, 3, 2, 1):
            for i in range(len(ws) - n + 1):
                k = " ".join(ws[i:i + n])
                kinds = _places().get(k, ())
                if "country" in kinds:
                    out["country"].add(_country_code(k))
                elif "city" in kinds and "region" not in kinds and len(k) >= 4 and k not in GENERIC | TITLE:
                    out["city"].add(k)
    return out


@functools.lru_cache(maxsize=1)
def _country_codes():
    out = {}
    for r in csv.DictReader(open(os.path.join(DATA, "aff_places.tsv"), encoding="utf-8"), delimiter="\t"):
        if r["kind"] == "country":
            out.setdefault(r["name"], r["cc"])
    return out


SAME_COUNTRY = {"HK": "CN", "MO": "CN", "TW": "CN"}   # 'City University of Hong Kong, China' / '..., Hong Kong':
                                                      # printed both ways, so never a conflict (not a statement of status)


def _country_code(k):
    cc = _country_codes().get(k, k)
    return SAME_COUNTRY.get(cc, cc)


# --- family 2: institutions (NESTED / SAME_INSTITUTION / RELATED / DIFFERENT) --------------------------------------
@functools.lru_cache(maxsize=1)
def _ror_words():
    """ROR names (labels and aliases, every language; not acronyms) as canonical words in order -> ROR ids, so 'Univ. of
    Vienna' and 'University of Vienna' find one key. Names of 2+ words with an organisation word (~5 s on first
    use)"""
    out = collections.defaultdict(set)
    with gzip.open(os.path.join(DATA, "aff_ror_names.tsv.gz"), "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if "acronym" in r["types"]:
                continue
            k = tuple(t.w for t in _tokens(r["name"]))
            if FEATURES["ror_clean"] and k and (all(_places().get(w) for w in k) or (
                    len(k) == 1 and len(re.findall(r"[^\W_]+", r["name"])) > 1)):
                continue      # 'AT&T (Netherlands)' -> 'netherlands', 'Q-Pharm' -> 'pharmacy': a place or a cut name
            if len(k) >= 2 and set(k) & ORG:
                out[k].add(r["ror"])
            if k and not all(w in GENERIC or w in ORG for w in k):
                _ROR_ANY[k].add(r["ror"])
    return out


@functools.lru_cache(maxsize=1)
def _ror_any():
    """every ROR label and alias (not acronyms) as canonical words in order -> ROR ids, any length: one-word names
    ('Sanofi', 'Fermilab') and names without an organisation word ('Erasmus MC', 'Virginia Tech'); built with
    _ror_words' pass"""
    _ror_words()
    return _ROR_ANY


_ROR_ANY = collections.defaultdict(set)


@functools.lru_cache(maxsize=1)
def _ror_rel():
    """ROR id -> {'parent': {...}, 'child': {...}, 'related': {...}} (build/aff_ror.py, aff_ror_rel.tsv.gz)"""
    out = collections.defaultdict(lambda: collections.defaultdict(set))
    p = os.path.join(DATA, "aff_ror_rel.tsv.gz")
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                out[r["ror"]][r["type"]].add(r["other"])
    return out


@functools.lru_cache(maxsize=1)
def _shared_names():
    """institutions (OpenAlex ids) with a ROR name another body also has ('China Medical University': Shenyang and
    Taichung): a different city then may well be the other body"""
    oa = {r: i for r, (i, _a, _r) in _ror_inst().items()}
    return {oa.get(r, r) for ids in _ror_words().values() if len(ids) > 1 for r in ids}


@functools.lru_cache(maxsize=1)
def _oa2ror():
    """OpenAlex institution id -> ROR id"""
    return {i: r for r, (i, _a, _r) in _ror_inst().items()}


WD_DEPTH = 3   # steps up Wikidata's parent chain


@functools.lru_cache(maxsize=1)
def _wd_ties():
    """(kind) -> ROR id -> parent ROR ids, from Wikidata (build/aff_wikidata.py, aff_wd_ties.tsv.gz): 'owned' (parent
    organization, part of, owned by) and 'affiliated' (affiliation). ROR calls a hospital 'related' to a university
    whether the university owns it or not; Wikidata often says which."""
    out = {k: collections.defaultdict(set) for k in ("owned", "part", "affiliated")}
    p = os.path.join(DATA, "aff_wd_ties.tsv.gz")
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                kind = "part" if r["prop"] in ("P361", "P527") else r["kind"]   # 'part of' / 'has part': loose
                out[kind][r["child"]].add(r["parent"])                         # (campuses, alliances, systems)
    return out


@functools.lru_cache(maxsize=200_000)
def _wd_up(ror, kind="owned", depth=None):
    """every Wikidata parent of a ROR id, up to `depth` steps"""
    up, frontier = set(), {ror}
    for _ in range(depth or WD_DEPTH):
        frontier = {q for r in frontier for q in _wd_ties()[kind].get(r, ())} - up - {ror}
        if not frontier:
            break
        up |= frontier
    return frozenset(up)


@functools.lru_cache(maxsize=1)
def _mega():
    """institutions with 50+ ROR children (CNRS, INRAE, INSERM, CSIC, CAS, Max Planck, big universities' joint units):
    a string naming one and another naming one of its children are not one inside the other unless that is all the
    first names"""
    oa = {r: i for r, (i, _a, _r) in _ror_inst().items()}
    return {oa.get(r, r) for r, d in _ror_rel().items() if len(d.get("child", ())) >= 50}


@functools.lru_cache(maxsize=1)
def _inst_type():
    """OpenAlex institution id (or a ROR id OpenAlex lacks) -> type (education, healthcare, government, facility ...)"""
    out = {}
    with gzip.open(os.path.join(DATA, "aff_institutions.tsv.gz"), "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            out[r["id"]] = r["type"]
    return out


@functools.lru_cache(maxsize=1)
def _ror_inst():
    """ROR id -> (OpenAlex institution id, {ancestor ids}, {related ids}). Ancestors: OpenAlex lineage plus ROR parents
    (two levels: 'University of Science, VNU-HCM' -> 'Vietnam National University Ho Chi Minh City'); related: ROR
    'related' links (a university and its teaching hospital), as OpenAlex ids where OpenAlex has the ROR id"""
    oa = {}
    with gzip.open(os.path.join(DATA, "aff_institutions.tsv.gz"), "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["ror"]:
                oa[r["ror"]] = (r["id"], set(r["ancestors"].split()))
    rel = _ror_rel() if FEATURES["ror_relations"] else {}
    oid = lambda r: oa[r][0] if r in oa else r      # noqa: E731
    out = {}
    for r, (i, anc) in oa.items():
        anc = set(anc)
        for p in rel.get(r, {}).get("parent", ()):
            anc.add(oid(p))
            anc |= {oid(q) for q in rel.get(p, {}).get("parent", ())}
            anc |= oa.get(p, (None, set()))[1]
        out[r] = (i, anc, {oid(q) for q in rel.get(r, {}).get("related", ())})
    for r in rel:                                   # ROR ids OpenAlex lacks
        if r not in out:
            anc = {oid(p) for p in rel[r].get("parent", ())}
            out[r] = (r, anc, {oid(q) for q in rel[r].get("related", ())})
    return out


def _orgs(segs):
    return [sg for sg in segs if sg.kind in ("org", "other", "acronym")]


def _seg_rors(segs, i):
    """ROR ids named by organisation part i: its words alone, or with the next part ('Indian Institute of Technology',
    'Dharwad'); an acronym part by ROR's acronyms"""
    sg = segs[i]
    if sg.kind == "acronym" or (len(sg.toks) == 1 and sg.toks[0].raw.isupper()):
        return set(_ror_names().get(sg.toks[0].w, ())) if len(sg.toks) == 1 and len(sg.toks[0].w) >= 3 else set()
    ws = [t.w for t in sg.toks]
    if i + 1 < len(segs) and segs[i + 1].kind in ("address", "other"):
        hit = _ror_words().get(tuple(sorted(ws + [t.w for t in segs[i + 1].toks])))
        if hit:
            return set(hit)
    return set(_ror_words().get(tuple(sorted(ws)), ()))


def _seg_same(x, y, rx, ry):
    """two organisation parts name the same unit: same words (after abbreviations and one-letter slips), an acronym of
    the other's words, or one ROR id"""
    cx, cy = collections.Counter(t.w for t in x.toks), collections.Counter(t.w for t in y.toks)
    if cx == cy:
        return True
    ex, ey = _pair_off(cx - cy, cy - cx, {t.w for t in x.toks if t.abbr}, {t.w for t in y.toks if t.abbr}, set())
    if not ex and not ey:
        return True
    for p, q in ((x, y), (y, x)):
        if len(p.toks) == 1 and p.toks[0].raw.isupper() and 2 <= len(p.toks[0].w) <= 8 \
                and "".join(fold(t.raw)[0] for t in q.toks) == p.toks[0].w:
            return True
    return bool(rx & ry)


def _top(orgs, matched):
    """index of the highest-ranked organisation part (the last one on a tie: names end with the institution)"""
    return max(range(len(orgs)), key=lambda i: (_rank(orgs[i]), i)) if orgs else None


def _partial_ok(ws, i, n, unit_part, around=False):
    """a ROR name found inside a longer part counts when it has a word that is not generic ('Institute of Technology'
    never does) and the words around it are a unit before it ('Department of Radiology [Beijing Friendship Hospital]')
    or a school after it ('[Stanford University] School of Medicine'), or only generic words; never a name in the
    middle of other distinctive words ('Birla [Institute of Technology] and Science', '"G. d'Annunzio" [University of
    Chieti]')"""
    key = ws[i:i + n]
    if all(w in GENERIC for w in key):
        return False
    before, after = ws[:i], ws[i + n:]
    plain = lambda w: w in GENERIC or w in TITLE or bool(_places().get(w))   # noqa: E731
    for side in ((before,) if after or around else ()) + (after,):   # a name that ends the part may follow anything
        if any(not plain(w) for w in side) and not any(RANK.get(w, 0) in (1, 2, 3) for w in side):
            return False
    return not unit_part or n >= 2


@functools.lru_cache(maxsize=1)
def _ror_country():
    """ROR id -> ISO country code, from OpenAlex institutions ('United States' -> US); ROR ids OpenAlex lacks: none"""
    out = {}
    with gzip.open(os.path.join(DATA, "aff_institutions.tsv.gz"), "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["ror"] and r["country"]:
                cc = _country_codes().get(fold(r["country"]).strip())
                if cc:
                    out[r["ror"]] = SAME_COUNTRY.get(cc, cc)
    return out


def _acronym_place(found, keys, segs):
    """keep an acronym's ROR bodies only where the string allows them: an acronym names bodies all over the world
    ('INEGI': a Porto institute and Mexico's statistics office; 'KTH': Khyber Teaching Hospital). With a printed
    country, only bodies in it ('wrong country': dropped); with none, an acronym of one body stays an acronym hit, one of
    several becomes 'weak', which counts only where the other string names the body or prints the acronym too ('UPM'
    beside 'Universidad Politecnica de Madrid'; _resolve_weak). (16 Dec 2026, #3107: in 4,442 judged strings, 188 of
    626 acronym lookups named only bodies in another country than the one printed)"""
    countries = _place_set(segs)["country"]
    by_key = collections.defaultdict(list)
    for r, how in found.items():
        if how == "acronym":
            by_key[keys.get(r, ())].append(r)
    out = dict(found)
    for key, rs in by_key.items():
        if countries:
            keep = [r for r in rs if _ror_country().get(r) in countries]
            if not keep and len(rs) == 1 and rs[0] not in _ror_country():
                keep = rs                       # the one body, of unknown country
            weak = keep if len(keep) > 3 else []
            for r in set(rs) - set(keep):
                del out[r]
        else:
            weak = rs if len(rs) > 1 else []
        for r in weak:
            out[r] = "weak"
    return out


_HOW_RANK = {"name": 3, "acronym": 2, "ambig": 1, "weak": 0}


def _resolve_weak(ia, ib):
    """a 'weak' acronym hit (one of several bodies, no country printed) stays only where the other string has the same
    body: named, an acronym hit, or the same weak acronym; it then counts as an acronym hit"""
    for x, y in ((ia, ib), (ib, ia)):
        for i, v in list(x.items()):
            if v.how == "weak":
                if i in y:
                    x[i] = v._replace(how="acronym")
                    if y[i].how == "weak":
                        y[i] = y[i]._replace(how="acronym")
                else:
                    del x[i]


Inst = collections.namedtuple("Inst", "anc how rel key")   # ancestor ids, how found, related ids, words matched


def _insts(segs):
    """OpenAlex institutions (id -> (ancestor ids, how, related ids)) whose ROR name is printed in the string. how:
    'name' (a ROR label or alias of 1-3 bodies), 'ambig' (a name of 4+ bodies printed in a part that is not a unit:
    'Sanofi', 'AstraZeneca'; kept only for 'same institution'), 'acronym' (ROR acronyms; same). Found: runs of words
    of an organisation part (with the next part, for 'Indian Institute of Technology', 'Dharwad'), longest first and
    anywhere in the part ('Stanford University School of Medicine' -> Stanford University); a one-word ROR name only
    when it is the part's only distinctive word ('Engelhard Corp'); acronyms printed in capitals anywhere, or any
    one-word part ('Unifesp'). 'Institute of Botany'-like names of 4+ bodies count as 'name' when their parent is
    printed too. ROR ids OpenAlex lacks count as their own id."""
    found, ambiguous, keys = {}, [], {}
    runs = FEATURES["ror_runs"]
    for k, sg in enumerate(segs):
        if sg.kind not in ("org", "other", "acronym"):
            continue
        one = len(sg.toks) == 1
        if sg.kind == "acronym" or (one and sg.toks[0].raw.isupper()) or (runs and one):
            if one and len(sg.toks[0].w) >= 3:
                for r in _ror_names().get(sg.toks[0].w, ()):
                    found.setdefault(r, "acronym")
                    keys.setdefault(r, (sg.toks[0].w,))
            if not runs or sg.kind == "acronym":
                continue
        ws = [t.w for t in sg.toks]
        nxt = [t.w for t in segs[k + 1].toks] if k + 1 < len(segs) and segs[k + 1].kind in ("address", "org") else []
        hits = []
        hit = _ror_words().get(tuple(ws + nxt)) if nxt else None
        pre_free = None
        if not hit and nxt and runs and FEATURES["next_prefix"]:   # 'Technische Univ Darmstadt Germany' (Darmstadt
            for i in range(len(ws)):         # went to the address part), 'CHU Liège GIGAI3': the part's ending and
                for j in range(len(nxt) - 1, 0, -1):   # the next part's first words make a ROR name
                    if not all(_places().get(w) for w in nxt[:j]):   # only a place joins: not 'University of
                        continue                                       # Oxford', 'School of Archaeology'
                    key = tuple(ws[i:] + nxt[:j])
                    h = _ror_words().get(key) or _ror_any().get(key)
                    if h and set(ws[i:]) - GENERIC and len(h) <= 3:   # not 'CHU' + 'Liège': with generic words
                        # alone it broke 8 judged pairs to fix 1 ('Michigan State University' + 'East Lansing')
                        hits.append((h, key))
                        pre_free = [x < i for x in range(len(ws))]
                        break
                if pre_free:
                    break
        if hit:
            hits.append((hit, tuple(ws + nxt)))
        elif not runs:
            for i in range(len(ws)):       # else the longest ending of the part that is a ROR name ('Department of
                hit = _ror_words().get(tuple(ws[i:]))   # Radiology Beijing Friendship Hospital')
                if hit:
                    hits.append((hit, tuple(ws[i:])))
                    break
        else:
            free = pre_free or [True] * len(ws)
            unit_part = _rank_max(sg) in (1, 2)
            for n in range(len(ws), 0, -1):
                for i in range(len(ws) - n + 1):
                    if not all(free[i:i + n]):
                        continue
                    key = tuple(ws[i:i + n])
                    if n < len(ws) and not _partial_ok(ws, i, n, unit_part):
                        caps = [t for t in sg.toks[i + n:]]   # 'Karlsruhe Institute of Technology ITIV': a name
                        if not (FEATURES["trailing_acronym"] and i == 0 and caps   # then acronyms in capitals
                                and all(t.raw.isupper() and len(t.w) >= 2 for t in caps)):
                            continue
                    hit = _ror_words().get(key) if n >= 2 else None
                    if not hit and FEATURES["inverted_univ"] and n >= 2 and key[-1] == "university" \
                            and not set(key[:-1]) & ORG:   # 'Minnesota Univ.', 'Liege University': 'University of X'
                        hit = _ror_words().get(("university",) + key[:-1])     # when 'X University' is no ROR name
                    if not hit and (n >= 2 or (not unit_part and all(w in GENERIC or w in ORG
                                                                      for w in ws[:i] + ws[i + 1:]))):
                        hit = _ror_any().get(key)
                    if hit and not (RANK.get(key[0], 0) in (1, 2) and not any(RANK.get(w, 0) >= 3 for w in key)):
                        hits.append((hit, key))          # not 'Department of Urology': ROR lists a few bodies
                        free[i:i + n] = [False] * n      # by such names, and every hospital has one
            for t in sg.toks:
                if t.raw.isupper() and 3 <= len(t.w) <= 8 and not one:
                    for r in _ror_names().get(t.w, ()):
                        found.setdefault(r, "acronym")
                        keys.setdefault(r, (t.w,))
        for hit, key in hits:
            if len(hit) <= 3:
                for r in hit:
                    found[r] = "name"
                    keys[r] = key
            else:                      # 'Institute of Botany' names 40 bodies: keep those whose parent is printed too
                ambiguous.append((hit, key, _rank_max(sg) not in (1, 2)))
    if FEATURES["acronym_place"]:
        found = _acronym_place(found, keys, segs)
    out = {}
    for r, how in found.items():
        oid, anc, rel = _ror_inst().get(r, (r, set(), set()))
        if oid not in out or _HOW_RANK[how] > _HOW_RANK[out[oid].how]:
            out[oid] = Inst(anc, how, rel, keys.get(r, ()))
    for hit, key, not_unit in ambiguous:
        for r in hit:
            oid, anc, rel = _ror_inst().get(r, (r, set(), set()))
            if anc & set(out):
                out[oid] = Inst(anc, "name", rel, key)
            elif runs and not_unit and oid not in out:
                out[oid] = Inst(anc, "ambig", rel, key)
    return out


def _units(segs, inst_words):
    """organisation parts below the institution: not an acronym, not of institution rank (university / hospital ...),
    not words of a ROR name found in the string"""
    return [collections.Counter(t.w for t in sg.toks) for sg in segs
            if sg.kind in ("org", "other") and _rank_max(sg) < 4
            and not (FEATURES["street_units"] and any(t.w in UNIT_STREET for t in sg.toks)
                     and not any(RANK.get(t.w, 0) for t in sg.toks))   # not 'State Road Research Institute'
            and not set(t.w for t in sg.toks) <= inst_words
            and not (len(sg.toks) == 1 and sg.toks[0].raw.isupper())]


def _unit_in(u, others):
    """a unit printed in the other string: same words, or words that differ only by generic words ('Department'), a
    word cut short or a one-letter slip"""
    for o in others:
        du, do = _pair_off(u - o, o - u, set(u), set(o), set())
        if all(w in GENERIC for w in du) and all(w in GENERIC for w in do):
            return True
        if FEATURES["unit_fuzzy"]:   # one unit renamed or cut ('Neurology' / 'Neurology and Geriatrics'; 'Catalysis'
            # / 'Catalytic Chemistry'; 'Cellular and Molecular [Endocrine] Research Center')
            gen = lambda w: w in ORG or RANK.get(w, 0) > 0 or w in STOP   # noqa: E731   unit words only: 'Medicine'
            xu = {w for w in (u - o) if not gen(w)}                       # vs 'Surgery' is a difference here
            xo = {w for w in (o - u) if not gen(w)}
            core = {w for w in u if not gen(w)} & {w for w in o if not gen(w)}
            stem = lambda x, y: len(x) >= 5 and len(y) >= 5 and x[:5] == y[:5]   # noqa: E731
            xu2 = {x for x in xu if not any(stem(x, y) for y in xo)}
            xo2 = {y for y in xo if not any(stem(x, y) for x in xu)}
            first = lambda c: next((w for w in c if not gen(w)), None)   # noqa: E731   first distinctive word
            if core and (not xu2 or not xo2) and len(xu2 | xo2) <= max(1, len(core)) \
                    and (len(core) >= 2 or first(u) == first(o)):   # 'Neurology [and Geriatrics]', not
                return True                                         # '[Theoretical] Physics', '[Colorectal] Surgery'
    return False


def _inst_parts(segs):
    """organisation parts that can name the institution: any of institution rank (institute / school / university ...)
    and the last part that is more than organisation words ('Sanofi', 'Erasmus MC', 'Texas Instruments')"""
    orgs = [sg for sg in segs if sg.kind in ("org", "other") and not (len(sg.toks) == 1 and sg.toks[0].raw.isupper())]
    out = [sg for sg in orgs if _rank_max(sg) >= 3]
    last = next((sg for sg in reversed(orgs) if not all(t.w in ORG for t in sg.toks)), None)
    if last is not None and last not in out:
        out.append(last)
    return [[t.w for t in sg.toks] for sg in out]


def _same_part(sa, sb):
    """both strings print one institution part: the same words ('Imperial College'), or one inside the other with only
    a unit around it ('University of Pecs [Medical School]', '[Amsterdam Institute for Social Science Research]
    University of Amsterdam'), never with a name word added ('Wuhan University of [Science and] Technology'). The part
    needs a word that is not generic (a place counts: 'University of Saarland'), and the strings no city or country
    that differs"""
    pa, pb = _place_set(sa), _place_set(sb)
    if any(pa[k] and pb[k] and not pa[k] & pb[k] for k in ("country", "city")):
        return False
    for x in _inst_parts(sa):
        for y in _inst_parts(sb):
            short, long_ = (x, y) if len(x) <= len(y) else (y, x)
            if all(w in GENERIC for w in short):
                continue
            n = len(short)
            for i in range(len(long_) - n + 1):
                if long_[i:i + n] == short and (n == len(long_) or _partial_ok(long_, i, n, False, around=True)):
                    return True
    return False


def _printed_acronyms(segs):
    """acronyms a string prints: an acronym part ('(CyPS)'), or a capitalised word of 3-10 letters with a capital
    after its first letter ('INAMOL', 'HydroModE'); never a place"""
    out = set()
    for sg in segs:
        if sg.kind in ("address", "title"):
            continue
        for t in sg.toks:
            r = t.raw
            if (sg.kind == "acronym" or (3 <= len(r) <= 10 and r[0].isupper() and any(c.isupper() for c in r[1:])
                                         and not r.isdigit() and not (r[1].isupper() and r[2:].islower()))) \
                    and not _places().get(t.w):                 # not "L'Étoile", "D'Alembert" (apostrophe dropped)
                out.add(t.w)
    return out


_FACULTY = {"school", "faculty", "facultad", "faculdade", "faculte", "fakultat", "college", "ecole", "escuela",
            "fakultesi", "wydzial", "fakulta", "fakultet", "fakultas", "sekolah", "xueyuan", "gakubu"}
_DEPT = {"department", "departamento", "departement", "dipartimento", "division", "section", "bolumu", "anabilim",
         "katedra", "zaklad", "kafedra", "tanszek", "jurusan", "otdel"}
_NOT_DEPT = {"institute", "institut", "instituto", "istituto", "center", "centre", "zentrum", "laboratory", "program"}
UNIT_STREET = {"drive", "road", "rd", "street", "avenue", "ave", "boulevard", "blvd", "lane", "via", "strada", "rua",
          "calle", "avenida", "av", "jalan", "ro", "gil", "gasse", "strasse", "str", "weg", "platz", "heights", "campus",
          "carretera", "rodovia", "estrada", "viale", "piazza", "piazzale", "rue", "chaussee", "ul", "ulica"}
_GEN_PLACE = {"general", "national", "state", "federal", "central", "science", "research", "studies", "applied",
              "advanced"}   # words too broad to tie a department to a faculty ('Faculty of Science')


HOSPITAL = {"hospital", "universitetshospital", "universitetssygehus", "sygehus", "sjukhus", "sjukhuset",
            "universitetssjukhuset", "universitetssjukhus", "krankenhaus", "ziekenhuis", "hospitalario", "hospitalar",
            "hospitalier", "hospitaliere", "chu", "chru", "irccs"}


def _sub_run(short, long_):
    """short appears in long_ as consecutive words"""
    n = len(short)
    return any(tuple(long_[i:i + n]) == tuple(short) for i in range(len(long_) - n + 1))


def _hosp_level():
    """A university and its own hospital: one institution under rubric v4 (Nick, 16 Dec 2026), never NESTED."""
    return "SAME_INSTITUTION" if FEATURES["own_hospital"] else "RELATED"


def _has_hospital(segs):
    """an organisation part names a hospital (any language), not as '... College and Hospital'; in a part read as a
    place, only a word that is no English word ('Universitetshospital')"""
    for sg in segs:
        if sg.kind in ("org", "other", "address"):   # 'Odense Universitetshospital' parses as a place
            for i, t in enumerate(sg.toks):
                if t.w in HOSPITAL and (sg.kind != "address" or t.w != "hospital") \
                        and not (t.conn and i and RANK.get(sg.toks[i - 1].w, 0) >= 3):   # 'Medical College and Hospital'
                    return True
    return False


def _family2(sa, sb, reasons):
    """level for two strings that are not EXACT: NESTED, SAME_INSTITUTION, RELATED or DIFFERENT"""
    ca, cb = _content(sa), _content(sb)
    common = ca & cb
    inst_w = lambda segs: {t.w for sg in segs if sg.kind in ("org", "other") and _rank_max(sg) >= 3  # noqa: E731
                           for t in sg.toks}
    distinct = [w for w in common if w not in GENERIC and not _places().get(w)
                and w in inst_w(sa) and w in inst_w(sb)]
    ia, ib = _insts(sa), _insts(sb)
    if FEATURES["acronym_place"]:
        _resolve_weak(ia, ib)
    shared = set(ia) & set(ib)
    if FEATURES["ror_runs"]:   # a name ROR found on one side whose words the other prints, with a word that is neither
        for x, y, cy in ((ia, ib, cb), (ib, ia, ca)):                  # generic nor a place: one institution printed
            for i, v in list(x.items()):                             # two ways ('Birla Institute of Technology
                spans = _place_spans([Tok(w, w, False, False) for w in v.key])   # and Science, Pilani Campus')
                if v.how == "name" and len(v.key) >= 2 and all(cy[w] for w in v.key) \
                        and any(w not in GENERIC and not _places().get(w) and j not in spans
                                for j, w in enumerate(v.key)) \
                        and not any(u.how == "name" and set(v.key) < set(u.key) for u in y.values()):
                    shared.add(i)              # not when the other names a longer one: 'Federal University of Sao Paulo'
                    y.setdefault(i, v)
    named = lambda d: {i for i, v in d.items() if v.how == "name"}   # noqa: E731
    if not shared and named(ia) and named(ib):
        typ, mega = _inst_type(), _mega()
        up = lambda d: {x for v in d.values() for x in v.anc if typ.get(x) != "government"}   # noqa: E731
        anc_a, anc_b = set(ia) | up(ia), set(ib) | up(ib)
        for hi, lo, anc_lo in ((ia, ib, anc_b), (ib, ia, anc_a)):
            # one string's institution is the other's, or above it: every institution it names (CNRS / INRAE-size
            # parents only so; they hold 50+ separate bodies and a string printing one names another of its labs)
            link = set(hi) & anc_lo
            if named(hi) <= anc_lo or (link and link - mega):
                if any(typ.get(x) == "healthcare" for x in named(lo) - anc_lo - set(hi)) and \
                        any(typ.get(x) == "education" for x in named(hi)):
                    return _hosp_level(), ["a hospital and its university (OpenAlex lineage or ROR parent)"]
                if FEATURES["joint_body"]:   # 'VIB-UGent Center for Inflammation Research' / 'Ghent University': a
                    # joint body of several parents is not part of one of them (Opus, rubric v3, 16 Dec 2026)
                    oa2ror = _oa2ror()
                    par = lambda x: _ror_rel().get(oa2ror.get(x, x), {}).get("parent", set())   # noqa: E731
                    hi_ror = {oa2ror.get(i, i) for i in hi}
                    linked = [x for x in named(lo) if lo[x].anc & set(hi)]
                    # not when the other string prints two of its parents ('Georgia Institute of Technology and Emory
                    # University' / 'Coulter Department of Biomedical Engineering'; 'INRAE, Oniris, Secalim UMR')
                    if linked and all(len(par(x)) >= 2 and len(par(x) & hi_ror) < 2 for x in linked):
                        return "RELATED", ["a joint body of several parents and one of its parents (ROR)"]
                return "NESTED", ["one institution is part of the other (OpenAlex lineage or ROR parent)"]
        if FEATURES["wd_owned"] or FEATURES["wd_affiliated"]:   # Wikidata says one body is part of the other
            oa2ror, mega_r = _oa2ror(), {_oa2ror().get(m, m) for m in mega}
            kinds = [k for k, f in (("owned", "wd_owned"), ("part", "wd_part"), ("affiliated", "wd_affiliated"))
                     if FEATURES[f]]
            for hi, lo in ((ia, ib), (ib, ia)):
                hi_r = {oa2ror.get(i, i) for i in named(hi)}
                for x in named(lo) - set(hi):
                    for kind in kinds:
                        link = _wd_up(oa2ror.get(x, x), kind) & hi_r
                        if not link or not (link - mega_r or len(hi_r) == len(link)):
                            continue
                        if typ.get(x) == "healthcare" and any(typ.get(i) == "education" for i in named(hi)):
                            return _hosp_level(), [f"a hospital and its university (Wikidata, {kind})"]
                        return "NESTED", [f"one institution is part of the other (Wikidata, {kind})"]
        if anc_a & anc_b:
            # not 'a hospital and another body of its university' (16 Dec, rubric v4): 1 right, 1 wrong (a common
            # parent can be a university system: UT Southwestern / UT Health Houston)
            return "RELATED", ["different institutions with a common parent (OpenAlex or ROR)"]
        if FEATURES["hospital_named"]:   # 'Uppsala University Hospital' / 'Uppsala University': a hospital named after
            for x, y in ((ia, ib), (ib, ia)):                                   # the university (OpenAlex lacks the tie)
                for i in named(x):
                    for j in named(y):
                        if typ.get(i) == "healthcare" and typ.get(j) == "education" and len(y[j].key) >= 2 \
                                and _sub_run(y[j].key, x[i].key):
                            return _hosp_level(), ["a hospital named after the university"]
        rel_a = set().union(*(v.rel for v in ia.values()))
        rel_b = set().union(*(v.rel for v in ib.values()))
        if rel_a & anc_b or rel_b & anc_a:
            if FEATURES["hospital_named_rel"]:   # 'Turku University Hospital' / 'University of Turku': the university's
                # words in another order, and ROR lists the two as related ('University of Washington Medical Center' /
                # 'Washington University' share the words but no ROR tie)
                for x, y, rx in ((ia, ib, rel_a), (ib, ia, rel_b)):
                    for i in named(x):
                        for j in named(y):
                            if typ.get(i) == "healthcare" and typ.get(j) == "education" and j in rx \
                                    and len(y[j].key) >= 2 and set(y[j].key) <= set(x[i].key):
                                return _hosp_level(), ["a hospital named after the university (ROR related)"]
            if FEATURES["hospital_ror_related"]:   # ROR lists a university hospital as 'related' to its university
                for x, y, rx in ((ia, ib, rel_a), (ib, ia, rel_b)):
                    if any(typ.get(i) == "healthcare" for i in named(x)) and \
                            any(typ.get(j) == "education" and j in rx for j in named(y)):
                        return "SAME_INSTITUTION", ["a hospital and its university (ROR related)"]
            return "RELATED", ["different institutions related in ROR"]
        return "DIFFERENT", ["different institutions in ROR"]
    if not (shared or distinct):
        if FEATURES["same_part"] and _same_part(sa, sb):
            distinct = ["(one institution part)"]
        else:
            return "DIFFERENT", ["no organisation in common"]
    leaves = lambda d: {i for i in named(d) if not any(i in v.anc for v in d.values())}   # noqa: E731
    if shared:
        la, lb = leaves(ia) - shared, leaves(ib) - shared
        tied = lambda x, y, d: any(j in d[i].anc or j in d[i].rel for i in x for j in y)   # noqa: E731
        if la and lb and (tied(la, lb, ia) or tied(lb, la, ib)):     # 'Amsterdam UMC' / 'VUmc': ROR ties them
            la = lb = set()
        typ = _inst_type()
        hosp = lambda s_: any(typ.get(x) == "healthcare" for x in s_)   # noqa: E731
        uni = any(typ.get(x) == "education" for x in shared)
        if la and lb and (not uni or (hosp(la) and hosp(lb))):   # a university's institutes are its units; two of its
            # hospitals, or 'Institute of Botany, CAS' / 'Institute of Zoology, CAS', are different bodies
            if FEATURES["own_hospital"] and uni:
                return "SAME_INSTITUTION", ["two hospitals of one university (OpenAlex)"]
            if FEATURES["hospital_sites"] and hosp(shared) and hosp(la) and hosp(lb):   # 'Copenhagen University
                # Hospital, Rigshospitalet' / '... (Hvidovre Hospital)': two sites of one hospital body
                return "SAME_INSTITUTION", ["two hospitals of one hospital body (OpenAlex)"]
            return "RELATED", ["different institutions under one parent in OpenAlex"]
    why = "one institution in ROR" if shared else "institution words in common"
    iw = set(distinct) | {w for sg in sa + sb if _rank_max(sg) >= 4 for t in sg.toks for w in [t.w]}
    iw |= {w for d in (ia, ib) for i in shared if i in d for w in d[i].key}   # the institution's name as either
                                                                            # string prints it ('Unifesp', 'Suomen
                                                                            # ymparistokeskus') is not a unit
    xa = [u for u in _units(sa, iw) if not _unit_in(u, _units(sb, iw))]
    xb = [u for u in _units(sb, iw) if not _unit_in(u, _units(sa, iw))]
    if FEATURES["hospital_unit"] and "one string lists more affiliations (;)" not in reasons:
        # Nick, 16 Dec 2026: a hospital is never NESTED in a university, even when the string prints it under one
        # ('Second Affiliated Hospital, Zhejiang University' / 'School of Public Health, Zhejiang University'). Not
        # when a string adds the hospital as another affiliation after ';' (the pair is compared on what they share),
        # nor when a unit of the other string is printed beside the hospital too (the hospital is where it sits:
        # 'State Key Laboratory of Reproductive Medicine, [Women's Hospital of] Nanjing Medical University')
        ha, hb = _has_hospital(sa), _has_hospital(sb)
        uni_ = any(_inst_type().get(x) == "education" for x in shared)   # the body in common: a university in ROR
        if ha != hb and uni_:
            ua, ub = _units(sa, set()), _units(sb, set())
            if not any(_unit_in(u, ub) for u in ua):   # no unit printed in both
                return _hosp_level(), ["a hospital and its university (hospital printed in one string only)"]
    if xa and xb and FEATURES["unit_acronym"]:
        common = _printed_acronyms(sa) & _printed_acronyms(sb)
        common -= {w for d in (ia, ib) for i in shared if i in d for w in d[i].key}   # not the institution's own
        common -= {w for d in (ia, ib) for v in d.values() if v.how in ("acronym", "weak") for w in v.key}
        common -= iw                                    # a word of the institution's name ('MGM Institute of ...')
        sh_ror = {_oa2ror().get(i, i) for i in shared}
        common = {w for w in common if not set(_ror_names().get(w, ())) & sh_ror}   # 'ULg': the university's own
        if common:
            return "NESTED", [f"{why}; one unit acronym in both ({', '.join(sorted(common))})"]
    if xa and xb and FEATURES["unit_in_faculty"]:   # 'Department of Environmental Engineering' / 'Faculty of
        # Engineering': the department belongs to the faculty its subject names (one stem in common)
        rk = lambda u: max((RANK.get(w, 0) for w in u), default=0)   # noqa: E731
        dist = lambda u: {w[:5] for w in u if not (w in ORG or RANK.get(w, 0) or w in STOP or w in _GEN_PLACE)}  # noqa: E731
        for hi_, lo_ in ((xa, xb), (xb, xa)):
            if all(set(u) & _FACULTY for u in hi_) and all(set(u) & _DEPT and not set(u) & _NOT_DEPT for u in lo_) \
                    and all(any(dist(h) & dist(l) for h in hi_) for l in lo_):
                return "NESTED", [f"{why}; a unit inside the other's faculty or school (subject in common)"]
    if xa and xb:
        return "SAME_INSTITUTION", [f"{why}; units differ"]
    if xa or xb:
        return "NESTED", [f"{why}; one string adds units"]
    return "NESTED", [f"{why}; no unit differs (name printed differently)"]


def compare_aff(a, b):
    """AffResult(level, lr, reasons, lr_inst) for two printed affiliation strings; the strings are the only input."""
    lv, reasons = _level(a, b)
    return AffResult(lv, level_lr(lv), reasons, level_lr(lv, kind="inst"))


def _level(a, b):
    if (a or "").strip() == (b or "").strip() and (a or "").strip():
        return "EXACT", ["identical"]
    if _key1911(a) and _key1911(a) == _key1911(b):
        return "EXACT", ["case, accents, punctuation or spacing (#1911 key)"]
    sa, sb = parse(a), parse(b)
    if FEATURES["several"] and _n_affs(a) != _n_affs(b):
        return _family2(sa, sb, {"one string lists more affiliations (;)"})
    ca, cb = _content(sa), _content(sb)
    if not ca or not cb:
        return "NO_ORG", ["no organisation named in " + ("either string" if not ca and not cb
                                                          else "the first string" if not ca else "the second string")]
    reasons = set()
    if FEATURES["acronym"]:
        for c, segs, other in ((ca, sa, sb), (cb, sb, sa)):
            oc = ca if c is cb else cb
            for w, (run, own) in _acronyms(segs, other).items():
                if oc[w] >= c[w] or not +(c - collections.Counter({w: c[w]})):
                    continue                     # the other string prints it too, or it is all this string has
                c[w] = 0
                if not own:                      # NAS here, National Academy of Sciences there
                    c.update(run)
                reasons.add("acronym added or dropped")
        ca, cb = +ca, +cb
    ea, eb = ca - cb, cb - ca
    abbr_a = {t.w for sg in sa for t in sg.toks if t.abbr}
    abbr_b = {t.w for sg in sb for t in sg.toks if t.abbr}
    ea, eb = _pair_off(ea, eb, abbr_a, abbr_b, reasons)
    addr_a = collections.Counter(t.w for sg in sa if sg.kind == "address" for t in sg.toks)
    addr_b = collections.Counter(t.w for sg in sb if sg.kind == "address" for t in sg.toks)
    if FEATURES["address"]:   # 'Silesian University in Opava' / 'Silesian University, Opava': a place in the name once
        for e, other_addr in ((ea, addr_b), (eb, addr_a)):
            for w in list(e):
                if other_addr[w] and _places().get(w):
                    e[w] = 0
                    reasons.add("address added, dropped or changed")
        ea, eb = +ea, +eb
    if FEATURES["levels"] and bool(ea) != bool(eb):
        if _intermediate(sb if eb else sa, eb or ea, sa if eb else sb):
            reasons.add("intermediate level added or dropped")
            ea, eb = collections.Counter(), collections.Counter()
    if FEATURES["unit_word"] and bool(ea) != bool(eb) and sum((ea or eb).values()) == 1 \
            and next(iter(ea or eb)) in ("department", "division", "section", "unit"):
        reasons.add("unit word added or dropped ('Department')")    # 'Electrical and Computer Engineering (Department)'
        ea, eb = collections.Counter(), collections.Counter()
    if FEATURES["unit_only"] and bool(ea) != bool(eb) and _unit_only(sb if eb else sa, sa if eb else sb):
        reasons.add("parent institution added or dropped")
        ea, eb = collections.Counter(), collections.Counter()
    common = ca & cb
    if not (ea or eb) and FEATURES["place_conflict"]:
        pa, pb = _place_set(sa), _place_set(sb)
        for kind in ("country", "city"):
            if pa[kind] and pb[kind] and not pa[kind] & pb[kind]:
                where = f"{', '.join(sorted(pa[kind]))} / {', '.join(sorted(pb[kind]))}"
                if kind == "city" and FEATURES["one_site"]:   # one institution ROR names without doubt, another
                    ia, ib = _insts(sa), _insts(sb)          # city: a site of it ('University of Turin, Candiolo')
                    na = {i for i, v in ia.items() if v.how == "name"}
                    if na and na == {i for i, v in ib.items() if v.how == "name"} \
                            and not any(i in _shared_names() for i in na) \
                            and not any(len(_ror_words().get(v.key[x:y], ())) > 1 for v in ia.values()
                                        if v.how == "name" for x in range(len(v.key))
                                        for y in range(x + 2, len(v.key) + 1)):   # '... Hospital of China Medical
                        # University': ROR has two China Medical Universities, so Taichung may be the other one
                        return "SAME_INSTITUTION", [f"one institution in ROR, another city ({where})"]
                return "DIFFERENT", [f"look-alike name, different {kind} ({where})"]
    if ea or eb or not any(w not in GENERIC for w in common):
        return _family2(sa, sb, reasons)
    if addr_a != addr_b:
        reasons.add("address added, dropped or changed")
    if sorted(t.w for sg in sa if sg.kind == "acronym" for t in sg.toks) != \
            sorted(t.w for sg in sb if sg.kind == "acronym" for t in sg.toks):
        reasons.add("acronym added or dropped")
    if any(sg.kind == "title" for sg in sa + sb):
        reasons.add("person title or role")
    if [t.w for sg in sa if sg.kind == "org" for t in sg.toks] != [t.w for sg in sb if sg.kind == "org" for t in sg.toks] \
            and not reasons - {"address added, dropped or changed"}:
        reasons.add("word order, stop words or abbreviations")
    return "EXACT", sorted(reasons) or ["word order, stop words or abbreviations"]


@functools.lru_cache(maxsize=1)
def _lr_table():
    p = os.path.join(DATA, "aff_level_lr.csv")
    if not os.path.exists(p):
        return {}
    t = {}
    for r in csv.DictReader(open(p, encoding="utf-8")):
        t[(r["group"], r["level"], "aff")] = float(r["fit_lr"])
        if r.get("fit_lr_inst"):
            t[(r["group"], r["level"], "inst")] = float(r["fit_lr_inst"])
    return t


def level_lr(level, pool="O", kind="aff"):
    """likelihood ratio of a level, measured on #3107's Opus-labelled pairs (data/aff_level_lr.csv,
    build/calibrate_aff.py). kind 'aff': P(level | same affiliation) / P(level | not the same affiliation); 'inst':
    P(level | same institution) / P(level | not the same institution), where same institution = judged SAME, NESTED or
    SAME_INSTITUTION. pool 'O': two strings printed with one ORCID iD (one person's seats: the AER / MatchAuthors use;
    the default); 'C': co-authors on one work. None before calibration."""
    return _lr_table().get((pool, level, kind))
