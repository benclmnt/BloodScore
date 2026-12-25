// SPDX-License-Identifier: MIT
// Draws a score's pages (`ink.blood`) with WebGL2, as `mac/ink_mac.m` does with Metal: every mark with exact area
// coverage, sharp at every zoom. Keep the shaders in step with `mac/ink.metal.inc`.

const COMMON = `#version 300 es
precision highp float; precision highp int; precision highp usampler2D;
uniform usampler2D page, glyphs;
const uint LINE_SQUARE = 1u, LINE_ROUND = 2u, GLYPH = 3u, SHAPE_ODD = 5u, PICTURE = 6u, TILES = 7u;
uint word(bool glyph, uint i) {
  ivec2 at = ivec2(int(i & 2047u), int(i >> 11));
  return glyph ? texelFetch(glyphs, at, 0).r : texelFetch(page, at, 0).r;
}
float real(bool glyph, uint i) { return uintBitsToFloat(word(glyph, i)); }
`
const VERTEX = COMMON + `
layout(location = 0) in vec4 ends;
layout(location = 1) in float b;
layout(location = 2) in uvec2 what;
layout(location = 3) in vec4 paint;
uniform vec2 at0, size; uniform float scale;
out vec2 at;
flat out vec2 half_; flat out vec4 color; flat out uint kind, shape;
void main() {
  vec2 side = vec2(gl_VertexID & 1, gl_VertexID >> 1), corner = side * 2.0 - 1.0;
  vec2 from = ends.xy * scale + at0, px;
  kind = what.x; shape = what.y;
  color = vec4(paint.rgb * paint.a, paint.a);
  if (kind == TILES) {
    at = mix(ends.xy, ends.zw, side);
    half_ = vec2(0);
    px = at * scale + at0;
  } else if (kind <= LINE_ROUND) {
    vec2 to = ends.zw * scale + at0, d = to - from;
    float len = length(d);
    vec2 dir = len > 0.0 ? d / len : vec2(1, 0);
    float hw = b > 0.0 ? b * scale / 2.0 : 0.5;
    half_ = vec2(len / 2.0 + (kind == LINE_SQUARE ? hw : 0.0), hw);
    at = corner * (half_ + (kind == LINE_ROUND ? hw : 0.0) + 1.0);
    px = (from + to) / 2.0 + dir * at.x + vec2(-dir.y, dir.x) * at.y;
  } else {
    vec2 lo = vec2(0), hi = vec2(1);
    if (kind != PICTURE) {
      bool g = kind == GLYPH;
      lo = vec2(real(g, shape), real(g, shape + 1u));
      hi = vec2(real(g, shape + 2u), real(g, shape + 3u));
    }
    vec2 x = ends.zw * scale, y = vec2(-ends.w, ends.z) * b * scale;
    half_ = 1.0 / vec2(length(x), length(y));
    at = mix(lo - half_, hi + half_, side);
    px = from + x * at.x + y * at.y;
  }
  gl_Position = vec4(px / size * vec2(2, -2) + vec2(-1, 1), 0, 1);
}`
const FRAGMENT = COMMON + `
uniform sampler2D picture;
in vec2 at;
flat in vec2 half_; flat in vec4 color; flat in uint kind, shape;
out vec4 ink;
float slab(float x, float h) { return clamp(min(x + 0.5, h) - max(x - 0.5, -h), 0.0, 1.0); }
float ramp(float t) { return t <= 0.0 ? 0.0 : t < 1.0 ? t * t / 2.0 : t - 0.5; }
float coverage(bool g, uint s, vec2 at, vec2 px, bool odd) {
  int bands = int(word(g, s + 4u));
  float top = real(g, s + 1u), step_ = max(real(g, s + 3u) - top, 1e-12) / float(bands);
  uint table = s + 5u, edges = table + uint(bands) + 1u;
  float y0 = at.y - px.y / 2.0, y1 = at.y + px.y / 2.0, right = at.x + px.x / 2.0;
  int first = clamp(int(floor((y0 - top) / step_)), 0, bands - 1);
  int last = clamp(int(floor((y1 - top) / step_)), 0, bands - 1);
  float sum = 0.0;
  for (int band = first; band <= last; band++) {
    float lo = max(y0, top + step_ * float(band)), hi = min(y1, top + step_ * float(band + 1));
    if (hi <= lo) continue;
    uint end = word(g, table + uint(band) + 1u);
    for (uint i = word(g, table + uint(band)); i < end; i++) {
      uint k = edges + i * 4u;
      vec4 e = vec4(real(g, k), real(g, k + 1u), real(g, k + 2u), real(g, k + 3u));
      float a = max(min(e.y, e.w), lo), b = min(max(e.y, e.w), hi);
      if (b <= a) continue;
      float slope = (e.z - e.x) / (e.w - e.y);
      float t0 = (right - e.x - (a - e.y) * slope) / px.x, t1 = (right - e.x - (b - e.y) * slope) / px.x;
      float share = abs(t1 - t0) < 1e-3 ? clamp((t0 + t1) / 2.0, 0.0, 1.0) : (ramp(t1) - ramp(t0)) / (t1 - t0);
      sum += e.w > e.y ? share * (b - a) : -share * (b - a);
    }
  }
  sum = abs(sum) / px.y;
  return odd ? 1.0 - abs(mod(sum, 2.0) - 1.0) : min(sum, 1.0);
}
void main() {
  float c;
  if (kind == PICTURE) {
    vec2 h = 0.5 / half_, p = (at - 0.5) / half_;
    ink = texture(picture, at) * (slab(p.x, h.x) * slab(p.y, h.y) * color.a);
    return;
  }
  if (kind == TILES) { ink = texture(picture, at / vec2(textureSize(picture, 0))); return; }
  if (kind == LINE_ROUND) {
    float past = max(abs(at.x) - half_.x, 0.0);
    c = clamp(half_.y - length(vec2(past, at.y)) + 0.5, 0.0, 1.0) * min(1.0, 2.0 * half_.y);
  } else if (kind < GLYPH) c = slab(at.x, half_.x) * slab(at.y, half_.y);
  else c = coverage(kind == GLYPH, shape, at, half_, kind == SHAPE_ODD);
  ink = color * c;
}`

