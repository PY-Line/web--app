import os
import secrets
from flask import Flask, redirect, url_for, session
from flask_dance.contrib.google import make_google_blueprint, google
import firebase_admin
from firebase_admin import credentials, firestore

# Initialize Flask app
app = Flask(__name__)

# 🔐 Load secret key from environment variable (secure way)
app.secret_key = os.getenv("FLASK_SECRET_KEY", secrets.token_hex(32))

# 🔹 Firebase setup
cred = credentials.Certificate("firebase.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

# 🔹 Google OAuth setup
app.config["GOOGLE_OAUTH_CLIENT_ID"] = "719493213112-5h8u4jojpcfet9aa4k9f6j6uc4p3aops.apps.googleusercontent.com"
app.config["GOOGLE_OAUTH_CLIENT_SECRET"] = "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"

blueprint = make_google_blueprint(
    client_id=app.config["GOOGLE_OAUTH_CLIENT_ID"],
    client_secret=app.config["GOOGLE_OAUTH_CLIENT_SECRET"],
    redirect_to="google_login"
)
app.register_blueprint(blueprint, url_prefix="/login")

# 🔹 Routes
@app.route("/")
def index():
    return "Welcome to Flask + Google OAuth + Firebase!"

@app.route("/login/google")
def google_login():
    if not google.authorized:
        return redirect(url_for("google.login"))
    resp = google.get("/oauth2/v2/userinfo")
    user_info = resp.json()

    # Store user info in Firestore
    db.collection("users").document(user_info["id"]).set(user_info)

    return f"Hello, {user_info['email']}! You are logged in."

if __name__ == "__main__":
    app.run(debug=True)
