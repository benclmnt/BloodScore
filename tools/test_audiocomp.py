# SPDX-License-Identifier: MIT
"""Run with the shared pyenv: python tools/test_audiocomp.py.

For the upstream ViSQOL conformance check, set VISQOL_SPEECH to its
`testdata/clean_speech` directory. No network access in this test suite.
"""
import contextlib
import io
import os
from pathlib import Path
import unittest

import audiocomp as comp
from audio import peaq, visqol
import numpy as np
from scipy import signal


class Metrics(unittest.TestCase):
    def test_snr(self):
        # Four 20 ms segments: silence, 20 dB, exact, -20 dB. Silence
        # contributes to the global error but not to the clipped mean.
        x = np.repeat([0., .05, .05, .05], 960)[:, None]
        y = np.repeat([.05, .045, .05, .55], 960)[:, None]
        overall, segmental = comp.snr(x, y)
        self.assertAlmostEqual(overall, 10*np.log10(3/101.01))
        self.assertAlmostEqual(segmental, 15.)
        self.assertEqual(comp.snr(x, x), (np.inf, 35))
        with self.assertRaises(ValueError):
            comp.snr(x*0, y)

    def test_integrated_loudness(self):
        # EBU Tech 3341: -23 dBFS 1 kHz sine in L and R -> -23 LUFS.
        t = np.arange(3*48000)/48000
        tone = 10**(-23/20)*np.sin(2*np.pi*1000*t)
        self.assertAlmostEqual(comp.loudness(np.stack([tone, tone], axis=1)), -23, delta=.1)

    def test_peaq_fft_ear(self):
        # GstPEAQ testpeaq.c:test_ear, step followed by a ramp. Check five
        # of the published excitation values, spanning the 109 bands.
        ramp = np.arange(-1024, 1024)/1024
        frames = np.stack([np.sign(ramp), ramp])
        weighted = abs(np.fft.rfft(frames*peaq._WINDOW))**2 * peaq._WEIGHT
        excitation, _, _ = peaq._ear(weighted, {})
        np.testing.assert_allclose(excitation[1, ::25],
                                   [1471383.154403, 773810.888644, 364925.163245,
                                    99626.273998, 1814.927982], rtol=5e-5)
        # Kabal, An Examination and Interpretation of ITU-R BS.1387:
        # 1 kHz at 40 dB SPL produces about 0.584 sone, not 1.0.
        t = np.arange(51*1024)/48000
        tone = 10**((40-92)/20)*np.sin(2*np.pi*1000*t)
        windows = np.lib.stride_tricks.sliding_window_view(tone, 2048)[::1024]
        power = abs(np.fft.rfft(windows*peaq._WINDOW))**2
        excitation, _, _ = peaq._ear(power*peaq._WEIGHT, {})
        self.assertAlmostEqual(peaq._loudness(excitation[-1]), .584, delta=.005)

    def test_peaq_published_odg(self):
        # HSU-ANT/gstpeaq 7397e49 src/runtest-1.0.sh. Match audiotestsrc's
        # float32 output and phase accumulation (important at saw edges).
        phase = 0.
        x = np.empty((128*1024, 1))
        for i in range(len(x)):
            phase = (phase + 2*np.pi*440/48000) % (2*np.pi)
            x[i] = phase
        sine, saw, triangle = [(.8*y).astype('f').astype(float) for y in (
            np.sin(x), np.where(x < np.pi, x, x-2*np.pi)/np.pi, 2*np.arcsin(np.sin(x))/np.pi)]
        self.assertAlmostEqual(peaq.peaq(sine, sine), .171, places=3)
        self.assertAlmostEqual(peaq.peaq(saw, triangle), -2.007, places=3)
        self.assertAlmostEqual(peaq.peaq(saw.repeat(2, axis=1), triangle.repeat(2, axis=1)),
                               -2.007, places=3)

    def test_visqol_mapping(self):
        self.assertEqual(visqol._mos(np.zeros(32)), 1.)
        self.assertAlmostEqual(visqol._mos(np.ones(32)), 4.732101253042362)

    def test_visqol_window_energy_matches_zero_state_filters(self):
        n = visqol.WINDOW
        x = np.zeros(4*n)
        x[n-100] = .8  # most of this response outlasts the first window
        x[n:2*n] = np.sin(2*np.pi*55*np.arange(n)/48000)
        x[2*n:3*n] = np.random.default_rng(71).uniform(-1., 1., n)
        windows = np.lib.stride_tricks.sliding_window_view(x, n)[::visqol.HOP] * np.hanning(n)
        energy = np.stack([np.mean(signal.sosfilt(f, windows)**2, axis=1)
                           for f in visqol._filters()], axis=1)
        expected = 5*np.log10(np.maximum(energy, 1e-9))
        np.testing.assert_allclose(visqol._spectrum(x), expected, rtol=0, atol=1e-7)

    def test_visqol_bounded_search_matches_exhaustive(self):
        # Include an insertion and repeated patch (competing local maxima).
        ref = np.random.default_rng(7).uniform(0, 40, (180, 32))
        ref[44:74] = ref[14:44]
        starts = np.arange(14, len(ref)-31, 30)
        for deg in (ref, np.roll(ref, 2, axis=0), np.roll(ref, -30, axis=0)):
            padded = np.pad(deg, ((0, 29), (0, 0)))
            patches = np.lib.stride_tricks.sliding_window_view(padded, 30, axis=0).swapaxes(1, 2)
            rows = []
            bounds = visqol._bounds(ref, padded, starts, 60)
            for i, (lo, upper) in zip(starts, bounds, strict=True):
                values = visqol._similarity(ref[i:i+30], patches[lo:lo+len(upper)]).mean(axis=1)
                self.assertTrue(np.all(upper >= values))
                rows.append((lo, upper, values))
            expected, _ = visqol._trace(rows)
            self.assertEqual([j for _, j, _ in visqol._match(ref, deg, 2)], expected)

    def test_visqol_shortened_by_global_alignment(self):
        x = np.random.default_rng(7).uniform(-.1, .1, 105600)
        y = np.r_[np.zeros(38400), x[:-38400]]
        lag = visqol._lag(x, y)
        self.assertEqual(lag, -38400)
        self.assertAlmostEqual(visqol.visqol(x, y), 4.00619482626, places=8)
        aligned = y[-lag:]
        aligned *= np.sqrt(np.mean(x*x)/np.mean(aligned*aligned))
        ref, deg = visqol._prepare(visqol._spectrum(x), visqol._spectrum(aligned))
        self.assertEqual((len(ref), len(deg)), (107, 67))
        padded = np.pad(deg, ((0, 29), (0, 0)))
        patches = np.lib.stride_tricks.sliding_window_view(padded, 30, axis=0).swapaxes(1, 2)
        rows = [(0, None, visqol._similarity(ref[i:i+30], patches).mean(axis=1))
                for i in (14, 44, 74)]
        expected, _ = visqol._trace(rows)
        self.assertEqual([j for _, j, _ in visqol._match(ref, deg, 60)], expected)
        with self.assertRaises(ValueError):
            list(visqol._match(ref, deg, 0))

    @unittest.skipUnless(os.getenv('VISQOL_SPEECH'), 'requires ViSQOL testdata/clean_speech')
    def test_visqol_conformance_333(self):
        # visqol_manager_test.cc compares these 48 kHz files in audio
        # mode (kCA01_01AsAudio), not with the speech-mode model.
        folder = Path(os.environ['VISQOL_SPEECH'])
        x, y = [comp.read(folder/name)[1][:, 0] for name in ('CA01_01.wav', 'transcoded_CA01_01.wav')]
        self.assertAlmostEqual(visqol.visqol(x, y), 1.7658378752958486, delta=.0001)

    def test_padding_and_rate(self):
        # Five seconds. At 128 kbps the empty Xing placeholder fits;
        # at 32 kbps the only extra samples are codec delay and padding.
        self.assertEqual(comp._padding(220500, 44100, 44100, 223488, True), (2257, 731))
        self.assertEqual(comp._padding(220500, 44100, 16000, 81216, True), (1105, 111))
        self.assertEqual(comp._padding(44101, 44100, 48000, 48002, False), (0, 0))
        with self.assertRaises(ValueError):
            comp._padding(44101, 44100, 48000, 48001, False)
        ref = 44100, np.ones((44101, 2))
        dec = 48000, np.ones((48002, 2))
        with self.assertRaises(ValueError):
            comp.prepare(ref, dec, (48000, dec[1][1:]))
        with contextlib.redirect_stdout(io.StringIO()):
            for array in comp.prepare(ref, dec, dec):
                self.assertEqual(array.shape, (48002, 2))

    def test_mp3_only_studio_needs_trimming(self):
        mix = np.random.default_rng(572).uniform(-.1, .1, (220500, 2))
        ref = (44100, mix)
        studio = (44100, np.pad(mix, ((2257, 731), (0, 0))))
        with contextlib.redirect_stdout(io.StringIO()):
            original, a, b = comp.prepare(ref, studio, ref, mp3=True)
        np.testing.assert_array_equal(original, a)
        np.testing.assert_array_equal(original, b)
        for bad in (studio, (44100, mix[:-1]), (44100, mix[:, :1])):
            with self.assertRaises(ValueError):
                comp.prepare(ref, studio, bad, mp3=True)

    def test_no_tradeoffs(self):
        a = comp.Scores(21, 20, -.8, 4.2, -21)
        b = comp.Scores(22, 19, -.5, 4., -20.9)
        self.assertEqual(comp.compare(a, b, comp.Scores(0, 0, 0, 0, 0)), ['segmental', 'mos', 'lufs'])
        self.assertEqual(comp.compare(a, b, comp.Scores(0, 1, 0, .25, .2)), [])


if __name__ == '__main__':
    unittest.main()
