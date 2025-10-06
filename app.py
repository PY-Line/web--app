import os
import secrets
from flask import Flask, redirect, render_template, url_for, session, request
from flask_dance.contrib.google import make_google_blueprint, google
import firebase_admin
from firebase_admin import credentials, firestore
import google.generativeai as genai
from dotenv import load_dotenv

# --- Load .env file ---
load_dotenv()

# --- Load Environment Variables ---
# It's recommended to use a .env file and a library like python-dotenv for local development
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY")
GOOGLE_OAUTH_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID")
GOOGLE_OAUTH_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
FIREBASE_KEY_PATH = os.getenv("FIREBASE_KEY_PATH")

# Allow insecure transport for local development
os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

# --- Flask App Setup ---
app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY

# --- Firebase Setup ---
try:
    if not FIREBASE_KEY_PATH:
        raise ValueError("FIREBASE_KEY_PATH environment variable not set.")
    cred = credentials.Certificate(FIREBASE_KEY_PATH)
    firebase_admin.initialize_app(cred)
    db = firestore.client()
except Exception as e:
    print(f"Firebase initialization error: {e}")
    db = None

# --- Google OAuth Setup ---
app.config["GOOGLE_OAUTH_CLIENT_ID"] = GOOGLE_OAUTH_CLIENT_ID
app.config["GOOGLE_OAUTH_CLIENT_SECRET"] = GOOGLE_OAUTH_CLIENT_SECRET

blueprint = make_google_blueprint(
    client_id=app.config["GOOGLE_OAUTH_CLIENT_ID"],
    client_secret=app.config["GOOGLE_OAUTH_CLIENT_SECRET"],
    scope=["openid", "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/userinfo.profile"],
    redirect_to="chatbot"
)
app.register_blueprint(blueprint, url_prefix="/login")

# --- Gemini Setup ---
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY environment variable not set.")
genai.configure(api_key=GEMINI_API_KEY)

# --- Routes ---
@app.route("/")
def index():
    return render_template("login.html")

@app.route("/chatbot", methods=["GET", "POST"])
def chatbot():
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
            return render_template("index.html", user=user_info, response="⚠️ Please enter a prompt.")

        try:
            # Using a stable and valid model name
            model = genai.GenerativeModel("gemini-2.5-pro")

            if action == "code":
                gemini_prompt = f"Write only the python code for the following task, without comments, explanation, or markdown. Task: {prompt}"
                response = model.generate_content(gemini_prompt)
                code = response.text.strip().replace("```python", "").replace("```", "") if response.text else "No code generated."
                return render_template("code.html", prompt=prompt, code=code, user=user_info)

            # --- CORRECTED LOGIC FOR FLOWCHART ---
            elif action == "flowchart":
                # Step 1: Generate the code for the left panel
                code_prompt = f"Write only the python code for the following task, without comments, explanation, or markdown. Task: {prompt}"
                code_response = model.generate_content(code_prompt)
                code = code_response.text.strip().replace("```python", "").replace("```", "") if code_response.text else "No code generated."

                # Step 2: Generate the flowchart for the right panel
                flowchart_prompt = f"Generate a flowchart in a simple, text-based format for: {prompt}"
                flowchart_response = model.generate_content(flowchart_prompt)
                flowchart = flowchart_response.text.strip() if flowchart_response.text else "No flowchart generated."
                
                # Step 3: Render the split-screen view with ALL the required data
                return render_template("flowchart.html", prompt=prompt, code=code, flowchart=flowchart, user=user_info)

        except Exception as e:
            error_message = f"⚠️ Gemini API error: {str(e)}"
            return render_template("index.html", user=user_info, response=error_message)

    return render_template("index.html", user=user_info, response=None)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)


