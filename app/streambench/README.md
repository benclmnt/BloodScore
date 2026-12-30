# Streaming instrument experiment

Run `blood test --frozen pkg/sfz pkg/synth app/streambench` for the self-contained checks. A generated stereo ramp gives every decoded frame an expected value, even after reusing both pages. One test deliberately withholds reads.

## Disk test

Use the [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE/tree/52ceb8232052f43e60090dbdccc6eff7d0252ac2/Keys/Organ) organ recorded by Simon Dalzell, distributed by Versilian Studios under CC0. Keep the recordings outside git. Pass the directory containing `Loud` and `Quiet`, with 32 WAVs each.

```sh
tools/streambench.sh "/path/to/VSCO-2-CE/Keys/Organ"
```

The default location is `$REFERENCE/samples/VSCO-2-CE/Keys/Organ`. The script skips a missing directory. It compares two independent float WAV bounces, then checks the paced render against another offline bounce with a different block size. To keep one capture, run `out/streambench wav "$organ" > capture.wav` with a fresh output path.

Each of 64 simultaneous voices reads a different stereo recording at its native pitch for four seconds. The generated SFZ assigns one key per file for stress testing. The engine accepts PCM16 mono or stereo WAV, key and velocity ranges, root pitch, volume and a linear release. The pure reader takes a map of source files. See `pkg/sfz/read_tests.blood` for includes and inherited headers. Any opcodes in `Instrument.unsupported` carry source locations and prevent playback.

* The render deadline is 256 frames at 48 kHz. Render time includes mixing and note dispatch. It excludes sleeping, file reads on the other task and checking the capture.
* Late blocks missed the unbuffered period. Queue misses also exhausted the simulated 4096-frame output lead. Missed voice frames count silence from absent sample data. Any queue miss, over-budget render, missing sample frame or byte difference fails the run.
* Sample buffer bytes count packed resident attacks and two tail pages per voice, including interpolation neighbours. Peak RSS from macOS also covers the executable, runtime and verification buffers. Streamed bytes count positioned reads after preload. The OS may serve these from its file cache.

## macOS output

```sh
blood build --frozen streammac.main -o out/streammac
out/streammac silent "$organ"
```

This exercises the same sampler through Studio’s CoreAudio output ring and waits for the last frame. Silent mode zeroes each block after rendering. Use `play` for audible output at low speaker volume. This plays the entire load test chord. Neither mode changes Studio’s default playback.
