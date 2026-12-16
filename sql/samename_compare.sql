-- samename as a Databricks SQL function (Unity Catalog Python UDF). Registered by build/databricks_udf.py, which fills in
-- __FN__ (catalog.schema.name) and __WHEEL__ (the samename wheel on a Unity Catalog volume).
--
--   SELECT __FN__('Đurđević-Milošević, Dragica', 'Dragica Djurdjevic-Milosevic')
--   -> {"level": "FOLD_EQUAL", "accepted": true, "reasons": [...], "given_names_match": false,
--       "surname_in_other_and_given_names_match": false}
--
-- level: EXACT, FOLD_EQUAL, VARIANT, TYPO, COMPATIBLE, SURNAME_ONLY, CONFLICT, DIFFERENT (strongest first); accepted = COMPATIBLE
-- or stronger. NULL when either name is NULL or on any error.
-- given_names_match / surname_in_other_and_given_names_match (oxjob #3503): set only on CONFLICT / DIFFERENT pairs, from the
-- printed names alone; signs of a changed surname (marriage); they never change the level.
-- Use: Python UDFs are slow next to SQL and a query may call Python UDFs at most 5 times (Databricks counts every place the
-- optimizer copies a call). Put the DISTINCT name pairs in a table first, call this once in a CREATE TABLE ... AS SELECT over that
-- table, and join the result back. A grant's family and given names printed apart are best passed as 'Family, Given'.
CREATE OR REPLACE FUNCTION __FN__(a STRING, b STRING)
RETURNS STRUCT<level: STRING, accepted: BOOLEAN, reasons: ARRAY<STRING>, given_names_match: BOOLEAN,
               surname_in_other_and_given_names_match: BOOLEAN>
LANGUAGE PYTHON
DETERMINISTIC
COMMENT 'samename (github.com/ourresearch/samename, oxjob #2844): are two printed personal names the same name? level, accepted (COMPATIBLE or stronger), reasons, given_names_match and surname_in_other_and_given_names_match (#3503, possible surname change). Wheel: __WHEEL__'
ENVIRONMENT (dependencies = '["__WHEEL__", "pykakasi==2.3.0", "Unidecode==1.3.8"]', environment_version = 'None')
AS $$
if a is None or b is None:
    return None
try:
    from samename import RANK, compare
    r = compare(a, b)
    return {"level": r.level, "accepted": RANK[r.level] <= RANK["COMPATIBLE"], "reasons": [str(x) for x in r.reasons],
            "given_names_match": bool(r.given_names_match),
            "surname_in_other_and_given_names_match": bool(r.surname_in_other_and_given_names_match)}
except Exception:
    return None
$$
