from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = "gym_tracker_super_secret_key_change_later"

# Ensure database exists when app starts
init_db()


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db_connection()
    user = conn.execute(
        "SELECT id, username, email, protein_goal, calorie_goal FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    return user


# -------------------- AUTH ROUTES --------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        protein_goal = int(request.form.get("protein_goal") or 140)
        calorie_goal = int(request.form.get("calorie_goal") or 2400)

        if not username or not email or not password:
            flash("Sabhi fields bharna zaroori hai.", "error")
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)
        conn = get_db_connection()
        try:
            conn.execute(
                """
                INSERT INTO users (username, email, password_hash, protein_goal, calorie_goal)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, email, password_hash, protein_goal, calorie_goal),
            )
            conn.commit()
            flash("Account ban gaya! Ab login kar le.", "success")
            return redirect(url_for("login"))
        except Exception:
            flash("Username ya Email pehle se registered hai.", "error")
            return redirect(url_for("register"))
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("index"))
        else:
            flash("Galat email ya password hai.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# -------------------- MAIN DASHBOARD --------------------

@app.route("/")
def index():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))
    return render_template("index.html", user=dict(user), today=date.today().isoformat())


# -------------------- API ROUTES (JSON) --------------------

@app.route("/api/dashboard")
def api_dashboard():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    today = date.today().isoformat()
    conn = get_db_connection()

    meals = conn.execute(
        "SELECT * FROM meals WHERE user_id = ? AND meal_date = ? ORDER BY id DESC",
        (user["id"], today),
    ).fetchall()

    total_protein = sum(m["protein"] for m in meals)
    total_calories = sum(m["calories"] for m in meals)

    workouts = conn.execute(
        "SELECT * FROM workouts WHERE user_id = ? ORDER BY id DESC LIMIT 30",
        (user["id"],),
    ).fetchall()

    prs = conn.execute(
        """
        SELECT exercise_name, MAX(weight) as max_weight
        FROM workouts
        WHERE user_id = ?
        GROUP BY exercise_name
        """,
        (user["id"],),
    ).fetchall()
    pr_map = {row["exercise_name"]: row["max_weight"] for row in prs}

    stats = conn.execute(
        "SELECT * FROM body_stats WHERE user_id = ? ORDER BY stat_date ASC, id ASC",
        (user["id"],),
    ).fetchall()

    conn.close()

    return jsonify({
        "user": dict(user),
        "today": today,
        "totals": {
            "protein": round(total_protein, 1),
            "calories": total_calories,
        },
        "meals": [dict(m) for m in meals],
        "workouts": [dict(w) for w in workouts],
        "prs": pr_map,
        "stats": [dict(s) for s in stats],
    })


@app.route("/api/workouts", methods=["POST"])
def add_workout():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    split_name = data.get("split_name", "Push").strip()
    exercise_name = data.get("exercise_name", "").strip()
    sets = int(data.get("sets", 0))
    reps = int(data.get("reps", 0))
    weight = float(data.get("weight", 0))
    workout_date = data.get("workout_date") or date.today().isoformat()

    if not exercise_name or sets <= 0 or reps <= 0:
        return jsonify({"error": "Valid exercise, sets aur reps daal."}), 400

    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO workouts (user_id, workout_date, split_name, exercise_name, sets, reps, weight)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user["id"], workout_date, split_name, exercise_name, sets, reps, weight),
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Workout saved!"}), 201


@app.route("/api/workouts/<int:workout_id>", methods=["DELETE"])
def delete_workout(workout_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db_connection()
    conn.execute("DELETE FROM workouts WHERE id = ? AND user_id = ?", (workout_id, user["id"]))
    conn.commit()
    conn.close()
    return jsonify({"message": "Deleted"})


@app.route("/api/meals", methods=["POST"])
def add_meal():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    food_name = data.get("food_name", "").strip()
    protein = float(data.get("protein", 0))
    calories = int(data.get("calories", 0))
    meal_date = data.get("meal_date") or date.today().isoformat()

    if not food_name:
        return jsonify({"error": "Food name daalna zaroori hai."}), 400

    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO meals (user_id, meal_date, food_name, protein, calories)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user["id"], meal_date, food_name, protein, calories),
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Meal added!"}), 201


@app.route("/api/meals/<int:meal_id>", methods=["DELETE"])
def delete_meal(meal_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db_connection()
    conn.execute("DELETE FROM meals WHERE id = ? AND user_id = ?", (meal_id, user["id"]))
    conn.commit()
    conn.close()
    return jsonify({"message": "Deleted"})


@app.route("/api/stats", methods=["POST"])
def add_stat():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    weight = float(data["weight"]) if data.get("weight") else None
    shoulder = float(data["shoulder"]) if data.get("shoulder") else None
    waist = float(data["waist"]) if data.get("waist") else None
    stat_date = data.get("stat_date") or date.today().isoformat()

    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO body_stats (user_id, stat_date, weight, shoulder, waist)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user["id"], stat_date, weight, shoulder, waist),
    )
    conn.commit()
    conn.close()
    return jsonify({"message": "Body stat saved!"}), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)