const MARK = 32, WIDE = 2048, PICTURE = 6, TILES = 7, TURNS = 3
const WHITE = 0xffffffff

// `memory()` is the wasm memory as it is now. What it has is copied before a call returns.
export function makeInk(memory) {
  const canvas = document.createElement('canvas')
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance' })
  if (!gl) return null
  const shader = (type, text) => {
    const s = gl.createShader(type)
    gl.shaderSource(s, text)
    gl.compileShader(s)
    return s
  }
  const program = gl.createProgram()
  const parts = [shader(gl.VERTEX_SHADER, VERTEX), shader(gl.FRAGMENT_SHADER, FRAGMENT)]
  for (const s of parts) gl.attachShader(program, s)
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS))
    throw new Error(`the score's shaders: ${gl.getProgramInfoLog(program)} ${parts.map(s => gl.getShaderInfoLog(s))}`)
  gl.useProgram(program)
  const at = Object.fromEntries(['at0', 'size', 'scale', 'page', 'glyphs', 'picture'].map(n => [n, gl.getUniformLocation(program, n)]))
  gl.uniform1i(at.page, 0)
  gl.uniform1i(at.glyphs, 1)
  gl.uniform1i(at.picture, 2)
  gl.enable(gl.BLEND)
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
  gl.enable(gl.SCISSOR_TEST)
  for (let i = 0; i < 4; i++) {
    gl.enableVertexAttribArray(i)
    gl.vertexAttribDivisor(i, 1)
  }
  const most = gl.getParameter(gl.MAX_TEXTURE_SIZE)

  const bytes = (p, n) => new Uint8Array(memory().buffer, p >>> 0, n >>> 0)
  const words = (p, n) => new Uint32Array(memory().buffer, p >>> 0, n >>> 0)
  const wordTexture = (p, n) => {
    const t = gl.createTexture(), high = Math.max(1, Math.ceil(n / WIDE)), all = new Uint32Array(WIDE * high)
    if (n) all.set(words(p, n))
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, t)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R32UI, WIDE, high, 0, gl.RED_INTEGER, gl.UNSIGNED_INT, all)
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST]]) gl.texParameteri(gl.TEXTURE_2D, k, v)
    return t
  }
  const buffer = data => {
    const b = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, b)
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW)
    return b
  }

  const pages = new Map(), pictures = new Map()   // by number, as BigInt
  const none = wordTexture(0, 0)
  let glyphs = none, changes = 1
  const sheets = [0, 1].map(() => ({ canvas: document.createElement('canvas'), w: 0, h: 0, turn: 0, last: '', seen: 0 }))
  for (const s of sheets) s.ink = s.canvas.getContext('2d', { alpha: false })

  const few = gl.createBuffer()   // marks made for one draw
  let bound = null
  const place = (x, y, scale) => {
    gl.uniform2f(at.at0, x, y)
    gl.uniform1f(at.scale, scale)
  }
  const draw = (marks, page, first, count) => {
    if (!count) return
    if (bound !== page) {
      gl.activeTexture(gl.TEXTURE0)
      gl.bindTexture(gl.TEXTURE_2D, page)
      bound = page
    }
    gl.bindBuffer(gl.ARRAY_BUFFER, marks)
    const from = first * MARK
    gl.vertexAttribPointer(0, 4, gl.FLOAT, false, MARK, from)
    gl.vertexAttribPointer(1, 1, gl.FLOAT, false, MARK, from + 16)
    gl.vertexAttribIPointer(2, 2, gl.UNSIGNED_INT, MARK, from + 20)
    gl.vertexAttribPointer(3, 4, gl.UNSIGNED_BYTE, true, MARK, from + 28)
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, count)
  }
  const drawOne = (reals, kind, color) => {
    const m = new ArrayBuffer(MARK)
    new Float32Array(m, 0, 5).set(reals)
    new Uint32Array(m, 20, 3).set([kind, 0, color])
    gl.bindBuffer(gl.ARRAY_BUFFER, few)
    gl.bufferData(gl.ARRAY_BUFFER, m, gl.STREAM_DRAW)
    draw(few, none, 0, 1)
  }
  const show = (picture, wrap) => {
    gl.activeTexture(gl.TEXTURE2)
    gl.bindTexture(gl.TEXTURE_2D, picture)
    for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, wrap)
  }
  const drawTiles = (num, x, y, scale, r) => {
    const t = num ? pictures.get(num) : null
    if (!t || !(scale > 0)) return
    show(t, gl.REPEAT)
    place(x, y, scale)
    const left = (r[0] - x) / scale, top = (r[1] - y) / scale
    drawOne([left, top, left + r[2] / scale, top + r[3] / scale, 0], TILES, WHITE)
  }
  const drawPage = (p, num) => {
    let from = 0
    for (const i of p.pictures) {
      draw(p.marks, p.words, from, i - from)
      from = i + 1
      const t = pictures.get((num >> 32n << 32n) | BigInt(p.data[i * 8 + 6]))
      if (!t) continue
      show(t, gl.CLAMP_TO_EDGE)
      draw(p.marks, p.words, i, 1)
    }
    draw(p.marks, p.words, from, p.count - from)
  }

  const host = {
    studio_ink_glyphs(p, n) {
      if (glyphs !== none) gl.deleteTexture(glyphs)
      glyphs = wordTexture(p, n)
      bound = null
      changes++
    },
    studio_ink_page(num, p, n, w, m) {
      host.forget(num)
      const data = words(p, n * 8).slice(), found = []
      for (let i = 0; i < n; i++) if (data[i * 8 + 5] === PICTURE) found.push(i)
      pages.set(num, { data, marks: buffer(data), words: wordTexture(w, m), count: n, pictures: found })
      bound = null
      changes++
    },
    studio_ink_picture(num, w, h, p, n) {
      if (!w || !h || w > most || h > most || n < w * h * 4) return
      const t = gl.createTexture(), rgba = bytes(p, w * h * 4).slice()
      // Colours times alpha, so what a transparent pixel hides doesn't show at its edges.
      for (let i = 0; i < rgba.length; i += 4) {
        const a = rgba[i + 3]
        if (a !== 255) for (let c = 0; c < 3; c++) rgba[i + c] = (rgba[i + c] * a + 127) / 255
      }
      gl.activeTexture(gl.TEXTURE2)
      gl.bindTexture(gl.TEXTURE_2D, t)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, rgba)
      gl.generateMipmap(gl.TEXTURE_2D)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
      gl.deleteTexture(pictures.get(num) ?? null)
      pictures.set(num, t)
      changes++
    },
    studio_ink_tint(num, first, count, color) {
      const p = pages.get(num)
      const from = Number(first), to = from + Number(count)
      if (!p || to > p.count || from === to) return
      for (let i = from; i < to; i++) p.data[i * 8 + 7] = color
      gl.bindBuffer(gl.ARRAY_BUFFER, p.marks)
      gl.bufferSubData(gl.ARRAY_BUFFER, from * MARK, p.data, from * 8, (to - from) * 8)
      changes++
    },
    forget(num) {
      const p = pages.get(num)
      if (!p) return
      gl.deleteBuffer(p.marks)
      gl.deleteTexture(p.words)
      pages.delete(num)
    },
    studio_ink_drop(num) {
      host.forget(num)
      gl.deleteTexture(pictures.get(num) ?? null)
      pictures.delete(num)
      changes++
    },
    studio_ink_resize(i, w, h) {
      const s = sheets[i]
      if (!s || w > most || h > most) return 0
      s.w = s.canvas.width = w
      s.h = s.canvas.height = h
      s.seen = 0
      const wide = Math.max(1, ...sheets.map(x => x.w)), high = Math.max(1, ...sheets.map(x => x.h))
      if (canvas.width !== wide || canvas.height !== high) [canvas.width, canvas.height] = [wide, high]
      return w && h ? 1 : 0
    },
    // What is drawn is copied at once, so the turns that a sheet has share one canvas; `ui` only needs to see them change.
    studio_ink_target: (i, slot) => BigInt(i * TURNS + slot),
    studio_ink_settle() {},
    studio_ink_render(i, scale, density, cp, cn, op, on, tp, tn, ip, inn, pp, pn, vp, vn) {
      const s = sheets[i], m = memory().buffer
      if (!s?.w || !s.h || gl.isContextLost()) return 0
      const corner = new Float32Array(m, cp, 2), colors = new Uint32Array(m, op, 2), tiles = new BigUint64Array(m, tp, 2)
      const ids = inn ? new BigUint64Array(m, ip, inn) : [], places = pn ? new Float32Array(m, pp, pn) : []
      const over = words(vp, vn * 8)
      const now = [scale, density, corner, colors, tiles, ids, places, over].join('|')
      if (s.seen === changes && now === s.last) return s.turn + 1
      s.turn = (s.turn + 1) % TURNS
      const { w, h } = s, low = canvas.height - h
      gl.viewport(0, low, w, h)
      gl.uniform2f(at.size, w, h)
      gl.scissor(0, low, w, h)
      gl.clearColor((colors[0] & 255) / 255, (colors[0] >> 8 & 255) / 255, (colors[0] >> 16 & 255) / 255, 1)
      gl.clear(gl.COLOR_BUFFER_BIT)
      gl.activeTexture(gl.TEXTURE1)
      gl.bindTexture(gl.TEXTURE_2D, glyphs)
      bound = null
      drawTiles(tiles[0], corner[0], corner[1], density, [0, 0, w, h])
      for (let k = 0; k < ids.length; k++) {
        const o = places.subarray(k * 7, k * 7 + 7), r = o.subarray(2)
        const within = (v, most) => Math.trunc(Math.min(Math.max(v, 0), most))
        let x0 = 0, y0 = 0, x1 = w, y1 = h
        if (r[4]) {
          ;[x0, y0, x1, y1] = [within(r[0], w), within(r[1], h), within(r[0] + r[2], w), within(r[1] + r[3], h)]
          if (x1 <= x0 || y1 <= y0) continue
        }
        gl.scissor(x0, low + h - y1, x1 - x0, y1 - y0)
        place(0, 0, 1)
        drawOne([r[0], r[1] + r[3] / 2, r[0] + r[2], r[1] + r[3] / 2, r[3]], 0, colors[1])
        const from = r[4] ? corner : r
        if (r[2] > 0) drawTiles(tiles[1], from[0], from[1], scale, r)
        const p = pages.get(ids[k])
        if (p) {
          place(o[0], o[1], scale)
          drawPage(p, ids[k])
        }
      }
      gl.scissor(0, low, w, h)
      if (vn) {
        place(0, 0, 1)
        gl.bindBuffer(gl.ARRAY_BUFFER, few)
        gl.bufferData(gl.ARRAY_BUFFER, over, gl.STREAM_DRAW)
        draw(few, none, 0, vn)
      }
      s.ink.drawImage(canvas, 0, 0, w, h, 0, 0, w, h)
      s.last = now
      s.seen = changes
      return s.turn + 1
    },
  }
  const { forget, ...imports } = host
  // The canvas behind an external image of `ui`.
  const sheetOf = slot => sheets[Math.floor((slot - 1) / TURNS)]?.canvas
  return { imports, sheetOf, shown: () => sheets[0].seen > 0 && pages.size > 0 }
}
