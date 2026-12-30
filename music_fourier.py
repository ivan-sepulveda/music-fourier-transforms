"""Find the musical notes in a sound using Fourier transforms.

This script brings the project's five notebooks together:

    python music_fourier.py demo
        Mix known sine waves, then recover their frequencies.

    python music_fourier.py analyze "tracks/05.Dos Gardenias.flac" --duration 10
        List the strongest notes in each short slice of a recording.

Add --plot FILE.png to either command to save a chart. The settings below are
the defaults; the command-line options override some of them for a single run.

Reads MP3, M4A, WAV and FLAC files.

Requires: pip install numpy soundfile matplotlib av
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from matplotlib.figure import Figure

# --- Settings ---------------------------------------------------------------

SAMPLE_SIZE_MS = 125        # Length of each slice of audio, in milliseconds.
                            # Longer separates low notes better; shorter
                            # follows fast playing better.
TOP_N_NOTES = 3             # Strongest notes to report per slice.
FREQ_MIN_HZ = 27.5          # Ignore anything below A0, the lowest piano key.
FREQ_MAX_HZ = 4200.0        # Ignore anything above C8, the highest piano key.
CHANNEL = 0                 # Channel to read from a stereo file (0 = left).
SILENCE_THRESHOLD = 0.001   # Skip peaks below this fraction of the loudest one.
NOISE_GATE_PERCENT = 0      # Zero out samples quieter than this percentage of
                            # the loudest sample (0 = off). This distorts the
                            # wave, so it can add high notes that aren't there.

# --- Musical constants ------------------------------------------------------

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
A4_HZ = 440.0
A4_MIDI = 69


@dataclass(frozen=True)
class Note:
    """A note on the equal-tempered scale, stored as its MIDI number."""

    midi: int

    @classmethod
    def from_frequency(cls, frequency: float) -> Note:
        """Return the note closest in pitch to a frequency in Hz."""
        if frequency <= 0:
            raise ValueError(f"A note needs a positive frequency, got {frequency}")
        return cls(round(A4_MIDI + 12 * np.log2(frequency / A4_HZ)))

    @property
    def frequency(self) -> float:
        return A4_HZ * 2 ** ((self.midi - A4_MIDI) / 12)

    def __str__(self) -> str:
        return f"{NOTE_NAMES[self.midi % 12]}{self.midi // 12 - 1}"


@dataclass(frozen=True)
class Peak:
    """A frequency that stands out in a spectrum."""

    frequency: float
    amplitude: float

    @property
    def note(self) -> Note:
        return Note.from_frequency(self.frequency)


@dataclass(frozen=True)
class NoteEvent:
    """The notes heard between two moments, strongest first."""

    start: float
    end: float
    notes: tuple[Note, ...]


def is_m4a(path: str | Path) -> bool:
    """M4A files need their own decoder, because soundfile can't open them."""
    return Path(path).suffix.lower() == ".m4a"


def read_samples(path: str | Path) -> np.ndarray:
    """Decode an audio file into an array with one column per channel."""
    if is_m4a(path):
        import av

        with av.open(str(path)) as container:
            to_float = av.AudioResampler(format="fltp")
            blocks = [
                block.to_ndarray()
                for frame in container.decode(audio=0)
                for block in to_float.resample(frame)
            ]
        return np.concatenate(blocks, axis=1).T

    import soundfile

    samples, _ = soundfile.read(str(path), always_2d=True)
    return samples


