// Shared page behaviour, loaded on every page.

// A submit button with data-confirm asks before its form is sent. (Inline
// onclick handlers would need the Content-Security-Policy to allow inline
// scripts.)
document.addEventListener('submit', (event) => {
    const message = event.submitter?.dataset.confirm
    if (message && !window.confirm(message)) event.preventDefault()
})

// The floating Poké Ball menu button on phones.
// Drag it anywhere; when you let go it sticks to the nearest side of the
// screen, and the spot is remembered for next time. A tap (no drag) opens
// the menu, which opens beside the ball: above it when the ball is low
// on the screen, below it when the ball is high.
(() => {
    const ball = document.querySelector('.poke-fab')
    const menu = document.getElementById('fab-menu')
    if (!ball || !menu) return

    const STORAGE_KEY = 'poke-fab-position'
    const EDGE = 16          // gap to the screen edge, px
    const DRAG_START = 8     // movement before a press counts as a drag, px

    let side = 'right'       // which side the ball sticks to
    let fromTop = null       // the ball's top as a share of the free height; null = default corner
    let press = null         // the current press: start point and offset
    let dragged = false

    function load() {
        try {
            const saved = JSON.parse(localStorage.getItem(STORAGE_KEY))
            if (saved && (saved.side === 'left' || saved.side === 'right') && typeof saved.fromTop === 'number') {
                side = saved.side
                fromTop = Math.min(1, Math.max(0, saved.fromTop))
            }
        } catch { /* storage may be unavailable; keep the default corner */ }
    }

    function save() {
        try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify({ side, fromTop }))
        } catch { /* not remembered, still works */ }
    }

    // Place the ball at its side and height, kept inside the screen.
    function place() {
        if (fromTop === null) return  // the CSS default: bottom-right corner
        const free = window.innerHeight - ball.offsetHeight - 2 * EDGE
        ball.style.top = `${EDGE + Math.round(fromTop * Math.max(0, free))}px`
        ball.style.bottom = 'auto'
        ball.style.left = side === 'left' ? `${EDGE}px` : 'auto'
        ball.style.right = side === 'right' ? `${EDGE}px` : 'auto'
    }

    ball.addEventListener('pointerdown', (event) => {
        if (event.button !== 0) return
        const box = ball.getBoundingClientRect()
        press = { x: event.clientX, y: event.clientY, dx: event.clientX - box.left, dy: event.clientY - box.top }
        dragged = false
        ball.setPointerCapture(event.pointerId)
    })

    ball.addEventListener('pointermove', (event) => {
        if (!press) return
        if (!dragged && Math.hypot(event.clientX - press.x, event.clientY - press.y) < DRAG_START) return
        if (!dragged) {
            dragged = true
            ball.classList.add('is-dragging')
            if (menu.matches(':popover-open')) menu.hidePopover()
        }
        const maxLeft = window.innerWidth - ball.offsetWidth
        const maxTop = window.innerHeight - ball.offsetHeight
        ball.style.left = `${Math.min(maxLeft, Math.max(0, event.clientX - press.dx))}px`
        ball.style.top = `${Math.min(maxTop, Math.max(0, event.clientY - press.dy))}px`
        ball.style.right = 'auto'
        ball.style.bottom = 'auto'
    })

    function endPress() {
        if (!press) return
        press = null
        if (!dragged) return
        ball.classList.remove('is-dragging')
        const box = ball.getBoundingClientRect()
        side = box.left + box.width / 2 < window.innerWidth / 2 ? 'left' : 'right'
        const free = window.innerHeight - box.height - 2 * EDGE
        fromTop = free > 0 ? Math.min(1, Math.max(0, (box.top - EDGE) / free)) : 1
        place()
        save()
    }

    ball.addEventListener('pointerup', endPress)
    ball.addEventListener('pointercancel', endPress)

    // A drag ends with a click; don't let that click open the menu.
    ball.addEventListener('click', (event) => {
        if (dragged) {
            event.preventDefault()
            dragged = false
        }
    }, true)

    // Open the menu beside the ball, on the screen side the ball is on.
    menu.addEventListener('beforetoggle', (event) => {
        if (event.newState !== 'open') return
        const box = ball.getBoundingClientRect()
        const gap = 12
        menu.style.left = box.left + box.width / 2 < window.innerWidth / 2 ? `${EDGE}px` : 'auto'
        menu.style.right = menu.style.left === 'auto' ? `${EDGE}px` : 'auto'
        if (box.top + box.height / 2 > window.innerHeight / 2) {
            menu.style.top = 'auto'
            menu.style.bottom = `${window.innerHeight - box.top + gap}px`
        } else {
            menu.style.bottom = 'auto'
            menu.style.top = `${box.bottom + gap}px`
        }
    })

    window.addEventListener('resize', place)
    load()
    place()
})()
