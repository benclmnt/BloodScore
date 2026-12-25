# SPDX-License-Identifier: GPL-3.0-only
# For the upstream Apache-2.0 material see VISQOL-LICENSE.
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
from scipy import fft, ndimage, signal

RATE = 48000
WINDOW = 3840  # 80 ms
HOP = WINDOW // 4
PATCH = 30
BANDS = 32


@cache
def _model():
    with Path(__file__).with_name('libsvm_nu_svr_model.txt').open() as f:
        header = {}
        for line in f:
            if line.strip() == 'SV':
                break
            key, value = line.split()
            header[key] = value
        if header.get('kernel_type') != 'rbf' or header.get('svm_type') != 'nu_svr':
            raise ValueError('invalid ViSQOL audio model')
        weights = np.empty(int(header['total_sv']))
        vectors = np.zeros((len(weights), BANDS))
        for row, line in zip(range(len(weights)), f, strict=True):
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


@cache
def _energy_filters():
    """Quadratic forms for the energy of each zero-state filter output.

    The full convolution energy is a Toeplitz form whose first column is
    the autocorrelation of h. Embed in a 2*WINDOW circulant for the FFT.
    ViSQOL discards the response after the window. That tail is a free
    response of four biquads with repeated conjugate poles: an 8-D space
    spanned by real/imaginary parts of t^k p^t, k=0..3. Project onto an
    orthonormal basis so the squared norm gives exactly what to subtract.
    """
    n = WINDOW
    # Even the lowest band has decayed by >60 time constants at 4 windows.
    impulse = np.zeros(4*n)
    impulse[0] = 1
    t = np.arange(len(impulse))[:, None]
    weights, history = [], []
    for sections in _filters():
        h = signal.sosfilt(sections, impulse)
        spectrum = fft.rfft(h, 2*len(h))
        corr = fft.irfft(abs(spectrum)**2)[:n]
        w = fft.rfft(np.r_[corr, 0, corr[:0:-1]]).real/n
        w[[0, -1]] *= .5
        weights.append(w)
        pole = np.roots(sections[0, 3:])[0]
        basis = (t/n)**np.arange(4) * pole**t
        q, _ = np.linalg.qr(np.column_stack((basis.real, basis.imag)))
        # For input sample i, the discarded tail starts at h[n-i].
        cross = spectrum * fft.rfft(q.T, 2*len(h)).conj()
        history.append(fft.irfft(cross)[:, n:0:-1])
    return np.stack(weights, axis=1), np.vstack(history).T.copy()


def _spectrum(samples):
    weights, history = _energy_filters()
    windows = sliding_window_view(samples, WINDOW)[::HOP]
    out = np.empty((len(windows), BANDS))
    hann = np.hanning(WINDOW)
    for i in range(0, len(windows), 128):
        block = windows[i:i+128] * hann
        full = abs(fft.rfft(block, 2*WINDOW))**2 @ weights
        tail = (block @ history).reshape(len(block), BANDS, 8)
        out[i:i+len(block)] = (full - np.sum(tail**2, axis=-1))/WINDOW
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


def _projection(x, reference):
    """One coordinate of the centered, unit-normalized NSIM neighborhoods."""
    mu = ndimage.convolve(x, _KERNEL, mode='nearest')
    variance = ndimage.convolve(x*x, _KERNEL, mode='nearest') - mu*mu
    sigma = np.sqrt(np.maximum(0, variance[1:-1]))
    # Project onto the difference of two equal-weight neighbors in time.
    diff = np.sqrt(_KERNEL[0, 1]/2)*(x[:-2]-x[2:])
    p = np.divide(diff, sigma, out=np.zeros_like(diff), where=sigma > 0)
    w = np.minimum(1, sigma/np.sqrt(.00045))
    terms = (w*p*p, w*p, w) if reference else (w, -2*w*p, w*p*p)
    return np.concatenate(terms, axis=1)


