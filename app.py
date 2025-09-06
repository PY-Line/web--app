import os
import secrets
from flask import Flask, redirect, render_template, url_for, session, request
from flask_dance.contrib.google import make_google_blueprint, google
import firebase_admin
from firebase_admin import credentials, firestore
import google.generativeai as genai

# Allow insecure transport for local development (HTTP)
os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

# =============================================================================
# FLASK APP INITIALIZATION
# =============================================================================
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", secrets.token_hex(32))

# =============================================================================
# FIREBASE SETUP
# =============================================================================
try:
    cred = credentials.Certificate("firebase.json")
    firebase_admin.initialize_app(cred)
    db = firestore.client()
except Exception as e:
    print(f"Firebase initialization error: {e}")
    db = None

# =============================================================================
# GOOGLE OAUTH 2.0 SETUP
# =============================================================================
app.config["GOOGLE_OAUTH_CLIENT_ID"] = "719493213112-5h8u4jojpcfet9aa4k9f6j6uc4p3aops.apps.googleusercontent.com"
app.config["GOOGLE_OAUTH_CLIENT_SECRET"] = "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"

blueprint = make_google_blueprint(
    client_id=app.config["GOOGLE_OAUTH_CLIENT_ID"],
    client_secret=app.config["GOOGLE_OAUTH_CLIENT_SECRET"],
    scope=["openid", "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/userinfo.profile"],
    redirect_to="chatbot"
)
app.register_blueprint(blueprint, url_prefix="/login")

# =============================================================================
# GEMINI SETUP
# =============================================================================
GEMINI_API_KEY = "AIzaSyBZhiIXjCluobbH5CAHEADYE5dnhDrhveo"

if not GEMINI_API_KEY or GEMINI_API_KEY == "PASTE_YOUR_REAL_API_KEY_HERE":
    raise ValueError("⚠️ Gemini API key not found. Please add your key to app.py.")

genai.configure(api_key=GEMINI_API_KEY)

# =============================================================================
# FLASK ROUTES
# =============================================================================

@app.route("/")
def index():
    """Serves the login page."""
    return render_template("login.html")


@app.route("/chatbot", methods=["GET", "POST"])
def chatbot():
    """Handles the main chatbot page and form submissions."""
    if not google.authorized:
        return redirect(url_for("google.login"))

    try:
        resp = google.get("/oauth2/v2/userinfo")
        user_info = resp.json() if resp.ok else {}
    except Exception as e:
        return f"Error fetching user info: {e}", 500

    if request.method == "POST":
        prompt = request.form.get("prompt")
        action = request.form.get("action")

        if not prompt:
            return render_template("index.html", user=user_info, response="Please enter a prompt.")

        try:
            model = genai.GenerativeModel("models/gemini-1.5-flash")

            if action == "code":
                gemini_prompt = f"Write only the code for the following task, without comments, explanation, or markdown. Task: {prompt}"
                response = model.generate_content(gemini_prompt)
                code = response.text.strip().replace("```python", "").replace("```", "")
                return render_template("code.html", prompt=prompt, code=code, user=user_info)

            elif action == "flowchart":
                gemini_prompt = f"Generate a flowchart in text-based format for: {prompt}"
                response = model.generate_content(gemini_prompt)
                response_text = response.text.strip()
                return render_template("index.html", user=user_info, response=response_text)

        except Exception as e:
            error_message = f"⚠️ An error occurred with the Gemini API: {str(e)}"
            return render_template("index.html", user=user_info, response=error_message)

    return render_template("index.html", user=user_info, response=None)


@app.route("/logout")
def logout():
    """Logs the user out."""
    session.clear()
    return redirect(url_for("index"))


# =============================================================================
# RUN THE APPLICATION
# =============================================================================
if __name__ == "__main__":
    app.run(debug=True)
