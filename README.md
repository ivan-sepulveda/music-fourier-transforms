# music-fourier-transforms

Find the musical notes in a sound using Fourier transforms.

```
pip install numpy soundfile matplotlib av

python music_fourier.py demo
python music_fourier.py analyze "tracks/05.Dos Gardenias.flac" --start 20 --duration 10
```

It reads MP3, M4A, WAV and FLAC files. `Scale Study.ipynb` walks through the same
steps on one recording: put `Scale Study.mp3` in `tracks/`, or change `TRACK_NAME`
and `AUDIO_FORMAT` at the top of the notebook to use another file.

Add `--plot chart.png` to save a chart. Defaults such as `SAMPLE_SIZE_MS` are at
the top of `music_fourier.py`. The notebooks are the original experiments that
the script grew out of.
