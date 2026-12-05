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
            await establishServerSession(session)
        } catch (error) {
            showMessage(error.message)
            return
        }
        window.location.href = doneUrl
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
        const { data, error } = await supabaseClient.auth.signUp(credentials())
        if (error) {
            showMessage(error.message)
            return
        }
        if (data.session) {
            await finish(data.session)
        } else {
            showMessage('Check your email to confirm your account, then log in.')
        }
    })
})()
