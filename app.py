from flask import Flask, render_template, request, redirect, session
import mysql.connector
import requests

app = Flask(__name__)
app.secret_key = "secretkey123"

# ---------------- DATABASE CONNECTION ----------------
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root123",
    database="dictionary_db"
)

# IMPORTANT: buffered=True fixes unread result errors
cursor = db.cursor(buffered=True)

# ---------------- HOME PAGE ----------------
@app.route("/", methods=["GET", "POST"])
def home():

    word = None
    meaning = None
    not_found = False

    # create history session
    if "history" not in session:
        session["history"] = []

    if request.method == "POST":

        word = request.form["word"].lower()

        # ---------------- SAVE HISTORY ----------------
        history = session["history"]

        if word not in history:
            history.insert(0, word)

            # keep latest 10 only
            history = history[:10]

            session["history"] = history

        # ---------------- CHECK DATABASE ----------------
        cursor.execute(
            "SELECT meaning FROM words WHERE word=%s",
            (word,)
        )

        result = cursor.fetchone()

        if result:
            meaning = result[0]

        else:

            # ---------------- TRY DICTIONARY API ----------------
            try:

                url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"

                response = requests.get(url)

                if response.status_code == 200:

                    data = response.json()

                    meaning = data[0]['meanings'][0]['definitions'][0]['definition']

                    # auto save to database
                    cursor.execute(
                        "INSERT INTO words (word, meaning) VALUES (%s, %s)",
                        (word, meaning)
                    )

                    db.commit()

                else:
                    not_found = True

            except:
                not_found = True

    return render_template(
        "index.html",
        word=word,
        meaning=meaning,
        not_found=not_found,
        history=session["history"]
    )

# ---------------- SUBMIT NEW WORD ----------------
@app.route("/submit", methods=["POST"])
def submit():

    word = request.form["word"].lower()
    meaning = request.form["meaning"]

    cursor.execute(
        "INSERT INTO pending_words (word, meaning) VALUES (%s, %s)",
        (word, meaning)
    )

    db.commit()

    return render_template("submitted.html")

# ---------------- CLEAR SEARCH HISTORY ----------------
@app.route("/clear_history")
def clear_history():

    session.pop("history", None)

    return redirect("/")

# ---------------- ADMIN LOGIN ----------------
@app.route("/admin", methods=["GET", "POST"])
def admin():

    error = None

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        cursor.execute(
            "SELECT * FROM admin WHERE username=%s AND password=%s",
            (username, password)
        )

        admin_data = cursor.fetchone()

        if admin_data:

            session["admin"] = True

            return redirect("/dashboard")

        else:
            error = "Invalid Username or Password"

    return render_template("admin_login.html", error=error)

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():

    if "admin" not in session:
        return redirect("/admin")

    cursor.execute(
        "SELECT * FROM pending_words WHERE status='pending'"
    )

    data = cursor.fetchall()

    return render_template(
        "dashboard.html",
        data=data
    )

# ---------------- APPROVE WORD ----------------
@app.route("/approve/<int:id>")
def approve(id):

    if "admin" not in session:
        return redirect("/admin")

    cursor.execute(
        "SELECT word, meaning FROM pending_words WHERE id=%s",
        (id,)
    )

    row = cursor.fetchone()

    if row:

        # insert into main dictionary
        cursor.execute(
            "INSERT INTO words (word, meaning) VALUES (%s, %s)",
            row
        )

        # update status
        cursor.execute(
            "UPDATE pending_words SET status='approved' WHERE id=%s",
            (id,)
        )

        db.commit()

    return redirect("/dashboard")

# ---------------- REJECT WORD ----------------
@app.route("/reject/<int:id>")
def reject(id):

    if "admin" not in session:
        return redirect("/admin")

    cursor.execute(
        "UPDATE pending_words SET status='rejected' WHERE id=%s",
        (id,)
    )

    db.commit()

    return redirect("/dashboard")

# ---------------- ADMIN LOGOUT ----------------
@app.route("/logout")
def logout():

    session.pop("admin", None)

    return redirect("/admin")

# ---------------- RUN APP ----------------
if __name__ == "__main__":
    app.run(debug=True)