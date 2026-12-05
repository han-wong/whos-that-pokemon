// Log in or sign up with Supabase in the browser, then hand the short-lived
// access token to our server, which checks it and keeps it in an
// HttpOnly cookie. The password goes only to Supabase.
(() => {
    const form = document.getElementById('auth-form')
    if (!form || !window.supabase) return
    const { supabaseUrl, supabaseKey, sessionUrl, doneUrl } = form.dataset

    const supabaseClient = window.supabase.createClient(supabaseUrl, supabaseKey, {
        auth: { persistSession: false, autoRefreshToken: false },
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
