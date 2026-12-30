import { useState } from 'react'
import songs from './songs.json'

const VIDEOS = `${import.meta.env.BASE_URL}videos/`
const REPO = 'https://github.com/ivan-sepulveda/music-fourier-transforms'

export default function App() {
  const [song, setSong] = useState(songs[0])

  return (
    <main>
      <header>
        <h1>Music Fourier Transforms</h1>
        <p className="lead">Pick a song and watch a Fourier transform find its notes as it plays.</p>
      </header>

      <fieldset className="picker">
        <legend>Pick a song</legend>
        {songs.map((option) => (
          <label key={option.id}>
            <input type="radio" name="song" checked={option.id === song.id} onChange={() => setSong(option)} />
            <span className="title" lang={option.lang}>{option.title}</span>
            <span className="kind">{option.kind}</span>
          </label>
        ))}
      </fieldset>

      {/* The key makes a new player for each song, so the last one stops. */}
      <video
        key={song.id}
        src={`${VIDEOS}${song.id}.mp4`}
        poster={`${VIDEOS}${song.id}.webp`}
        width={1280}
        height={720}
        controls
        playsInline
        preload="metadata"
        aria-label={`${song.title}: the sound wave above, and the notes found in it below`}
      />

      <section>
        <h2>Reading the video</h2>
        <dl>
          <div>
            <dt>Top half</dt>
            <dd>The sound wave of the whole recording. The orange line marks the moment you are hearing.</dd>
          </div>
          <div>
            <dt>Bottom half</dt>
            <dd>How strong each pitch is at that moment, from low on the left to high on the right. The three strongest are labeled.</dd>
          </div>
        </dl>
      </section>

      <section>
        <h2>How it works</h2>
        <p>A recording only stores how the air pressure changes over time. Every note being played is mixed into that one wave.</p>
        <p>The script cuts the recording into slices of 125 milliseconds and runs a Fourier transform on each one. That splits the slice into the frequencies it is made of. The strongest frequencies are then matched to the nearest notes on a piano, so 440 Hz becomes A4.</p>
      </section>

      <section>
        <h2>Where it gets things wrong</h2>
        <p>An instrument playing one note also sounds quieter, higher frequencies called overtones, and some of those get labeled as notes too. Low notes sit so close together in frequency that two played at once can blur into one. Longer slices separate them better, but lose track of fast playing.</p>
      </section>

      <footer>
        <a href={REPO}>See the code on GitHub</a>
        <a href="/">Back to the portfolio</a>
      </footer>
    </main>
  )
}
