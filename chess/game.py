"""Community chess for the profile README. Moves arrive as issue titles."""
import json
import os
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import chess
import chess.svg

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "usama-codes/usama-codes")
STATE = ROOT / "chess" / "state.json"
README = ROOT / "README.md"
TITLE = re.compile(r"chess\|(\d+)\|(\d+)\|([a-h][1-8][a-h][1-8][qrbn]?)")
START, END = "<!-- chess:start -->", "<!-- chess:end -->"
NAMES = {1: "Pawn", 2: "Knight", 3: "Bishop", 4: "Rook", 5: "Queen", 6: "King"}


def load():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"game": 1, "moves": [], "last_result": None, "players": {}}


def board_of(state):
    board = chess.Board()
    for move in state["moves"]:
        board.push_uci(move["uci"])
    return board


def play(state, title, user):
    """Apply one move. Returns (accepted, message)."""
    match = TITLE.fullmatch(title.strip())
    if not match:
        return False, "That title isn't a move. Please use the links on the profile and don't edit the title."
    game, ply, uci = int(match[1]), int(match[2]), match[3]
    board = board_of(state)
    if (game, ply) != (state["game"], len(state["moves"])):
        return False, "The board changed since you opened that link. Refresh the profile and pick again."
    if state["moves"] and state["moves"][-1]["user"].lower() == user.lower():
        return False, "You made the last move. Someone else has to play before you can move again."
    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        return False, "That move isn't legal in this position."
    san = board.san(move)
    board.push(move)
    state["moves"].append({"uci": uci, "san": san, "user": user})
    state["players"][user] = state["players"].get(user, 0) + 1
    message = f"Played **{san}**. Thanks for moving!"
    outcome = board.outcome()
    if outcome:
        winner = {True: "White wins", False: "Black wins", None: "Draw"}[outcome.winner]
        state["last_result"] = f"Game {state['game']}: {winner} by {outcome.termination.name.lower().replace('_', ' ')}, finished by {user}."
        state["game"] += 1
        state["moves"] = []
        message += f" That ends the game: {winner}. A new board is ready."
    return True, message


def link(state, uci, label):
    title = quote(f"chess|{state['game']}|{len(state['moves'])}|{uci}", safe="")
    body = quote("Just press Create. Don't change the title. The board updates in about a minute.")
    return f"[{label}](https://github.com/{REPO}/issues/new?title={title}&body={body})"


def section(state, image):
    board = board_of(state)
    side = "White ⚪" if board.turn else "Black ⚫"
    check = " You're in **check**!" if board.is_check() else ""
    out = [START, "## 🎁 Did you scroll to the end? Here's your treat", "", "### ♟️ Community chess", "",
           f"**Game {state['game']} · {side} to move.**{check} Anyone can play: pick a move, press **Create** on the page that opens, "
           "and the board updates in about a minute. One move per turn, so you can't play twice in a row.", "",
           f'<p align="center"><img src="{image}" width="420" alt="Chess board, {side.split()[0]} to move"></p>', ""]
    if state["last_result"]:
        out += [f"🏆 {state['last_result']}", ""]
    groups = {}
    for move in board.legal_moves:
        groups.setdefault(move.from_square, []).append(move)
    out += ["<details>", "<summary><b>👉 Make your move</b></summary>", "<br>", "", "| Piece | Move to |", "| :-- | :-- |"]
    for square in sorted(groups):
        piece = NAMES[board.piece_type_at(square)]
        targets = []
        for m in sorted(groups[square], key=lambda m: m.uci()):
            promo = f"={chess.piece_symbol(m.promotion).upper()}" if m.promotion else ""
            targets.append(link(state, m.uci(), chess.square_name(m.to_square) + promo))
        out.append(f"| {piece} {chess.square_name(square)} | {' · '.join(targets)} |")
    out += ["", "</details>", ""]
    if state["moves"]:
        out += ["<details>", "<summary><b>Recent moves</b></summary>", "<br>", "", "| # | Move | Player |", "| :-- | :-- | :-- |"]
        for i, m in reversed(list(enumerate(state["moves"]))[-5:]):
            out.append(f"| {i // 2 + 1}{'.' if i % 2 == 0 else '…'} | {m['san']} | [{m['user']}](https://github.com/{m['user']}) |")
        out += ["", "</details>", ""]
    top = Counter(state["players"]).most_common(5)
    if top:
        out += ["**Top players:** " + " · ".join(f"[{u}](https://github.com/{u}) ({n})" for u, n in top), ""]
    out.append(END)
    return "\n".join(out)


def render(state):
    board = board_of(state)
    # A new filename per position stops GitHub serving a cached board.
    image = f"chess/board-{state['game']}-{len(state['moves'])}.svg"
    for old in (ROOT / "chess").glob("board-*.svg"):
        old.unlink()
    (ROOT / image).write_text(chess.svg.board(
        board, size=420,
        lastmove=board.peek() if board.move_stack else None,
        check=board.king(board.turn) if board.is_check() else None,
        colors={"square light": "#e6edf3", "square dark": "#4f8f8a",
                "square light lastmove": "#fde68a", "square dark lastmove": "#d9a520",
                "margin": "#161b22", "coord": "#f0f6fc"},
    ))
    text = README.read_text()
    head, rest = text.split(START, 1)
    tail = rest.split(END, 1)[1]
    README.write_text(head + section(state, image) + tail)
    STATE.write_text(json.dumps(state, indent=1) + "\n")


def main():
    state = load()
    title = os.environ.get("ISSUE_TITLE")
    if title is None:  # no issue: just redraw
        render(state)
        return
    accepted, message = play(state, title, os.environ["ISSUE_USER"])
    if accepted:
        render(state)
    Path(os.environ["RESULT_FILE"]).write_text(message)


if __name__ == "__main__":
    main()
