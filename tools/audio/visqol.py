"""ViSQOL audio mode, 48 kHz mono. Not the speech-mode MOS mapping.

Python port of google/visqol a1598b143e73441b19d7ca054f55cd8f920565bf
(conformance 333). Copyright 2019 Google LLC, Andrew Hines; 2021 Google LLC.
Apache-2.0, see VISQOL-LICENSE. libsvm_nu_svr_model.txt is the model from
that revision with trailing spaces removed. No libsvm or ViSQOL needed.
"""
from functools import cache
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy import ndimage, signal

RATE = 48000
WINDOW = 3840  # 80 ms
HOP = WINDOW // 4
PATCH = 30
BANDS = 32


@cache
def _model():
    with Path(__file__).with_name('libsvm_nu_svr_model.txt').open() as f:
        header = dict(line.split() for line in iter(f.readline, 'SV\n'))
        assert header['kernel_type'] == 'rbf' and header['svm_type'] == 'nu_svr'
        weights = np.empty(int(header['total_sv']))
        vectors = np.zeros((len(weights), BANDS))
        for row, line in enumerate(f):
            weight, *features = line.split()
            weights[row] = float(weight)
            for feature in features:
                index, value = feature.split(':')
                vectors[row, int(index)-1] = float(value)
    return float(header['gamma']), float(header['rho']), weights, vectors


def _mos(means):
    if means.mean() < 0.15:
        return 1.0
    gamma, rho, weights, vectors = _model()
    distances = np.sum((vectors - means)**2, axis=1)
    return float(np.clip(weights @ np.exp(-gamma * distances) - rho, 1, 5))


@cache
def _filters():
    # EquivalentRectangularBandwidth::MakeFilters, ordered low to high.
    q, width = 9.26449, 24.7
    center = np.geomspace(50 + q*width, RATE/2 + q*width, BANDS+1)[:-1] - q*width
    bank = []
    for f in center:
        theta = 2*np.pi*f/RATE
        r = np.exp(-1.019 * 2*np.pi*(f/q + width)/RATE)
        signs = np.array([1+np.sqrt(2), -1-np.sqrt(2), np.sqrt(2)-1, 1-np.sqrt(2)])
        sos = np.zeros((4, 6))
        sos[:, 0] = 1
        sos[:, 1] = -r * (np.cos(theta) + signs*np.sin(theta))
        sos[:, 3:] = [1, -2*r*np.cos(theta), r*r]
        # Normalize the cascade's gain at this center frequency.
        z = np.exp(-1j*theta*np.arange(3))
        sos[0, :3] /= abs(np.prod((sos[:, :3] @ z)/(sos[:, 3:] @ z)))
        bank.append(sos)
    return bank


def _spectrum(samples):
    # Each window starts with zero filter state, even where windows overlap.
    windows = sliding_window_view(samples, WINDOW)[::HOP]
    out = np.empty((len(windows), BANDS))
    hann = np.hanning(WINDOW)
    for i in range(0, len(windows), 128):
        block = windows[i:i+128] * hann
        for j, sections in enumerate(_filters()):
            y = signal.sosfilt(sections, block)
            out[i:i+len(y), j] = np.einsum('ij,ij->i', y, y)/WINDOW
    # ViSQOL uses 10 log10(RMS), not 20 log10(RMS).
    return 5 * np.log10(np.maximum(out, 1e-9))


def _prepare(ref, deg):
    n = min(len(ref), len(deg))
    floor = np.maximum(ref[:n].max(axis=1), deg[:n].max(axis=1)) - 45
    for x in (ref, deg):
        np.maximum(x[:n], floor[:, None], out=x[:n])
    minimum = min(ref.min(), deg.min())
    return ref - minimum, deg - minimum


_KERNEL = np.array([[.0113033910173052, .0838251475442633, .0113033910173052],
                    [.0838251475442633, .619485845753726, .0838251475442633],
                    [.0113033910173052, .0838251475442633, .0113033910173052]])


def _similarity(ref, deg):
    """NSIM for one patch vs one or more candidates, averaged over time."""
    def smooth(x):
        return ndimage.convolve(x, _KERNEL, axes=(-2, -1), mode='nearest')

    a, b = smooth(ref), smooth(deg)
    variance_a = smooth(ref*ref) - a*a
    variance_b = smooth(deg*deg) - b*b
    covariance = smooth(ref*deg) - a*b
    intensity = (2*a*b + .0001)/(a*a + b*b + .0001)
    structure = (covariance + .00045)/(np.sqrt(np.maximum(variance_a * variance_b, 0)) + .00045)
    return (intensity * structure).mean(axis=-2)


