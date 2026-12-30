#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare independently decoded MuseScore (A) and bscore (B) against PCM.

Decode at the codec's native rate, e.g. ffmpeg -v error -xerror -i X -c:a
pcm_f32le -f wav A.wav. Use --mp3 for Studio's untagged MP3s. No gain fit,
lag search, removal of quiet samples or common-prefix truncation for SNR.
Exit 0: no regression; 1: regression; 2: invalid/incomparable input.
"""
import argparse
from dataclasses import dataclass
import math
import os
import sys

# One worker, including when NumPy links to a threaded BLAS.
for name in ('OPENBLAS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[name] = '1'

import numpy as np
from scipy import signal
from scipy.io import wavfile
from audio.peaq import peaq
from audio.visqol import visqol

RATE = 48000


def read(path):
    rate, samples = wavfile.read(path)
    if samples.ndim == 1:
        samples = samples[:, None]
    if samples.ndim != 2 or samples.shape[1] not in (1, 2) or not len(samples) or rate <= 0:
        raise ValueError(f'{path}: expected nonempty mono or stereo WAV')
    if samples.dtype.kind == 'i':
        samples = samples.astype(np.float64) / (1 << (samples.dtype.itemsize*8 - 1))
    elif samples.dtype.kind != 'f' or not np.isfinite(samples).all():
        raise ValueError(f'{path}: expected finite floats or signed PCM')
    return rate, samples


def _ceil(n, d):
    return (n+d-1)//d


def _padding(n, rate, hz, length, mp3):
    samples = _ceil(n*hz, rate)
    if not mp3:
        if length != samples:
            raise ValueError(f'expected {samples} frames at {hz} Hz, got {length}')
        return 0, 0
    # lame_encode_flush counts the usable resampler input and the 16-sample
    # filter delay separately. Studio doesn't seek back to fill in the Xing
    # frame. If present it adds a whole silent frame before ENCDELAY + 529.
    coded = n if rate == hz else _ceil(max(0, n-16)*hz, rate) + (16*hz)//rate
    frame = 1152 if hz >= 32000 else 576
    extra = length - _ceil(coded+1152, frame)*frame
    if extra not in (0, frame):
        raise ValueError(f'unexpected MP3 frame count at {hz} Hz: {length}')
    delay = 1105 + extra
    return delay, length-delay-samples


def _resample(x, hz, length):
    if hz == RATE:
        return x.astype(np.float64, copy=False)
    # Apply the same linear-phase low-pass to both decodes. The final
    # fractional source sample was rounded up before decoding.
    return signal.resample_poly(x.astype(np.float64, copy=False), RATE, hz, axis=0,
                                window=('kaiser', 10.0))[:length]


def prepare(original, first, second, mp3=False):
    rate, ref = original
    hz, a = first
    other, b = second
    if hz != other or a.shape[1] != b.shape[1] or a.shape[1] != ref.shape[1]:
        raise ValueError(f'incompatible decodes: A {a.shape} at {hz}, B {b.shape} at {other}, '
                         f'original has {ref.shape[1]} channel(s)')
    head, tail = _padding(len(ref), rate, hz, len(a), mp3)
    # bscore writes gapless metadata. Require the decoder to return the
    # exact input interval, even when Studio's output still has padding.
    _padding(len(ref), rate, hz, len(b), False)
    n = _ceil(len(ref)*RATE, rate)
    end = len(a)-tail
    print(f'decode at {hz} Hz: A {len(a)} frames (delay {head}, padding {tail}), '
          f'B {len(b)} frames; compare {n} at {RATE} Hz')
    return (_resample(ref, rate, n), _resample(a[head:end], hz, n), _resample(b, hz, n))


def snr(ref, deg):
    """Full-signal SNR and mean clipped 20 ms SNR, across all channels.

    Digital silence in the original is excluded only from the segmental
    mean. Include a partial final frame. Exact matches have infinite SNR.
    """
    def energy(x):
        samples = np.einsum('ij,ij->i', x, x)
        return np.add.reduceat(samples, np.arange(0, len(x), RATE//50))

    power, error = energy(ref), energy(ref-deg)
    active = power > 0
    if not active.any():
        raise ValueError('silent reference: SNR undefined')
    with np.errstate(divide='ignore'):
        overall = 10*np.log10(power.sum()/error.sum())
        segments = 10*np.log10(power[active]/error[active])
    return float(overall), float(np.clip(segments, -10, 35).mean())


def loudness(x):
    """BS.1770 integrated loudness in LUFS (mono or stereo, 48 kHz)."""
    sections = [[1.53512485958697, -2.69169618940638, 1.19839281085285,
                 1., -1.69065929318241, .73248077421585],
                [1., -2., 1., 1., -1.99004745483398, .99007225036621]]
    y = signal.sosfilt(sections, x, axis=0)
    hop = RATE//10
    partial = np.einsum('ij,ij->i', y, y)[:len(x)//hop*hop].reshape(-1, hop).mean(axis=1)
    powers = np.convolve(partial, [.25]*4, mode='valid')
    audible = powers[powers > 10**((-70+.691)/10)]
    if not len(audible):
        raise ValueError('loudness below absolute gate')
    gated = audible[audible > audible.mean()*.1]
    return float(-.691 + 10*np.log10(gated.mean()))


@dataclass(frozen=True)
class Scores:
    snr: float
    segmental: float
    odg: float
    mos: float
    lufs: float

    def __str__(self):
        return (f'SNR {self.snr:.6f} dB  segmental {self.segmental:.6f} dB  '
                f'PEAQ {self.odg:.6f} ODG  ViSQOL {self.mos:.6f} MOS  {self.lufs:.6f} LUFS')


def score(ref, deg):
    if ref.shape != deg.shape or len(ref) < 46080:
        raise ValueError('metrics require aligned PCM of at least 0.96 s')
    # Known codec delays are already removed. Use ViSQOL's option to skip
    # global alignment; retain its coarse patch search and fine realignment.
    return Scores(*snr(ref, deg), peaq(ref, deg),
                  visqol(ref.mean(axis=1), deg.mean(axis=1), align=False), loudness(deg))


def compare(a, b, margins):
    failures = []
    for key in ('snr', 'segmental', 'odg', 'mos'):
        if not getattr(b, key) + getattr(margins, key) >= getattr(a, key):
            failures.append(key)
    if not abs(a.lufs-b.lufs) <= margins.lufs:
        failures.append('lufs')
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original')
    parser.add_argument('a')
    parser.add_argument('b')
    parser.add_argument('--mp3', action='store_true', help="remove Studio's MP3 frame padding and delay from A")
    for key in Scores.__annotations__:
        parser.add_argument(f'--{key}-margin', dest=key, type=float, default=0.,
                            help='nonnegative tolerance in the displayed units (default: strict)')
    args = parser.parse_args()
    margins = Scores(*(getattr(args, k) for k in Scores.__annotations__))
    if not all(math.isfinite(m) and m >= 0 for m in vars(margins).values()):
        parser.error('margins must be finite and nonnegative')
    try:
        ref, a, b = prepare(read(args.original), read(args.a), read(args.b), args.mp3)
        print(f'original: {loudness(ref):.6f} LUFS')
        sa = score(ref, a)
        print('A:', sa)
        sb = score(ref, b)
        print('B:', sb)
        failures = compare(sa, sb, margins)
        if failures:
            print('outside margins:', ', '.join(failures))
        return int(bool(failures))
    except (ValueError, OSError, EOFError) as error:
        print(f'audiocomp: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
