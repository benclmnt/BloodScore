# SPDX-License-Identifier: MIT
"""ITU-R BS.1387 basic (FFT ear model) for synchronized 48 kHz PCM.

Equations and network constants: BS.1387 Annex 2, basic version. For
ambiguities in the recommendation use the conventions of GstPEAQ develop
7397e49 (truncated detection steps, DC removal before EHS windowing,
no clipping of network inputs). The network's raw ODG spans -3.98..0.22.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy import signal, sparse
from scipy.special import expit

RATE = 48000
N = 2048
HOP = N // 2
BANDS = 109
DZ = 0.25

# FFT level calibration: a full-scale 1019.5 Hz sine gives 92 dB SPL at bin 43.
_WINDOW = np.hanning(N) * (10**(92/20) * 4 / (.84971762641205 * (N-1)))
_f = np.arange(1, HOP+1) * RATE/N/1000
_WEIGHT = np.r_[0, 10**((-.6*3.64*_f**-.8 + 6.5*np.exp(-.6*(_f-3.3)**2) - .001*_f**3.6)/10)]

# Critical bands cover 80 Hz..18 kHz. Split each FFT bin according to
# fractional overlap, including bins which straddle more than two bands.
_z = np.minimum(7*np.arcsinh(80/650) + DZ*np.arange(BANDS+1), 7*np.arcsinh(18000/650))
_edges = 650*np.sinh(_z/7) * N/RATE
_center = 650*np.sinh((_z[:-1]+_z[1:])/14)
_GROUP = sparse.csr_matrix(np.diff(np.clip(_edges[:, None] - np.arange(HOP+1) + .5, 0, 1), axis=0))
_THRESHOLD = 10**(.364*(_center/1000)**-.8)
_NOISE = _THRESHOLD**.4
_MASK = 10**(np.maximum(3, .25 * DZ * np.arange(BANDS))/10)
_S = 10**(.1*(-2 - 2.05*np.arctan(_center/4000) - .75*np.arctan((_center/1600)**2)))
_LOUD = 1.07664*(_THRESHOLD/(1e4*_S))**.23


def _group(power):
    flat = power.reshape(-1, HOP+1)
    return np.maximum((_GROUP @ flat.T).T.reshape(*power.shape[:-1], BANDS), 1e-12)


def _spread(power):
    # Nonlinear frequency spreading. The downward slope is fixed; upward
    # it depends on both the source band and its instantaneous energy.
    down = 10**(-2.7*DZ)
    up = 10**((-2.4-23/_center)*DZ) * power**(.2*DZ)
    lower = (1-down**np.arange(1, BANDS+1))/(1-down)
    upper = (1-up**np.arange(BANDS, 0, -1))/(1-up)
    source = (power/(lower+upper-1))**.4
    total = signal.lfilter([1], [1, -down**.4], source[..., ::-1])[..., ::-1]
    factor = up**.4
    for d in range(1, BANDS):
        source = source[..., :BANDS-d] * factor[..., :BANDS-d]
        total[..., d:] += source
    return total**2.5


_NORMALIZE = _spread(np.ones(BANDS))
_SLOW = np.exp(-HOP/RATE/(.008 + 4.2/_center))
_FAST = np.exp(-HOP/RATE/(.008 + 2.2/_center))


def _smooth(x, state, key, decay=_SLOW):
    """Independent first-order time filters, preserving state at chunk boundaries."""
    old = state.get(key, 0.)
    result = np.empty_like(x)
    np.multiply(x, 1-decay, out=result)
    for row in result:
        row += decay*old
        old = row
    state[key] = old.copy()
    return result


def _loudness(excitation):
    partial = _LOUD*((1-_S + _S*excitation/_THRESHOLD)**.23 - 1)
    return 24*np.maximum(partial, 0).mean(axis=-1)


def _ear(weighted, state):
    unsmeared = _spread(_group(weighted) + _NOISE) / _NORMALIZE
    excitation = np.maximum(unsmeared, _smooth(unsmeared, state, 'excitation', _FAST))
    loud = unsmeared**.3
    derivative = np.empty_like(loud)
    derivative[0] = loud[0] - state.get('previous', 0.)
    derivative[1:] = np.diff(loud, axis=0)
    state['previous'] = loud[-1].copy()
    average = _smooth(loud, state, 'average')
    modulation = RATE/HOP * _smooth(abs(derivative), state, 'derivative') / (1+average/.3)
    return excitation, modulation, average


def _adapt(excitation, state):
    # Match overall levels first, then adapt spectral patterns. The local
    # frequency average extends three bands down and four up in basic mode.
    ref, deg = _smooth(excitation, state, 'level').transpose(1, 0, 2, 3)
    ratio = (np.sqrt(ref*deg).sum(axis=-1) / deg.sum(axis=-1))**2
    level = excitation.copy()
    level[:, 0] /= np.maximum(1, ratio)[..., None]
    level[:, 1] *= np.minimum(1, ratio)[..., None]
    corr = _smooth(level*level[:, :1], state, 'correlation')
    factors = np.minimum(1, corr[:, ::-1]/corr)
    prefix = np.cumsum(factors, axis=-1)
    lo = np.maximum(np.arange(BANDS)-3, 0)
    hi = np.minimum(np.arange(BANDS)+5, BANDS)
    neighborhood = (prefix[..., hi-1] - np.where(lo == 0, 0, prefix[..., lo-1]))/(hi-lo)
    return level * _smooth(neighborhood, state, 'pattern')


def _detection(excitation):
    ref, deg = 10*np.log10(excitation.transpose(1, 0, 2, 3))
    level = .3*np.maximum(ref, deg) + .7*deg
    step = (5.95072*(6.39468/np.maximum(level, 1e-12))**1.71332 + 9.01033e-11*level**4
            + 5.05622e-6*level**3 - .00102438*level**2 + .0550197*level - .198719)
    step[level <= 0] = 1e30
    error = ref-deg
    prob = 1 - .5**((error/step)**np.where(error > 0, 4, 6))
    # Take the more sensitive ear in each band, then combine the bands.
    detected = 1 - (1-prob.max(axis=1)).prod(axis=1)
    steps = (abs(np.trunc(error))/step).max(axis=1).sum(axis=1)
    return detected, steps


def _harmonics(ref, deg):
    # Error harmonic structure: normalized correlation of the first 256
    # log-spectral differences against displacements 0..255.
    d = np.log(np.maximum(deg[..., :512], 1e-300)) - np.log(np.maximum(ref[..., :512], 1e-300))
    d[..., 0] = 0
    fft = np.fft.rfft(d) * np.fft.rfft(d[..., :256], n=512).conj()
    corr = np.fft.irfft(fft)[..., :256]
    energy = np.cumsum(d*d, axis=-1)
    norms = energy[..., 255:511].copy()
    norms[..., 1:] -= energy[..., :255]
    scale = np.sqrt(np.maximum(norms[..., :1]*norms, 0))
    corr = np.divide(corr, scale, out=np.zeros_like(corr), where=scale > 0)
    window = np.hanning(256)*np.sqrt(8/3)/256
    power = abs(np.fft.rfft((corr-corr.mean(axis=-1, keepdims=True))*window))**2
    return 1000*np.where(np.diff(power, axis=-1) > 0, power[..., 1:], 0).max(axis=-1)


def _measure(frames, state):
    # Axes: time, reference/degraded, channel, sample/bin/band.
    power = abs(np.fft.rfft(frames * _WINDOW))**2
    floor = power[:, 1, :, 921:1024].max(axis=-1, keepdims=True)
    bins = np.arange(1, 922)
    bw_ref = np.where(power[:, 0, :, :921] > 10*floor, bins, 0).max(axis=-1)
    bw_deg = np.where((power[:, 1, :, :921] >= np.sqrt(10)*floor) &
                      (bins <= bw_ref[..., None]), bins, 0).max(axis=-1)
    weighted = power * _WEIGHT
    excitation, modulation, average = _ear(weighted, state)
    adapted = _adapt(excitation, state)
    mr, md = modulation[:, 0], modulation[:, 1]
    diff = abs(mr-md)
    mod1 = 100*(diff/(1+mr)).mean(axis=-1)
    mod2 = 100*(np.where(md >= mr, 1., .1)*diff/(.01+mr)).mean(axis=-1)
    weight = (average[:, 0]/(average[:, 0]+100*_NOISE**.3)).sum(axis=-1)
    er, ed = adapted[:, 0], adapted[:, 1]
    sr, sd = .15*mr + .5, .15*md + .5
    beta = np.exp(-1.5*(ed-er)/er)
    noise = np.maximum(sd*ed-sr*er, 0)/(_NOISE+sr*er*beta)
    nl = 24*((_NOISE/sd)**.23*((1+noise)**.23-1)).mean(axis=-1)
    spectral_error = (np.sqrt(weighted[:, 0])-np.sqrt(weighted[:, 1]))**2
    nmr = _group(spectral_error)*_MASK/excitation[:, 0]
    detected, steps = _detection(excitation)
    harmonic = _harmonics(weighted[:, 0], weighted[:, 1])
    valid = np.any((frames[..., HOP:]**2).sum(axis=-1) >= 8000/32768**2, axis=(1, 2))
    loud = (_loudness(excitation) > .1).all(axis=1).any(axis=1)
    # Only trim leading and trailing quiet frames. Internal gaps count.
    sums = np.cumsum(abs(frames[:, 0]), axis=-1)
    active = (sums[..., 5:] - sums[..., :-5]).max(axis=(1, 2)) >= 200/32768
    return (active, loud, valid, bw_ref, bw_deg, nmr.mean(axis=-1), mod1, mod2, weight,
            steps, detected, harmonic, nl, nmr.max(axis=-1) > 10**.15)


def _average(x, mask):
    return np.divide((x*mask).sum(axis=0), mask.sum(axis=0),
                     out=np.zeros(x.shape[1]), where=mask.any(axis=0)).mean()


def _movs(ref, deg):
    state, blocks = {}, []
    # Flush one zero-padded frame for the remaining overlap.
    count = max(1, len(ref)//HOP)
    for i in range(0, count, 128):
        stop = min(i+128, count)
        x = np.stack([s[i*HOP:(stop+1)*HOP] for s in (ref, deg)], axis=1)
        pad = (stop+1-i)*HOP - len(x)
        if pad:
            x = np.pad(x, ((0, pad), (0, 0), (0, 0)))
        blocks.append(_measure(sliding_window_view(x, N, axis=0)[::HOP], state))
    (active, loud, valid, bw_ref, bw_deg, nmr, mod1, mod2, weight,
     steps, detected, harmonic, nl, distorted) = (np.concatenate(v) for v in zip(*blocks))
    indices = np.flatnonzero(active)
    if not len(indices):
        raise ValueError('PEAQ: reference below activity threshold')
    start, end = indices[0], indices[-1]+1
    all_frames = slice(start, end)
    after_warmup = slice(max(start, 24), end)
    if end - after_warmup.start < 4:
        raise ValueError('PEAQ: too few active frames after warmup')
    loud_start = max(after_warmup.start, np.argmax(loud)+3) if loud.any() else end
    rms_noise = np.sqrt(np.mean(nl[loud_start:end]**2, axis=0)).mean() if loud_start < end else 0.
    bw = bw_ref[all_frames] > 346
    win = sliding_window_view(np.sqrt(mod1[after_warmup]), 4, axis=0).mean(axis=-1)
    probability = detected[all_frames]
    above = steps[all_frames][probability > .5]
    adb = 0. if not len(above) else np.log10(above.mean()) if above.any() else -.5
    wt = weight[after_warmup]
    return np.array([
        _average(bw_ref[all_frames], bw), _average(bw_deg[all_frames], bw),
        (10*np.log10(nmr[all_frames].mean(axis=0))).mean(),
        np.sqrt((win**4).mean(axis=0)).mean(), adb,
        _average(harmonic[all_frames], valid[all_frames, None]),
        np.average(mod1[after_warmup], axis=0, weights=wt).mean(),
        np.average(mod2[after_warmup], axis=0, weights=wt).mean(), rms_noise,
        signal.lfilter([.1], [1, -.9], probability).max(), distorted[all_frames].mean(),
    ])


# Basic network, in the recommendation's MOV order.
_MIN = np.array([393.916656, 361.965332, -24.045116, 1.110661, -.206623, .074318,
                 1.113683, .950345, .029985, .000101, 0])
_MAX = np.array([921, 881.131226, 16.212030, 107.137772, 2.886017, 13.933351,
                 63.257874, 1145.018555, 14.819740, 1, 1])
_WEIGHTS = np.array([
    [-.502657, .436333, 1.219602], [4.307481, 3.246017, 1.123743],
    [4.984241, -2.211189, -.192096], [.051056, -1.762424, 4.331315],
    [2.321580, 1.789971, -.754560], [-5.303901, -3.452257, -10.814982],
    [2.730991, -6.111805, 1.519223], [.624950, -1.331523, -5.955151],
    [3.102889, .871260, -5.922878], [-1.051468, -.939882, -.142913],
    [-1.804679, -.503610, -.620456],
])


def peaq(ref, deg):
    """Basic ODG for sample-aligned arrays with shape (frames, channels)."""
    normalized = (_movs(ref, deg) - _MIN)/(_MAX - _MIN)
    hidden = expit(normalized @ _WEIGHTS + [-2.518254, .654841, -2.207228])
    distortion = hidden @ [-3.817048, 4.107138, 4.629582] - .307594
    return float(-3.98 + 4.2*expit(distortion))
