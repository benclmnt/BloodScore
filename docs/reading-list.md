# Reading list: algorithms in a music notation program

Collected while rewriting MuseScore in Blood (December 2026): the algorithms BloodScore relies on, where bit-exact
matching required care, and further reading. Each entry notes the corresponding code location. Entries within each section
are roughly ordered by usefulness.

## Numbers: bit-exact arithmetic

- **Correctly rounded maths: CORE-MATH and crlibm** (`pkg/geom/trig.blood`): `sin`, `cos` and `atan` that always return
  the double nearest the exact result. Ziv's two-phase strategy uses a fast polynomial with a proven error bound and falls
  back to an expensive exact path only when the result is too close to call. BloodScore's implementations are correctly
  rounded but always take the slow path, 8–16x slower than Apple's libm; Apple's routines are faster but off by 1 ULP on
  1–2% of inputs, which is why 4 big scores differ from MuseScore by a thousandth of a unit. Read: CORE-MATH (Paul
  Zimmermann et al., INRIA, core-math.gitlabpages.inria.fr), the crlibm documentation (Arénaire, ENS Lyon), Jean-Michel
  Muller, *Handbook of Floating-Point Arithmetic*.
- **Double-double arithmetic** (`Wide` in `trig.blood`): represents a number as the sum of two doubles for twice the
  precision, built from error-free transformations (Knuth's TwoSum, Dekker's TwoProduct). Read: Dekker (1971); the QD
  library (Hida, Li, Bailey).
- **Fused multiply-add** (`ms_geom.Transform`): MuseScore's arm64 build lets the compiler fuse `a*b + c` into a single
  rounding; the x86 build does not. Matching its slurs and stems required fusing in the exact same places. The same C++
  source does not produce identical floating-point arithmetic across CPU architectures.
- **Tolerant comparisons in layout** (`pkg/geom/real.blood`): MuseScore uses two tolerances (1e-9 relative to the smaller
  value, 1e-7 relative to the larger), and its 1e-7 is computed as `1/10/10/10/10/10/10/10` rather than the double nearest
  1e-7. Because layout branches on these comparisons, the port reproduces the exact rule. Read: Bruce Dawson, "Comparing
  Floating Point Numbers, 2012 Edition".

## Drawing: vectors to pixels

