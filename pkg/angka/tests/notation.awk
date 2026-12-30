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
    digits = rhythm = ""
    depth = beats = 0
    for (i = 1; i <= length($0); i++) {
        c = substr($0,i,1)
        if (c == "[") depth++
        if (c == "]") depth--
        if (index("/\\^_@\047",c)) suffix[length(digits)] = suffix[length(digits)] c
        if (c !~ /[0-7.]/) continue
        if (c != ".") {
            digits = digits c
            suffix[length(digits)] = ""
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
    if (scan == "marks") {
        printf "%d %s", bar, digits
        for (i = 1; i <= length(digits); i++) if (suffix[i]) printf " %d:%s", i, suffix[i]
        print ""
    } else if (scan == "photo") {
        printf "%d\t", bar
        for (i = 1; i <= length(digits); i++) printf " %s%s", substr(digits,i,1), suffix[i]
        printf "\t%s\n", rhythm
    } else print bar rhythm
}
END { if (!bar) exit 2 }
