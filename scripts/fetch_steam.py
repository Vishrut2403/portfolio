#!/usr/bin/env python3
"""Refresh data/steam.json with recently played games from the public Steam profile.

No API key needed: uses the profile's public XML. If the fetch fails the
previously committed JSON is kept, so the site always builds.
"""
import datetime, html, json, re, sys, urllib.request
from pathlib import Path

PROFILE = "https://steamcommunity.com/profiles/76561198973267321/?xml=1"
HIDE = {"Cell to Singularity"}   # games never shown on the site (matched by name prefix)
OUT = Path(__file__).resolve().parent.parent / "data" / "steam.json"


def text(block, tag):
    m = re.search(rf"<{tag}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{tag}>", block, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def hours(s):
    return float(s.replace(",", "")) if s else 0.0


def parse(xml):
    games = []
    for block in re.findall(r"<mostPlayedGame>(.*?)</mostPlayedGame>", xml, re.S):
        name = text(block, "gameName")
        if not name or any(name.startswith(h) for h in HIDE):
            continue
        appid = re.search(r"/app/(\d+)", text(block, "gameLink"))
        games.append({"name": name, "appid": appid.group(1) if appid else "",
                      "hours_2wk": hours(text(block, "hoursPlayed")), "hours_total": hours(text(block, "hoursOnRecord"))})
    return games


def main():
    try:
        req = urllib.request.Request(PROFILE, headers={"User-Agent": "portfolio-build (+https://notvishrut.me)"})
        xml = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        if "<privacyState>public</privacyState>" not in xml:
            raise ValueError("profile not public")
        data = {"updated": datetime.date.today().isoformat(), "recent": parse(xml)}
    except Exception as e:   # keep the committed copy
        print(f"warn: steam: {e}", file=sys.stderr)
        return
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"wrote data/steam.json ({len(data['recent'])} recent games)")


def _check():
    sample = """<mostPlayedGame><gameName><![CDATA[God of War Ragnarök]]></gameName><gameLink><![CDATA[https://steamcommunity.com/app/2322010]]></gameLink>
<hoursPlayed>4.8</hoursPlayed><hoursOnRecord>1,229</hoursOnRecord></mostPlayedGame>
<mostPlayedGame><gameName><![CDATA[Cell to Singularity - Evolution Never Ends]]></gameName><hoursPlayed>0.4</hoursPlayed></mostPlayedGame>"""
    g = parse(sample)
    assert len(g) == 1 and g[0]["appid"] == "2322010" and g[0]["hours_total"] == 1229.0, g


if __name__ == "__main__":
    _check()
    if "--check" not in sys.argv:
        main()
