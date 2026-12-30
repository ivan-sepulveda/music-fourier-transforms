# music-fourier-transforms

Find the musical notes in a sound using Fourier transforms.

```
pip install numpy soundfile matplotlib

python music_fourier.py demo
python music_fourier.py analyze "tracks/05.Dos Gardenias.flac" --start 20 --duration 10
```

Add `--plot chart.png` to save a chart. Defaults such as `SAMPLE_SIZE_MS` are at
the top of `music_fourier.py`. The notebooks are the original experiments that
the script grew out of.
