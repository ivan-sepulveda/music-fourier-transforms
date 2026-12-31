"""Make the portfolio page's videos from the recordings in tracks/.

    npm run videos                          every song in src/songs.json
    npm run videos -- stepwise-practice     just one

This runs the code in "Waveform and Notes Video.ipynb", so adjustments made there
carry over. Only the settings in OVERRIDES differ, to match the page's dark colors.

Each song needs an MP3 in tracks/ named after its title in src/songs.json. The
video and its still picture go in public/videos/.

Requires: pip install numpy soundfile matplotlib av jupyter
"""

import json
import os
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = ROOT / "Waveform and Notes Video.ipynb"
OUTPUT = ROOT / "public" / "videos"
POSTER_MOMENT = 5.0     # The moment shown before the video plays, in seconds

BACKGROUND = "#070d1a"
OVERRIDES = {
    "AUDIO_FORMAT": "mp3",
    "START": 0.0,
    "DURATION": None,
    "WAVE_COLOR": "#22d3ee",
    "NOTES_COLOR": "#22d3ee",
    "PLAYHEAD_COLOR": "#fb923c",
    "TEXT": "#dbe4f3",
    "MUTED": "#8b9aba",
    "GRID": "#1f2d4d",
}


def find_recording(title: str) -> Path | None:
    """Find a song's MP3, however its accents were saved in the file name."""
    wanted = unicodedata.normalize("NFC", title)
    for path in (ROOT / "tracks").glob("*.mp3"):
        if unicodedata.normalize("NFC", path.stem) == wanted:
            return path
    return None


def run_notebook(track_name: str) -> dict:
    """Run the notebook's code for one recording and return its variables."""
    settings = {**OVERRIDES, "TRACK_NAME": track_name}
    variables: dict = {"__name__": "notebook"}
    for cell in json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]:
        if cell["cell_type"] != "code":
            continue
        lines = "".join(cell["source"]).splitlines()
        code = "\n".join(line for line in lines if not line.startswith("%"))
        exec(compile(code, NOTEBOOK.name, "exec"), variables)
        variables.update(settings)      # Replace what this cell has just set
    return variables


def main() -> None:
    import matplotlib
    from PIL import Image

    os.chdir(ROOT)                      # The notebook uses paths from here
    sys.path.insert(0, str(ROOT))       # and imports music_fourier.py
    matplotlib.rcParams["figure.facecolor"] = BACKGROUND
    matplotlib.rcParams["axes.facecolor"] = BACKGROUND

    songs = json.loads((ROOT / "src" / "songs.json").read_text(encoding="utf-8"))
    wanted = sys.argv[1:]
    unknown = set(wanted) - {song["id"] for song in songs}
    if unknown:
        sys.exit(f"Not in src/songs.json: {', '.join(sorted(unknown))}")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    missing = []
    for song in songs:
        if wanted and song["id"] not in wanted:
            continue
        recording = find_recording(song["title"])
        if recording is None:
            missing.append(song["title"])
            continue
        result = run_notebook(recording.stem)
        shutil.copyfile(result["output"], OUTPUT / f"{song['id']}.mp4")
        poster = Image.fromarray(result["VideoFrame"]().draw(POSTER_MOMENT))
        poster.save(OUTPUT / f"{song['id']}.webp", quality=85)

    for title in missing:
        print(f"Skipped {title}: there is no tracks/{title}.mp3")
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
