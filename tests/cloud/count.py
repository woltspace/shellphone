import sqlite3,pathlib,sys
rooms=streams=files=0
for db in pathlib.Path("/tmp/state").rglob("*.sqlite"):
    c=sqlite3.connect(f"file:{db}?mode=ro",uri=True)
    names={n for n, in c.execute("SELECT name FROM sqlite_schema WHERE type='table'") if not n.startswith("_cf_") and not n.startswith("sqlite_")}
    if "_mf_objects" in names:
        files+=c.execute("SELECT COUNT(*) FROM _mf_objects").fetchone()[0]
    elif "members" in names:
        rooms+=1
    elif "messages" in names:
        streams+=1
    else:
        assert not names, names
expected=(2,3,2) if sys.argv[1]=="before" else (1,1,1)
assert (rooms,streams,files)==expected,(rooms,streams,files)
print("PASS direct storage counts",sys.argv[1],rooms,"rooms",streams,"streams",files,"R2 files")
