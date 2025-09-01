from flask import Flask, render_template, redirect, url_for, session
from flask_dance.contrib.google import make_google_blueprint, google
import firebase_admin
from firebase_admin import credentials, auth, firestore
import logging

# 🔧 Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

app = Flask(__name__)
app.secret_key = "super-secret-key"  # 🔐 Replace with a secure key in production

# 🔹 Firebase setup
cred = credentials.Certificate("firebase.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

# 🔹 Google OAuth setup
app.config["GOOGLE_OAUTH_CLIENT_ID"] = "YOUR_GOOGLE_CLIENT_ID"
app.config["GOOGLE_OAUTH_CLIENT_SECRET"] = "YOUR_GOOGLE_CLIENT_SECRET"

google_bp = make_google_blueprint(
    client_id=app.config["GOOGLE_OAUTH_CLIENT_ID"],
    client_secret=app.config["GOOGLE_OAUTH_CLIENT_SECRET"],
    redirect_url="/login/google/authorized",
    scope=["profile", "email"]
)
app.register_blueprint(google_bp, url_prefix="/login")

# 🔸 Home route
@app.route("/")
def home():
    return redirect(url_for("google.login"))

# 🔸 Google OAuth callback
@app.route("/login/google/authorized")
def google_authorized():
    if not google.authorized:
        logging.warning("Unauthorized access attempt to /login/google/authorized")
        return redirect(url_for("google.login"))

    resp = google.get("/oauth2/v2/userinfo")
    user_info = resp.json()
    logging.info(f"Google user info retrieved: {user_info}")

    try:
        user = auth.get_user_by_email(user_info["email"])
        logging.info(f"User found in Firebase Auth: {user.uid}")
    except Exception as e:
        logging.warning(f"User not found, creating new Firebase user: {user_info['email']}")
        try:
            user = auth.create_user(email=user_info["email"])
            logging.info(f"New Firebase user created: {user.uid}")
        except Exception as create_err:
            logging.error(f"Failed to create Firebase user: {create_err}")
            return f"Error creating user: {str(create_err)}"

    try:
        db.collection("users").document(user.uid).set({
            "name": user_info["name"],
            "email": user_info["email"]
        })
        logging.info(f"User data saved to Firestore: {user.uid}")
    except Exception as db_err:
        logging.error(f"Error saving user data to Firestore: {db_err}")
        return f"Error saving user data: {str(db_err)}"

    session["user"] = user_info
    return redirect(url_for("dashboard"))

# 🔸 Dashboard route
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        logging.warning("Dashboard access attempted without login")
        return redirect(url_for("home"))

    user_info = session["user"]
    logging.info(f"Fetching dashboard for user: {user_info['email']}")

    try:
        user_record = auth.get_user_by_email(user_info["email"])
        user_doc = db.collection("users").document(user_record.uid).get()

        if user_doc.exists:
            logging.info(f"User document found in Firestore: {user_record.uid}")
            user_data = user_doc.to_dict()
            return render_template("dashboard.html", user=user_data)
        else:
            logging.warning(f"No Firestore document found for user: {user_record.uid}")
            return "No user data found in Firestore."
    except Exception as e:
        logging.error(f"Error retrieving user data: {e}")
        return f"Error retrieving user data: {str(e)}"

# 🔸 Logout route (optional)
@app.route("/logout")
def logout():
    session.clear()
    logging.info("User logged out")
    return redirect(url_for("home"))

# 🔸 Run the app
if __name__ == "__main__":
    logging.info("Starting Flask app...")
    app.run(debug=True)