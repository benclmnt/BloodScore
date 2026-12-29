# SPDX-License-Identifier: MIT
# Written .angka rows only. The lyric chart omits rests and tied notes;
# a rewrite can turn [1.] into 1. Keep both in the camera trial scans.
function put(symbol, lines) {
    rhythm = rhythm " " symbol (lines ? lines : "")
}
# Only called for a validated draft. In jianpu [17] [.4] has two
# isolated underlines and no printed dot: the 7 lasts a full beat.
function underline(symbol, beats,    lines) {
    if (!beats) return
    while (beats < 1) { beats *= 2; lines++ }
    put(symbol, lines)
    while (beats >= 2) { put(symbol == "r" ? "r" : "-", 0); beats-- }
    while (beats > 1) { rhythm = rhythm "."; beats = (beats - 1) * 2 }
}
/^[|]/ {
    bar++
    digits = marks = rhythm = ""
    marked = depth = beats = 0
    for (i = 1; i <= length($0); i++) {
        c = substr($0,i,1)
        if (c == "[") depth++
        if (c == "]") depth--
        if (index("/\\^_@\047",c)) {
            if (!marked) marks = marks " " length(digits) ":"
            marks = marks c
            marked = 1
        }
        if (c !~ /[0-7.]/) continue
        if (c != ".") {
            digits = digits c
            marked = 0
            c = (c == "0" ? "r" : "x")
        }
        if (scan == "jianpu") {
            if (c != ".") {
                underline(symbol, beats)
                symbol = c
                beats = 0
            }
            beats += 1 / (2 ^ depth)
        } else put(c, depth)
    }
    if (scan == "jianpu") underline(symbol, beats)
    if (scan == "marks") print bar, digits marks
    else if (scan == "photo") printf "%d\t%s\t%s\n", bar, digits marks, rhythm
    else print bar rhythm
}
END { if (!bar) exit 2 }
