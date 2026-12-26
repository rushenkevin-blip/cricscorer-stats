#!/usr/bin/env python3
"""Men's international T20 / ODI / Test career numbers from Cricsheet -> stats.json"""
import io, json, sys, zipfile, datetime, urllib.request

BASE = "https://cricsheet.org/downloads/"
FILES = [("TEST", "tests_male_json.zip"), ("ODI", "odis_male_json.zip"), ("T20", "t20s_male_json.zip")]
BOWLER_WICKETS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
NOT_OUT = {"retired hurt", "retired not out"}


def new_fmt():
    return dict(m=0, bi=0, runs=0, balls=0, outs=0, hs=0, hsno=False, f50=0, f100=0,
                wi=0, wballs=0, wruns=0, wkts=0, best=None)


def add_match(players, fmt, match):
    info = match["info"]
    if info.get("team_type") != "international" or info.get("gender") != "male":
        return
    ids = info.get("registry", {}).get("people", {})
    date = str(info["dates"][-1])

    def stat(name):
        pid = ids.get(name, name)
        p = players.setdefault(pid, dict(name=name, team="", last="", f={}))
        return p["f"].setdefault(fmt, new_fmt())

    for team, names in info.get("players", {}).items():
        for name in names:
            stat(name)["m"] += 1
            p = players[ids.get(name, name)]
            if date >= p["last"]:
                p.update(name=name, team=team, last=date)

    place = info.get("city") or info.get("venue", "")
    year = date[:4]

    def other(team):
        return next((t for t in info.get("teams", []) if t != team), "")

    for inn in match.get("innings", []):
        if inn.get("super_over"):
            continue
        bat, bowl = {}, {}                       # name -> [runs, balls, out] / [balls, runs, wickets]
        for over in inn.get("overs", []):
            for d in over["deliveries"]:
                ex = d.get("extras", {})
                b = bat.setdefault(d["batter"], [0, 0, False])
                bat.setdefault(d["non_striker"], [0, 0, False])
                w = bowl.setdefault(d["bowler"], [0, 0, 0])
                b[0] += d["runs"]["batter"]
                if "wides" not in ex:
                    b[1] += 1
                if "wides" not in ex and "noballs" not in ex:
                    w[0] += 1
                w[1] += d["runs"]["batter"] + ex.get("wides", 0) + ex.get("noballs", 0)
                for wk in d.get("wickets", []):
                    if wk["kind"] not in NOT_OUT:
                        bat.setdefault(wk["player_out"], [0, 0, False])[2] = True
                    if wk["kind"] in BOWLER_WICKETS:
                        w[2] += 1
        for name, (runs, balls, out) in bat.items():
            s = stat(name)
            s["bi"] += 1
            s["runs"] += runs
            s["balls"] += balls
            s["outs"] += out
            if "hsd" not in s or runs > s["hs"] or (runs == s["hs"] and not out):
                s["hs"], s["hsno"] = runs, not out
                s["hsd"] = (other(inn.get("team")), place, year)
            if runs >= 100:
                s["f100"] += 1
            elif runs >= 50:
                s["f50"] += 1
        for name, (balls, runs, wkts) in bowl.items():
            s = stat(name)
            s["wi"] += 1
            s["wballs"] += balls
            s["wruns"] += runs
            s["wkts"] += wkts
            if s["best"] is None or (wkts, -runs) > (s["best"][0], -s["best"][1]):
                s["best"] = (wkts, runs)
                s["bbd"] = (inn.get("team", ""), place, year)


def ratio(a, b, k=1):
    return "%.2f" % (a * k / b) if b else "-"


def finish(players):
    out = []
    for pid, p in players.items():
        stats = {}
        for fmt, s in p["f"].items():
            f = {}
            if s["bi"]:
                f["bat"] = {"m": str(s["m"]), "inn": str(s["bi"]), "runs": str(s["runs"]),
                            "avg": ratio(s["runs"], s["outs"]), "sr": ratio(s["runs"], s["balls"], 100),
                            "hs": str(s["hs"]) + ("*" if s["hsno"] else ""),
                            "50": str(s["f50"]), "100": str(s["f100"])}
                f["bat"]["hsv"], f["bat"]["hsc"], f["bat"]["hsy"] = s["hsd"]
            if s["wi"]:
                f["bowl"] = {"m": str(s["m"]), "inn": str(s["wi"]), "wkts": str(s["wkts"]),
                             "avg": ratio(s["wruns"], s["wkts"]), "econ": ratio(s["wruns"], s["wballs"], 6),
                             "bbi": "%d/%d" % s["best"]}
                f["bowl"]["bbv"], f["bowl"]["bbc"], f["bowl"]["bby"] = s["bbd"]
            if f:
                stats[fmt] = f
        if stats:
            out.append(dict(id=pid, name=p["name"], team=p["team"], last=p["last"], stats=stats))
    return sorted(out, key=lambda x: x["name"])


def download(name):
    req = urllib.request.Request(BASE + name, headers={"User-Agent": "cricscorer-stats"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return io.BytesIO(r.read())


def main(get=download):
    players = {}
    for fmt, name in FILES:
        with zipfile.ZipFile(get(name)) as z:
            matches = [n for n in z.namelist() if n.endswith(".json")]
            for n in matches:
                add_match(players, fmt, json.loads(z.read(n)))
        print(fmt, len(matches), "matches")
    out = finish(players)
    if not out:
        sys.exit("No players found, stats.json is left as it was")
    with open("stats.json", "w", encoding="utf-8") as fh:
        json.dump(dict(generated=str(datetime.date.today()), source="Cricsheet (ODC-By)", players=out),
                  fh, ensure_ascii=False, separators=(",", ":"))
    print(len(out), "players")


if __name__ == "__main__":
    main()
