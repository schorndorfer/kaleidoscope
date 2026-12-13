"""The critic and the judge (docs/worlds/process.md), each a Claude of its own that sees only
its pictures and its instructions (.agents/skills/world/critic.md and judge.md):

    uv run python tools/review.py critic --frames a.png b.png --exemplars best.png --out r.json
    uv run python tools/review.py judge --defect "A seam ..." --old a.png --new b.png --out r.json

Each run gets a new folder outside the repository: the pictures re-saved without metadata,
under neutral names. Claude starts there as a separate process, with no project instructions,
git history, memory, plugins or connectors, and one tool, Read, confined to that folder. (A
subagent of the builder's session would be given the repository's instructions and recent
commits.) Afterwards the log of what it read is checked: a run that strayed is refused, and so
is an answer that doesn't hold together. It uses your Claude account.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / ".agents" / "skills" / "world"
STANDARD = ROOT / "docs" / "worlds" / "standard.md"
CLAUDE = "claude"
RUBRIC = range(1, 11)  # its lines
# A still can't show 5 (its sound), and the critic isn't told what 9 asks about (what the place
# says it draws from); asked anyway, it answered 9 from what it happened to know.
LINES = [n for n in RUBRIC if n not in (5, 9)]
TIMEOUT = 1200  # seconds


def _record(**properties: Any) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


_TEXT = {"type": "string"}
_LINE = {"type": "integer", "enum": LINES}
_SCORE = {"type": ["integer", "null"], "minimum": 1, "maximum": 5}
CRITIC = _record(
    scores={"type": "array", "items": _record(frame=_TEXT, line=_LINE, score=_SCORE, why=_TEXT)},
    defects={"type": "array", "items": _record(frame=_TEXT, line=_LINE, what=_TEXT, where=_TEXT)},
)
VERDICTS = ["gone", "still there", "hidden", "can't tell"]
JUDGE = _record(verdict={"type": "string", "enum": VERDICTS}, why=_TEXT)


class Strayed(RuntimeError):
    """The run used something it wasn't given."""


def _copy(source: Path, to: Path) -> None:
    """The picture's pixels alone: no metadata."""
    with Image.open(source) as im:
        rgb = im.convert("RGB")
    clean = Image.new("RGB", rgb.size)
    clean.paste(rgb)
    clean.save(to)


def _folder() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="review-")).resolve()
    if folder.is_relative_to(ROOT):
        raise RuntimeError(f"{folder} is inside the repository")
    return folder


def pack(groups: Mapping[str, Sequence[Path]]) -> tuple[Path, dict[str, str]]:
    """A new folder of the pictures, named by group and number; and each one's real path."""
    folder, real = _folder(), {}
    for group, sources in groups.items():
        for i, source in enumerate(sources, 1):
            name = f"{group}-{i:02d}.png"
            _copy(source, folder / name)
            real[name] = str(source)
    return folder, real


def critic_instructions() -> str:
    """critic.md with the standard's rubric in it: the LINES a still can show, as numbered there."""
    section = STANDARD.read_text().split("## Rubric for the critic", 1)[1]
    lines = re.findall(r"^\d+\. \*\*.+$", section, flags=re.M)
    if [int(line.split(".")[0]) for line in lines] != list(RUBRIC):
        raise ValueError("the rubric's lines have changed: change RUBRIC and LINES too")
    lines = [line for n, line in zip(RUBRIC, lines, strict=True) if n in LINES]
    return (SKILL / "critic.md").read_text().replace("{rubric}", "\n".join(lines))


def command(instructions: str, schema: dict[str, Any]) -> list[str]:
    return [
        CLAUDE, "--print", "--safe-mode", "--restricted", "--strict-mcp-config",
        "--no-session-persistence", "--permission-prompts", "none", "--tools", "Read",
        "--system-prompt", instructions, "--json-schema", json.dumps(schema),
        "--output-format", "stream-json", "--verbose",
    ]  # fmt: skip


def files_read(events: Sequence[dict[str, Any]], folder: Path) -> list[str]:
    """The files the run read, in order. Raises Strayed if it used anything else."""
    read = []
    for event in events:
        if event.get("type") != "assistant":
            continue
        for block in event["message"]["content"]:
            if block["type"] != "tool_use" or block["name"] == "StructuredOutput":
                continue
            if block["name"] != "Read":
                raise Strayed(f"it used {block['name']}: {block['input']}")
            path = (folder / block["input"]["file_path"]).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise Strayed(f"it tried to read {path}")
            read.append(str(path.relative_to(folder.resolve())))
    return read


