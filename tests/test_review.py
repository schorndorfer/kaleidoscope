"""The critic and the judge see only what they're given (pl-gh3). These don't start Claude:
they check what it would be given, how it would be started, and that a run which strayed, or
whose answer doesn't hold together, is refused."""

import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

spec = importlib.util.spec_from_file_location(
    "review", Path(__file__).parent.parent / "tools" / "review.py"
)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


@pytest.fixture
def frames(tmp_path):
    """Two frames whose names and metadata give away how they were made."""
    out = []
    for name in ("after-fixing-the-vault.png", "before.png"):
        info = PngInfo()
        info.add_text("comment", "the builder's note")
        Image.new("RGB", (40, 30), "teal").save(tmp_path / name, pnginfo=info)
        out.append(tmp_path / name)
    return out


def names(folder):
    return sorted(p.name for p in folder.iterdir())


def test_the_critics_folder_holds_only_frames_under_neutral_names(frames):
    folder, real = review.pack({"frame": frames, "exemplar": frames[:1]})
    assert names(folder) == ["exemplar-01.png", "frame-01.png", "frame-02.png"]
    assert real["frame-01.png"] == str(frames[0])
    assert not folder.is_relative_to(review.ROOT)
    for p in folder.iterdir():
        assert b"builder" not in p.read_bytes()


def test_the_rubric_comes_from_the_standard():
    text = review.critic_instructions()
    assert "1. **The light performs.**" in text
    assert "10. **Beside Persia.**" in text
    assert "sounds like its shape" not in text  # a still can't show it
    assert "Faithful where it claims" not in text  # it isn't told what is claimed
    assert "Gates" not in text
    assert "{rubric}" not in text


def test_claude_is_started_with_nothing_of_the_project(tmp_path):
    command = review.command("instructions", {"type": "object"})
    for flag in ("--safe-mode", "--restricted", "--strict-mcp-config", "--no-session-persistence"):
        assert flag in command
    assert command[command.index("--tools") + 1] == "Read"
    assert command[command.index("--permission-prompts") + 1] == "none"
    assert command[command.index("--system-prompt") + 1] == "instructions"
    assert "--add-dir" not in command


def use(tool, **arguments):
    content = [{"type": "tool_use", "name": tool, "input": arguments}]
    return {"type": "assistant", "message": {"content": content}}


def test_it_reports_what_was_read(tmp_path):
    events = [use("Read", file_path=str(tmp_path / "frame-01.png")), use("Read", file_path="b.png")]
    assert review.files_read(events, tmp_path) == ["frame-01.png", "b.png"]


@pytest.mark.parametrize(
    "event",
    [
        use("Read", file_path="/etc/hosts"),
        use("Read", file_path="../notes.md"),
        use("Bash", command="ls"),
    ],
)
def test_a_run_that_strayed_is_refused(event, tmp_path):
    with pytest.raises(review.Strayed):
        review.files_read([event], tmp_path)


def scores(frame="frame-01.png", **changed):
    lines = {str(n): 4 for n in (1, 2, 3, 4, 6, 7, 8, 10)} | changed
    return [{"frame": frame, "line": int(n), "score": s, "why": "-"} for n, s in lines.items()]


def test_a_whole_answer_passes_and_gets_its_real_names():
    defect = {"frame": "frame-01.png", "line": 3, "what": "flat plaster", "where": "left wall"}
    answer = {"scores": scores(**{"3": 2, "4": None}), "defects": [defect]}
    out = review.check_critic(
        answer, {"frame-01.png": "/x/hall.png", "exemplar-01.png": "/x/e.png"}
    )
    assert {s["frame"] for s in out["scores"]} == {"/x/hall.png"}
    assert out["defects"][0]["frame"] == "/x/hall.png"


def test_frames_named_without_their_extension_are_found():
    """Critics often answer "frame-01" for frame-01.png (pl-537)."""
    defect = {"frame": "frame-01", "line": 3, "what": "flat plaster", "where": "left wall"}
    answer = {"scores": scores("frame-01", **{"3": 2}), "defects": [defect]}
    out = review.check_critic(answer, {"frame-01.png": "/x/hall.png"})
    assert {s["frame"] for s in out["scores"]} == {"/x/hall.png"}
    assert out["defects"][0]["frame"] == "/x/hall.png"


@pytest.mark.parametrize(
    "answer",
    [
        {"scores": scores()[:-1], "defects": []},  # a line not scored
        {"scores": scores() + scores("frame-01")[:1], "defects": []},  # twice, under two names
        {"scores": scores() + scores()[:1], "defects": []},  # a line scored twice
        {"scores": scores(**{"9": 4}), "defects": []},  # a line it can't judge
        {"scores": scores("frame-09.png"), "defects": []},  # a frame it wasn't given
        {"scores": scores(**{"3": 2}), "defects": []},  # a low score with no defect
    ],
)
def test_a_critics_answer_that_doesnt_hold_together_is_refused(answer):
    with pytest.raises(ValueError):
        review.check_critic(answer, {"frame-01.png": "/x/hall.png"})


def test_the_whole_run(frames, tmp_path, monkeypatch):
    """With a stand-in for Claude that reads its frames and answers."""
    answer = {"verdict": "gone", "why": "the seam has closed"}
    log = [
        use("Read", file_path="old.png"),
        use("Read", file_path="new.png"),
        {"type": "result", "subtype": "success", "is_error": False, "structured_output": answer},
    ]
    fake = tmp_path / "claude"
    body = "\n".join(json.dumps(e) for e in log)
    fake.write_text(f"#!/bin/sh\ncat <<'END'\n{body}\nEND\n")
    fake.chmod(0o755)
    monkeypatch.setattr(review, "CLAUDE", str(fake))
    out = review.judge("A seam in the vault", frames[1], frames[0])
    assert out["verdict"] == "gone"
    assert out["read"] == ["old.png", "new.png"]


def test_a_judge_that_didnt_look_at_both_is_refused(frames, monkeypatch):
    answer = {"verdict": "gone", "why": "trust me"}
    monkeypatch.setattr(review, "run", lambda *a: (answer, ["new.png"]))
    with pytest.raises(ValueError, match="old.png"):
        review.judge("A seam in the vault", frames[1], frames[0])
