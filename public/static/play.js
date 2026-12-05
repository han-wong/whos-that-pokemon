function disableInput(key) {
    disabledKeys += key
    const input = document.getElementById('btn' + key)
    input.disabled = true
}

function gameIsOngoing() {
    return document.getElementById('masked-name')?.textContent.includes('_')
}

function gameIsOver() {
    const lives = document.getElementById('lives').dataset.lives
    return lives === "0" || !lives
}

const BATCH_DELAY_MS = 150

async function handleInput(value) {
    disableInput(value)
    pendingLetters.push(value)
    clearTimeout(batchTimer)
    batchTimer = setTimeout(flushBatch, BATCH_DELAY_MS)
}

async function flushBatch() {
    if (waiting || pendingLetters.length === 0) return
    waiting = true
    const batch = pendingLetters.join('')
    pendingLetters = []

    const response = await fetch('/game' + window.location.search, {
        method: 'PUT',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content
        },
        body: JSON.stringify({ "guessed_letters": batch })
    })
    const { masked_name, lives, streak } = await response.json();
    waiting = false

    if (lives) {
        document.getElementById('masked-name').textContent = masked_name;
        renderMaskedNameForScreenReaders(masked_name);
        if (!masked_name.includes('_')) {
            location.reload();
            return
        }
        // let message = document.getElementById('message');
        // if (message && masked_name.split(" ").filter((a) => a != "_").length) {
        //     message.classList.add("is-hidden")
        // }
        renderLives(lives);
        renderStreak(streak);
        // more letters may have queued up while this request was in flight
        if (pendingLetters.length > 0) {
            flushBatch()
        }
    } else {
        location.reload()
    }
}


function input() {
    const [{ value }] = arguments
    if (value && !gameIsOver()) {
        handleInput(value)
    }
}

async function loadGuesses() {
    const response = await fetch('/game' + window.location.search)
    const { guessed_letters } = await response.json()
    Array(...guessed_letters).forEach((c) => disableInput(c))
    if (gameIsOngoing()) {
        loadKeyboard()
    }
    if (gameIsOver()) {
        location.reload()
    }
}

function loadKeyboard() {
    document.addEventListener(
        'keyup',
        ({ key }) => {
            const allowedCharacters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
            key = key?.toUpperCase()
            // Only letters count while guessing. (Enter used to submit the
            // first form on the page, which was the menu's "New game".)
            if (allowedCharacters.includes(key) && !disabledKeys.includes(key)) {
                handleInput(key)
            }
        },
        false
    );
}

// Draws every life as a heart: filled for lives left, hollow for lives lost.
function renderLives(lives) {
    const element = document.getElementById('lives')
    const left = parseInt(lives, 10)
    const max = parseInt(element.dataset.maxLives, 10) || left
    element.dataset.lives = left
    element.replaceChildren(...Array.from({ length: max }, (_, i) => {
        const heart = document.createElement('span')
        heart.className = i < left ? 'heart-full' : 'heart-lost'
        heart.textContent = i < left ? '♥' : '♡'
        return heart
    }))
    const spoken = document.getElementById('lives-sr')
    if (spoken) spoken.textContent = `${left} ${left === 1 ? 'life' : 'lives'} left`
}

// Screen readers would read the hidden name as "underscore underscore E";
// say "5 letters: blank, blank, blank, E, blank" instead.
function renderMaskedNameForScreenReaders(maskedName) {
    const spoken = document.getElementById('masked-name-sr')
    if (!spoken) return
    const letters = maskedName.split(' ').filter(Boolean)
    spoken.textContent = `${letters.length} letters: ` + letters.map((c) => (c === '_' ? 'blank' : c)).join(', ')
}

function renderStreak(streak) {
    document.getElementById('streak').textContent = parseInt(streak, 10)
}

// Letter keys on screen; wired here because the Content-Security-Policy
// doesn't allow inline onclick handlers.
function wireLetterKeys() {
    document.querySelectorAll('button.key').forEach((key) => {
        key.addEventListener('click', () => input(key))
    })
}

function start() {
    wireLetterKeys()
    if (!gameIsOngoing() && !gameIsOver()) {
        setTimeout(() => {
            location.reload()
        }, 3000);
    }
    renderLives(document.getElementById('lives').dataset.lives)
    loadGuesses()
    document.documentElement.scroll({ top: document.body.scrollHeight })
}

const allowedCharacters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
let disabledKeys = ''
let waiting = false
let pendingLetters = []
let batchTimer = null

if (!gameIsOver()) {
    start()
}