class Signal:
    """A single-channel sound: its samples and how many there are per second."""

    def __init__(self, samples: np.ndarray, sample_rate: float) -> None:
        self.samples = np.asarray(samples, dtype=float)
        self.sample_rate = sample_rate
        if self.samples.ndim != 1 or self.samples.size == 0:
            raise ValueError("A signal needs one channel with at least one sample")
        if sample_rate <= 0:
            raise ValueError(f"Sample rate must be positive, got {sample_rate}")

    @staticmethod
    def detect_sample_rate(path: str | Path) -> int:
        """Read the sample rate, in Hz, from an audio file's header."""
        if is_m4a(path):
            import av

            with av.open(str(path)) as container:
                return container.streams.audio[0].rate

        import soundfile

        return soundfile.info(str(path)).samplerate

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        start: float = 0.0,
        duration: float | None = None,
        channel: int = CHANNEL,
    ) -> Signal:
        """Load one channel of an audio file, or just a section of it."""
        if not Path(path).is_file():
            raise FileNotFoundError(f"No such file: {path}")
        sample_rate = cls.detect_sample_rate(path)
        samples = read_samples(path)
        length = len(samples) / sample_rate
        if not 0 <= start < length:
            raise ValueError(f"Start must be between 0 and {length:.1f} seconds")
        begin = round(start * sample_rate)
        end = None if duration is None else begin + round(duration * sample_rate)
        if channel >= samples.shape[1]:
            raise ValueError(f"{path} has no channel {channel}")
        return cls(samples[begin:end, channel], sample_rate)

    @classmethod
    def from_tones(
        cls,
        frequencies: Sequence[float],
        duration: float,
        sample_rate: float,
        noise: float = 0.0,
        seed: int | None = None,
    ) -> Signal:
        """Mix equally loud sine waves, with optional random noise."""
        time = np.arange(round(duration * sample_rate)) / sample_rate
        samples = sum(
            (np.sin(2 * np.pi * f * time) for f in frequencies), np.zeros_like(time)
        )
        noise_samples = np.random.default_rng(seed).standard_normal(time.size)
        return cls(samples + noise * noise_samples, sample_rate)

    @property
    def duration(self) -> float:
        return self.samples.size / self.sample_rate

    @property
    def time(self) -> np.ndarray:
        """The moment of each sample, in seconds."""
        return np.arange(self.samples.size) / self.sample_rate

    @cached_property
    def spectrum(self) -> Spectrum:
        return Spectrum(self)

    def noise_gate(self, percent: float) -> Signal:
        """Zero out samples quieter than a percentage of the loudest one."""
        level = np.abs(self.samples)
        gated = np.where(level < level.max() * percent / 100, 0.0, self.samples)
        return Signal(gated, self.sample_rate)

    def slices(self, size_ms: float) -> Iterator[Signal]:
        """Yield back-to-back slices, dropping any incomplete one at the end."""
        step = self.sample_rate * size_ms / 1000
        size = int(step)
        if size < 1:
            raise ValueError(f"A {size_ms} ms slice is shorter than one sample")
        # `step` may not be a whole number. Rounding each start separately stops
        # the error from building up over a long recording.
        for index in range(int((self.samples.size - size) // step) + 1):
            begin = int(index * step)
            yield Signal(self.samples[begin : begin + size], self.sample_rate)

    def low_pass(self, cutoff: float) -> Signal:
        """Remove every frequency above the cutoff."""
        # Half a step of slack keeps the frequency nearest the cutoff.
        return self._keep(lambda f: f <= cutoff + 0.5 / self.duration)

    def isolate(self, frequency: float) -> Signal:
        """Keep only the component closest to a frequency."""
        return self._keep(
            lambda f: np.arange(f.size) == np.abs(f - frequency).argmin()
        )

    def _keep(self, choose) -> Signal:
        """Rebuild the signal from only the frequencies that `choose` selects."""
        transform = np.fft.rfft(self.samples)
        frequencies = np.fft.rfftfreq(self.samples.size, 1 / self.sample_rate)
        transform[~choose(frequencies)] = 0
        rebuilt = np.fft.irfft(transform, n=self.samples.size)
        return Signal(rebuilt, self.sample_rate)


class Spectrum:
    """How strongly each frequency is present in a signal."""

    def __init__(self, signal: Signal) -> None:
        size = signal.samples.size
        # A Hann window fades the edges to zero, so cutting a slice out of a
        # longer sound doesn't smear energy across unrelated frequencies.
        window = 0.5 * (1 - np.cos(2 * np.pi * np.arange(size) / size))
        self.frequencies = np.fft.rfftfreq(size, 1 / signal.sample_rate)
        self.amplitudes = np.abs(np.fft.rfft(signal.samples * window))

    @property
    def resolution(self) -> float:
        """The gap between neighbouring frequencies, in Hz."""
        return float(self.frequencies[1])

    def peaks(
        self,
        count: int,
        freq_min: float = 0.0,
        freq_max: float = np.inf,
        min_amplitude: float = 0.0,
    ) -> list[Peak]:
        """Return the strongest peaks, loudest first.

        Only local maxima count. One loud tone also raises the frequencies on
        either side of it, and those are not separate tones.
        """
        a = self.amplitudes
        is_peak = (a[1:-1] > a[:-2]) & (a[1:-1] >= a[2:]) & (a[1:-1] > min_amplitude)
        peaks = [self._refine(i) for i in np.flatnonzero(is_peak) + 1]
        in_range = [p for p in peaks if freq_min <= p.frequency <= freq_max]
        return sorted(in_range, key=lambda p: p.amplitude, reverse=True)[:count]

    def _refine(self, i: int) -> Peak:
        """Fit a parabola through a peak to place it between FFT steps."""
        tiny = np.finfo(float).tiny
        left, middle, right = np.log(self.amplitudes[i - 1 : i + 2] + tiny)
        offset = 0.5 * (left - right) / (left - 2 * middle + right)
        return Peak(
            frequency=float((i + offset) * self.resolution),
            amplitude=float(self.amplitudes[i]),
        )


class NoteExtractor:
    """Turn a signal into a sequence of notes, one short slice at a time."""

    def __init__(
        self,
        sample_size_ms: float = SAMPLE_SIZE_MS,
        top_n: int = TOP_N_NOTES,
        freq_min: float = FREQ_MIN_HZ,
        freq_max: float = FREQ_MAX_HZ,
        silence_threshold: float = SILENCE_THRESHOLD,
    ) -> None:
        self.sample_size_ms = sample_size_ms
        self.top_n = top_n
        self.freq_min = freq_min
        self.freq_max = freq_max
        self.silence_threshold = silence_threshold

    def peaks_by_slice(self, signal: Signal) -> list[list[Peak]]:
        """Return the strongest peaks of each slice, at most one per note."""
        spectra = [part.spectrum for part in signal.slices(self.sample_size_ms)]
        loudest = max((s.amplitudes.max() for s in spectra), default=0.0)
        return [self._top_peaks(s, loudest * self.silence_threshold) for s in spectra]

    def extract(self, signal: Signal) -> list[NoteEvent]:
        """Return the notes over time, joining neighbouring slices that match."""
        step = self.sample_size_ms / 1000
        events: list[NoteEvent] = []
        for index, peaks in enumerate(self.peaks_by_slice(signal)):
            notes = tuple(peak.note for peak in peaks)
            start, end = index * step, (index + 1) * step
            if events and events[-1].notes == notes:
                events[-1] = NoteEvent(events[-1].start, end, notes)
            else:
                events.append(NoteEvent(start, end, notes))
        return [event for event in events if event.notes]

    def _top_peaks(self, spectrum: Spectrum, min_amplitude: float) -> list[Peak]:
        loudest_per_note: dict[Note, Peak] = {}
        for peak in spectrum.peaks(
            spectrum.frequencies.size, self.freq_min, self.freq_max, min_amplitude
        ):
            loudest_per_note.setdefault(peak.note, peak)
        return list(loudest_per_note.values())[: self.top_n]


class Plotter:
    """Draw charts of signals and spectra, returned as matplotlib figures."""

    LINE = "#257de0"
    TEXT = "#191919"
    MUTED = "#666666"
    GRID = "#e6e6e6"

    def components(
        self, signal: Signal, parts: dict[str, Signal], seconds: float
    ) -> Figure:
        """Draw a signal above the components recovered from it."""
        rows = {"Original": signal, **parts}
        figure, axes = self._figure(len(rows), height=1.6 * len(rows), sharex=True)
        for axis, (title, row) in zip(axes, rows.items()):
            shown = row.time < seconds
            axis.plot(row.time[shown], row.samples[shown], color=self.LINE, lw=1.5)
            self._style(axis, title)
        axes[-1].set_xlabel("Time (seconds)", color=self.MUTED)
        return figure

    def spectrum(
        self, spectrum: Spectrum, peaks: Sequence[Peak], title: str
    ) -> Figure:
        """Draw a spectrum with its strongest notes labelled."""
        figure, (axis,) = self._figure(1, height=4.5)
        scale = spectrum.amplitudes.max() or 1.0
        shown = (spectrum.frequencies >= FREQ_MIN_HZ) & (
            spectrum.frequencies <= FREQ_MAX_HZ
        )
        axis.plot(
            spectrum.frequencies[shown],
            spectrum.amplitudes[shown] / scale,
            color=self.LINE,
            lw=1.5,
        )
        for peak in peaks:
            axis.annotate(
                str(peak.note),
                (peak.frequency, peak.amplitude / scale),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                color=self.TEXT,
            )
        self._style(axis, title)
        axis.set_xscale("log")
        ticks = [Note(midi) for midi in range(24, 109, 12)]  # C1 to C8
        axis.set_xticks([n.frequency for n in ticks], [str(n) for n in ticks])
        axis.minorticks_off()
        axis.set_ylim(0, 1.12)
        axis.set_xlabel("Pitch", color=self.MUTED)
        axis.set_ylabel("Relative strength", color=self.MUTED)
        return figure

    @staticmethod
    def _figure(rows: int, height: float, **options):
        from matplotlib.figure import Figure

        figure = Figure(figsize=(10, height), layout="constrained")
        return figure, figure.subplots(rows, squeeze=False, **options)[:, 0]

    def _style(self, axis, title: str) -> None:
        axis.set_title(title, loc="left", color=self.TEXT, fontsize=11)
        axis.grid(axis="y", color=self.GRID, lw=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=self.MUTED, length=0)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color(self.GRID)


# --- Commands ---------------------------------------------------------------


def save(figure: Figure, path: str | Path) -> None:
    figure.savefig(path, dpi=160)
    print(f"Saved {path}")


def frequencies(peaks: Sequence[Peak]) -> list[float]:
    """Return the frequencies of some peaks, lowest first."""
    return sorted(peak.frequency for peak in peaks)


def run_demo(plot: str | None = None) -> None:
    """Repeat the practice notebooks: hide known tones, then find them again."""
    chord = Signal.from_tones([261.63, 329.63, 392.0], 0.4, 1000, noise=0.01, seed=0)
    demos = [
        ("Slow wave with noise", Signal.from_tones([0.2], 10, 20, 0.25, seed=0), 1),
        ("A4 with heavy noise", Signal.from_tones([440], 0.1, 1000, 0.5, seed=0), 1),
        ("Three mixed waves", Signal.from_tones([0.2, 0.5, 0.9], 10, 20), 3),
        ("C major chord", chord, 3),
    ]
    for name, signal, tone_count in demos:
        found = signal.spectrum.peaks(tone_count)
        print(f"{name}: {', '.join(f'{f:.2f} Hz' for f in frequencies(found))}")

    tones = frequencies(chord.spectrum.peaks(3))
    print(f"Chord notes: {' '.join(str(Note.from_frequency(f)) for f in tones)}")
    if plot:
        parts = {
            f"{Note.from_frequency(f)} ({f:.1f} Hz)": chord.isolate(f) for f in tones
        }
        save(Plotter().components(chord, parts, seconds=0.05), plot)


def run_analyze(args: argparse.Namespace) -> None:
    """List the notes in a recording."""
    signal = Signal.from_file(args.file, args.start, args.duration)
    if args.noise_gate:
        signal = signal.noise_gate(args.noise_gate)
    extractor = NoteExtractor(args.sample_size_ms, args.top)

    print(f"Sample rate: {signal.sample_rate} Hz")
    print(f"Slices: {args.sample_size_ms:g} ms each, {signal.duration:.1f} s in total")
    for event in extractor.extract(signal):
        start, end = args.start + event.start, args.start + event.end
        print(f"{start:8.3f} - {end:8.3f} s  {' '.join(map(str, event.notes))}")

    if args.plot:
        slices = list(signal.slices(args.sample_size_ms))
        if not slices:
            raise ValueError("The section is shorter than one slice")
        loudest = max(
            range(len(slices)), key=lambda i: slices[i].spectrum.amplitudes.max()
        )
        moment = args.start + loudest * args.sample_size_ms / 1000
        figure = Plotter().spectrum(
            slices[loudest].spectrum,
            extractor.peaks_by_slice(signal)[loudest],
            title=f"Loudest slice, at {moment:.2f} s",
        )
        save(figure, args.plot)


def positive(kind: type):
    """Make an argparse type that accepts only numbers above zero."""

    def parse(text: str):
        value = kind(text)
        if value <= 0:
            raise argparse.ArgumentTypeError(f"{text} is not above zero")
        return value

    parse.__name__ = kind.__name__
    return parse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Find the musical notes in a sound using Fourier transforms."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    demo = commands.add_parser("demo", help="recover known tones from generated waves")
    demo.add_argument("--plot", metavar="PNG", help="save a chart of the chord")

    analyze = commands.add_parser("analyze", help="list the notes in an audio file")
    analyze.add_argument("file", help="MP3, M4A, WAV or FLAC file")
    analyze.add_argument("--start", type=float, default=0.0, help="start, in seconds")
    analyze.add_argument(
        "--duration", type=positive(float), help="seconds to read (default: all)"
    )
    analyze.add_argument(
        "--sample-size-ms", type=positive(float), default=SAMPLE_SIZE_MS,
        help="slice length (default: %(default)s)",
    )
    analyze.add_argument(
        "--top", type=positive(int), default=TOP_N_NOTES,
        help="notes per slice (default: %(default)s)",
    )
    analyze.add_argument(
        "--noise-gate", type=float, default=NOISE_GATE_PERCENT, metavar="PERCENT",
        help="silence samples below this percentage of the loudest",
    )
    analyze.add_argument("--plot", metavar="PNG", help="save the loudest spectrum")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "demo":
            run_demo(args.plot)
        else:
            run_analyze(args)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
