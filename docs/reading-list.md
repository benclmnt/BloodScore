# Reading list: interesting things in a music notation program

Collected while rewriting MuseScore in Blood (December 2026): the algorithms the code relies on, why some were hard to
match bit for bit, and where to read more. Each entry says where it lives in our code. Rough order within a section: most
rewarding first.

## Numbers: getting the same bits as someone else

- **Correctly rounded maths: CORE-MATH and crlibm.** `sin`, `cos`, `atan` that always return the double nearest the exact
  result. Ziv's two-phase trick: a fast polynomial with a proven error bound, and an expensive exact path only when the
  result is too close to call. Ours (`pkg/geom/trig.blood`) are correctly rounded but always take the slow path, 8-16x
  slower than Apple's libm; Apple's are faster but wrong in the last bit on 1-2% of inputs, which is why 4 big scores
  differ from MuseScore by a thousandth of a unit. Read: CORE-MATH (Paul Zimmermann et al., INRIA, core-math.gitlabpages.inria.fr),
  the crlibm documentation (Arénaire, ENS Lyon), Jean-Michel Muller, *Handbook of Floating-Point Arithmetic*.
- **Double-double arithmetic** (`Wide` in `trig.blood`): a number as the sum of two doubles, twice the precision, built
  from error-free transformations (Knuth's TwoSum, Dekker's TwoProduct). Read: Dekker 1971; the QD library (Hida, Li, Bailey).
- **Fused multiply-add changes results.** MuseScore's arm64 build lets the compiler fuse `a*b + c` into one rounding; the
  x86 build doesn't. To match its slurs and stems we had to fuse in exactly the same places (`ms_geom.Transform`). A good
  lesson that "the same C++" isn't the same arithmetic on two CPUs.
- **Tolerant comparisons that layout branches on** (`pkg/geom/real.blood`): MuseScore has two rules (1e-9 relative to the
  smaller value, 1e-7 relative to the larger), and its 1e-7 is `1/10/10/10/10/10/10/10`, not the double nearest 1e-7. Layout
  takes different branches on the result, so a port must copy the exact rule. Read: Bruce Dawson, "Comparing Floating
  Point Numbers, 2012 Edition".

## Drawing: vectors to pixels

- **Coverage-accumulation rasterizers** (`pkg/draw/raster.blood`, a port of Qt's `qgrayraster`, itself from FreeType's
  "smooth" rasterizer): each edge adds signed area and coverage to the cells it crosses; one sweep per scanline turns them
  into exact anti-aliased pixels, under the nonzero or even-odd rule. Read: Raph Levien, "Inside the fastest font renderer in
  the world" (font-rs, 2016); FreeType's `ftgrays.c` comments.
- **Fixed point: 26.6 and 16.16** (`line_raster.blood`): FreeType and Qt do geometry in integers with 6 or 16 fraction bits,
  so results are identical on every machine. Thin lines take a different code path from filled shapes, which is why they
  had to be ported separately.
