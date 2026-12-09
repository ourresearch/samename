"""samename.compare_aff on hand cases and pairs Opus judged in oxjob #3107 (draws D1-D4, rubric v1;
~/ox/oxdata/same-affiliation-master-function/judge/). Expected level, or a set of acceptable levels."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from samename import compare_aff  # noqa: E402
from samename.aff import _key1911  # noqa: E402

NOT_SAME = {"NOT_EXACT"}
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
    ("University of California, Los Angeles", "University of California", NOT_SAME),                      # campus
    ("University of Bath", "University of Bristol", NOT_SAME),
    ("Department of Physics, University of Bath", "Department of Physics, University of Bristol, Bath", NOT_SAME),
    ("University for Development Studies", "Department of Sociology, University for Development Studies", NOT_SAME),
    ("Department of Chemistry, College of Sciences, Shiraz University, Shiraz, Iran", "Department of Chemistry, "
     "Isfahan, Iran", NOT_SAME),                                                                           # D1
    ("Research Institute of Organic Agriculture", "Research Institute for Organic Agriculture (FiBL), Department of "
     "Socioeconomic Sciences, Ackerstrasse 113 CH-5070 Frick, Switzerland", NOT_SAME),                     # D1 NESTED
    ("Department of Surgery, Division of Trauma, Burns, and Surgical Critical Care, University of California Irvine, "
     "Orange, California", "Department of Surgery, University of California, Irvine, 101 The City Drive South, Orange, "
     "CA 92868, United States", NOT_SAME),                                                                 # D4 NESTED
    ("Institute of Crop Science and Resource Conservation, Dpt. of Agro-Ecology and Organic Farming, University of "
     "Bonn, Auf dem Hügel 6, 53121, Bonn, Germany", "Institute of Crop Science and Resource Conservation, University "
     "of Bonn, 53115 Bonn, Germany", NOT_SAME),                                                            # D4 NESTED
    ("Graduate School of Engineering, Nagoya University, Nagoya 464-8603, Japan", "Graduate School of Engineering",
     NOT_SAME),                                                                                            # D1
    ("Warszawa 2017, s", "t. 120, 2008, s. 141 i n", "NO_ORG"),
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
    assert r.level == "EXACT" and r.reasons and (r.lr is None or r.lr > 1)
