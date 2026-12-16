"""samename.compare_aff on hand cases and pairs Opus judged in oxjob #3107 (draws D1-D11, rubrics v1 and v2;
~/ox/oxdata/same-affiliation-master-function/judge/). Expected level, or a set of acceptable levels."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import compare_aff  # noqa: E402
from samename.aff import _key1911  # noqa: E402

CASES = [
    # rendering: judged SAME
    ("Dept. of Physics, Univ. of Vienna, Austria", "Department of Physics, University of Vienna", "EXACT"),
    ("Department of Radiology and Radiological Sciences, Vanderbilt University, Nashville, TN, USA",
     "Department of Radiology and Radiological Sciences Vanderbilt University  Nashville TN USA", "EXACT"),   # #1911
    ("Institute of Deep-sea Science and Engineering, Chinese Academy of Sciences, Sanya 572000, China",
     "Institute of Deep Sea Science and Engineering Chinese Academy of Sciences Sanya China", "EXACT"),
    ("Universidad Politécnica Salesiana", "Universidad Politécnica Salesiana, UPS", "EXACT"),               # acronym
    ("Faculty of Management and Economics, Gdansk University of Technology, ul. Gabriela Narutowicza 11/12, 80-233 "
     "Gdansk, Poland", "Faculty of Management and Economics, Gdańsk University of Technology, ul. Narutowicza 11/12, "
     "80 233 Gdańsk, Poland", "EXACT"),                                                                    # street
    ("Kamianets-Podіlskyi Ivan Ohiienko National University, Kamianets-Podіlskyi, Ukraine",               # Cyrillic і
     "Kamianets-Podilsky Ivan Ohienko National University, Kamianets-Podilsky, Ukraine", "EXACT"),
    ("Division of Rheumatology, Department of Internal Medicine, Faculty of Medicine, Uludag University, Bursa, Turkey",
     "Division of Rheumatology, Faculty of Medicine, Uludag University, Bursa, Turkey", "EXACT"),      # D1: level dropped
    ("Institute of Physics, Silesian University in Opava", "Institute of Physics, Silesian University, Opava, "
     "Czech Republic", "EXACT"),                                                                           # D1
    ("Institute of Geology and Geochemistry of Combustible Minerals of NAS of Ukraine",
     "Institute of Geology and Geochemistry of Combustible Minerals of the National Academy of Sciences of Ukraine, "
     "Lviv", "EXACT"),                                                                                     # D1: NAS
    ("Department of Basic Medical Sciences, Western University of Health Sciences, 309 E. Second St, Pomona, CA 91766, "
     "USA", "Department of Basic Medical Sciences, Western University of Health Sciences, 309 E. Second St, Pomona, CA "
     "91766, USA. Electronic address: someone@example.edu", "EXACT"),                                      # D1: e-mail
    ("Instituto Aggeu Magalhães/Fiocruz,  Brazil", "Instituto Aggue Magalhães – FIOCRUZ,  Brazil", "EXACT"),  # D1: slip
    ("Institute for Materials Applications in Mechanical Engineering (IWM), RWTH Aachen University, 52062, Aachen, "
     "Germany", "Institute for Materials Applications in Mechanical Engineering, RWTH Aachen University, 52062 Aachen, "
     "Germany", "EXACT"),                                                                                  # (IWM)
    ("Department of Accounting, Faculty of Economics and Business, Padjadjaran University, Indonesia",
     "Department of Accounting, Faculty of Economics and Business, Universitas Padjadjaran, Bandung 45363, Indonesia",
     "EXACT"),                                                                                             # D4
    ("Electrical and Computer Engineering Department, Northeastern University, Boston, MA, USA",
     "Electrical and Computer Engineering, Northeastern University, Boston, Massachusetts, USA", "EXACT"),  # D4
    ("Department of Radiation and Cellular Oncology, University of Chicago, Chicago, IL 60637, United States",
     "Department of Radiation and Cellular Oncology, https://ror.org/024mw5h28University of Chicago, Chicago, IL, USA",
     "EXACT"),                                                                                             # D4
    # judged not the same: must not be EXACT
    ("University of California, Los Angeles", "University of California", "NESTED"),                      # campus
    ("University of Bath", "University of Bristol", "DIFFERENT"),
    ("Department of Physics, University of Bath", "Department of Physics, University of Bristol, Bath", "DIFFERENT"),
    ("University for Development Studies", "Department of Sociology, University for Development Studies", "NESTED"),
    ("Department of Chemistry, College of Sciences, Shiraz University, Shiraz, Iran", "Department of Chemistry, "
     "Isfahan, Iran", "DIFFERENT"),                                                                           # D1
    ("Research Institute of Organic Agriculture", "Research Institute for Organic Agriculture (FiBL), Department of "
     "Socioeconomic Sciences, Ackerstrasse 113 CH-5070 Frick, Switzerland", "NESTED"),                     # D1 NESTED
    ("Department of Surgery, Division of Trauma, Burns, and Surgical Critical Care, University of California Irvine, "
     "Orange, California", "Department of Surgery, University of California, Irvine, 101 The City Drive South, Orange, "
     "CA 92868, United States", "NESTED"),                                                                 # D4 NESTED
    ("Institute of Crop Science and Resource Conservation, Dpt. of Agro-Ecology and Organic Farming, University of "
     "Bonn, Auf dem Hügel 6, 53121, Bonn, Germany", "Institute of Crop Science and Resource Conservation, University "
     "of Bonn, 53115 Bonn, Germany", "NESTED"),                                                            # D4 NESTED
    ("Graduate School of Engineering, Nagoya University, Nagoya 464-8603, Japan", "Graduate School of Engineering",
     "NESTED"),                                                                                            # D1
    # family 2 (institutions)
    ("Department of Physics, University of Vienna, Austria", "Department of Sociology, University of Vienna",
     "SAME_INSTITUTION"),
    ("Michael Smith Laboratories, University of British Columbia, Vancouver, BC V6T 1Z4, Canada",
     "School of Biomedical Engineering, University of British Columbia, Vancouver, Canada", "SAME_INSTITUTION"),  # D9
    ("Department of Biomedical Engineering, Duke University, 101 Science Drive, Durham, North Carolina, 27708-0187, "
     "UNITED STATES", "Duke University, Durham, NC, United States of America", "NESTED"),                 # D1
    ("Department of Sociology, The Ohio State University, Columbus, Ohio, USA", "The Ohio State University, 241 "
     "Townshend Hall, 1885 Neil Ave., Columbus, OH, 43210, USA", "NESTED"),                                # D5
    ("Institute of Botany, Chinese Academy of Sciences, Beijing", "Institute of Zoology, Chinese Academy of Sciences, "
     "Beijing", "RELATED"),
    ("University of California, Berkeley", "University of California, Los Angeles", "RELATED"),
    ("Institute of Botany, Chinese Academy of Sciences", "Chinese Academy of Sciences", "NESTED"),
    ("China Medical University, Shenyang, China", "China Medical University, Taichung, Taiwan", "DIFFERENT"),
    ("Hunan Normal University", "Hunan University of Arts and Science", "DIFFERENT"),                    # D2
    ("Nara Institute of Science and Technology, Japan", "Nara Sangyo University, Japan", "DIFFERENT"),    # D2
    ("Warszawa 2017, s", "t. 120, 2008, s. 141 i n", "NO_ORG"),
    # 15 Dec (#3107): DIFFERENT's misses (judged one institution)
    ("Department of Otolaryngology-Head & Neck Surgery, Stanford University School of Medicine, Stanford, California, U.S.A",
     "Department of Otolaryngology–Head and Neck Surgery, Division of Laryngology Stanford University School of Medicine Stanford California USA", {"NESTED", "SAME_INSTITUTION"}),
    ("Biomolecular Medicine, Department of Surgery and Cancer, Imperial College, London, UK",
     "Department of Epidemiology and Biostatistics, Imperial College, St Mary's Campus, Norfolk Place, London, UK", "SAME_INSTITUTION"),
    ("Immunology & Inflammation Research, Sanofi, Cambridge, USA", "Large Molecules Research, Sanofi, Cambridge, USA", "SAME_INSTITUTION"),
    ("Unifesp,  Brasil", "Universidade Federal de Sao Paulo, Campus Baixada Santista, Departamento de Politicas Publicas e Saude Coletiva . Santos, Brasil", "NESTED"),
    ("Suomen ympäristökeskus", "Finnish Environment Institute, Joensuu, Finland", {"EXACT", "NESTED"}),
    ("Ankara Şehir Hastanesi", "Department of Anesthesia and Reanimation , Ankara City Hospital , Ankara , Turkey", "NESTED"),
    ("Department of Oncology, University of Turin, Strada Provinciale 142, 10060 Candiolo, Italy",
     "Department of Oncology, University of Turin, Regione Gonzole 10, 10143 Orbassano, Italy", "SAME_INSTITUTION"),
    ("Biology Department, Woods Hole Oceanographic Institution, Woods Hole, MA 02543, USA",
     "Marine Mammal Center, Woods Hole Oceanographic Institution 4 , Woods Hole, MA 02543 , USA", "SAME_INSTITUTION"),
    ("ENGELHARD CORPORATION", "Engelhard Corp", "EXACT"),
    # ... and the look-alikes they must not join
    ("Department of Electrical Engineering, University of Sao Paulo, Sao Paulo, Brazil",
     "Department of Marine Sciences, Federal University of Sao Paulo, Santos, Brazil", "DIFFERENT"),
    ("Wuhan University of Technology, Wuhan, China", "Wuhan University of Science and Technology, Wuhan, China", "DIFFERENT"),
    ("Department of Neurosurgery, The Fourth Affiliated Hospital of China Medical University, Shenyang, China",
     "Department of Neurosurgery, The Fourth Affiliated Hospital of China Medical University, Taichung City, China", "DIFFERENT"),
    ("Department of Urology, Jönköping County Council, Jönköping, Sweden",
     "Department of Urology, Sahlgrenska Academy, University of Göteborg, Göteborg, Sweden", "DIFFERENT"),
    # an acronym names bodies all over the world: only those in the printed country, else only one the other string
    # names (16 Dec 2026)
    ("INEGI, Faculdade de Engenharia, Universidade do Porto, Porto, Portugal",
     "Instituto Nacional de Estadística y Geografía, Aguascalientes, Mexico", "DIFFERENT"),
    ("KTH, Stockholm, Sweden", "Khyber Teaching Hospital, Peshawar, Pakistan", "DIFFERENT"),
    ("Centre d'Immunophénomique (CIPHE), Marseille, France",
     "Chartered Institute of Plumbing and Heating Engineering, Hornchurch, UK", "DIFFERENT"),
    ("UPM, Kuala Lumpur, Malaysia", "Universidad Politecnica de Madrid, Madrid, Spain", "DIFFERENT"),
    ("UPM, Madrid", "Universidad Politecnica de Madrid, Madrid, Spain", {"EXACT", "NESTED"}),
    ("UPM, Serdang, Malaysia", "Universiti Putra Malaysia, Serdang, Selangor, Malaysia", {"EXACT", "NESTED"}),
    ("Coordenação em Biodiversidade INPA Manaus Brazil", "Instituto Nacional de Pesquisas da Amazônia, Brazil", "NESTED"),
    # a hospital is never NESTED in a university, even printed under it (Nick, 16 Dec 2026), but a university's own
    # hospital is part of it: SAME_INSTITUTION (Nick, 16 Dec 2026, rubric v4); a joint body of several parents is not
    # part of one of them
    ("College of Computer Science and Technology, Zhejiang University, China",
     "Eye Center of the Second Affiliated Hospital, School of Medicine, Zhejiang University, Hangzhou, Zhejiang, China", "SAME_INSTITUTION"),
    ("International Center for Aging and Cancer, Hainan Academy of Medical Sciences, Hainan Medical University, Haikou, 571199 China",
     "The First Affiliated Hospital, Hainan Medical University, Haikou, 570102, PR China", "SAME_INSTITUTION"),
    ("CIMT - Centre for Innovative Medical Technology, Odense University Hospital, Kloevervaenget 8, DK-5000, Odense, Denmark",
     "Centre for Innovative Medical Technology, Odense Universitetshospital, Odense, Denmark", {"EXACT", "NESTED"}),
    ("Department of Biomedical Molecular Biology, Ghent University, Ghent, Belgium",
     "VIB-UGent Center for Inflammation Research, Ghent, Belgium", "RELATED"),
    ("Georgia Institute of Technology and Emory University, Atlanta, United States",
     "Wallace H Coulter Department of Biomedical Engineering, Atlanta, United States", "NESTED"),
    # one unit printed two ways (16 Dec 2026): a translation, an acronym in both, a renamed or cut name, a street part
    ("Department of Life Sciences, University of Siena, Siena, Italy",
     "Dipartimento di Scienze della Vita, Università di Siena, Via Aldo Moro 2, 53100 Siena, Italy", "EXACT"),
    ("Department of Chemistry, Federal University of Espírito Santo, 29075-910, Vitória, ES, Brazil",
     "Departamento de Química, Universidade Federal do Espírito Santo, 29075-910 Vitória-ES, Brazil", "EXACT"),
    ("Group of Catalysis and Separation Processes (CyPS), Department of Chemical Engineering and Materials, Universidad Complutense of Madrid, 28040, Madrid",
     "Grupo de Catálisis y Procesos de Separación (CyPS), Departamento de Ingeniería Química y de Materiales, Universidad Complutense de Madrid, 28040 Madrid",
     {"EXACT", "NESTED"}),
    ("Department of Neurology, Gifu University Graduate School of Medicine, Gifu, Japan",
     "Department of Neurology and Geriatrics, Gifu University Graduate School of Medicine, Gifu, Japan", {"EXACT", "NESTED"}),
    ("Institute of Physics, Jagiellonian University, Kraków, Poland",
     "Institute of Theoretical Physics, Jagiellonian University, Kraków, Poland", "SAME_INSTITUTION"),
    ("Division of Cardiovascular Medicine, Saitama Medical Center, Jichi Medical University, Saitama, Japan",
     "Division of Cardiovascular Surgery, Saitama Medical Center, Jichi Medical University, Saitama, Japan", "SAME_INSTITUTION"),
    ("Department of Plant Sciences, College of Agriculture and Bioresources, 51 Campus Drive, University of Saskatchewan, Saskatoon, Canada",
     "Department of Plant Sciences, College of Agriculture and Bioresources, Campus Drive, University of Saskatchewan, Saskatoon, Canada",
     {"EXACT", "NESTED"}),
    ("Swiss Tropical Institute, Basel, Switzerland", "Swiss Tropical Institute, P.O. Box, CH-4002, Basel, Switzerland", "EXACT"),
    # a ROR name that shrinks to a place ('AT&T (Netherlands)') ties nothing
    ("Delft University of Technology, Delft, The Netherlands",
     "Department of Software Science, Radboud University, Nijmegen, The Netherlands", "DIFFERENT"),
    ("Department of Medical Sciences, Uppsala University Hospital, Uppsala, Sweden",
     "Department of Statistics, Uppsala University, Uppsala, Sweden", "SAME_INSTITUTION"),
    ("Dept of Vascular Surgery, Turku Univ Hosp, Turku, Finland", "Dept of Biostatistics, Univ of Turku, Turku, Finland",
     "SAME_INSTITUTION"),   # known miss: 'Universitätsklinikum Erlangen' / 'University of Erlangen-Nuremberg' (RELATED)
    # known miss: two sites of Copenhagen University Hospital (Rigshospitalet / Hvidovre) say RELATED
    # same-person seat pairs of the AER frame f1 that read as DIFFERENT (16 Dec 2026): German inflection, a city in
    # the next part, an inverted name, a name then an acronym
    ("Chirurgische Klinik und Poliklinik, Technische Universität München, Klinikum rechts der Isar, Ismaninger Straße 22, 81675, München, Deutschland",
     "Chir. Klinik d. Technischen Universität München, Ismaningerstr. 22, D-8000, München 80, Deutschland", {"EXACT", "NESTED", "SAME_INSTITUTION"}),
    ("Ecological Networks Research Group, Dept of Biology, Technische Univ Darmstadt Germany", "Technical University of Darmstadt", "NESTED"),
    ("School of Physics & Astronomy, University of Minnesota, Minneapolis, MN 55455, USA", "Dept. Phys., Minnesota Univ., Minneapolis, MN, USA",
     {"EXACT", "NESTED"}),
    ("Karlsruhe Institute of Technology ITIV, Engesserstrasse. 5, Karlsruhe, Germany",
     "Institute for Information Processing Technologies (ITIV), Karlsruhe Institute of Technology (KIT), Karlsruhe, Germany",
     {"EXACT", "NESTED", "SAME_INSTITUTION"}),
    # a university system's members stay RELATED
    ("Division of Cardiology, Department of Medicine, University of Texas Southwestern Medical Center, Dallas, TX",
     "Department of Internal Medicine, The University of Texas Health Science Center at Houston, Houston, TX", "RELATED"),
]


def test_cases():
    bad = []
    for a, b, want in CASES:
        for x, y in ((a, b), (b, a)):
            got = compare_aff(x, y).level
            if got not in (want if isinstance(want, set) else {want}):
                bad.append((x[:60], y[:60], got, want))
    assert not bad, bad


def test_identical_and_1911_key_are_exact():
    assert compare_aff("Fermilab", "Fermilab").reasons == ["identical"]
    a, b = "School of Pharmacy, University of Camerino, Via Sant’Agostino 1", "School of Pharmacy, University of " \
                                                                             "Camerino, Via Sant'Agostino 1"
    assert _key1911(a) == _key1911(b) and compare_aff(a, b).level == "EXACT"


def test_result_shape():
    r = compare_aff("Dept. of Physics, Univ. of Vienna", "Department of Physics, University of Vienna, Austria")
    assert r.level == "EXACT" and r.reasons and (r.lr is None or r.lr > 1) and (r.lr_inst is None or r.lr_inst > 1)
