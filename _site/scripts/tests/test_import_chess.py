"""Offline regression tests. Run with python -m unittest discover -s scripts/tests."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import import_chess as chess


def game(n, mode="rapid", color="white", result="win", rating=1000, **extra):
    own = {"username": "Namelessenko", "rating": rating, "result": result}
    other = {"username": "ExampleOpponent", "rating": 1000,
             "result": "win" if result in chess.LOSSES else "resigned" if result == "win" else result}
    return {"url": f"https://www.chess.com/game/{'daily' if mode == 'daily' else 'live'}/{n}",
            "rules": "chess", "rated": True, "end_time": 1704067200 + n * 1800,
            "time_class": mode, "white": own if color == "white" else other,
            "black": other if color == "white" else own,
            "pgn": '[ECOUrl "https://www.chess.com/openings/French-Defense-1.e4-e6"]\n', **extra}


class ImportTests(unittest.TestCase):
    def test_player_perspective_and_result_codes(self):
        for color in ("white", "black"):
            for outcome, reasons in (("draw", chess.DRAWS), ("loss", chess.LOSSES), ("win", ["win"])):
                for reason in reasons:
                    with self.subTest(color=color, reason=reason):
                        g = chess.normalize(game(1, color=color, result=reason))
                        self.assertEqual((g["color"], g["outcome"], g["opponent"]),
                                         (color, outcome, "ExampleOpponent"))
        self.assertIsNone(chess.normalize(game(1, rules="chess960")))
        with self.assertRaisesRegex(ValueError, "Unrecognized result"):
            chess.normalize(game(1, result="unrecognized"))
        with self.assertRaisesRegex(ValueError, "missing from game"):
            chess.normalize(game(1, white={"username": "SomeoneElse"}))

    def test_openings_and_game_links(self):
        self.assertEqual(chess.normalize(game(1))["opening"], "French Defense")
        self.assertEqual(chess.normalize(game(1, pgn='[Opening "Queen\'s Gambit"]'))["opening"], "Queen's Gambit")
        self.assertEqual(chess.normalize(game(1, pgn='[ECO "C44"]'))["opening"], "C44")
        self.assertEqual(chess.normalize(game(1, pgn="", eco="https://www.chess.com/openings/Sicilian-Defense"))["opening"], "Sicilian Defense")
        self.assertIsNone(chess.normalize(game(1, pgn=""))["opening"])
        self.assertEqual(chess.normalize(game(1, url="https://chess.com/live/game/1?ref=x"))["url"], game(1)["url"])

    def test_summary_separates_formats_and_rated_games(self):
        games = [game(1, rating=1050), game(2, rating=1010, color="black", result="resigned"),
                 game(3, rating=1200, rated=False), game(4, "blitz", rating=750, result="agreed"),
                 game(5, "bullet", rated=False, pgn=""), game(6, "daily", rating=800)]
        stats = chess.summarize([chess.normalize(g) for g in games])
        modes = {m["name"]: m for m in stats["by_mode"]}
        self.assertEqual((modes["rapid"]["latest_rating"], modes["rapid"]["peak_rating"]), (1010, 1050))
        self.assertEqual((modes["rapid"]["win"], modes["rapid"]["loss"]), (2, 1))
        self.assertEqual(modes["blitz"]["latest_rating"], 750)
        self.assertIsNone(modes["bullet"]["latest_rating"])
        self.assertEqual(modes["daily"]["total"], 1)
        self.assertEqual(stats["results"], {"win": 4, "draw": 1, "loss": 1})
        self.assertEqual(stats["top_openings"], [{"name": "French Defense", "games": 5, "wins": 3}])
        self.assertEqual(chess.normalize(game(8, end_time=1704067199))["date"], "2023-12-31")

    def test_public_archive_requests_are_sequential_and_checked(self):
        january, february = (f"{chess.ARCHIVE}/2024/{m}" for m in ("01", "02"))
        with patch.object(chess.requests, "Session") as factory:
            get = factory.return_value.__enter__.return_value.get
            get.return_value.json.side_effect = [{"archives": [february, january, january]},
                                                 {"games": [game(1)]}, {"games": [game(2)]}]
            self.assertEqual(list(chess.fetch_games()), [game(1), game(2)])
            self.assertEqual([c.args[0] for c in get.call_args_list], [f"{chess.ARCHIVE}/archives", january, february])
            self.assertEqual(get.return_value.raise_for_status.call_count, 3)

    def test_offline_cli_is_repeatable_and_keeps_good_data_on_failure(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / "scripts"
            scripts.mkdir()
            script = scripts / "import_chess.py"
            shutil.copyfile(chess.__file__, script)
            months = root / "archives"
            months.mkdir()
            command = [sys.executable, str(script), "--archive-dir", str(months)]
            january = months / "2024-01.json"
            january.write_text(json.dumps({"games": [game(3), game(1), game(2, "blitz", result="stalemate"),
                                                      game(1, url="https://chess.com/live/game/1"), game(4, rules="bughouse")]}))
            subprocess.run(command, check=True, capture_output=True)
            data = root / "_data/chess"
            assets = root / "assets/chess"
            rows = json.loads((data / "games.json").read_text())
            self.assertEqual([g["url"] for g in rows], [game(i)["url"] for i in (3, 2, 1)])
            self.assertEqual(json.loads((data / "stats.json").read_text())["total"], 3)
            self.assertEqual({p.name for p in assets.iterdir()}, {f"{s}.svg" for s in ("rating", "activity", "openings", "results")})
            for p in assets.iterdir():
                self.assertEqual(ET.parse(p).getroot().tag, "{http://www.w3.org/2000/svg}svg")
            before = {p: p.read_bytes() for folder in (data, assets) for p in folder.iterdir()}
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            january.write_text(json.dumps({"games": [game(8)]}))
            february = months / "2024-02.json"
            february.write_text(json.dumps({"error": "invalid archive"}))
            failure = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("monthly archive", failure.stderr)
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            february.write_text(json.dumps({"games": [game(2, "rapid", rating=1100)]}))
            subprocess.run(command, check=True, capture_output=True)
            rows = json.loads((data / "games.json").read_text())
            self.assertEqual(len(rows), 4)
            self.assertEqual(next(g["mode"] for g in rows if g["url"] == game(2)["url"]), "rapid")

    def test_empty_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(chess.save_dashboard(root, []), 0)
            stats = json.loads((root / "_data/chess/stats.json").read_text())
            self.assertIsNone(stats["last_game"])
            self.assertEqual(stats["total"], 0)
            self.assertEqual([m["name"] for m in stats["by_mode"]], ["rapid", "blitz", "bullet"])
            for p in (root / "assets/chess").glob("*.svg"):
                self.assertIn("No games", p.read_text())

    def test_final_position_uses_fen_then_replays_main_line(self):
        fen = "8/7n/2pk4/3pq3/P6p/1P6/2P5/2K5 w - - 0 34"
        self.assertEqual(chess.final_board({"fen": fen}).fen(), fen)
        self.assertEqual(chess.final_board({"fen": "bad", "pgn": f'[CurrentPosition "{fen}"]'}).fen(), fen)
        record = {"pgn": "1. f3 e5 2. g4 (2. g3) Qh4# 0-1"}
        self.assertTrue(chess.final_board(record).is_checkmate())
        self.assertIsNone(chess.final_board({"pgn": '[Event "No moves recorded"]'}))
        custom = '[SetUp "1"]\n[FEN "8/P6k/8/8/8/8/8/K7 w - - 0 1"]\n\n1. a8=Q *'
        self.assertEqual(chess.final_board({"pgn": custom}).board_fen().split("/")[0], "Q7")

    @patch.object(chess, "RECENT_LIMIT", 5)
    def test_five_boards_follow_archive_updates_and_partial_imports(self):
        fen = "8/7n/2pk4/3pq3/P6p/1P6/2P5/2K5 w - - 0 34"
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            games = [game(i, color="black" if i % 2 else "white", fen=fen) for i in range(1, 7)]
            games[5]["black"]["result"] = "timeout"
            games[4] = game(5, color="black", result="resigned", fen=fen)
            games[3] = game(4, result="stalemate", fen=fen)
            games[2] = game(3, color="black", pgn="")
            chess.save_dashboard(root, [*reversed(games), games[5], game(7, rules="chess960")])
            recent = root / "_data/chess/recent.json"
            cards = json.loads(recent.read_text())
            self.assertEqual([c["url"] for c in cards], [game(i)["url"] for i in range(6, 1, -1)])
            self.assertEqual([(c["outcome"], c["reason"]) for c in cards[:3]],
                             [("win", "on time"), ("loss", "by resignation"), ("draw", "by stalemate")])
            self.assertIsNone(cards[3]["board"])
            boards = root / "assets/chess/recent"
            before = {p.name: p.read_bytes() for p in boards.iterdir()}
            for card in cards[:2]:
                svg = ET.parse(root / card["board"].lstrip("/")).getroot()
                square = next(x for x in svg.iter() if "a1" in x.get("class", "").split())
                x, y = float(square.get("x")), float(square.get("y"))
                self.assertEqual(x < y, card["color"] == "white")
            chess.save_dashboard(root, [games[0]])
            self.assertEqual(cards, json.loads(recent.read_text()))
            self.assertEqual(before, {p.name: p.read_bytes() for p in boards.iterdir()})
            chess.save_dashboard(root, [game(8, result="checkmated", fen=fen)])
            self.assertFalse((boards / "live-2.svg").exists())
            self.assertEqual(json.loads(recent.read_text())[0]["reason"], "by checkmate")


if __name__ == "__main__":
    unittest.main()
