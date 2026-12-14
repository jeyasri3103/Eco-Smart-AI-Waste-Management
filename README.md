<<<<<<< HEAD
# Eco Smart AI Waste Management System

A college mini project that classifies waste images with machine learning and gives eco-friendly disposal advice. Built with **Python Flask, SQLite, HTML, CSS, JavaScript and scikit-learn**.

![Stack](https://img.shields.io/badge/Flask-3.x-green) ![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![ML](https://img.shields.io/badge/ML-scikit--learn-orange)

---

## Features

| # | Feature | Where |
|---|---------|-------|
| 1 | User registration, login and logout | `/register`, `/login`, `/logout` |
| 2 | Personal dashboard with stats | `/dashboard` |
| 3 | Waste image upload with validation | `/classify` |
| 4 | AI classification: organic, plastic, paper, metal, glass | `/classify` |
| 5 | Prediction result with confidence score and per-class probabilities | `/result/<id>` |
| 6 | Eco-friendly disposal suggestions | Result page |
| 7 | Classification history with filter, pagination and delete | `/history` |
| 8 | Analytics with charts (donut, bar and monthly trend) | `/analytics` |
| 9 | Admin dashboard: users, all scans, model status | `/admin` |
| 10 | Profile update, password change and logout | `/profile` |

Extra behaviour:

- Passwords stored as salted hashes with Werkzeug (`generate_password_hash`).
- Upload validation: extension, real image check with Pillow, 5 MB limit, unique file names.
- SQLite database and tables created automatically on first start.
- Demo users and sample classification history are added automatically.
- A clearly labelled **demo AI model** is trained automatically if no saved model exists.
- Custom canvas charts (no CDN), so the app works offline.

---

## Project structure

```text
eco_smart_ai/
├── app.py                  # Flask app, routes and validation
├── config.py               # Settings, classes, disposal suggestions
├── database.py             # SQLite schema, connection and demo seed data
├── requirements.txt
├── README.md
├── .gitignore
├── database/               # eco_smart.db is created here
├── dataset/
│   ├── raw/                # add your own photos: organic/ plastic/ paper/ metal/ glass/
│   └── processed/          # generated demo training images
├── models/
│   ├── __init__.py
│   └── waste_classifier.py # features, demo dataset, training, prediction
├── uploads/                # uploaded and demo images
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/
└── templates/
    ├── base.html
    ├── index.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── classify.html
    ├── result.html
    ├── history.html
    ├── analytics.html
    ├── admin_dashboard.html
    ├── profile.html
    ├── 404.html
    └── 500.html
```

---

## Installation and run

> Use Python 3.10 or newer.

### Windows

```bat
cd eco_smart_ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

### macOS / Linux

```bash
cd eco_smart_ai
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** in a browser.

The first start does all setup automatically:

1. Creates `database/eco_smart.db` and its tables.
2. Creates the demo users and 25 sample classifications.
3. Trains the demo model and saves `models/waste_model.joblib` (takes a few seconds).
4. Starts the Flask server.

To use a different port: `PORT=8080 python app.py` (Linux/macOS) or `set PORT=8080 && python app.py` (Windows).

## Deploying on Render

Create a new Blueprint in Render from this repository. The root `render.yaml` sets up the Flask web service, installs `requirements.txt`, runs `gunicorn app:app`, and generates a `SECRET_KEY`.

Render's free service uses temporary storage for SQLite and uploaded images. Accounts, scans, and uploads may disappear after a restart or redeploy. Demo accounts and sample history are not seeded on Render.

Vercel can also detect the Flask application in `app.py`; set a strong `SECRET_KEY` environment variable in Vercel before deploying. Its SQLite database and uploaded images also use temporary storage.

---

## Demo accounts

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@ecosmart.ai` | `Admin@123` |
| Student | `demo@ecosmart.ai` | `Demo@123` |
| Student | `aarav@example.com` | `Student@123` |
| Student | `priya@example.com` | `Student@123` |

New accounts can also be created from the registration page.

---

## How the AI works (simple explanation for your demo)

1. **Feature extraction** (`extract_features`): the uploaded image is resized to 96×96. The code measures colour averages, saturation, brightness, hue histogram, colourfulness, edge density, texture entropy and colour-family percentages. This gives a numeric feature vector.
2. **Model**: a K-Nearest Neighbours classifier (`KNeighborsClassifier`, k=7, distance weights) inside a `StandardScaler` pipeline.
3. **Prediction**: the model calculates a probability for each of the five classes. The highest probability is the prediction and the confidence score. All probabilities are stored and shown.
4. **Demo fallback**: when no `models/waste_model.joblib` exists, synthetic sample images are generated for the five classes at `dataset/processed/demo_train/`. The model is trained on them and labelled **Demo model** in the UI, on results, and in the database (`is_demo = 1`). No random predictions are used.

### Train on real photos (recommended for a better demo)

1. Add at least 5 images per class (20 or more in total) to:

```text
dataset/raw/organic/
dataset/raw/plastic/
dataset/raw/paper/
dataset/raw/metal/
dataset/raw/glass/
```

Use JPG, PNG, GIF or WEBP. More images (50–100 per class) give better results.

2. Run:

```bash
python models/waste_classifier.py --train
```

This trains on your photos, prints the test accuracy and replaces `models/waste_model.joblib`. The app now shows **Trained AI model** and no demo warning.

To retrain the demo model on purpose:

```bash
python models/waste_classifier.py --train --demo
```

> **Note:** This is a lightweight college-project classifier, not an industrial waste-recognition system. Accuracy depends heavily on the training photos. The demo model is trained on synthetic images and is for demonstration only.

---

## Database schema

`users`

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER | primary key |
| name | TEXT | full name |
| email | TEXT | unique, login id |
| password_hash | TEXT | salted password hash |
| is_admin | INTEGER | 1 = admin |
| created_at | TEXT | ISO timestamp |

`predictions`

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER | primary key |
| user_id | INTEGER | foreign key → users.id |
| image_filename | TEXT | file in `uploads/` |
| original_name | TEXT | original upload name |
| predicted_class | TEXT | organic / plastic / paper / metal / glass |
| confidence | REAL | 0–100 |
| is_demo | INTEGER | 1 = demo model prediction |
| scores | TEXT | JSON of all class probabilities |
| created_at | TEXT | ISO timestamp |

---

## Test checklist (for your demonstration)

1. Open the home page and click **Get started**.
2. Register a new account, then log in.
3. Upload a waste image (or the demo sample from `uploads/`).
4. Check the predicted class, confidence and disposal suggestion.
5. Open **History**, filter by category, view a record, delete a record.
6. Open **Analytics** and show the charts.
7. Open **Profile**, change your name and password.
8. Log out, log in as `admin@ecosmart.ai` and open **Admin**.
9. Delete a classification record from the admin page.

Automated checks were run during development on all routes, forms and the classifier.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError` | Activate the virtual environment and run `pip install -r requirements.txt`. |
| Model fails to load after upgrading scikit-learn | Delete `models/waste_model.joblib` and restart, or retrain. |
| Port 5000 already in use | Run with `PORT=8000 python app.py`. |
| Database errors | Delete `database/eco_smart.db` and restart; it is recreated and reseeded. |
| Upload rejected | Use PNG/JPG/JPEG/GIF/WEBP under 5 MB. |

---

## Tech summary

- **Backend:** Flask 3, Werkzeug security, SQLite (`sqlite3`)
- **Machine learning:** scikit-learn KNN pipeline, NumPy, Pillow, joblib
- **Frontend:** HTML5, Jinja2 templates, CSS3 grid/flex, vanilla JavaScript, Canvas charts
- **No external CDN or API keys needed**

Built as a college mini project for demonstration and learning.
=======
# Eco-Smart-AI-Waste-Management
AI Based Waste Classification and Recycling System
>>>>>>> 6f0d9ae91b5349da115dd36b388916fd81753cb6