def _bounds(ref, deg, starts, radius):
    """Upper bounds on patch similarity without a full convolution per pair.

    Let r,d be centered unit neighborhood vectors. The NSIM structure loss
    1-S = ||r-d||²/2 * σrσd/(σrσd+c3) >= (pr-pd)² wr wd/4 by projection.
    Intensity I is in [0,1], so 1-I*S >= (1-S)/2 even when S is negative.
    Omit the two edge frames where patch boundary replication changes p.
    """
    width = (PATCH-2)*3*BANDS
    x = sliding_window_view(_projection(ref, True).ravel(), width)[::3*BANDS]
    y = sliding_window_view(_projection(deg, False).ravel(), width)[::3*BANDS]
    for i in range(0, len(starts), 32):
        batch = starts[i:i+32]
        begin = max(0, batch[0]-radius)
        end = min(len(y), batch[-1]+radius+1)
        loss = x[batch] @ y[begin:end].T.copy()
        # Allow for roundoff in nearly constant windows.
        upper = 1 + 1e-7 - loss/(8*PATCH*BANDS)
        for j, start in enumerate(batch):
            lo, hi = max(0, start-radius), min(len(y), start+radius+1)
            yield lo, upper[j, lo-begin:hi-begin]


def _search(ref, patches, starts, bounds):
    """Resolve potentially winning entries first. If alignment changes,
    a second pass admits every entry within the path's *total* shortfall
    from independent row maxima. No better or tied path can use the rest.
    """
    rows = []
    for start, (lo, upper) in zip(starts, bounds, strict=True):
        if not len(upper):
            raise ValueError('No degraded patch within the search radius')
        # After a negative global lag the final reference patch can start
        # beyond the degraded signal. Seed inside the surviving search band;
        # the reference algorithm still considers its zero-padded candidates.
        seed = min(start, lo+len(upper)-1)
        scores = np.full(len(upper), -np.inf)
        scores[seed-lo] = _similarity(ref[start:start+PATCH], patches[seed]).mean()
        rows.append((lo, upper, scores))
    gap = 0.
    for attempt in range(2):
        for start, (lo, upper, scores) in zip(starts, rows):
            threshold = scores.max() - gap
            todo = np.flatnonzero((upper >= threshold) & ~np.isfinite(scores))
            for j in range(0, len(todo), 64):
                idx = todo[j:j+64]
                scores[idx] = _similarity(ref[start:start+PATCH], patches[idx+lo]).mean(axis=1)
        path, total = _trace(rows)
        gap = sum(max(0, scores.max()) for _, _, scores in rows) - total
        if gap <= 1e-9 or attempt == 1:
            return path


def _trace(rows):
    backtrace = []
    prev = None
    for lo, _, raw in rows:
        scores = raw.copy()
        hi = lo+len(scores)
        if prev is None:
            back = np.full(len(scores), -1, dtype=np.int32)
        else:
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
        backtrace.append((lo, back))
        prev, prev_lo = scores, lo
    pos = prev_lo + np.argmax(prev)
    path = []
    for lo, back in reversed(backtrace):
        before = back[pos-lo]
        path.append(None if pos == before else pos)
        pos = before
    return path[::-1], prev.max()


def _match(ref, deg, radius):
    """ComparisonPatchesSelector: monotone matches, zero credit for skips.

    Retain just the search band of each backtrace row. For a given end
    position the best strictly earlier match is a running prefix maximum.
    """
    if len(ref) < 45:
        raise ValueError('ViSQOL needs at least 45 frames (0.96 s)')
    starts = np.arange(14, max(15, len(ref)-PATCH-1), PATCH)
    starts = starts[starts-PATCH//2 <= len(deg)]
    padded = np.pad(deg, ((0, PATCH-1), (0, 0)))
    patches = sliding_window_view(padded, PATCH, axis=0).swapaxes(1, 2)
    if not len(starts):
        raise ValueError('Degraded signal too short for aligned patch search')
    bounds = _bounds(ref, padded, starts, radius*PATCH)
    path = _search(ref, patches, starts, bounds)
    for start, pos in zip(starts, path):
        yield start, pos, None if pos is None else _similarity(ref[start:start+PATCH], patches[pos])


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