- **Coverage-accumulation rasterisers** (`pkg/draw/raster.blood`, a port of Qt's `qgrayraster`, itself derived from
  FreeType's "smooth" rasteriser): each edge adds signed area and coverage to the cells it crosses; a single sweep per
  scanline converts them into anti-aliased pixels under the nonzero or even-odd rule. Read: Raph Levien, "Inside the
  fastest font renderer in the world" (font-rs, 2016); FreeType's `ftgrays.c` comments.
- **Fixed point: 26.6 and 16.16** (`line_raster.blood`): FreeType and Qt perform geometry in integers with 6 or 16
  fractional bits, yielding identical results across machines. Thin lines follow a different code path from filled shapes
  and had to be ported separately.
- **Offsetting Bézier curves for strokes** (`curve_stroke.blood`, Qt's `QStroker`): the offset of a Bézier curve is not a
  Bézier curve, so strokers subdivide and approximate. Read: Raph Levien, "Cleaner parallel curves with Euler spirals"
  (2023), "Flattening quadratic Béziers" (2019); Mark Kilgard, "Polar Stroking" (2020).
- **GPU rendering** (for later): Vello (compute-shader 2D rendering, Levien et al.), Eric
  Lengyel's Slug (glyphs evaluated from curves in a pixel shader), Valve's signed distance fields for text (Green, 2007).

## Fonts and text

- **SMuFL: Standard Music Font Layout** (`pkg/draw/smufl*.blood`, `fonts/`): how music fonts (Bravura, Leland, Petaluma)
  name ~3,000 symbols and publish layout metadata—stem attachment points on noteheads, cutouts that allow accidentals to
  tuck into notehead corners, and engraving defaults such as line thicknesses. Read: w3c.github.io/smufl.
- **OpenType internals** (`cff.blood`, `glyf.blood`, `gvar.blood`, `sbix.blood`): cubic outlines as CFF charstrings (a
  small stack machine), quadratic TrueType contours, variable fonts as per-axis point deltas (`gvar`) and colour bitmaps
  (`sbix`). Read: the OpenType specification (Microsoft Learn); Behdad Esfahbod's writing on HarfBuzz.
- **Font subsetting for PDF** (`subset.blood`): Qt's PDF writer converts every glyph from cubic to quadratic TrueType
  contours and renumbers them. Matching its PDFs required reproducing that conversion.
- **Unicode Bidirectional Algorithm** (`rtl.blood`): how Hebrew or Arabic text mixes with numbers and Latin text,
  including rules W1–W7 for weak characters. Read: Unicode UAX #9.
- **Hinted bitmap strikes** (`strikes.blood`): small text is drawn from pre-rendered glyphs at subpixel phases and large
  text from outlines; Qt switches between them at 64 device pixels.

## Files

- **DEFLATE as zlib writes it** (`png_deflate.blood`): LZ77 with a rolling hash and hash chains, lazy matching (checking
  the next position before committing), followed by Huffman coding. BloodScore's PNGs are byte-identical to libpng's level
  6 output, matching zlib's `deflate_slow`. Read: RFC 1951; Mark Adler and Jean-loup Gailly's zlib notes (`algorithm.txt`).
- **PNG row filters** (`png_filter.blood`): predicting each byte from its neighbours (Paeth predictor) before compression.
- **PDF internals** (`pdf.blood`): objects, cross-reference tables, CID fonts and ToUnicode maps. Read: the PDF 1.7
  specification; John Whitington, *PDF Explained*.
- **Faster and parallel DEFLATE** (PNG export time on a 1200 dpi page is roughly 51% deflate, 25% rasterisation and 12%
  filtering):
  - Parallel: pigz (Mark Adler: 128 KB blocks primed with the previous 32 KB, producing different bytes from zlib); Klein
    and Wiseman, "Parallel Lempel-Ziv Coding" (2005).
  - Same format, faster: zlib-ng (its compat mode preserves zlib's choices, providing a model for byte-exact speedup),
    Cloudflare's zlib fork (SIMD `longest_match`), libdeflate (Eric Biggers: near-optimal parsing, whole buffers), Intel
    ISA-L igzip.
  - PNG-specific: fpng (Rich Geldreich) and fpnge (Luca Versari), 10–30x faster than libpng using RLE matches, precomputed
    Huffman tables and SIMD filters.
  - GPU: Ozsoy and Swany, CULZSS (2011); Patel et al. (2012); Sitaridi et al., Gompresso (ICPP 2016); Weissenberger and
    Schmidt, parallel Huffman decoding (2018).
  - Successors: Zstandard (RFC 8878), Brotli (RFC 7932).
  - Byte-exactness rules out pigz-style splitting within a page because every zlib choice depends on all preceding input;
    speedups must either make the same choices faster or parallelise across pages.

## Sound

- **SoundFont synthesis** (`pkg/synth`, based on FluidSynth's design): pitches recorded samples by interpolation, shapes
  them with ADSR envelopes and LFOs, applies a per-voice resonant low-pass biquad filter (`filter.blood`) and wires MIDI
  controls to parameters via modulators. Read: the SoundFont 2.04 specification; FluidSynth's source.
- **Vorbis decoding** (`vorbis.blood`, `mdct.blood`): SF3 SoundFonts store samples as Ogg Vorbis, decoded via an inverse
  MDCT, overlapping windows and floor curves for the spectral envelope. Matching MuseScore to the 16-bit sample required
  executing `stb_vorbis`'s float butterflies in the exact same order. Read: the Vorbis I specification; Sean Barrett's
  `stb_vorbis.c`.
- **Algorithmic reverb** (`reverb.blood`): MuseScore's reverb combines 24 modulated feedback delay lines with early
  reflections on power-of-two ring buffers. Read: Jot's feedback delay networks; Schroeder (1962); Freeverb; Valhalla
  DSP's blog.

## Engraving: laying out music

- **Horizontal spacing** (`pkg/layout/spacing.blood`): notes receive space roughly proportional to the logarithm of their
  duration, then elements are packed as tightly as their shapes permit ("springs and rods"). Read: Gourlay, "Spacing a
  line of music" (1987); Haken and Blostein, "A new algorithm for horizontal spacing of printed music" (1995); Elaine
  Gould, *Behind Bars*.
- **Line and page breaking**: MuseScore fills each system greedily, whereas LilyPond breaks lines and pages optimally
  using a Knuth-Plass-style algorithm. Read: Knuth and Plass, "Breaking paragraphs into lines" (1981); LilyPond's essay on
  engraving.
- **Skylines and collision shapes** (`skyline.blood`, `pkg/geom/shape.blood`): tracks the upper and lower outline of every
  staff so dynamics, slurs and adjacent staves sit as close as possible without colliding.
- **Beams** (`beams.blood`, `beam_slope.blood`): slopes and positions snap to quarter-space positions relative to the
  staff lines. LilyPond scores candidate beam positions ("quanting"), an optimisation-by-scoring approach.
- **Slurs** (`slurs.blood`, `slur.blood`): Bézier curves adjusted to clear underlying elements; LilyPond also uses
  candidate scoring.
- **Vertical justification** (`page_fill.blood`): distributes remaining space at the foot of a page across staves and
  systems.
- **Reference books**: Elaine Gould, *Behind Bars* (the standard modern reference); Ted Ross, *The Art of Music Engraving
  and Processing*.

## Performance and differential testing

- **Data-oriented design** (`pkg/score`): represents the score as flat tables indexed by small integer IDs,
  struct-of-arrays for hot fields and per-pass arenas. Read: Mike Acton, "Data-Oriented Design and C++" (CppCon 2014);
  Andrew Kelley, "A Practical Guide to Applying Data-Oriented Design" (2021); Richard Fabian, *Data-Oriented Design*.
- **Doing less work**: relayout runs from the edited bar until systems stop changing, visible pages are laid out first and
  parsing is lazy. Opening Beethoven 9/IV dropped from seconds in MuseScore to a fraction of a second, with most of the remaining time in
  layout.
- **Differential testing against a reference binary**: every output is compared against MuseScore's, paired with negative
  controls (stand-ins that do nothing, crash or corrupt output must fail) to validate the test harness. Read: McKeeman,
  "Differential Testing for Software" (1998).
- **Fast draw-data comparison** (`app/ddcomp`): MuseScore's draw-data comparator performs O(n²) set containment;
  BloodScore's hashes the same keys, reducing Beethoven 9/IV comparison from 20 minutes to 0.6 s (1,900x faster) with the
  same verdict across 1,448 validation pairs.
- **Edge cases**: Apple's `diff` takes hours on two 26 MB inputs passed through pipes but 0.4 s on the same files from
  disk; Qt's hash seed caused MuseScore's PDFs to vary across runs (`QT_HASH_SEED=0`); a slur with no end in the file
  produces an angle of 0/0, which the reference turns from NaN into 0.
