"""Configuration for the Eco Smart AI Waste Management System."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
IS_VERCEL = os.environ.get("VERCEL") == "1"
IS_RENDER = os.environ.get("RENDER") == "true"
RUNTIME_DIR = (
    os.path.join(os.environ.get("TMPDIR", "/tmp"), "eco_smart_ai")
    if IS_VERCEL or IS_RENDER
    else BASE_DIR
)


class Config:
    """Application settings. Override SECRET_KEY with an environment variable in production."""

    SECRET_KEY = os.environ.get("SECRET_KEY")
    if not SECRET_KEY:
        if IS_VERCEL or IS_RENDER:
            raise RuntimeError("Set the SECRET_KEY environment variable in the hosting platform.")
        SECRET_KEY = "eco-smart-ai-college-project-secret-key"

    DATABASE_DIR = os.path.join(RUNTIME_DIR, "database")
    DATABASE = os.path.join(DATABASE_DIR, "eco_smart.db")

    UPLOAD_FOLDER = os.path.join(RUNTIME_DIR, "uploads")
    MODEL_DIR = os.path.join(BASE_DIR, "models")
    MODEL_PATH = os.path.join(MODEL_DIR, "waste_model.joblib")
    DATASET_DIR = os.path.join(BASE_DIR, "dataset")
    DEMO_DATASET_DIR = os.path.join(RUNTIME_DIR, "dataset", "processed", "demo_train")
    SEED_DEMO_DATA = not (IS_VERCEL or IS_RENDER)

    # Upload limits and validation
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    CLASSES = ["organic", "plastic", "paper", "metal", "glass"]

    CLASS_COLORS = {
        "organic": "#4caf50",
        "plastic": "#2196f3",
        "paper": "#ffc107",
        "metal": "#78909c",
        "glass": "#26c6da",
    }

    CLASS_ICONS = {
        "organic": "🍃",
        "plastic": "🥤",
        "paper": "📄",
        "metal": "🔩",
        "glass": "🍾",
    }

    # Eco-friendly disposal suggestions shown on the result page.
    SUGGESTIONS = {
        "organic": {
            "title": "Organic / Biodegradable Waste",
            "bin": "Green bin (wet waste)",
            "summary": "Food scraps, leaves and garden waste that break down naturally.",
            "tips": [
                "Separate organic waste from dry waste before disposal.",
                "Home-compost fruit peels, vegetable scraps and dry leaves.",
                "Use a covered bin to avoid smell and flies.",
                "Never mix plastic bags with organic waste.",
            ],
            "impact": "Composting one kilogram of food waste avoids about 0.5 kg of CO2 emissions.",
        },
        "plastic": {
            "title": "Plastic Waste",
            "bin": "Blue bin (dry recyclable waste)",
            "summary": "Bottles, bags, containers and packaging made of plastic.",
            "tips": [
                "Rinse and dry bottles and containers before recycling.",
                "Remove caps and labels when your local centre asks for it.",
                "Reuse bags and containers as many times as possible.",
                "Avoid single-use plastic whenever you can.",
            ],
            "impact": "Recycling one plastic bottle saves enough energy to light a bulb for about 3 hours.",
        },
        "paper": {
            "title": "Paper Waste",
            "bin": "Blue bin (dry recyclable waste)",
            "summary": "Newspapers, notebooks, cardboard and paper packaging.",
            "tips": [
                "Keep paper dry and clean so it can be recycled.",
                "Flatten cardboard boxes to save space.",
                "Reuse one-sided printed sheets as rough paper.",
                "Do not recycle greasy or food-stained paper with clean paper.",
            ],
            "impact": "Recycling one tonne of paper saves about 17 trees and 7,000 litres of water.",
        },
        "metal": {
            "title": "Metal Waste",
            "bin": "Grey bin (recyclable metal)",
            "summary": "Cans, foil, tins and metal scrap.",
            "tips": [
                "Wash cans and tins before recycling.",
                "Crush cans to save space in the bin.",
                "Keep sharp edges covered and safe.",
                "Return scrap metal to a local scrap dealer.",
            ],
            "impact": "Recycling aluminium uses about 95% less energy than making it from ore.",
        },
        "glass": {
            "title": "Glass Waste",
            "bin": "Separate glass bin / bottle bank",
            "summary": "Bottles, jars and broken glass items.",
            "tips": [
                "Rinse bottles and jars before recycling.",
                "Never mix broken glass with normal waste; wrap it safely.",
                "Reuse bottles and jars for storage at home.",
                "Keep glass away from paper and plastic recycling.",
            ],
            "impact": "Glass can be recycled endlessly without losing quality.",
        },
    }
