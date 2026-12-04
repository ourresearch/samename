"""Build samename's wheel, copy it to a Unity Catalog volume, and register sql/samename_compare.sql as a SQL function.
  python3 build/databricks_udf.py --fn openalex.oxjobs.samename_compare \
      --volume /Volumes/openalex/oxjobs/data/same-name-master-function/wheels [--profile nick]
Needs the Databricks CLI (profile with SQL warehouse access) and ~/ox/scripts/dbx.py (oxjob #2232's query runner) on the desk.
The wheel's file name carries the version: bump pyproject.toml's version for a new release, or the function keeps running the
old wheel's cached environment."""
import argparse, glob, os, subprocess, sys, tempfile, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--fn", required=True)
ap.add_argument("--volume", required=True)
ap.add_argument("--profile", default="nick")
args = ap.parse_args()
version = tomllib.load(open(os.path.join(ROOT, "pyproject.toml"), "rb"))["project"]["version"]
out = tempfile.mkdtemp()
subprocess.run([sys.executable, "-m", "pip", "wheel", ROOT, "--no-deps", "-q", "-w", out], check=True)
whl = glob.glob(f"{out}/samename-{version}-*.whl")[0]
dest = f"{args.volume.rstrip('/')}/{os.path.basename(whl)}"
env = dict(os.environ, DATABRICKS_CONFIG_FILE=os.path.expanduser("~/ox/.databrickscfg"), DATABRICKS_CONFIG_PROFILE=args.profile)
subprocess.run(["databricks", "-p", args.profile, "fs", "mkdirs", f"dbfs:{args.volume}"], check=True, env=env)
subprocess.run(["databricks", "-p", args.profile, "fs", "cp", "--overwrite", whl, f"dbfs:{dest}"], check=True, env=env)
sql = open(os.path.join(ROOT, "sql", "samename_compare.sql")).read().replace("__FN__", args.fn).replace("__WHEEL__", dest)
stmt = sql[sql.index("CREATE OR REPLACE FUNCTION"):]
subprocess.run([sys.executable, os.path.expanduser("~/ox/scripts/dbx.py"), "--expect-min", "1", stmt], check=True, env=env)
print(f"registered {args.fn} -> {dest}")
