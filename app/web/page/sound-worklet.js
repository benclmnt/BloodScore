// SPDX-License-Identifier: MIT
// The audio thread: plays the stereo frames that `sound.js` sends, and tells how far it is.
class Frames extends AudioWorkletProcessor {
  chunks = []
  at = 0      // floats played of the first chunk
  read = 0    // frames played since the last cut
  told = 0
  turn = 0
  constructor() {
    super()
    this.port.onmessage = ({ data }) => {
      if (data.cut === undefined) return this.chunks.push(data)
      this.chunks = []
      this.at = this.read = this.told = 0
      this.turn = data.cut
    }
  }
  process(_in, [[left, right]]) {
    for (let i = 0; i < left.length && this.chunks.length; i++) {
      const c = this.chunks[0]
      left[i] = c[this.at++]
      if (right) right[i] = c[this.at]
      this.at++
      this.read++
      if (this.at >= c.length) { this.chunks.shift(); this.at = 0 }
    }
    if (this.read - this.told >= 512) {
      this.told = this.read
      this.port.postMessage({ turn: this.turn, read: this.read })
    }
    return true
  }
}
registerProcessor('frames', Frames)
