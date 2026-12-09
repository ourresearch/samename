"""Place names for compare_aff (oxjob #3107): words that, standing alone in an affiliation, are address, not
organisation (cities, regions, countries), so that an added or dropped "Gdansk, Poland" keeps two strings EXACT.

Source: ROR (Research Organization Registry, CC0), every active organisation's GeoNames location (city, region,
country), read from OpenAlex's copy `openalex.institutions.ror` (desk: ~/ox/scripts/dbx.py, ~$0.05). Plus printed
country and region forms ROR doesn't spell (USA, P.R. China, UK, Korea ...) and US / Canadian / Australian state codes:
hand list below (ISO 3166-1, USPS, Canada Post, Australia Post).
  python3 build/aff_places.py  -> samename/data/aff_places.tsv (kind, folded name, country code, ROR organisations)
"""
import collections, csv, os, re, sys

sys.path.insert(0, os.path.expanduser("~/ox/scripts"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from samename.text import fold  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../samename/data/aff_places.tsv")
SQL = """
SELECT l.geonames_details.name AS city, l.geonames_details.country_code AS cc, l.geonames_details.country_name AS country,
       l.geonames_details.country_subdivision_name AS region, COUNT(*) AS n
FROM openalex.institutions.ror LATERAL VIEW EXPLODE(locations) x AS l
WHERE status = 'active' GROUP BY 1, 2, 3, 4"""

COUNTRY_FORMS = {   # printed forms beyond GeoNames' English name
    "US": ["usa", "u s a", "us", "u s", "united states of america", "america"],
    "GB": ["uk", "u k", "england", "scotland", "wales", "northern ireland", "great britain", "britain"],
    "CN": ["pr china", "p r china", "peoples republic of china", "people s republic of china", "prc", "p r c",
           "china pr", "mainland china"],
    "KR": ["korea", "south korea", "republic of korea", "rep of korea", "korea republic of", "korea south", "r o korea"],
    "KP": ["north korea", "dpr korea"], "TW": ["taiwan roc", "republic of china", "roc"], "RU": ["russian federation"],
    "IR": ["iran", "islamic republic of iran"], "VN": ["viet nam"], "CZ": ["czech republic", "czechia"],
    "NL": ["the netherlands", "holland"], "DE": ["deutschland", "germany"], "ES": ["espana"], "BR": ["brasil"],
    "IT": ["italia"], "MX": ["mexico"], "JP": ["nippon"], "TR": ["turkiye", "turkey"], "AE": ["uae", "u a e"],
    "SA": ["ksa", "kingdom of saudi arabia"], "HK": ["hong kong sar", "hong kong sar china", "hksar"],
    "MO": ["macao", "macau sar"], "CI": ["cote d ivoire", "ivory coast"], "CD": ["dr congo", "drc"],
    "TZ": ["tanzania"], "SY": ["syria"], "LA": ["laos"], "MD": ["moldova"], "BO": ["bolivia"], "VE": ["venezuela"],
    "PS": ["palestine"], "MK": ["north macedonia", "macedonia"], "SK": ["slovak republic"], "FR": ["france"],
}
STATE_CODES = {   # only counted when printed as a capitalised code (compare_aff checks the raw token)
    "US": "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH "
          "OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR",
    "CA": "AB BC MB NB NL NS NT NU ON PE QC SK YT", "AU": "ACT NSW NT QLD SA TAS VIC WA"}


def key(s):
    return re.sub(r"[^a-z0-9]+", " ", fold(s)).strip()


def main():
    from dbx import sql
    rows = sql(SQL, expect_min=1)
    out = collections.Counter()
    for r in rows:
        n = int(r["n"])
        for kind, v in (("city", r["city"]), ("region", r["region"]), ("country", r["country"])):
            if v:
                out[(kind, key(v), r["cc"])] += n
                if kind == "region":   # "State of Vienna" -> "vienna", "Île-de-France" stays
                    k = re.sub(r"^(state|province|region|county|prefecture|oblast|district) of ", "", key(v))
                    k = re.sub(r" (province|state|region|county|prefecture|oblast|district|governorate)$", "", k)
                    out[(kind, k, r["cc"])] += n
    for cc, forms in COUNTRY_FORMS.items():
        for f in forms:
            out[("country", key(f), cc)] += 1
    for cc, codes in STATE_CODES.items():
        for c in codes.split():
            out[("state_code", c.lower(), cc)] += 1
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["kind", "name", "cc", "n"])
        for (kind, k, cc), n in sorted(out.items()):
            if k:
                w.writerow([kind, k, cc, n])
    print(len(out), "->", OUT)


if __name__ == "__main__":
    main()
