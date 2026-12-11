"""The hall's windows as sentences (pl-0z9.3): one per window, kept between visits."""

import pytest

from persian_light.persia.sentences import kept, parse_sentence, sentence


def test_a_sentence_names_the_window_and_the_design():
    assert sentence(2, "6.6.6", 30.0, "Kashan") == "east-3:6.6.6:30:Kashan"
    assert sentence(None, "4.8.8", 62.5, "Shiraz") == "east:4.8.8:62.5:Shiraz"
    assert sentence(0, "penrose", 36.25, "Isfahan") == "east-1:penrose:36.25:Isfahan"


def test_it_reads_back_what_it_writes():
    for args in [(2, "6.6.6", 30.0, "Kashan", 1.0), (None, "4.8.8", 62.5, "Shiraz", 0.55)]:
        assert parse_sentence(sentence(*args)) == args


def test_scale_is_its_fifth_word_and_one_by_default():
    """pl-0z9.4: the stars' size relative to the glass's own. Records kept before it read as 1."""
    assert sentence(2, "6.6.6", 30.0, "Kashan", 0.6) == "east-3:6.6.6:30:Kashan:0.6"
    assert sentence(2, "6.6.6", 30.0, "Kashan", 1.0) == "east-3:6.6.6:30:Kashan"
    assert parse_sentence("east-3:6.6.6:30:Kashan")[4] == 1.0
    assert parse_sentence("east-3:6.6.6:30:Kashan:0.45")[4] == 0.45


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "east-3:6.6.6:30",
        "west-1:6.6.6:30:Kashan",
        "east-0:6.6.6:30:Kashan",
        "east-x:a:b:c",
        "east-3:6.6.6:30:Kashan:0",
        "east-3:6.6.6:30:Kashan:x",
        "east-3:6.6.6:30:Kashan:0.5:1",
    ],
)
def test_it_refuses_what_isnt_a_sentence(bad):
    with pytest.raises(ValueError):
        parse_sentence(bad)


def test_the_record_keeps_the_last_word_for_each_window():
    record = kept([], "east-3:6.6.6:30:Kashan")
    record = kept(record, "east-4:4.8.8:70:Isfahan")
    record = kept(record, "east-3:4.4.4.4:45:Shiraz")
    assert record == ["east-4:4.8.8:70:Isfahan", "east-3:4.4.4.4:45:Shiraz"]
    # A sentence for all of them covers whatever was there.
    assert kept(record, "east:6.6.6:30:Kashan") == ["east:6.6.6:30:Kashan"]
    assert kept(["east:6.6.6:30:Kashan"], "east-1:4.8.8:62:Shiraz") == [
        "east:6.6.6:30:Kashan",
        "east-1:4.8.8:62:Shiraz",
    ]


CASES = {
    "write": [
        [2, "6.6.6", 30.0, "Kashan"],
        [None, "4.8.8", 62.5, "Shiraz"],
        [0, "penrose", 36.25, "Isfahan"],
        [3, "4.8.8", 70.0, "Shiraz", 0.6],
        [5, "6.6.6", 30.0, "Kashan", 0.55],
        [1, "3.12.12", 45.5, "Isfahan", 1.0],
    ],
    "read": [
        "east-3:6.6.6:30:Kashan",
        "east:4.8.8:62.5:Shiraz",
        "",
        "east-3:6.6.6:30",
        "west-1:a:1:b",
        "east-0:a:1:b",
        "east-3:6.6.6:30:Kashan:0.45",
        "east-3:6.6.6:30:Kashan:0",
        "east-3:6.6.6:30:Kashan:-1",
        "east-3:6.6.6:30:Kashan:x",
        "east-3:6.6.6:30:Kashan:0.5:1",
    ],
    "keep": [
        "east-3:6.6.6:30:Kashan",
        "east-4:4.8.8:70:Isfahan",
        "east-3:4.4.4.4:45:Shiraz",
        "east:6.6.6:30:Kashan",
        "east-1:4.8.8:62:Shiraz",
    ],
}


def _reference():
    def read(s):
        try:
            return list(parse_sentence(s))
        except ValueError:
            return None

    records, record = [], []
    for s in CASES["keep"]:
        record = kept(record, s)
        records.append(record)
    return {
        "write": [sentence(*c) for c in CASES["write"]],
        "read": [read(s) for s in CASES["read"]],
        "keep": records,
    }


def test_the_web_viewer_says_the_same():
    import json
    import subprocess
    from pathlib import Path

    root = Path(__file__).parent.parent
    if not (root / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    run = subprocess.run(
        ["node", str(root / "tools" / "web_sentences.mjs"), json.dumps(CASES)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout) == _reference()


def test_godot_says_the_same():
    import json
    import subprocess
    from pathlib import Path

    root = Path(__file__).parent.parent
    godot = Path("/Applications/Godot.app/Contents/MacOS/Godot")
    if not godot.exists():
        pytest.skip("Godot isn't installed")
    command = [
        godot,
        "--headless",
        "--path",
        root / "godot",
        "--script",
        root / "tools" / "godot_sentences.gd",
    ]
    run = subprocess.run(
        [str(c) for c in command] + ["--", json.dumps(CASES)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    said = [
        x.removeprefix("PL sentences ")
        for x in run.stdout.splitlines()
        if x.startswith("PL sentences ")
    ]
    assert said, run.stdout[-2000:] + run.stderr[-2000:]
    assert json.loads(said[0]) == _reference()
