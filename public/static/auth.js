// Log in or sign up with Supabase in the browser, then hand the short-lived
// access token to our server, which checks it and keeps it in an
// HttpOnly cookie. The password goes only to Supabase.
(() => {
    const form = document.getElementById('auth-form')
    if (!form || !window.supabase) return
    const { supabaseUrl, supabaseKey, sessionUrl, doneUrl, resetPath } = form.dataset

    const supabaseClient = window.supabase.createClient(supabaseUrl, supabaseKey, {
        auth: { persistSession: false, autoRefreshToken: false, flowType: 'implicit' },
    })

    async function establishServerSession(session) {
        const response = await fetch(sessionUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]').content,
            },
            body: JSON.stringify({ access_token: session.access_token }),
        })
        if (!response.ok) {
            throw new Error('Unable to establish a secure session.')
        }
        // The server may send them back to a score waiting to be saved.
        const { next } = await response.json().catch(() => ({}))
        return next && next.startsWith('/') && !next.startsWith('//') ? next : doneUrl
    }

    function showMessage(text) {
        document.getElementById('auth-message').textContent = text
        document.getElementById('auth-info').textContent = ''
    }

    function showInfo(text) {
        document.getElementById('auth-info').textContent = text
        document.getElementById('auth-message').textContent = ''
    }

    function credentials() {
        return {
            email: document.getElementById('auth-email').value,
            password: document.getElementById('auth-password').value,
        }
    }

    async function finish(session) {
        try {
            window.location.href = await establishServerSession(session)
            return
        } catch (error) {
            showMessage(error.message)
        }
    }

    // Arriving from the sign-up confirmation email: the link carries a
    // one-time login in the URL fragment (#access_token=…&type=signup), which
    // browsers never send to our server. Log in with it, and take it out of
    // the address bar first.
    const fragment = new URLSearchParams(window.location.hash.slice(1))
    if (window.location.hash) {
        history.replaceState(null, '', window.location.pathname + window.location.search)
    }
    if (fragment.get('error')) {
        showMessage('That confirmation link has expired or was already used. Log in below, or sign up again for a new link.')
    } else if (fragment.get('type') === 'signup' && fragment.get('access_token')) {
        showInfo('Your email is confirmed. Logging you in…')
        establishServerSession({ access_token: fragment.get('access_token') })
            .then((next) => { window.location.href = next })
            .catch(() => showInfo('Your email is confirmed. Log in below.'))
    }

    document.getElementById('auth-login').addEventListener('click', async () => {
        const { data, error } = await supabaseClient.auth.signInWithPassword(credentials())
        if (error) {
            showMessage(error.message)
            return
        }
        await finish(data.session)
    })

    // Forgot password: Supabase emails a link to /auth/reset. The answer is
    // the same whether or not the email has an account, so the form can't be
    // used to find out who plays.
    document.getElementById('auth-forgot').addEventListener('click', async () => {
        const email = document.getElementById('auth-email').value.trim()
        if (!email) {
            showMessage('Type your email above first, then press "Forgot your password?" again.')
            document.getElementById('auth-email').focus()
            return
        }
        const { error } = await supabaseClient.auth.resetPasswordForEmail(email, {
            redirectTo: new URL(resetPath, window.location.origin).href,
        })
        if (error && error.status === 429) {
            showMessage('Too many emails have been sent just now. Try again in an hour.')
            return
        }
        if (error && error.name !== 'AuthApiError') {
            showMessage(error.message)
            return
        }
        showInfo(`If ${email} has an account, a reset link is on its way. Check your inbox and spam folder.`)
    })

    document.getElementById('auth-signup').addEventListener('click', async () => {
        const { data, error } = await supabaseClient.auth.signUp({
            ...credentials(),
            // The confirmation email links back here, which logs them in.
            options: { emailRedirectTo: new URL(window.location.pathname, window.location.origin).href },
        })
        if (error) {
            showMessage(error.message)
            return
        }
        if (data.session) {
            await finish(data.session)
        } else {
            showInfo('Almost done: check your email and press the link to confirm. It logs you in.')
        }
    })
})()