- **Offsetting Bézier curves for strokes** (`curve_stroke.blood`, Qt's `QStroker`): the offset of a Bézier isn't a Bézier,
  so strokers subdivide and approximate. Read: Raph Levien, "Cleaner parallel curves with Euler spirals" (2023);
  "Flattening quadratic Béziers" (2019); Mark Kilgard, "Polar Stroking" (2020).
- **Rendering on the GPU** (for later: AGENTS.md allows Metal/WebGPU): Vello (compute-shader 2D rendering, Levien et al.),
  Eric Lengyel's Slug (glyphs drawn from their curves in a pixel shader), Valve's signed distance fields for text (Green, 2007).

## Fonts and text

- **SMuFL, the Standard Music Font Layout** (`pkg/draw/smufl*.blood`, `fonts/`): how music fonts (Bravura, Leland, Petaluma)
  name ~3,000 symbols and publish metadata layout depends on: where a stem attaches to a notehead, "cutouts" so an
  accidental can tuck into a notehead's corner, engraving defaults like line thicknesses. Read: w3c.github.io/smufl.
- **Inside OpenType** (`cff.blood`, `glyf.blood`, `gvar.blood`, `sbix.blood`): cubic outlines as CFF charstrings (a little
  stack machine), quadratic TrueType contours, variable fonts as per-axis point deltas (gvar), colour bitmaps (sbix).
  Read: the OpenType spec (Microsoft Learn), Behdad Esfahbod's writing on HarfBuzz.
- **Font subsetting for PDF** (`subset.blood`): Qt's writer converts every glyph to quadratic TrueType contours, cubic to
  quadratic, and renumbers them. Matching its PDFs meant matching that conversion.
- **The Unicode Bidirectional Algorithm** (`rtl.blood`): how Hebrew or Arabic text mixes with numbers and Latin, with its
  W1-W7 rules for weak characters. Read: Unicode UAX #9.
- **Hinted bitmap strikes** (`strikes.blood`): small text is drawn from pre-rendered glyphs at subpixel phases, large text
  from outlines; the switch is at 64 device pixels in Qt.

## Files

- **DEFLATE as zlib writes it** (`png_deflate.blood`): LZ77 with a rolling hash and hash chains, "lazy" matching (try the
  next position before committing), then Huffman codes. Our PNGs are byte-identical to libpng's level 6 output, so this
  matches zlib's `deflate_slow` exactly. Read: RFC 1951; Mark Adler's and Jean-loup Gailly's zlib notes (`algorithm.txt`).
- **PNG row filters** (`png_filter.blood`): predicting each byte from its neighbours (Paeth predictor) before compressing.
- **PDF internals** (`pdf.blood`): objects, cross-reference table, CID fonts and ToUnicode maps. Read: the PDF 1.7 spec, or
  "PDF Explained" (John Whitington).
- **Faster and parallel DEFLATE** (where PNG export's time goes: ~51% deflate, 25% raster, 12% filter on a 1200 dpi page).
  Parallel: pigz (Mark Adler: 128 KB blocks primed with the previous 32 KB, different bytes from zlib); Klein & Wiseman,
  "Parallel Lempel-Ziv Coding" (2005). Same format, faster: zlib-ng (its compat mode keeps zlib's choices: the model for a
  byte-exact speed-up), Cloudflare's zlib fork (SIMD longest_match), libdeflate (Eric Biggers: near-optimal parsing, whole
  buffers), Intel ISA-L igzip. PNG only: fpng (Rich Geldreich) and fpnge (Luca Versari): 10-30x libpng with RLE matches,
  precomputed Huffman tables and SIMD filters. GPU: Ozsoy & Swany, CULZSS (2011); Patel et al. (2012); Sitaridi et al.,
  Gompresso (ICPP 2016); Weissenberger & Schmidt, parallel Huffman decoding (2018). Successors: Zstandard (RFC 8878),
  Brotli (RFC 7932). Why byte-exact rules out pigz-style splitting within a page: zlib's every choice depends on all the
  input before it, so we can only make the same choices faster (and go wide across pages).

## Sound

- **SoundFont synthesis** (`pkg/synth`, FluidSynth's design): play recorded samples at other pitches by interpolation,
  shape them with ADSR envelopes and LFOs, apply a per-voice resonant low-pass filter (a biquad, `filter.blood`), with
  "modulators" wiring MIDI controls to parameters. Read: the SoundFont 2.04 spec; FluidSynth's source.
- **Vorbis decoding** (`vorbis.blood`, `mdct.blood`): SF3 SoundFonts store samples as Ogg Vorbis. An inverse MDCT,
  overlapping windows, "floor" curves for the spectral envelope. Matching MuseScore to the 16-bit sample meant doing
  stb_vorbis's float butterflies in its exact order. Read: the Vorbis I spec; Sean Barrett's `stb_vorbis.c`.
- **Algorithmic reverb** (`reverb.blood`): MuseScore's reverb is 24 modulated feedback delay lines plus early reflections,
  on power-of-two ring buffers. Read: Jot's feedback delay networks; Schroeder's 1962 paper; Freeverb; Valhalla DSP's blog.

## Engraving: laying out music

- **Horizontal spacing** (`pkg/layout/spacing.blood`): notes get space roughly by the logarithm of their duration, then
  everything is pushed as close as the shapes allow ("springs and rods"). Read: Gourlay, "Spacing a line of music" (1987);
  Haken and Blostein, "A new algorithm for horizontal spacing of printed music" (1995); Elaine Gould, *Behind Bars*.
- **Line and page breaking**: MuseScore fills each system greedily; LilyPond breaks lines and pages optimally like TeX's
  Knuth-Plass algorithm. Read: Knuth and Plass, "Breaking paragraphs into lines" (1981); LilyPond's essay on engraving.
- **Skylines and shapes for collisions** (`skyline.blood`, `pkg/geom/shape.blood`): the outline of everything above and
  below a staff, so dynamics, slurs and the next staff sit as close as they can without touching.
- **Beams** (`beams.blood`, `beam_slope.blood`): slopes and positions snap to quarter-space positions relative to the staff
  lines. LilyPond scores candidate beam positions ("quanting"), a nice optimisation-by-scoring idea.
- **Slurs** (`slurs.blood`, `slur.blood`): Béziers bent so nothing under them collides; LilyPond also scores candidates.
- **Vertical justification** (`page_fill.blood`): spreading the space left at the foot of a page over staves and systems.
- **Books**: Elaine Gould, *Behind Bars* (the modern bible); Ted Ross, *The Art of Music Engraving and Processing*.

## Speed, and testing against an oracle

- **Data-oriented design**: the score as flat tables with small integer ids, struct-of-arrays for hot fields, arenas per
  pass (`pkg/score`). Read: Mike Acton, "Data-Oriented Design and C++" (CppCon 2014); Andrew Kelley, "A Practical Guide to
  Applying Data-Oriented Design" (2021); Richard Fabian, *Data-Oriented Design*.
- **Doing less work**: relayout from the edited bar until systems stop changing; lay out visible pages first; parse lazily.
  Opening Beethoven 9/IV went from MuseScore's 5.3 s to ~0.3 s, most of the rest being layout.
- **Differential testing against a reference binary**: every output compared with MuseScore's, with negative controls
  (stand-ins that do nothing, crash or corrupt output must fail) so a passing test means something. Read: McKeeman,
  "Differential Testing for Software" (1998).
- **A comparator 1,900x faster** (`app/ddcomp`): MuseScore's draw-data comparison is O(n²) set containment; ours hashes
  the same keys. 20 minutes became 0.6 s on Beethoven 9/IV, same verdict on 1,448 validation pairs.
- **Small surprises**: Apple's `diff` takes hours on two 26 MB inputs through pipes and 0.4 s on the same files from disk;
  Qt's hash seed made MuseScore's PDFs differ run to run (`QT_HASH_SEED=0`); a slur with no end in the file has an angle of
  0/0, and the reference quietly turns that NaN into 0.