def run(instructions: str, schema: dict[str, Any], folder: Path, ask: str) -> tuple[Any, list[str]]:
    """Claude's answer, and the files it read. The log stays beside the folder."""
    done = subprocess.run(
        command(instructions, schema),
        input=ask,
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
    )
    log = folder.with_suffix(".jsonl")
    log.write_text(done.stdout)
    print(f"its folder: {folder}\nits log: {log}", file=sys.stderr)
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    read = files_read(events, folder)
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if result is None or result.get("is_error") or result.get("structured_output") is None:
        raise RuntimeError(f"no answer: {result or done.stderr}")
    return result["structured_output"], read


def _named(answer: dict[str, Any], real: Mapping[str, str]) -> dict[str, Any]:
    """The answer with each frame under its file's name: critics often drop the extension
    ("frame-01" for frame-01.png), sometimes only in part of an answer (pl-537)."""

    def name(frame: str) -> str:
        return frame + ".png" if frame not in real and frame + ".png" in real else frame

    return answer | {
        k: [x | {"frame": name(x["frame"])} for x in answer[k]] for k in ("scores", "defects")
    }


def check_critic(answer: dict[str, Any], real: Mapping[str, str]) -> dict[str, Any]:
    """The critic's answer with the frames' real paths, if it scores every frame on every line
    once and has a defect for every score below 3. A frame may be named with or without its
    extension; scored under both, it has been scored twice."""
    answer = _named(answer, real)
    wanted = {(f, n) for f in real if f.startswith("frame-") for n in LINES}
    scored = Counter((s["frame"], s["line"]) for s in answer["scores"])
    if set(scored) != wanted or max(scored.values()) > 1:
        wrong = sorted((set(scored) ^ wanted) | {k for k, n in scored.items() if n > 1})
        raise ValueError(f"not scored once each: {wrong}")
    found = {(d["frame"], d["line"]) for d in answer["defects"]}
    if not found <= wanted:
        raise ValueError(f"defects in frames it wasn't asked about: {sorted(found - wanted)}")
    low = {(s["frame"], s["line"]) for s in answer["scores"] if (s["score"] or 3) < 3}
    if not low <= found:
        raise ValueError(f"low scores with no defect: {sorted(low - found)}")
    return {k: [x | {"frame": real[x["frame"]]} for x in answer[k]] for k in ("scores", "defects")}


def _looked_at(wanted: set[str], read: list[str]) -> None:
    if missed := sorted(wanted - set(read)):
        raise ValueError(f"it answered without looking at {', '.join(missed)}")


def critic(frames: Sequence[Path], exemplars: Sequence[Path]) -> dict[str, Any]:
    folder, real = pack({"frame": frames, "exemplar": exemplars})
    ask = (
        f"Score the frames. The pictures: {', '.join(sorted(real))}. "
        "Name each frame exactly as its file is named, with .png."
    )
    answer, read = run(critic_instructions(), CRITIC, folder, ask)
    _looked_at(set(real), read)
    return check_critic(answer, real) | {"read": read}


def judge(defect: str, old: Path, new: Path) -> dict[str, Any]:
    folder = _folder()
    _copy(old, folder / "old.png")
    _copy(new, folder / "new.png")
    ask = f"Has this defect gone from new.png?\n\n{defect}"
    answer, read = run((SKILL / "judge.md").read_text(), JUDGE, folder, ask)
    _looked_at({"old.png", "new.png"}, read)
    return answer | {"defect": defect, "old": str(old), "new": str(new), "read": read}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    roles = parser.add_subparsers(dest="role", required=True)
    c = roles.add_parser("critic", help="score frames by the rubric and list their defects")
    c.add_argument("--frames", type=Path, nargs="+", required=True)
    c.add_argument("--exemplars", type=Path, nargs="*", default=[])
    j = roles.add_parser("judge", help="decide whether one defect has gone")
    j.add_argument("--defect", required=True)
    j.add_argument("--old", type=Path, required=True)
    j.add_argument("--new", type=Path, required=True)
    for p in (c, j):
        p.add_argument("--out", type=Path, required=True, help="the JSON file to write")
    a = parser.parse_args()
    out = critic(a.frames, a.exemplars) if a.role == "critic" else judge(a.defect, a.old, a.new)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
