#!/usr/bin/env python3
"""Import namelessenko's standard Chess.com games and rebuild the Jekyll dashboard.

Run without arguments for the public archive. For an offline import, point
--archive-dir at a folder of monthly Chess.com JSON responses (YYYY-MM.json).
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import shorten
from urllib.parse import unquote, urlsplit

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import MaxNLocator
import requests
import chess
import chess.pgn
import chess.svg
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
PLAYER = "namelessenko"
ARCHIVE = f"https://api.chess.com/pub/player/{PLAYER}/games"
MODES = {"rapid": "#245c93", "blitz": "#a55e34", "bullet": "#71619c", "daily": "#36776a"}
OUTCOMES = {"win": "#36776a", "draw": "#92949b", "loss": "#af6253"}
DRAWS = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
LOSSES = {"checkmated", "timeout", "resigned", "lose", "abandoned"}
RECENT_LIMIT = 10
ENDINGS = {
    "checkmated": "by checkmate", "resigned": "by resignation", "timeout": "on time",
    "abandoned": "by abandonment", "agreed": "by agreement", "repetition": "by repetition",
    "stalemate": "by stalemate", "insufficient": "by insufficient material",
    "50move": "by the 50-move rule", "timevsinsufficient": "on time against insufficient material",
}
GAME_PATH = re.compile(r"/(?:game/(live|daily)|(live|daily)/game)/(\d+)/?")
PGN_TAG = re.compile(r'^\[(\w+)\s+"((?:[^"\\]|\\.)*)"\]\s*$', re.MULTILINE)


def month_games(archive):
    if not isinstance(archive, dict) or not isinstance(archive.get("games"), list):
        raise ValueError("Expected a Chess.com monthly archive with a games array")
    return archive["games"]


def fetch_games():
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    with requests.Session() as session:
        session.headers["User-Agent"] = "namelessenko.github.io/chess (+https://github.com/namelessenko)"
        session.mount("https://", HTTPAdapter(max_retries=retry))

        def get(url):
            response = session.get(url, timeout=(10, 45))
            response.raise_for_status()
            return response.json()

        archives = get(f"{ARCHIVE}/archives")["archives"]
        if not isinstance(archives, list):
            raise ValueError("Expected a list of archive URLs")
        for url in sorted(set(archives)):
            if not re.fullmatch(re.escape(ARCHIVE) + r"/\d{4}/(?:0[1-9]|1[0-2])", url):
                raise ValueError(f"Unexpected monthly archive URL: {url}")
            yield from month_games(get(url))


def local_games(folder):
    months = sorted(folder.glob("[0-9][0-9][0-9][0-9]-[0-1][0-9].json"))
    if not months:
        raise ValueError(f"No monthly archives (YYYY-MM.json) found in {folder}")
    for month in months:
        yield from month_games(json.loads(month.read_text(encoding="utf-8")))


def opening_name(headers, eco_url):
    if headers.get("Opening"):
        return headers["Opening"]
    path = unquote(urlsplit(headers.get("ECOUrl") or eco_url or "").path)
    if "/openings/" in path:
        slug = path.rstrip("/").rsplit("/", 1)[-1]
        # Chess.com sometimes appends numbered moves to the opening name.
        name = re.split(r"-\d+\.", slug, maxsplit=1)[0].replace("-", " ")
        if name:
            return name
    return headers.get("ECO") or None


def normalize(game):
    if game["rules"] != "chess":
        return None
    if game["time_class"] not in MODES:
        raise ValueError(f"Unrecognized time class: {game['time_class']}")
    for color, other in (("white", "black"), ("black", "white")):
        if game[color]["username"].casefold() == PLAYER:
            break
    else:
        raise ValueError(f"{PLAYER} is missing from game {game['url']}")
    me, opponent = game[color], game[other]
    result = me["result"]
    if result == "win":
        outcome = "win"
    elif result in DRAWS:
        outcome = "draw"
    elif result in LOSSES or opponent["result"] == "win":
        outcome = "loss"
    else:
        raise ValueError(f"Unrecognized result {result!r} in {game['url']}")

    url = urlsplit(game["url"])
    match = GAME_PATH.fullmatch(url.path)
    if url.hostname not in {"www.chess.com", "chess.com"} or not match:
        raise ValueError(f"Unexpected game URL: {game['url']}")
    kind, legacy_kind, number = match.groups()
    headers = {k: re.sub(r'\\(["\\])', r'\1', v) for k, v in PGN_TAG.findall(game.get("pgn") or "")}
    end_time = int(game["end_time"])
    return {
        "url": f"https://www.chess.com/game/{kind or legacy_kind}/{number}",
        "end_time": end_time,
        "date": datetime.fromtimestamp(end_time, timezone.utc).date().isoformat(),
        "mode": game["time_class"], "color": color, "opponent": opponent["username"],
        "rated": game["rated"], "rating": me.get("rating"), "outcome": outcome,
        "opening": opening_name(headers, game.get("eco")),
    }


def summarize(games):
    """Games are chronological so the last rated game gives each latest rating."""
    modes = []
    for mode in MODES:
        group = [g for g in games if g["mode"] == mode]
        if mode == "daily" and not group:
            continue
        counts = Counter(g["outcome"] for g in group)
        ratings = [g["rating"] for g in group if g["rated"] and g["rating"] is not None]
        modes.append({"name": mode, "total": len(group), **{k: counts[k] for k in OUTCOMES},
                      "latest_rating": ratings[-1] if ratings else None,
                      "peak_rating": max(ratings, default=None)})

    counts = defaultdict(Counter)
    for g in games:
        if g["opening"]:
            counts[g["opening"]][g["outcome"]] += 1
    openings = [{"name": name, "games": sum(c.values()), "wins": c["win"]}
                for name, c in counts.items()]
    openings.sort(key=lambda o: (-o["games"], o["name"]))
    return {"username": PLAYER, "total": len(games), "last_game": games[-1]["date"] if games else None,
            "by_mode": modes, "results": {k: sum(m[k] for m in modes) for k in OUTCOMES},
            "top_openings": openings[:6]}


def chart(folder, name, title, size, draw):
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    try:
        for edge in ax.spines.values():
            edge.set_visible(False)
        ax.tick_params(length=0, pad=6, labelcolor="#525252")
        if not draw(ax):
            ax.set_axis_off()
            ax.text(.5, .5, "No games with data for this chart yet", ha="center", va="center",
                    transform=ax.transAxes, color="#626262")
        fig.savefig(folder / f"{name}.svg", transparent=True, metadata={"Date": None, "Title": title})
    finally:
        plt.close(fig)


def rating_plot(ax, games):
    closing = defaultdict(dict)
    for g in games:
        if g["rated"] and g["rating"] is not None:
            closing[g["mode"]][g["date"]] = g["rating"]
    if not closing:
        return False
    for mode, color in MODES.items():
        series = closing.get(mode)
        if series:
            dates = [datetime.fromisoformat(d) for d in series]
            ax.plot(dates, list(series.values()), color=color, label=mode.title(),
                    marker="o", markersize=3, linewidth=1.5)
    days = sorted({d for series in closing.values() for d in series})
    if len(days) == 1:
        day = datetime.fromisoformat(days[0])
        ax.set_xlim(day - timedelta(days=1), day + timedelta(days=1))
        ax.set_xticks([day], [day.strftime("%d %b %Y")])
    else:
        ticks = mdates.AutoDateLocator(minticks=2, maxticks=5, interval_multiples=True)
        ax.xaxis.set_major_locator(ticks)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ticks))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    ax.grid(axis="y", color="#dddddd", linewidth=.7)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncol=len(closing), frameon=False)
    return True


def activity_plot(ax, games):
    if not games:
        return False
    counts = Counter(g["date"] for g in games)
    end = datetime.fromisoformat(games[-1]["date"]).date()
    start = end - timedelta(days=363)
    monday = start - timedelta(days=start.weekday())
    shades = ("#e2e4e6", "#bdcfdf", "#87abc9", "#4e82ab", "#245c93")
    ticks, labels = [], []
    for offset in range(364):
        day = start + timedelta(days=offset)
        week = (day - monday).days // 7
        n = counts[day.isoformat()]
        level = sum(n >= threshold for threshold in (1, 2, 4, 8))
        ax.add_patch(Rectangle((week, day.weekday()), .86, .86, color=shades[level], linewidth=0))
        if day.day == 1:
            ticks.append(week)
            labels.append(day.strftime("%b"))
    ax.set(xlim=(-.2, (end - monday).days // 7 + 1), ylim=(7, -.1), aspect="equal")
    ax.xaxis.tick_top()
    ax.set_xticks(ticks, labels, fontsize=9)
    ax.set_yticks([.43, 3.43, 6.43], ["Mon", "Thu", "Sun"], fontsize=9)
    legend = [Patch(color=color, label=label) for color, label in zip(shades, ("0", "1", "2–3", "4–7", "8+"))]
    ax.legend(handles=legend, loc="upper right", bbox_to_anchor=(1, -.1), frameon=False,
              ncol=5, handlelength=1, columnspacing=1.3, fontsize=9, title="Games per day")
    return True


def opening_plot(ax, openings):
    if not openings:
        return False
    ax.set(xlim=(0, 100), ylim=(-.6, len(openings) - .2))
    ax.axis("off")
    for i, op in enumerate(reversed(openings)):
        pct = 100 * op["wins"] / op["games"]
        ax.barh(i, 100, height=.15, color="#e2e4e6")
        ax.barh(i, pct, height=.15, color="#245c93")
        ax.text(0, i + .18, shorten(op["name"], width=45, placeholder="…"), va="bottom", fontsize=10)
        ax.text(100, i + .18, f"{pct:.0f}%   ({op['wins']}/{op['games']})", ha="right", va="bottom", fontsize=10)
    return True


def result_plot(ax, counts):
    total = sum(counts.values())
    if not total:
        return False
    for y, (outcome, color) in enumerate(OUTCOMES.items()):
        pct = counts[outcome] * 100 / total
        ax.barh(y, 100, color="#e2e4e6", height=.36)
        ax.barh(y, pct, color=color, height=.36)
        ax.text(103, y, f"{counts[outcome]:,}  ({pct:.0f}%)", va="center")
    ax.set_yticks(range(3), ["Wins", "Draws", "Losses"])
    ax.invert_yaxis()
    ax.set_xlim(0, 130)
    ax.set_xticks([])
    return True


def final_board(raw):
    pgn = raw.get("pgn") or ""
    headers = dict(PGN_TAG.findall(pgn))
    for fen in (raw.get("fen"), headers.get("CurrentPosition")):
        if fen:
            try:
                board = chess.Board(fen)
                if board.is_valid():
                    return board
            except ValueError:
                pass
    # Older archives can omit the final FEN. Replay the main line from the
    # game's actual starting position, including custom setups in the PGN.
    record = chess.pgn.read_game(StringIO(pgn))
    if record and record.variations and not record.errors:
        return record.end().board()
    return None


def recent_cards(games, sources, previous, stage):
    cards = []
    for game in reversed(games[-RECENT_LIMIT:]):
        url = game["url"]
        old = previous.get(url, {})
        board = chess.Board(old["fen"]) if old.get("fen") else None
        reason = old.get("reason", "")
        raw = sources.get(url)
        if raw is not None:
            board = final_board(raw) or board
            opponent_color = "black" if game["color"] == "white" else "white"
            side = opponent_color if game["outcome"] == "win" else game["color"]
            code = raw[side]["result"]
            # A win is just 'win' on the winner's side. The losing player's
            # result distinguishes resignation, mate and a flag fall.
            reason = ENDINGS.get(code, "")
            if not reason:
                termination = dict(PGN_TAG.findall(raw.get("pgn") or "")).get("Termination")
                reason = f"· {termination}" if termination else "· reason unavailable"

        card = {key: game[key] for key in ("url", "opponent", "date", "mode", "color", "outcome")}
        card.update(reason=reason, fen=None, board=None)
        if board is not None:
            kind, number = url.rsplit("/", 2)[-2:]
            filename = f"{kind}-{number}.svg"
            card.update(fen=board.fen(), board=f"/assets/chess/recent/{filename}")
            svg = chess.svg.board(board, orientation=game["color"] == "white", size=320,
                                  colors={"square light": "#efe9db", "square dark": "#91a6ad",
                                          "margin": "#faf9f6", "coord": "#43545a"})
            credit = "<!-- Chess piece artwork by Colin M. L. Burnett, rendered by python-chess. -->"
            (stage / filename).write_text(credit + "\n" + svg + "\n", encoding="utf-8")
        cards.append(card)
    return cards


def save_dashboard(root, raw_games):
    data = root / "_data/chess"
    assets = root / "assets/chess"
    path = data / "games.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    indexed = {g["url"]: g for g in existing}
    recent_path = data / "recent.json"
    previous = {}
    if recent_path.exists():
        previous = {g["url"]: g for g in json.loads(recent_path.read_text(encoding="utf-8"))}
    recent_sources = {}
    for raw in raw_games:
        game = normalize(raw)
        if game:
            url = game["url"]
            indexed[url] = game
            recent_sources[url] = raw
            if len(recent_sources) > RECENT_LIMIT:
                oldest = min(recent_sources, key=lambda u: (indexed[u]["end_time"], u))
                del recent_sources[oldest]
    games = sorted(indexed.values(), key=lambda g: (g["end_time"], g["url"]))
    stats = summarize(games)
    # Finish all downloads and rendering before replacing any published output.
    with TemporaryDirectory(dir=root, prefix=".chess-import-") as tmp:
        stage = Path(tmp)
        board_stage = stage / "recent"
        board_stage.mkdir()
        cards = recent_cards(games, recent_sources, previous, board_stage)
        for name, obj in (("games", list(reversed(games))), ("stats", stats), ("recent", cards)):
            (stage / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with plt.rc_context({"svg.hashsalt": "chess-dashboard", "svg.fonttype": "none", "font.size": 10,
                             "font.family": "DejaVu Sans", "text.parse_math": False}):
            chart(stage, "rating", "Daily closing ratings", (7, 3), lambda ax: rating_plot(ax, games))
            chart(stage, "activity", "Games per day in UTC", (7, 1.95), lambda ax: activity_plot(ax, games))
            chart(stage, "openings", "Win rate in the most played openings", (7, max(1.6, .48 * len(stats["top_openings"]))),
                  lambda ax: opening_plot(ax, stats["top_openings"]))
            chart(stage, "results", "Wins, draws and losses", (7, 1.6), lambda ax: result_plot(ax, stats["results"]))
        for output in sorted(stage.rglob("*")):
            if output.is_dir():
                continue
            dest = (data if output.suffix == ".json" else assets) / output.relative_to(stage)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_bytes() != output.read_bytes():
                output.replace(dest)
        # A partial offline import can reuse the previous cards. Prune only
        # our generated board files after all replacement assets are ready.
        keep = {card["board"] for card in cards}
        for old in (assets / "recent").glob("*.svg"):
            if re.fullmatch(r"(live|daily)-\d+\.svg", old.name) and f"/assets/chess/recent/{old.name}" not in keep:
                old.unlink()
    return len(games)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, help="read monthly YYYY-MM.json files offline")
    args = parser.parse_args()
    try:
        games = local_games(args.archive_dir) if args.archive_dir else fetch_games()
        print(f"Dashboard ready: {save_dashboard(ROOT, games)} games for {PLAYER}.")
    except (requests.RequestException, OSError, KeyError, ValueError, TypeError) as err:
        parser.exit(1, f"Chess import failed: {err}\n")


if __name__ == "__main__":
    main()
