"""Independent SQLite reproduction from dated CSVs, without the forecasting package."""
import csv
import json
import math
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1] / "forecast"
report = json.loads((ROOT / "observed/summary.json").read_text("utf8"))
rule = json.loads((ROOT / "fixed/rule.json").read_text("utf8"))


def require(ok):
    if not ok:
        raise ValueError("Forecast cross-check failed")


def same(a, b):
    require((a is None and b is None) or
            (a is not None and b is not None and math.isclose(a, b, abs_tol=6e-9)))


def rows(path, header):
    with path.open(encoding="utf8", newline="") as f:
        reader = csv.reader(f)
        require(next(reader) == header.split())
        yield from reader


db = sqlite3.connect(":memory:")
db.executescript("""
create table snapshot (batch text, deal text, cut text, due text, stage text,
    flag integer check(flag in (0,1)), primary key(deal,cut));
create table label (batch text, deal text primary key, due text,
    state text check(state in ('open','won','lost')));
create table published (deal text primary key, cut text, stage_name text, flag integer,
    zero real, stage real, selected real, outcome text, y integer);
""")
for batch in ["train", "select", "evaluate"]:
    folder = ROOT / ("observed" if batch == "evaluate" else "fixed")
    db.executemany("insert into snapshot values (?,?,?,?,?,?)",
                   ((batch, *r) for r in rows(folder / f"{batch}-snapshots.csv",
                                               "deal snapshot deadline stage flag")))
    db.executemany("insert into label values (?,?,?,?)",
                   ((batch, *r) for r in rows(folder / f"{batch}-outcomes.csv", "deal deadline state")))
db.executemany("insert into published values (?,?,?,?,?,?,?,?,?)",
               rows(ROOT / "observed/predictions.csv",
                    "deal cut stage_name flag zero stage selected outcome on_time_win"))
db.executescript("""
create table sample as
 select s.*,l.state,l.state='won' as y from snapshot s join label l using(deal,due,batch)
 where julianday(s.due) - julianday(s.cut) = 30;
create unique index one_forecast on sample(deal);
create table base as select stage, (sum(y)+1.0)/(count(*)+2) as p
 from sample where batch='train' group by stage;
create table flag_model as select stage,flag,(sum(y)+16*p)/(count(*)+16) as q
 from sample join base using(stage) where batch='train' group by stage,flag,p;
create table scores as select * from sample join base using(stage) join flag_model using(stage,flag);
""")
require(db.execute("select count(*) from snapshot").fetchone()[0] == 5040)
require(db.execute("select count(*) from label").fetchone()[0] == 1680)
require(db.execute("select count(*) from published").fetchone()[0] == 448)
earliest = None
for batch, size in [("train", 896), ("select", 336), ("evaluate", 448)]:
    n, first, last = db.execute(
        "select count(*), min(date(cut,'-14 days')), max(due) from scores where batch=?", [batch]).fetchone()
    require(size == n and (earliest is None or earliest < first))
    earliest = last
selection = db.execute("""
with weights(w) as (values(0.0),(0.5),(1.0))
select w, avg((p+w*(q-p)-y)*(p+w*(q-p)-y)) loss from weights cross join scores
where batch='select' group by w order by loss,w
""").fetchall()
weight = selection[0][0]
require(weight == rule["weight"])
for w, metric in selection:
    same(metric, next(x for x in rule["selection"] if x["weight"] == w)["brier"])
db.execute("""create table audit as
 select deal,cut,stage as stage_name,flag,0.0 as zero,p as stage,p+?*(q-p) as selected,
 state as outcome,y from scores where batch='evaluate'""", [weight])
match = db.execute("""select count(*) from audit a join published b
    using (deal,cut,stage_name,flag,zero,outcome,y)
    where abs(a.stage-b.stage)<1e-12 and abs(a.selected-b.selected)<1e-12""").fetchone()[0]
require(match == 448)
for window, where in {"complete": "1", "early": "cut < '2025-04-04'", "late": "cut >= '2025-04-04'"}.items():
    seen = report["windows"][window]
    states = dict(db.execute(f"select outcome,count(*) from audit where {where} group by outcome"))
    require(states == seen["outcomes"])
    for forecast in ["zero", "stage", "selected"]:
        n, brier, included = db.execute(f"""select count(*),avg(({forecast}-y)*({forecast}-y)),
            sum({forecast} >= 0.5) from audit where {where}""").fetchone()
        require(n == seen["deals"] and included == seen["included"][forecast])
        same(brier, seen["brier"][forecast])
        for i in range(5):
            low, high = i / 5, (i+1) / 5
            bound = "<=" if i == 4 else "<"
            n, wins, p, rate = db.execute(f"""select count(*), coalesce(sum(y),0),
                avg({forecast}), avg(y) from audit where {where}
                and {forecast} >= ? and {forecast} {bound} ?""", [low, high]).fetchone()
            cell = seen["calibration"][forecast][i]
            require((low, high, n, wins) == (cell["lower"], cell["upper"], cell["n"], cell["wins"]))
            same(p, cell["mean_probability"])
            same(rate, cell["observed_rate"])
db.close()
print("SQLite reconciled 5,040 dated snapshots, 1,680 outcomes, 448 predictions, 9 scores and 45 bins.")
