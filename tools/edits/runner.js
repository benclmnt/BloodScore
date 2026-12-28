// SPDX-License-Identifier: MIT
// Runs an edit spec (tools/edits/*.edit) inside MuseScore as a "macros" extension.
// tools/bench-edits.sh prepends `var SPEC = "<file contents>";` and installs the result as action "run";
// the converter writes the edited score.
// Prints "BENCH NAME MS" per command to the MuseScore log (api.log.info).

function tokens(line) {
    var out = [], m, re = /"([^"]*)"|(\S+)/g
    while ((m = re.exec(line)) !== null) out.push(m[1] !== undefined ? m[1] : m[2])
    return out
}

function measures() {
    var ms = []
    for (var m = curScore.firstMeasure; m; m = m.nextMeasure) ms.push(m)
    return ms
}

function endTick() { return curScore.lastSegment.tick + 1 }

// tick range of 1-based measures [first, last]
function measureRange(first, last) {
    var ms = measures()
    // Short scores have fewer measures than a spec may ask for.
    first = Math.min(Math.max(first, 1), ms.length); last = Math.min(Math.max(last, first), ms.length)
    var a = ms[first - 1].firstSegment.tick
    var b = last < ms.length ? ms[last].firstSegment.tick : endTick()
    return [a, b]
}

function selectMeasures(first, last) {
    var r = measureRange(first, last)
    curScore.selection.selectRange(r[0], r[1], 0, curScore.nstaves)
}

function cursorAt(staff) {
    var c = curScore.newCursor(); c.staffIdx = staff; c.voice = 0; c.rewind(0)
    return c
}

// every element of a type: segment annotations, plus chord lyrics and articulations (ornaments live there)
function removeAll(typeName) {
    var type = Element[typeName.toUpperCase()]
    var doomed = []
    function take(list) { for (var j = 0; list && j < list.length; j++) if (list[j].type === type) doomed.push(list[j]) }
    for (var s = curScore.firstSegment(); s; s = s.next) {
        take(s.annotations)
        for (var t = 0; t < curScore.ntracks; t++) {
            var e = s.elementAt(t)
            if (e && e.type === Element.CHORD) { take(e.lyrics); take(e.articulations) }
        }
    }
    for (var k = 0; k < doomed.length; k++) removeElement(doomed[k])
}

