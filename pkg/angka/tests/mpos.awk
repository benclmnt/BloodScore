# SPDX-License-Identifier: MIT
# Read a validated .angka followed by the measure positions of its render.
# The boxes follow written order, the events playing order. Both use
# zero-based IDs, including any pickup.
BEGIN { FS = "\"" }
NR == FNR { if (/^[|]/) bars++; next }
/<element id=/ {
    if ($2 != boxes+0 || $6 == "" || $12 == "") bad = 1
    # The y coordinate alone can repeat across a page turn.
    if (boxes && ($6 != y || $12 != page)) ends = ends boxes " "
    y = $6; page = $12
    boxes++
}
scan == "route" && /<event elid=/ {
    if ($2 !~ /^[0-9]+$/ || $2 >= bars) bad = 1
    order = order (order ? " " : "") ($2 + 1)
}
END {
    if (bad || !bars || boxes != bars || (scan == "route" && !order)) {
        print "cannot match " scan " to written bars" > "/dev/stderr"
        exit 2
    }
    if (scan == "systems") print ends boxes
    else print order
}
