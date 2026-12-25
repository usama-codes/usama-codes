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
        state["finished"] = {"game": state["game"], "moves": state["moves"], "winner": winner,
                             "how": outcome.termination.name.lower().replace("_", " ")}
        state["game"] += 1
        state["moves"] = []
        if outcome.winner is None:
            message += f" That ends the game in a draw. The next one starts whenever someone moves."
        else:
            message = f"# 👑 CHECKMATE!\n\n**{san}** wins the game for {winner.split()[0]}. You're on the profile as the finisher. 🎉"
    return True, message


def board_svg(board):
    return chess.svg.board(
        board, size=420,
        lastmove=board.peek() if board.move_stack else None,
        check=board.king(board.turn) if board.is_check() else None,
        colors={"square light": "#e6edf3", "square dark": "#4f8f8a",
                "square light lastmove": "#fde68a", "square dark lastmove": "#d9a520",
                "margin": "#161b22", "coord": "#f0f6fc"},
    )


def topple_king(svg, board):
    """Make the mated king wobble, fall and lie there, then replay."""
    square = board.king(board.turn)
    file, rank = chess.square_file(square), chess.square_rank(square)
    color = "white" if board.turn else "black"
    pattern = rf'<use [^>]*#{color}-king" transform="translate\({15 + 45 * file}, {15 + 45 * (7 - rank)}\)" />'
    king = re.search(pattern, svg)
    side = 1 if file < 4 else -1  # fall towards the middle of the board
    angles = [0, 0, -9, 7, -5, 96, 82, 90, 90, 0]
    values = ";".join(f"{a * side} 22.5 31" for a in angles)
    fall = ('<animateTransform attributeName="transform" type="rotate" additive="sum" dur="7s" repeatCount="indefinite" '
            f'keyTimes="0;0.12;0.17;0.22;0.26;0.35;0.39;0.43;0.97;1" values="{values}"/>')
    fallen = king[0].replace(" />", f">{fall}</use>")
    # Draw it last so it falls over its neighbours, not under them.
    svg = svg.replace(king[0], "")
    return svg[:svg.rindex("</svg>")] + fallen + "</svg>"


def finale_svg(finished):
    """Final position under a victory banner, with confetti unless it was a draw."""
    draw = finished["winner"] == "Draw"
    headline = "DRAW" if draw else "CHECKMATE!"
    sub = "Honours even" if draw else f"👑 {finished['winner']} 👑"
    confetti = []
    for i in range(0 if draw else 46):
        x, delay, speed = (i * 137) % 420, (i * 29 % 40) / 10, 2.6 + (i * 17 % 20) / 10
        color = ("#2dd4bf", "#a78bfa", "#fbbf24", "#fb7185")[i % 4]
        confetti.append(
            f'<g transform="translate({x} -20)"><rect width="7" height="12" rx="1.5" fill="{color}" opacity="0">'
            f'<animate attributeName="opacity" values="1;1" begin="{delay}s" dur="{speed}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{(i % 7 - 3) * 14} 560" begin="{delay}s" dur="{speed}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="rotate" additive="sum" from="0" to="{360 if i % 2 else -360}" dur="1.3s" repeatCount="indefinite"/>'
            '</rect></g>')
    position = board_of(finished)
    board = board_svg(position).replace("<svg ", '<svg y="100" ', 1)
    if not draw:
        board = topple_king(board, position)
    font = "-apple-system,Segoe UI,Helvetica,Arial,sans-serif"
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 520" width="420" height="520">'
            '<rect width="420" height="520" rx="14" fill="#161b22"/>'
            f'<text x="210" y="54" text-anchor="middle" font-family="{font}" font-size="44" font-weight="900" letter-spacing="2" fill="#fbbf24">{headline}'
            '<animate attributeName="fill" values="#fbbf24;#2dd4bf;#a78bfa;#fbbf24" dur="3s" repeatCount="indefinite"/></text>'
            f'<text x="210" y="84" text-anchor="middle" font-family="{font}" font-size="20" font-weight="600" fill="#f0f6fc">{sub}</text>'
            f'{board}{"".join(confetti)}</svg>')


def finale_text(finished):
    moves = finished["moves"]
    last = moves[-1]
    players = list(dict.fromkeys(m["user"] for m in moves))
    record = " ".join(f"{i // 2 + 1}. {m['san']}" if i % 2 == 0 else m["san"] for i, m in enumerate(moves))
    title = "Game drawn" if finished["winner"] == "Draw" else f"{finished['winner']} by {finished['how']}!"
    return [f'<h3 align="center">🎉 {title} 🎉</h3>', "",
            f'<p align="center">Final blow: <b>{last["san"]}</b> by <a href="https://github.com/{last["user"]}">{last["user"]}</a> · '
            f'{len(moves)} moves · {len(players)} player{"s" if len(players) != 1 else ""}</p>', "",
            "<details>", "<summary><b>📜 Replay the whole game</b></summary>", "<br>", "", f"`{record}`", "",
            "Played by " + ", ".join(f"[{u}](https://github.com/{u})" for u in players), "", "</details>", ""]


def link(state, uci, label):
    title = quote(f"chess|{state['game']}|{len(state['moves'])}|{uci}", safe="")
    body = quote("Just press Create. Don't change the title. The board updates in about a minute.")
    return f"[{label}](https://github.com/{REPO}/issues/new?title={title}&body={body})"


def section(state, image):
    board = board_of(state)
    side = "White ⚪" if board.turn else "Black ⚫"
    check = " You're in **check**!" if board.is_check() else ""
    finished = None if state["moves"] else state.get("finished")
    out = [START, "## 🎁 Did you scroll to the end? Here's your treat", "", "### ♟️ Community chess", "",
           f"**Game {state['game']} · {side} to move{' and open the new game' if finished else ''}.**{check} Anyone can play: pick a move, press **Create** on the page that opens, "
           "and the board updates in about a minute. One move per turn, so you can't play twice in a row.", "",
           f'<p align="center"><img src="{image}" width="420" alt="Chess board, {side.split()[0]} to move"></p>', ""]
    if finished:
        out[-2] = f'<p align="center"><img src="{image}" width="420" alt="{finished["winner"]}: final position of game {finished["game"]}"></p>'
        out += finale_text(finished)
    elif state["last_result"]:
        out += [f"🏆 {state['last_result']}", ""]
    groups = {}
    for move in board.legal_moves:
        groups.setdefault(move.from_square, []).append(move)
    out += ["<details open>", "<summary><b>👉 Make your move</b></summary>", "<br>", "", "| Piece | Move to |", "| :-- | :-- |"]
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
    finished = None if state["moves"] else state.get("finished")
    (ROOT / image).write_text(finale_svg(finished) if finished else board_svg(board))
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
