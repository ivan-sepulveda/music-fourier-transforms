# music-fourier-transforms

Find the musical notes in a sound using Fourier transforms.

```
pip install numpy soundfile matplotlib av

python music_fourier.py demo
python music_fourier.py analyze "tracks/Scale Study.mp3" --start 20 --duration 10
```

It reads MP3, M4A, WAV and FLAC files. `Scale Study.ipynb` walks through the same
steps on one recording. Change `TRACK_NAME` and `AUDIO_FORMAT` at the top of the
notebook to use another file from `tracks/`.

`Waveform and Notes Video.ipynb` turns a recording into a video, with the audio wave on
top and the notes being heard underneath. It saves the video in `videos/`.

Add `--plot chart.png` to save a chart. Defaults such as `SAMPLE_SIZE_MS` are at
the top of `music_fourier.py`. The notebooks are the original experiments that
the script grew out of.

## Portfolio page

The page lets visitors pick one of three songs and watch its video.

```
npm install
npm run dev      # opens under /music-fourier-transforms/
npm run build    # writes the page to dist/
```

Every push to `main` builds the page and copies it to the
[portfolio](https://github.com/ivan-sepulveda/portfolio) repo, which serves it at
`portfolio.iesepulveda.com/music-fourier-transforms/`. The workflow
(`.github/workflows/publish.yml`) signs in with a deploy key for the portfolio repo,
stored here as the `PORTFOLIO_DEPLOY_KEY` secret.

To change the songs, edit `src/songs.json`, put an MP3 named after each title in
`tracks/`, and run `npm run videos`. It uses the code in
`Waveform and Notes Video.ipynb`, so adjustments made there show up on the page.
Two of the songs' recordings aren't in this repo, only their videos.
