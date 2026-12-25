// SPDX-License-Identifier: MIT
// The menus and alerts that AppKit shows on the desktop. Rows come as `fill_menu` in `mac/studio_mac.m` reads them:
// depth, kind (menu, item, grayed or ticked item, separator, recent files), action, key, modifier bits, title.

const NAMES = { '\u007f': '⌫', '\b': '⌫', '\r': '↩', '\u001b': '⎋', '\t': '⇥', ' ': 'Space', '\uf700': '↑', '\uf701': '↓', '\uf702': '←', '\uf703': '→', '\uf728': '⌦', '\uf729': '↖', '\uf72b': '↘', '\uf72c': '⇞', '\uf72d': '⇟' }
const isMac = /Mac|iPhone|iPad/.test(navigator.platform)
const SIGNS = isMac ? [[8, '⌃'], [4, '⌥'], [2, '⇧'], [1, '⌘']] : [[1, 'Ctrl+'], [8, 'Win+'], [4, 'Alt+'], [2, 'Shift+']]
const keyText = (key, mods) => key && SIGNS.filter(([bit]) => mods & bit).map(([, s]) => s).join('') + (NAMES[key] ?? key.toUpperCase())

function element(kind, name, text) {
  const e = document.createElement(kind)
  if (name) e.className = name
  if (text) e.textContent = text
  return e
}

export function makeMenus(bar, picked) {
  let popped = null, open = null
  const close = () => {
    popped?.remove()
    popped = null
    open?.classList.remove('open')
    open = null
  }
  const fill = (root, rows, fromBar) => {
    const stack = [root]
    for (const row of rows.split('\n')) {
      const f = row.split('\t')
      if (f.length !== 6) continue
      const [depth, kind, action, key, mods, title] = f
      stack.length = Number(depth) + 1
      const menu = stack[depth]
      if (kind === 'r') continue
      if (kind === 's') { if (menu.lastChild && menu.lastChild.className !== 'line') menu.append(element('div', 'line')); continue }
      const item = element('div', 'item')
      item.setAttribute('role', 'menuitem')
      item.append(element('span', 'title', title))
      if (kind === 'm') {
        const inner = element('div', 'menu')
        item.classList.add('more')
        item.append(inner)
        stack.push(inner)
      } else {
        if (key) item.append(element('span', 'key', keyText(key, Number(mods))))
        if (kind === 'g') item.classList.add('gray')
        if (kind === 't') item.classList.add('ticked')
        item.addEventListener('click', e => {
          e.stopPropagation()
          if (kind === 'g') return
          close()
          picked(Number(action), fromBar)
        })
      }
      menu.append(item)
    }
  }
  bar.addEventListener('pointerdown', e => {
    const top = e.target.closest('#menu > .item')
    if (!top || e.target.closest('.menu')) return
    e.preventDefault()
    const was = open
    close()
    if (was !== top) (open = top).classList.add('open')
  })
  bar.addEventListener('pointerover', e => {
    const top = e.target.closest('#menu > .item')
    if (!open || !top || top === open) return
    open.classList.remove('open')
    ;(open = top).classList.add('open')
  })
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.menu, #menu')) close() })
  return {
    close,
    bar(rows) {
      close()
      bar.replaceChildren()
      fill(bar, rows, true)
    },
    pop(rows, x, y) {
      close()
      popped = element('div', 'menu popped')
      fill(popped, rows, false)
      document.body.append(popped)
      popped.style.left = `${Math.max(0, Math.min(x, innerWidth - popped.offsetWidth - 4))}px`
      popped.style.top = `${Math.max(0, Math.min(y, innerHeight - popped.offsetHeight - 4))}px`
    },
  }
}

// Shows an alert; the number of the button that was pressed. The last one is what Esc means.
export function ask(title, text, buttons) {
  const box = document.getElementById('ask')
  box.replaceChildren(element('h2', '', title), element('p', '', text))
  const row = box.appendChild(element('div', 'buttons'))
  return new Promise(done => {
    let chosen = buttons.length - 1
    buttons.forEach((name, i) => {
      const b = row.appendChild(element('button', i ? '' : 'main', name))
      b.addEventListener('click', () => { chosen = i; box.close() })
    })
    box.addEventListener('close', () => done(chosen), { once: true })
    box.showModal()
    row.firstChild.focus()
  })
}