var OPS = {
    "append-measures": function(a) { curScore.appendMeasures(parseInt(a[0])) },
    "delete-measures-last": function(a) {
        var n = measures().length
        selectMeasures(n - parseInt(a[0]) + 1, n); cmd("time-delete")
    },
    "text": function(a) { curScore.addText(a[0], a[1]) },
    "add-part": function(a) { curScore.appendPart(a[0]) },
    "remove-part-last": function() { curScore.removeParts([curScore.parts[curScore.parts.length - 1]]) },
    // Staves of the first part, by number from 0. The user interface also arranges the brackets by the score order after
    // adding one, as moving a staff to where it is does.
    "add-staff": function() {
        var last = curScore.staves.filter(function(x) { return x.part.is(curScore.parts[0]) }).pop()
        curScore.moveStaves([curScore.appendStaff(curScore.parts[0])], last, 1)
    },
    "add-linked-staff": function() {
        var last = curScore.staves.filter(function(x) { return x.part.is(curScore.parts[0]) }).pop()
        curScore.moveStaves([curScore.appendLinkedStaff(curScore.staves[0], curScore.parts[0])], last, 1)
    },
    "remove-staff": function(a) {
        var own = curScore.staves.filter(function(x) { return x.part.is(curScore.parts[0]) }), at = parseInt(a[0])
        if (own.length > 1 && at < own.length) curScore.removeStaves([own[at]])
    },
    "move-staff": function(a) {
        var own = curScore.staves.filter(function(x) { return x.part.is(curScore.parts[0]) }), from = parseInt(a[0]), to = parseInt(a[1])
        if (Math.max(from, to) < own.length) curScore.moveStaves([own[from]], own[to], to > from ? 1 : 0)
    },
    // Parts and staves by number from 0; nothing happens without them.
    "replace-instrument": function(a) { if (curScore.parts[parseInt(a[0])]) curScore.replaceInstrument(curScore.parts[parseInt(a[0])], a[1]) },
    "move-part": function(a) {
        var from = parseInt(a[0]), to = parseInt(a[1])
        if (Math.max(from, to) < curScore.parts.length) curScore.moveParts([curScore.parts[from]], curScore.parts[to], to > from ? 1 : 0)
    },
    "show-part": function(a) { if (curScore.parts[parseInt(a[0])]) curScore.setPartVisible(curScore.parts[parseInt(a[0])], a[1] === "1") },
    "sharp-flat": function(a) { if (curScore.parts[parseInt(a[0])]) curScore.setPartSharpFlat(curScore.parts[parseInt(a[0])], parseInt(a[1])) },
    // A number of the style, by its name in files.
    "style": function(a) { curScore.style.setValue(a[0], parseFloat(a[1])) },
    "score-order": function(a) { curScore.setScoreOrder(a[0]) },
    "staff-type": function(a) { if (curScore.staves[parseInt(a[0])]) curScore.setStaffType(curScore.staves[parseInt(a[0])], parseInt(a[1])) },
    "system-objects": function(a) {
        var at = a[1] === "-" ? curScore.staves.length - 1 : parseInt(a[1]), to = curScore.staves[at]
        if (!to || at === 0) return
        if (a[0] === "add") curScore.addSystemObjects([to])
        else if (a[0] === "remove") curScore.removeSystemObjects([to])
        else if (curScore.staves.length > parseInt(a[2])) curScore.moveSystemObjects(to, curScore.staves[parseInt(a[2])])
    },
    "lock-systems": function(a) { curScore.addRemoveSystemLocks(parseInt(a[0]), a[1] === "1") },
    "per-measure-dynamic": function(a) {
        var c = cursorAt(parseInt(a[0]))
        while (c.segment) {
            var d = newElement(Element.DYNAMIC); d.text = a[1]; c.add(d)
            if (!c.nextMeasure()) break
        }
    },
    "per-chord-lyrics": function(a) {
        var c = cursorAt(parseInt(a[0]))
        while (c.segment) {
            if (c.element && c.element.type === Element.CHORD) { var l = newElement(Element.LYRICS); l.text = a[1]; c.add(l) }
            if (!c.next()) break
        }
    },
    "per-measure-hairpin": function(a) {
        var c = cursorAt(parseInt(a[0]))
        while (c.segment) {
            var h = newElement(Element.HAIRPIN), m = c.measure
            h.spannerTick = m.tick; h.spannerTicks = m.ticks; h.spannerTrack2 = c.track
            c.add(h)
            if (!c.nextMeasure()) break
        }
    },
    "per-chord-ornament": function(a) {
        var c = cursorAt(parseInt(a[0]))
        while (c.segment) {
            if (c.element && c.element.type === Element.CHORD) { var o = newElement(Element.ORNAMENT); o.symbol = SymId[a[1]]; c.element.add(o) }
            if (!c.next()) break
        }
    },
    "remove": function(a) { removeAll(a[0]) },
    // what a palette drop onto a range does to the score: the element lands on every chord in the range
    "drop-articulation": function(a) {
        var r = measureRange(parseInt(a[0]), parseInt(a[1]))
        for (var s = curScore.firstSegment(); s; s = s.next) {
            if (s.tick < r[0] || s.tick >= r[1]) continue
            for (var t = 0; t < curScore.ntracks; t++) {
                var e = s.elementAt(t)
                if (e && e.type === Element.CHORD) { var x = newElement(Element.ARTICULATION); x.symbol = SymId[a[2]]; e.add(x) }
            }
        }
    },
    // what dragging elements does to the score: their offset moves
    "nudge": function(a) {
        var type = Element[a[0].toUpperCase()], dx = parseFloat(a[1]), dy = parseFloat(a[2])
        for (var s = curScore.firstSegment(); s; s = s.next)
            for (var i = 0; i < s.annotations.length; i++)
                if (s.annotations[i].type === type) { s.annotations[i].offsetX += dx; s.annotations[i].offsetY += dy }
    },
    // a property of the font of every text of a type
    "font": function(a) {
        var type = Element[a[0].replace(/([a-z])([A-Z])/g, "$1_$2").toUpperCase()]
        for (var s = curScore.firstSegment(); s; s = s.next)
            for (var i = 0; i < s.annotations.length; i++)
                if (s.annotations[i].type === type) s.annotations[i][a[1]] = a[1] === "fontFace" ? a[2] : parseFloat(a[2])
    },
    // a property of every line of a type
    "line": function(a) {
        var type = Element[a[0].toUpperCase()], list = curScore.spanners, value = parseInt(a[2])
        for (var i = 0; i < list.length; i++)
            if (list[i].type === type) list[i][a[1]] = a[1] === "lineVisible" ? value !== 0 : value
    },
    "select-range": function(a) { selectMeasures(parseInt(a[0]), parseInt(a[1])) },
    // a range of measures and of staves (0-based, "-" for the last), then an action
    "range-action": function(a) {
        var r = measureRange(parseInt(a[0]), parseInt(a[1])), last = a[3] === "-" ? curScore.nstaves : Math.min(parseInt(a[3]) + 1, curScore.nstaves)
        // The elements within a range are only looked up at the end of a command.
        curScore.startCmd(); curScore.selection.selectRange(r[0], r[1], Math.min(parseInt(a[2]), last - 1), last); curScore.endCmd()
        cmd(a[4])
    },
    // an action on part of the staves' measures: from a beat of one measure to a beat of another, in quarters from 0
    "beats-action": function(a) {
        var from = measureRange(parseInt(a[0]), parseInt(a[0]))[0] + parseInt(a[1]) * division
        var to = measureRange(parseInt(a[2]), parseInt(a[2]))[0] + parseInt(a[3]) * division
        if (to >= curScore.lastSegment.tick) to = endTick()
        curScore.startCmd(); curScore.selection.selectRange(from, to, 0, curScore.nstaves); curScore.endCmd()
        cmd(a[4])
    },
    // the first note of every Nth chord of the first voice of the first staff, one after the other, then the actions on each
    "each-note-action": function(a) {
        var c = cursorAt(0), found = [], n = 0
        while (c.segment) {
            if (c.element && c.element.type === Element.CHORD && n++ % parseInt(a[0]) === 0) found.push(c.element.notes[0])
            if (!c.next()) break
        }
        for (var i = 0; i < found.length; i++) {
            // Only a selection that the user interface makes tells note input which duration to go on with,
            // so go to the chord with its actions first: from the one before it or after it.
            var there = false
            for (var way = 0; way < 2 && !there; way++) {
                var back = way ? "next-chord" : "prev-chord"
                curScore.selection.select(found[i], false); cmd(back)
                if (curScore.selection.elements[0] && curScore.selection.elements[0].is(found[i])) continue
                for (var k = 0; k < 9 && !there; k++) {
                    cmd(way ? "prev-chord" : "next-chord")
                    var at = curScore.selection.elements[0]
                    there = at && at.type === Element.NOTE && at.parent.is(found[i].parent)
                }
            }
            curScore.selection.select(found[i], false)
            for (var j = 1; j < a.length; j++) cmd(a[j])
        }
    },
    "time-signature": function(a) {
        var c = cursorAt(0), nd = a[1].split("/"), t = newElement(Element.TIMESIG)
        c.rewindToTick(measureRange(parseInt(a[0]), parseInt(a[0]))[0])
        t.timesig = fraction(parseInt(nd[0]), parseInt(nd[1])); c.add(t)
    },
    "select-all-action": function(a) { cmd("notation-select-all"); cmd(a[0]) },

    "notes": function(a) {
        var c = cursorAt(parseInt(a[0]))
        c.rewindToTick(measureRange(parseInt(a[1]), parseInt(a[1]))[0])
        var nd = a[4].split("/"); c.setDuration(parseInt(nd[0]), parseInt(nd[1]))
        for (var i = 0; i < parseInt(a[2]); i++) c.addNote(parseInt(a[3]))
    },
    // STAFF VOICE MEASURE, then what is entered one after the other: a length (1/8), a pitch (64), one more note of the
    // chord before (+67), a rest (r), a tuplet as long as the length (t3:2), whose notes get their own length.
    // Each is a command, as when typed: a slur whose end is replaced twice in one command is lost.
    "type-action": function(a) {
        var c = cursorAt(parseInt(a[0])), len = ["1", "4"]
        c.rewindToTick(measureRange(parseInt(a[2]), parseInt(a[2]))[0]); c.voice = parseInt(a[1])
        for (var i = 3; i < a.length; i++) {
            var x = a[i]
            curScore.startCmd()
            if (x.indexOf("/") > 0) { len = x.split("/"); c.setDuration(parseInt(len[0]), parseInt(len[1])) }
            else if (x === "r") c.addRest()
            else if (x[0] === "t") {
                var r = x.slice(1).split(":")
                c.addTuplet(fraction(parseInt(r[0]), parseInt(r[1])), fraction(parseInt(len[0]), parseInt(len[1])))
            }
            else c.addNote(parseInt(x), x[0] === "+")
            curScore.endCmd()
        }
    },
    // TYPE, then "note" or "bar", then a measure: copies the last written element of the type and pastes it on the first note
    // of the measure's first staff, or on the measure as a range of all staves. Only where the clipboard is the program's own
    // (tools/mscore-offscreen.sh): it would replace what the user copied.
    "copy-one-action": function(a) {
        var type = Element[a[0].replace(/([a-z])([A-Z])/g, "$1_$2").toUpperCase()], last = null
        function take(list) { for (var i = 0; list && i < list.length; i++) if (list[i].type === type && !list[i].generated) last = list[i] }
        take(curScore.spanners)
        for (var m = curScore.firstMeasure; m; m = m.nextMeasure) take(m.elements)
        for (var s = curScore.firstSegment(); s; s = s.next) {
            take(s.annotations)
            for (var t = 0; t < curScore.ntracks; t++) {
                var e = s.elementAt(t)
                take([e].filter(Boolean))
                if (!e || e.type !== Element.CHORD) continue
                for (var n = 0; n < e.notes.length; n++) { take(e.notes[n].elements); take(e.notes[n].spannerForward) }
            }
        }
        if (!last) return
        // Scripts may only select notes, rests and some texts, so go to it as the keyboard does. Of a line, a piece is selected.
        var pieces = last.spannerSegments && last.spannerSegments.length ? last.spannerSegments : [last]
        function there() {
            var at = curScore.selection.elements[0]
            for (var i = 0; at && i < pieces.length; i++) if (at.is(pieces[i])) return true
            return false
        }
        cmd("first-element")
        for (var steps = 0; !there(); steps++) {
            if (steps === 5000) throw new Error("no way to the " + a[0])
            cmd("next-element")
        }
        cmd("copy")
        var r = measureRange(parseInt(a[2]), parseInt(a[2]))
        if (a[1] === "bar") { curScore.startCmd(); curScore.selection.selectRange(r[0], r[1], 0, curScore.nstaves); curScore.endCmd() }
        else {
            var c = cursorAt(0); c.rewindToTick(r[0])
            while (c.element && c.element.type !== Element.CHORD && c.next()) {}
            if (!c.element || c.element.type !== Element.CHORD) return
            curScore.selection.select(c.element.notes[0], false)
        }
        cmd("paste")
    },
    // Measures FIRST to LAST of a staff (from 0) are copied and pasted on measure TO of staff ON. Only as copy-one-action.
    "copy-bars-action": function(a) {
        function range(first, last, staff) {
            var r = measureRange(first, last)
            staff = Math.min(staff, curScore.nstaves - 1)
            curScore.startCmd(); curScore.selection.selectRange(r[0], r[1], staff, staff + 1); curScore.endCmd()
        }
        range(parseInt(a[0]), parseInt(a[1]), parseInt(a[2]))
        // Nothing is, in a multimeasure rest. The clipboard still has what was copied in the score before.
        if (!curScore.selection.elements.length) return
        cmd("copy")
        range(parseInt(a[3]), parseInt(a[3]), parseInt(a[4])); cmd("paste")
    },
    "copy-paste": function(a) {
        selectMeasures(parseInt(a[0]), parseInt(a[1])); cmd("copy")
        selectMeasures(parseInt(a[2]), parseInt(a[2])); cmd("paste")
    }
}