def _match(ref, deg, radius):
    """ComparisonPatchesSelector: monotone matches, zero credit for skips.

    Retain just the search band of each backtrace row. For a given end
    position the best strictly earlier match is a running prefix maximum.
    """
    if len(ref) < 45:
        raise ValueError('ViSQOL needs at least 45 frames (0.96 s)')
    starts = range(14, max(15, len(ref)-PATCH-1), PATCH)
    padded = np.pad(deg, ((0, PATCH-1), (0, 0)))
    patches = sliding_window_view(padded, PATCH, axis=0).swapaxes(1, 2)
    backtrace = []
    prev = None
    for start in starts:
        if start - PATCH//2 > len(deg):
            break
        lo = max(0, start - radius*PATCH)
        hi = min(len(deg), start + radius*PATCH + 1)
        scores = np.empty(hi-lo)
        for j in range(lo, hi, 64):
            sims = _similarity(ref[start:start+PATCH], patches[j:min(j+64, hi)])
            scores[j-lo:j-lo+len(sims)] = sims.mean(axis=1)
        if prev is None:
            back = np.full(len(scores), -1, dtype=np.int32)
        else:
            # Ties in the backward search go to the latest predecessor.
            earlier = np.maximum.accumulate(prev)
            indices = np.arange(len(prev), dtype=np.int32)
            best = np.maximum.accumulate(np.where(prev == earlier, indices, -1))
            at = np.arange(lo, hi) - prev_lo
            back = best[np.clip(at-1, 0, len(prev)-1)] + prev_lo
            scores += np.where(at == 0, -np.inf, prev[back-prev_lo])
            same = np.where(at < len(prev), prev[np.minimum(at, len(prev)-1)], -np.inf)
            skip = same > scores
            back[skip] = at[skip] + prev_lo
            scores[skip] = same[skip]
        backtrace.append((start, lo, back))
        prev, prev_lo = scores, lo
    if prev is None:
        raise ValueError('No degraded patch available')
    pos = prev_lo + np.argmax(prev)
    for start, lo, back in reversed(backtrace):
        before = back[pos-lo]
        yield start, pos, None if before == pos else _similarity(ref[start:start+PATCH], patches[pos])
        pos = before


def _lag(x, y):
    # Envelope::Hilbert uses a real inverse of the doubled positive
    # spectrum (PFFFT), not the magnitude of a complex analytic signal.
    def envelope(v):
        mean = v.mean()
        return np.abs(2*(v - mean)) + mean

    lag = int(signal.correlate(envelope(x), envelope(y), method='fft').argmax()) - len(y) + 1
    return 0 if abs(lag) > len(x)/2 else lag


def _slice(x, frame):
    start = frame * (HOP/RATE)
    end = (start + PATCH*HOP/RATE)*RATE
    part = x[int(start*RATE):min(int(end), len(x)-1)]
    return np.pad(part, (max(0, int(end-len(x))), 0))


def visqol(ref, deg, radius=60, align=True):
    """Return audio MOS-LQO. For already synchronized PCM, align=False
    disables the *global* lag search, not the per-patch fine alignment.
    """
    if align:
        lag = _lag(ref, deg)
        if lag:
            deg = np.pad(deg, (lag, 0)) if lag > 0 else deg[-lag:]
    power = np.mean(deg**2)
    if power > 0:
        deg = deg * np.sqrt(np.mean(ref**2) / power)
    a, b = _prepare(_spectrum(ref), _spectrum(deg))
    means = []
    for i, j, coarse in _match(a, b, radius):
        if coarse is None:
            means.append(np.zeros(BANDS))
            continue
        x, y = _slice(ref, i), _slice(deg, j)
        lag = _lag(x, y)
        x, y = x[max(lag, 0):], y[max(-lag, 0):]
        n = min(len(x), len(y))
        fine = _similarity(*_prepare(_spectrum(x[:n]), _spectrum(y[:n])))
        means.append(fine if fine.mean() >= coarse.mean() else coarse)
    return _mos(np.mean(means, axis=0))
