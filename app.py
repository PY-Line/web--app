import os
import secrets
from flask import Flask, redirect, render_template, url_for, session
from flask_dance.contrib.google import make_google_blueprint, google
import firebase_admin
from firebase_admin import credentials, firestore

# Allow insecure transport for local development (HTTP).
os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

# =============================================================================
# FLASK APP INITIALIZATION
# =============================================================================
app = Flask(__name__)

# Load secret key for session security.
app.secret_key = os.getenv("FLASK_SECRET_KEY", secrets.token_hex(32))


# =============================================================================
# FIREBASE SETUP
# =============================================================================
cred = credentials.Certificate("firebase.json")
firebase_admin.initialize_app(cred)
db = firestore.client()


# =============================================================================
# GOOGLE OAUTH 2.0 SETUP
# =============================================================================
app.config["GOOGLE_OAUTH_CLIENT_ID"] = "719493213112-5h8u4jojpcfet9aa4k9f6j6uc4p3aops.apps.googleusercontent.com"
app.config["GOOGLE_OAUTH_CLIENT_SECRET"] = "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"

blueprint = make_google_blueprint(
    client_id=app.config["GOOGLE_OAUTH_CLIENT_ID"],
    client_secret=app.config["GOOGLE_OAUTH_CLIENT_SECRET"],
    # UPDATED: Use the full URLs for the scopes to prevent mismatch errors.
    scope=[
        "openid",
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
    ],
    redirect_to="chatbot"
)
app.register_blueprint(blueprint, url_prefix="/login")


# =============================================================================
# FLASK ROUTES
# =============================================================================

@app.route("/")
def index():
    """Serves the login page."""
    return render_template("login.html")


@app.route("/chatbot")
def chatbot():
    """Serves the main chatbot page after successful login."""
    if not google.authorized:
        return redirect(url_for("google.login"))

    resp = google.get("/oauth2/v2/userinfo")
    if not resp.ok:
        print(f"Failed to fetch user info: {resp.text}")
        return "Error fetching user info from Google.", 500
    
    user_info = resp.json()
    
    db.collection("users").document(user_info["id"]).set(user_info)

    return render_template("index.html", user=user_info)


@app.route("/logout")
def logout():
    """Logs the user out by clearing the session."""
    session.clear()
    return "You have been logged out! <a href='/'>Go back home</a>"


# =============================================================================
# RUN THE APPLICATION
# =============================================================================
if __name__ == "__main__":
    app.run(debug=True)