// Ops headless MuseScore can't perform (see standard.edit); reported as n/a.
var HEADLESS_UNSUPPORTED = { "slurs": true, "undo": true, "redo": true, "copy-paste": true }

function main() {
    var lines = SPEC.split("\n")
    for (var i = 0; i < lines.length; i++) {
        var line = lines[i].trim()
        if (!line || line[0] === "#") continue
        var t = tokens(line), name = t[0], op = t[1], args = t.slice(2)
        if (HEADLESS_UNSUPPORTED[op]) { api.log.info("BENCH " + name + " n/a"); continue }
        var t0 = Date.now()
        // An action of the user interface makes its own command, and some crash inside another.
        var own = /-action$/.test(op)
        try {
            if (own) OPS[op](args)
            else { curScore.startCmd(); OPS[op](args); curScore.endCmd() }
        } catch (e) {
            api.log.info("BENCH_ERROR " + name + " " + e); curScore.endCmd()
            // Seen in the saved score too, so that a failed edit is never taken for one that changes nothing.
            curScore.startCmd(); curScore.addText("title", "BENCH_ERROR " + name + " " + e); curScore.endCmd()
        }
        api.log.info("BENCH " + name + " " + (Date.now() - t0) + " selected=" + curScore.selection.elements.length)
        curScore.selection.clear()
    }
}
