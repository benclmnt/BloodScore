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

    def test_no_tradeoffs(self):
        a = comp.Scores(21, 20, -.8, 4.2, -21)
        b = comp.Scores(22, 19, -.5, 4., -20.9)
        self.assertEqual(comp.compare(a, b, comp.Scores(0, 0, 0, 0, 0)), ['segmental', 'mos', 'lufs'])
        self.assertEqual(comp.compare(a, b, comp.Scores(0, 1, 0, .25, .2)), [])


if __name__ == '__main__':
    unittest.main()
