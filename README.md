cat << 'EOF' > README.md
# IronTrack – Gym & Physique Tracker

A full-stack, mobile-first gym and diet tracking web app built with **Python (Flask)**, **SQLite**, **HTML**, **CSS**, and **JavaScript**.

## Features
- **User Authentication:** Signup & Login with hashed passwords (`werkzeug.security`) and session-based auth.
- **Workout Logger:** Log splits (`Push`, `Pull`, `Legs`, `Arms`, `Upper`), sets, reps, and weights with automatic **PR** badges.
- **Macro & Diet Tracker:** Quick-add presets for Indian high-protein foods (soya chunks, eggs, protein oats, besan chilla, roti, rice) plus custom food logging.
- **Body Stats & V-Taper Ratio:** Track body weight, shoulder, and waist measurements with automatic shoulder-to-waist ratio calculation.

## Local Setup
```bash
git clone [https://github.com/suryashmaithani1/gym-tracker.git](https://github.com/suryashmaithani1/gym-tracker.git)
cd gym-tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py