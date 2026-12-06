// The page a password-reset email links to. Supabase sends people here
// with a one-time login in the URL fragment (#access_token=…&type=recovery),
// which browsers never send to our server. This script reads it, lets the
// person choose a new password with Supabase directly, then logs them in
// here the same way the login page does.
(() => {
    const form = document.getElementById('reset-form')
    if (!form || !window.supabase) return
    const { supabaseUrl, supabaseKey, sessionUrl, doneUrl } = form.dataset

    const supabaseClient = window.supabase.createClient(supabaseUrl, supabaseKey, {
        auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false, flowType: 'implicit' },
    })

    const fragment = new URLSearchParams(window.location.hash.slice(1))
    // Take the tokens out of the address bar right away, so they don't stay
    // in the history or get copied with the link.
    if (window.location.hash) {
        history.replaceState(null, '', window.location.pathname + window.location.search)
    }

    function showMessage(text) {
        document.getElementById('reset-message').textContent = text
    }

    function linkUnusable() {
        form.hidden = true
        document.getElementById('reset-intro').hidden = true
        document.getElementById('reset-expired').hidden = false
    }

    const accessToken = fragment.get('access_token')
    const refreshToken = fragment.get('refresh_token')
    if (fragment.get('error') || fragment.get('type') !== 'recovery' || !accessToken || !refreshToken) {
        linkUnusable()
        return
    }

    const ready = supabaseClient.auth.setSession({ access_token: accessToken, refresh_token: refreshToken })

    form.addEventListener('submit', async (event) => {
        event.preventDefault()
        const password = document.getElementById('reset-password').value
        const confirmation = document.getElementById('reset-confirm').value
        if (password !== confirmation) {
            showMessage('The two passwords are different.')
            return
        }
        const button = document.getElementById('reset-save')
        button.disabled = true
        showMessage('')

        const { error: sessionError } = await ready
        if (sessionError) {
            linkUnusable()
            return
        }
        const { error } = await supabaseClient.auth.updateUser({ password })
        if (error) {
            showMessage(error.message)
            button.disabled = false
            return
        }

        // Log in here with the session Supabase now holds.
        const { data } = await supabaseClient.auth.getSession()
        const response = data.session && await fetch(sessionUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]').content,
            },
            body: JSON.stringify({ access_token: data.session.access_token }),
        })
        if (!response || !response.ok) {
            showMessage('Your password is changed. Log in with it on the login page.')
            return
        }
        const { next } = await response.json().catch(() => ({}))
        window.location.href = next && next.startsWith('/') && !next.startsWith('//') ? next : doneUrl
    })
})()
