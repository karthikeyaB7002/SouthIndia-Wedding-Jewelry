"""
Sri Anandha Jewelers - Virtual South Indian Wedding Jewelry Exhibition & Store
Backend application powered by Python Flask, Amazon DynamoDB, Amazon SNS, and AWS IAM Role (via Boto3).
"""

import json
import os
import random
import threading
import uuid
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from functools import wraps

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# Application & AWS Configuration
# ---------------------------------------------------------------------------
app = Flask(
    __name__,
    static_folder="static",
    static_url_path="/static",
    template_folder="templates",
)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "sri-anandha-jewelers-heritage-secret-key")
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
LOCAL_STORE_PATH = os.environ.get(
    "LOCAL_DEMO_STORE_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_store.json"),
)
_LOCAL_STORE_LOCK = threading.Lock()
_LOCAL_STORE_PERSIST_KEYS = (
    "users",
    "wishlist",
    "cart",
    "orders",
    "quiz",
    "quiz_attempts",
    "coupons",
)

AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
_env_demo_flag = os.environ.get("LOCAL_DEMO_MODE")
if _env_demo_flag is not None:
    LOCAL_DEMO_MODE = _env_demo_flag.strip().lower() == "true"
else:
    try:
        LOCAL_DEMO_MODE = boto3.Session().get_credentials() is None
    except Exception:
        LOCAL_DEMO_MODE = True

# DynamoDB Table Names (can be overridden via environment variables)
TABLE_USERS = os.environ.get("DYNAMODB_USERS_TABLE", "SriAnandha_Users")
TABLE_JEWELRY = os.environ.get("DYNAMODB_JEWELRY_TABLE", "SriAnandha_Jewelry")
TABLE_WISHLIST = os.environ.get("DYNAMODB_WISHLIST_TABLE", "SriAnandha_Wishlist")
TABLE_CART = os.environ.get("DYNAMODB_CART_TABLE", "SriAnandha_Cart")
TABLE_ORDERS = os.environ.get("DYNAMODB_ORDERS_TABLE", "SriAnandha_Orders")
TABLE_QUIZ = os.environ.get("DYNAMODB_QUIZ_TABLE", "SriAnandha_QuizResults")
TABLE_QUIZ_QUESTIONS = os.environ.get("DYNAMODB_QUIZ_QUESTIONS_TABLE", "SriAnandha_QuizQuestions")
TABLE_QUIZ_ATTEMPTS = os.environ.get("DYNAMODB_QUIZ_ATTEMPTS_TABLE", "SriAnandha_QuizAttempts")
TABLE_COUPONS = os.environ.get("DYNAMODB_COUPONS_TABLE", "SriAnandha_Coupons")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("sri_anandha")

# Initialize AWS Clients using IAM Role attached to EC2 (no hardcoded keys)
if not LOCAL_DEMO_MODE:
    dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
    sns_client = boto3.client("sns", region_name=AWS_REGION)
else:
    dynamodb = None
    sns_client = None
    logger.warning(
        "Running in LOCAL_DEMO_MODE with in-memory storage (%s).",
        "explicit env" if _env_demo_flag is not None else "no AWS credentials detected",
    )


# ---------------------------------------------------------------------------
# Curated South Indian Wedding Jewelry Collection (Exhibition Catalog)
# ---------------------------------------------------------------------------
INITIAL_JEWELRY_CATALOG = [
    {
        "item_id": "SAJ-001",
        "name": "Lakshmi Kasu Mala",
        "category": "Haram & Mala",
        "metal": "22K Antique Temple Gold (Demo Specification)",
        "weight_grams": Decimal("68.5"),
        "price": Decimal("485000"),
        "mrp": Decimal("528000"),
        "discount_percent": 8,
        "occasion": "Muhurtham Bridal Essential",
        "craftsmanship": "Hand-struck Ashta Lakshmi coin motifs linked with woven zari-inspired gold mesh.",
        "heritage_story": (
            "Revered across Tamil Nadu and Andhra Pradesh weddings, the Kasu Mala symbolizes "
            "prosperity and Goddess Lakshmi's blessings as the bride steps into her new home."
        ),
        "svg_type": "kasu_mala",
        "image": "kasu_mala.jpg",
        "gallery": ["kasu_mala.jpg", "temple_pendant.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-002",
        "name": "Chettinad Manga Mala",
        "category": "Haram & Mala",
        "metal": "22K Kemp & Nakshi Gold (Demo Specification)",
        "weight_grams": Decimal("82.0"),
        "price": Decimal("595000"),
        "mrp": Decimal("655000"),
        "discount_percent": 9,
        "occasion": "Grand Wedding Procession",
        "craftsmanship": "56 hand-carved mango paisley drops set with deep crimson kemp stones and ruby accents.",
        "heritage_story": (
            "Inspired by sacred mango motifs symbolizing fertility and abundance, this heirloom "
            "style echoes centuries-old Karaikudi and Travancore royal treasuries."
        ),
        "svg_type": "manga_mala",
        "image": "temple_mango_haram.jpg",
        "gallery": ["temple_mango_haram.jpg", "hero_bridal.jpg", "choker_attigai.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": False,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-003",
        "name": "Guttapusalu Pearl Haram",
        "category": "Haram & Mala",
        "metal": "22K Gold & Coastal Pearls (Demo Specification)",
        "weight_grams": Decimal("74.0"),
        "price": Decimal("540000"),
        "mrp": Decimal("590000"),
        "discount_percent": 8,
        "occasion": "Telugu & Tamil Bridal Reception",
        "craftsmanship": "Cascading clusters of luminous pearls suspended beneath sculpted lotus medallions.",
        "heritage_story": (
            "Named after the coastal tradition of pearl fishing, 'Guttapusalu' translates to a "
            "shoal of pearls shimmering in unison with every graceful movement."
        ),
        "svg_type": "guttapusalu",
        "image": "guttapusalu.jpg",
        "gallery": ["guttapusalu.jpg", "bridal_kada_medallion.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-004",
        "name": "Attigai Emerald Bridal Choker",
        "category": "Necklaces & Chokers",
        "metal": "22K Temple Gold & Emeralds (Demo Specification)",
        "weight_grams": Decimal("44.0"),
        "price": Decimal("325000"),
        "mrp": Decimal("360000"),
        "discount_percent": 10,
        "occasion": "Kanjeevaram Saree Pairing",
        "craftsmanship": "Articulated floral gold collars inlaid with cabochon emerald and ruby accents.",
        "heritage_story": (
            "Worn high around the collarbone, the traditional Attigai frames the bride's face and "
            "contrasts brilliantly with crimson and gold Kanjeevaram silk weaves."
        ),
        "svg_type": "attigai_choker",
        "image": "choker_attigai.jpg",
        "gallery": ["choker_attigai.jpg", "bridal_kundan_choker.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-005",
        "name": "Mullai Mottu Jasmine Necklace",
        "category": "Necklaces & Chokers",
        "metal": "22K Hallmarked Style Gold (Demo Specification)",
        "weight_grams": Decimal("36.5"),
        "price": Decimal("265000"),
        "mrp": Decimal("289000"),
        "discount_percent": 8,
        "occasion": "Haldi, Nalangu & Muhurtham",
        "craftsmanship": "Delicately faceted jasmine bud links hand-assembled for fluid collar drape.",
        "heritage_story": (
            "Celebrating Kerala's beloved Mullapoo garland, each golden bud captures the timeless "
            "fragrance and purity of South Indian temple blossoms."
        ),
        "svg_type": "mullai_mottu",
        "image": "bridal_kundan_choker.jpg",
        "gallery": ["bridal_kundan_choker.jpg", "choker_attigai.jpg", "kasu_mala.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-006",
        "name": "Mayil Nagas Peacock Choker",
        "category": "Necklaces & Chokers",
        "metal": "22K Nakshi Gold & Kemp (Demo Specification)",
        "weight_grams": Decimal("52.0"),
        "price": Decimal("385000"),
        "mrp": Decimal("425000"),
        "discount_percent": 9,
        "occasion": "Bridal Muhurtham",
        "craftsmanship": "Twin sculpted peacocks flanking a temple kalash centerpiece in deep repousse relief.",
        "heritage_story": (
            "Inspired by fourth-generation Nagercoil artisans using traditional pitch-filled embossing "
            "techniques passed down through temple guilds."
        ),
        "svg_type": "peacock_choker",
        "image": "temple_pendant.jpg",
        "gallery": ["temple_pendant.jpg", "choker_attigai.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": False,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-007",
        "name": "Raja Jhumka with Mattal Chains",
        "category": "Earrings & Jhumkas",
        "metal": "22K Antique Gold & Pearls (Demo Specification)",
        "weight_grams": Decimal("28.0"),
        "price": Decimal("198000"),
        "mrp": Decimal("220000"),
        "discount_percent": 10,
        "occasion": "Bridal Hair & Ear Ensemble",
        "craftsmanship": "Fluted temple bells with pearl drops paired with triple-strand bridal Mattal ear chains.",
        "heritage_story": (
            "Designed to distribute weight gracefully into the bride's braided hair while framing "
            "her profile in golden resonance."
        ),
        "svg_type": "jhumka_mattal",
        "image": "jhumka_mattal.jpg",
        "gallery": ["jhumka_mattal.jpg", "diamond_stud_jhumka.jpg", "temple_jhumkas.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-008",
        "name": "Nagercoil Kemp Jimikki Kammal",
        "category": "Earrings & Jhumkas",
        "metal": "22K Gold & Crimson Kemp (Demo Specification)",
        "weight_grams": Decimal("22.5"),
        "price": Decimal("158000"),
        "mrp": Decimal("174000"),
        "discount_percent": 9,
        "occasion": "Sangeet & Temple Ceremonies",
        "craftsmanship": "Lotus-petal kemp ear studs suspending micro-granulated dome bells.",
        "heritage_story": (
            "A beloved classic of Tamil bridal trousseaux, known for its fiery kemp brilliance under "
            "traditional oil lamp illumination."
        ),
        "svg_type": "kemp_jhumka",
        "image": "temple_jhumkas.jpg",
        "gallery": ["temple_jhumkas.jpg", "jhumka_mattal.jpg", "diamond_stud_jhumka.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-009",
        "name": "Netti Chutti & Suryaprabha Set",
        "category": "Bridal Headpieces",
        "metal": "22K Nakshi Temple Gold (Demo Specification)",
        "weight_grams": Decimal("34.0"),
        "price": Decimal("248000"),
        "mrp": Decimal("275000"),
        "discount_percent": 10,
        "occasion": "Muhurtham Coiffure",
        "craftsmanship": "Three-part forehead ornament paired with radiant Sun and Crescent Moon motifs.",
        "heritage_story": (
            "Invoking celestial harmony, the Suryaprabha and Chandraprabha adorn either side of "
            "the bridal parting as witnesses to sacred wedding vows."
        ),
        "svg_type": "netti_chutti",
        "image": "bridal_headpiece.jpg",
        "gallery": ["bridal_headpiece.jpg", "gold_maang_tikka.jpg", "rakodi_crest.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": False,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-010",
        "name": "Gopuram Rakodi Hair Crest",
        "category": "Bridal Headpieces",
        "metal": "22K Antique Gold & Kemp (Demo Specification)",
        "weight_grams": Decimal("26.0"),
        "price": Decimal("188000"),
        "mrp": Decimal("205000"),
        "discount_percent": 8,
        "occasion": "Traditional Jadai Braiding",
        "craftsmanship": "Circular bridal bun medallion featuring concentric lotus petals and ruby cabochons.",
        "heritage_story": (
            "Anchored atop the jasmine-woven bridal braid (Poo Jadai), the Rakodi crowns the "
            "traditional South Indian bridal silhouette."
        ),
        "svg_type": "rakodi",
        "image": "rakodi_crest.jpg",
        "gallery": ["rakodi_crest.jpg", "bridal_headpiece.jpg", "maang_tikka.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-011",
        "name": "Mahalakshmi Bridal Oddiyanam",
        "category": "Waist & Arm Ornaments",
        "metal": "22K Sculpted Temple Gold (Demo Specification)",
        "weight_grams": Decimal("118.0"),
        "price": Decimal("845000"),
        "mrp": Decimal("925000"),
        "discount_percent": 9,
        "occasion": "Muhurtham Silk Saree Belt",
        "craftsmanship": "Articulated temple-arch waist belt showcasing Gajalakshmi and dancing apsara motifs.",
        "heritage_story": (
            "More than an ornament of regal beauty, the Oddiyanam anchors heavy Kanjeevaram "
            "bridal pleats while symbolizing grace and strength."
        ),
        "svg_type": "oddiyanam",
        "image": "oddiyanam_belt.jpg",
        "gallery": ["oddiyanam_belt.jpg", "oddiyanam_vanki.jpg", "vanki_armlets.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": False,
        "is_new": False,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-012",
        "name": "Mayil Vanki Bridal Armlet Pair",
        "category": "Waist & Arm Ornaments",
        "metal": "22K Temple Gold & Rubies (Demo Specification)",
        "weight_grams": Decimal("42.0"),
        "price": Decimal("305000"),
        "mrp": Decimal("335000"),
        "discount_percent": 9,
        "occasion": "Bridal Mandap Entry",
        "craftsmanship": "Traditional inverted-V South Indian armlets crowned with peacock plumes and pearl tassels.",
        "heritage_story": (
            "Worn on the upper arms beneath short zari silk sleeves, the Vanki reflects royal "
            "Chola and Vijayanagara court aesthetics."
        ),
        "svg_type": "vanki",
        "image": "vanki_armlets.jpg",
        "gallery": ["vanki_armlets.jpg", "oddiyanam_vanki.jpg", "oddiyanam_belt.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": False,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-013",
        "name": "Traditional South Indian Temple Necklace",
        "category": "Necklaces & Chokers",
        "metal": "22K Matte Temple Finish (Demo Specification)",
        "weight_grams": Decimal("58.0"),
        "price": Decimal("415000"),
        "mrp": Decimal("465000"),
        "discount_percent": 11,
        "occasion": "Temple Muhurtham & Classical Dance",
        "craftsmanship": "Sculpted Ashtalakshmi medallion suspended along cascading ruby-floral gold links.",
        "heritage_story": (
            "A timeless Chola-inspired sanctuary heirloom bringing sacred temple iconography into contemporary bridal wear."
        ),
        "svg_type": "temple_necklace",
        "image": "temple_mango_haram.jpg",
        "gallery": ["temple_mango_haram.jpg", "temple_pendant.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-014",
        "name": "Bridal Kundan & Kemp Layered Choker",
        "category": "Necklaces & Chokers",
        "metal": "22K Gold & Kemp Cabochons (Demo Specification)",
        "weight_grams": Decimal("62.0"),
        "price": Decimal("448000"),
        "mrp": Decimal("498000"),
        "discount_percent": 10,
        "occasion": "Grand Sangeet & Muhurtham",
        "craftsmanship": "Triple-tier kemp collar finished with fresh-water pearl fringes and gold ghungroo drops.",
        "heritage_story": (
            "Marries Deccan kundan symmetry with classic Tamil Nadu goldsmithing in a dramatic neckline statement."
        ),
        "svg_type": "bridal_kundan",
        "image": "bridal_kundan_choker.jpg",
        "gallery": ["bridal_kundan_choker.jpg", "choker_attigai.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-015",
        "name": "Diamond Thodu Stud Earrings",
        "category": "Earrings & Jhumkas",
        "metal": "22K Gold & Polki Diamonds (Demo Specification)",
        "weight_grams": Decimal("16.5"),
        "price": Decimal("245000"),
        "mrp": Decimal("272000"),
        "discount_percent": 10,
        "occasion": "Bridal Reception & Formal Evening",
        "craftsmanship": "Classic seven-stone South Indian floral Vairathodu studs crafted with traditional screw-backs.",
        "heritage_story": (
            "Inspired by Mylapore and Chettinad diamond thodus cherished as daily-wear heirlooms passed down generations."
        ),
        "svg_type": "diamond_studs",
        "image": "diamond_stud_earrings.jpg",
        "gallery": ["diamond_stud_earrings.jpg", "diamond_stud_jhumka.jpg", "jhumka_mattal.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-016",
        "name": "Antique Yali & Lakshmi Gold Bangles (Pair)",
        "category": "Bangles & Kada",
        "metal": "22K Nakshi Temple Gold (Demo Specification)",
        "weight_grams": Decimal("48.0"),
        "price": Decimal("342000"),
        "mrp": Decimal("380000"),
        "discount_percent": 10,
        "occasion": "Bridal Sumangali Valayal Stack",
        "craftsmanship": "Deep-carved Yali and lotus medallions accented with emerald and crimson cabochons.",
        "heritage_story": (
            "Heavy sculpted bangles worn at the wrist center anchor the bride's glass and gold bangle stack."
        ),
        "svg_type": "antique_bangles",
        "image": "antique_gold_bangles.jpg",
        "gallery": ["antique_gold_bangles.jpg", "bridal_kada.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-017",
        "name": "Traditional Sculpted Bridal Kada",
        "category": "Bangles & Kada",
        "metal": "22K Antique Matte Gold (Demo Specification)",
        "weight_grams": Decimal("38.0"),
        "price": Decimal("278000"),
        "mrp": Decimal("310000"),
        "discount_percent": 10,
        "occasion": "Muhurtham & Festive Ceremonies",
        "craftsmanship": "Hinged royal kappu kada embossed with sacred peacock and coin reliefs.",
        "heritage_story": (
            "Modeled after ancestral temple kappus worn as protective blessings during wedding rituals."
        ),
        "svg_type": "bridal_kada",
        "image": "bridal_kada.jpg",
        "gallery": ["bridal_kada.jpg", "antique_gold_bangles.jpg", "hero_bridal.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-018",
        "name": "Mandapam Designer Temple Gold Ring",
        "category": "Rings",
        "metal": "22K Nakshi Gold & Rubies (Demo Specification)",
        "weight_grams": Decimal("14.2"),
        "price": Decimal("108000"),
        "mrp": Decimal("120000"),
        "discount_percent": 10,
        "occasion": "Engagement & Bridal Cocktail",
        "craftsmanship": "Architectural temple-gopuram cocktail dome edged with fine gold granulation and rubies.",
        "heritage_story": (
            "A bold statement ring sculpting sacred temple dome geometry to finger-ring proportions."
        ),
        "svg_type": "traditional_ring",
        "image": "traditional_gold_ring.jpg",
        "gallery": ["traditional_gold_ring.jpg", "gold_diamond_rings.jpg", "diamond_ring.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-019",
        "name": "Imperial Polki Diamond Solitaire Ring",
        "category": "Rings",
        "metal": "22K Gold & Uncut Diamond Style (Demo Specification)",
        "weight_grams": Decimal("11.8"),
        "price": Decimal("195000"),
        "mrp": Decimal("218000"),
        "discount_percent": 11,
        "occasion": "Nichayathartham Engagement",
        "craftsmanship": "Bezel-set cushion solitaire flanked by leaf-etched gold shoulders and crimson rubies.",
        "heritage_story": (
            "Brings royal Vijayanagara bezel craftsmanship together with a luminous focal gemstone."
        ),
        "svg_type": "diamond_ring",
        "image": "diamond_ring.jpg",
        "gallery": ["diamond_ring.jpg", "gold_diamond_rings.jpg", "traditional_gold_ring.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": False,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-020",
        "name": "Grand South Indian Bridal Suite",
        "category": "Bridal Collection",
        "metal": "22K Heritage Temple Gold (Demo Specification)",
        "weight_grams": Decimal("210.0"),
        "price": Decimal("1495000"),
        "mrp": Decimal("1650000"),
        "discount_percent": 9,
        "occasion": "Complete Kanjeevaram Muhurtham Set",
        "craftsmanship": "Curated ensemble featuring Kasu Mala, Kemp Attigai, Manga Haram, Jhumkas, and Bangles.",
        "heritage_story": (
            "Assembled as a flagship showroom bridal presentation celebrating layered South Indian heritage."
        ),
        "svg_type": "bridal_suite",
        "image": "hero_bridal.jpg",
        "gallery": ["hero_bridal.jpg", "south_indian_bride_hero.jpg", "oddiyanam_vanki.jpg"],
        "in_stock": True,
        "featured": True,
        "is_bestseller": True,
        "is_trending": True,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-021",
        "name": "Royal Temple Bridal Ensemble",
        "category": "Bridal Collection",
        "metal": "22K Antique Gold & Pearls (Demo Specification)",
        "weight_grams": Decimal("185.0"),
        "price": Decimal("1325000"),
        "mrp": Decimal("1460000"),
        "discount_percent": 9,
        "occasion": "Temple Courtyard Wedding",
        "craftsmanship": "Complete ceremonial bridal pairing of Oddiyanam waist belt, Vanki armlets, and pearl haram.",
        "heritage_story": (
            "Inspired by Madurai Meenakshi bridal portraits, balancing sculpted gold relief with gentle coastal pearls."
        ),
        "svg_type": "temple_bridal_set",
        "image": "oddiyanam_vanki.jpg",
        "gallery": ["oddiyanam_vanki.jpg", "south_indian_bride_hero.jpg", "guttapusalu.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": False,
        "is_new": True,
        "is_demo": True,
    },
    {
        "item_id": "SAJ-022",
        "name": "Heirloom Gold Maang Tikka & Pendant",
        "category": "Other Jewelry",
        "metal": "22K Gold & Kemp Rubies (Demo Specification)",
        "weight_grams": Decimal("24.0"),
        "price": Decimal("172000"),
        "mrp": Decimal("192000"),
        "discount_percent": 10,
        "occasion": "Bridal Forehead & Necklace Accents",
        "craftsmanship": "Crescent peacock medallion framed by kemp drops and articulated floral chain links.",
        "heritage_story": (
            "Designed for modular bridal styling, doubling between traditional Netti Chutti and a ceremonial pendant."
        ),
        "svg_type": "gold_pendant",
        "image": "gold_maang_tikka.jpg",
        "gallery": ["gold_maang_tikka.jpg", "temple_pendant.jpg", "bridal_headpiece.jpg"],
        "in_stock": True,
        "featured": False,
        "is_bestseller": False,
        "is_trending": False,
        "is_new": True,
        "is_demo": True,
    },
]

# ---------------------------------------------------------------------------
# South Indian Traditional Jewelry Quiz Bank (32 Unique Questions)
# 10 random questions selected per attempt; Passing score >= 8 / 10 (80%)
# ---------------------------------------------------------------------------
INITIAL_QUIZ_QUESTIONS = [
    {
        "question_id": "Q001",
        "category": "Tamil Traditional Jewelry",
        "question": "In South Indian bridal jewelry, what does the classic 'Manga Mala' motif represent?",
        "options": [
            "Mango paisley — symbolizing fertility and abundance",
            "Banyan leaf — symbolizing winter harvest",
            "Conch shell — used only for temple bells",
            "Lotus root — representing ocean tides",
        ],
        "correct_answer": "Mango paisley — symbolizing fertility and abundance",
        "explanation": "The Manga Mala features stylized mango drops symbolizing fertility, prosperity, and auspicious beginnings.",
    },
    {
        "question_id": "Q002",
        "category": "Waist Belts & Anklets",
        "question": "Which traditional gold ornament is worn around the waist over a Kanjeevaram bridal saree?",
        "options": [
            "Oddiyanam (Vaddanam)",
            "Netti Chutti",
            "Jimikki Kammal",
            "Kasu Mala",
        ],
        "correct_answer": "Oddiyanam (Vaddanam)",
        "explanation": "The Oddiyanam (Tamil) or Vaddanam (Telugu) is the sculpted gold waist belt that secures bridal silk saree pleats.",
    },
    {
        "question_id": "Q003",
        "category": "Traditional Earrings",
        "question": "What are the decorative gold or pearl chains that connect heavy Jhumkas to the bride's hair called?",
        "options": [
            "Mattal (Champaswaralu)",
            "Rakodi",
            "Attigai",
            "Vanki",
        ],
        "correct_answer": "Mattal (Champaswaralu)",
        "explanation": "Mattal (or Champaswaralu in Telugu) support heavy Jhumkas by gracefully anchoring them into the hair.",
    },
    {
        "question_id": "Q004",
        "category": "Telugu Wedding Jewelry",
        "question": "Which iconic coastal Andhra bridal haram is famous for cascading clusters of pearls resembling a shoal of small fish?",
        "options": [
            "Guttapusalu",
            "Mullai Mottu",
            "Kemp Attigai",
            "Suryaprabha",
        ],
        "correct_answer": "Guttapusalu",
        "explanation": "'Guttapusalu' literally translates to a 'shoal of pearls' suspended in lush clusters from golden motifs.",
    },
    {
        "question_id": "Q005",
        "category": "Bridal Jewelry Collections",
        "question": "What celestial pair do the 'Suryaprabha' and 'Chandraprabha' bridal hair ornaments represent?",
        "options": [
            "The Sun and the Moon",
            "Stars and Comets",
            "Lightning and Rain",
            "Dawn and Dusk",
        ],
        "correct_answer": "The Sun and the Moon",
        "explanation": "Suryaprabha (Sun) and Chandraprabha (Moon) flank the bride's parting as eternal celestial witnesses.",
    },
    {
        "question_id": "Q006",
        "category": "Temple Jewelry",
        "question": "Which deep-crimson and emerald cabochon stone-setting technique is a hallmark of Nagercoil temple jewelry?",
        "options": [
            "Kemp stone setting",
            "Meenakari enamel",
            "Filigree silverwork",
            "Polki diamond foil",
        ],
        "correct_answer": "Kemp stone setting",
        "explanation": "Uncut crimson and green Kemp cabochons set in 22K antique gold define traditional Nagercoil temple jewelry.",
    },
    {
        "question_id": "Q007",
        "category": "Traditional Necklace Designs",
        "question": "In a traditional Lakshmi Kasu Mala, what is embossed on each overlapping gold coin?",
        "options": [
            "Goddess Lakshmi seated on a lotus",
            "A royal chariot wheel",
            "Two crossed swords",
            "A dancing peacock feather",
        ],
        "correct_answer": "Goddess Lakshmi seated on a lotus",
        "explanation": "Each coin ('kasu') bears Goddess Lakshmi, invoking wealth, auspiciousness, and grace for the bride.",
    },
    {
        "question_id": "Q008",
        "category": "Tamil Traditional Jewelry",
        "question": "What is the close-fitting collar necklace worn high around the bride's neck in Tamil Nadu called?",
        "options": [
            "Attigai",
            "Kolusu",
            "Vanki",
            "Metti",
        ],
        "correct_answer": "Attigai",
        "explanation": "The Attigai is a traditional short choker-style necklace crafted with floral gold and gemstone links.",
    },
    {
        "question_id": "Q009",
        "category": "Traditional Necklace Designs",
        "question": "Which Kerala and Tamil necklace is crafted with interlocking gold links shaped like jasmine buds?",
        "options": [
            "Mullai Mottu (Mullapoo Mala)",
            "Palakka Mala",
            "Nallapusalu",
            "Kappu",
        ],
        "correct_answer": "Mullai Mottu (Mullapoo Mala)",
        "explanation": "Mullai Mottu (or Mullapoo Mala) mimics fresh jasmine flower buds strung into a fluid gold garland.",
    },
    {
        "question_id": "Q010",
        "category": "South Indian Traditional Gold Jewelry",
        "question": "What purity of gold is traditionally used for heirloom South Indian wedding temple jewelry and bears the 916 hallmark?",
        "options": [
            "22 Karat gold",
            "14 Karat gold",
            "10 Karat gold",
            "18 Karat white gold",
        ],
        "correct_answer": "22 Karat gold",
        "explanation": "BIS 916 indicates 91.6% pure 22 Karat gold, the cherished standard for South Indian bridal heirlooms.",
    },
    {
        "question_id": "Q011",
        "category": "Telugu Wedding Jewelry",
        "question": "What is the traditional Telugu forehead ornament worn along the hair parting by a bride called?",
        "options": [
            "Papidi Billa",
            "Kasu Per",
            "Gajulu",
            "Kadiyam",
        ],
        "correct_answer": "Papidi Billa",
        "explanation": "Papidi Billa (similar to Netti Chutti in Tamil) rests gracefully on the center parting of the bride's forehead.",
    },
    {
        "question_id": "Q012",
        "category": "Bridal Jewelry Collections",
        "question": "What is the circular gold hair ornament pinned at the top of the bride's braided hair bun in Tamil weddings?",
        "options": [
            "Rakodi",
            "Mookuthi",
            "Oddiyanam",
            "Kammalu",
        ],
        "correct_answer": "Rakodi",
        "explanation": "The Rakodi sits atop the bridal hair bun above the jasmine-woven Poo Jadai braid.",
    },
    {
        "question_id": "Q013",
        "category": "Bangles and Bracelets",
        "question": "Which South Indian bridal arm ornament features an inverted-V shape worn on the upper arm?",
        "options": [
            "Vanki (Bajuband)",
            "Kolusu",
            "Thali",
            "Mookuthi",
        ],
        "correct_answer": "Vanki (Bajuband)",
        "explanation": "The iconic inverted-V Vanki (often adorned with peacock or Nagas motifs) graces the upper arms of South Indian brides.",
    },
    {
        "question_id": "Q014",
        "category": "Jewelry Names & Cultural Significance",
        "question": "What is the sacred wedding thread or gold chain tied around the bride's neck during the Muhurtham called in Tamil?",
        "options": [
            "Thirumangalyam (Thali)",
            "Choker Attigai",
            "Jhumka Mattal",
            "Jadai Nagam",
        ],
        "correct_answer": "Thirumangalyam (Thali)",
        "explanation": "The Thirumangalyam (or Mangalsutra / Pusthelu in Telugu) is the sacred symbol of marriage tied during Muhurtham.",
    },
    {
        "question_id": "Q015",
        "category": "Telugu Wedding Jewelry",
        "question": "In Telugu weddings, what is the traditional black-beaded gold necklace worn by married women for protection and auspiciousness?",
        "options": [
            "Nallapusalu",
            "Guttapusalu",
            "Vaddanam",
            "Suryaprabha",
        ],
        "correct_answer": "Nallapusalu",
        "explanation": "Nallapusalu pairs black beads with 22K gold chains and pendants, symbolizing marital well-being.",
    },
    {
        "question_id": "Q016",
        "category": "Temple Jewelry",
        "question": "Which traditional gold-embossing craft creates raised 3D figures of deities and peacocks over a pitch-filled backing?",
        "options": [
            "Nakshi (Repoussé) work",
            "Laser etching",
            "Rhodium plating",
            "Wire mesh crocheting",
        ],
        "correct_answer": "Nakshi (Repoussé) work",
        "explanation": "Nakshi artistry uses hand chisels and pitch molds to sculpt intricate temple reliefs in 22K gold.",
    },
    {
        "question_id": "Q017",
        "category": "Traditional Necklace Designs",
        "question": "Which classic Kerala bridal necklace features leaf- or shield-shaped green enamelled or emerald-hued drops?",
        "options": [
            "Palakka Mala",
            "Netti Chutti",
            "Jimikki",
            "Metti",
        ],
        "correct_answer": "Palakka Mala",
        "explanation": "Palakka Mala is famed in Kerala for its vibrant green palakka motifs framed in traditional gold settings.",
    },
    {
        "question_id": "Q018",
        "category": "Traditional Earrings",
        "question": "What does the bell-shaped lower dome of a traditional South Indian 'Jimikki' earring hang beneath?",
        "options": [
            "A floral or kemp-studded ear stud (Kammal)",
            "A waist belt clasp",
            "A toe ring band",
            "An upper-arm bracelet",
        ],
        "correct_answer": "A floral or kemp-studded ear stud (Kammal)",
        "explanation": "Jimikki Kammal pairs an upper floral stud (Kammal) with a swaying dome bell (Jimikki) fringed with pearls or gold beads.",
    },
    {
        "question_id": "Q019",
        "category": "Traditional Earrings",
        "question": "Which traditional South Indian ear ornament clips onto the upper helix of the ear without requiring extra piercings?",
        "options": [
            "Bugadi (Maatal clip)",
            "Vaddanam",
            "Kasu Mala",
            "Kolusu",
        ],
        "correct_answer": "Bugadi (Maatal clip)",
        "explanation": "Bugadi or ear cuffs decorate the upper rim of the ear, often encrusted with pearls or kemp stones.",
    },
    {
        "question_id": "Q020",
        "category": "Waist Belts & Anklets",
        "question": "Why are traditional South Indian anklets (Kolusu / Payal) crafted predominantly in silver rather than gold?",
        "options": [
            "Respect for Goddess Lakshmi, reserving gold for ornaments worn above the waist",
            "Silver cannot be melted into rings",
            "Gold anklets are illegal in India",
            "Silver weighs nothing compared to gold",
        ],
        "correct_answer": "Respect for Goddess Lakshmi, reserving gold for ornaments worn above the waist",
        "explanation": "In South Indian tradition, gold embodies Goddess Lakshmi and is worn from the waist upward, while silver adorns the ankles.",
    },
    {
        "question_id": "Q021",
        "category": "Waist Belts & Anklets",
        "question": "Which silver ornament worn on the second toe of each foot signifies marital status in South India?",
        "options": [
            "Metti (Mettel / Bichhiya)",
            "Kappu",
            "Poothali",
            "Nagas",
        ],
        "correct_answer": "Metti (Mettel / Bichhiya)",
        "explanation": "Metti (Tamil) or Mettelu (Telugu) are silver toe rings worn during the wedding ceremony.",
    },
    {
        "question_id": "Q022",
        "category": "Bangles and Bracelets",
        "question": "In Telugu and Tamil traditions, what are sturdy, solid carved gold bangles worn singly or in pairs on each wrist called?",
        "options": [
            "Kappu (Kada)",
            "Papidi Billa",
            "Jada Billa",
            "Champaswaralu",
        ],
        "correct_answer": "Kappu (Kada)",
        "explanation": "A Kappu or Kada is a thick, sculpted gold bangle — often featuring lion, elephant, or temple motifs — framing glass or gold bangles.",
    },
    {
        "question_id": "Q023",
        "category": "Bangles and Bracelets",
        "question": "During a Telugu bride's pre-wedding ritual, what colorful bangles are paired with 22K gold bangles for auspiciousness?",
        "options": [
            "Red and green glass bangles (Matti Gajulu)",
            "Plastic neon bangles",
            "Cast-iron cuffs",
            "Leather wrist straps",
        ],
        "correct_answer": "Red and green glass bangles (Matti Gajulu)",
        "explanation": "Green and crimson glass bangles paired with gold bangles symbolize fertility, joy, and long marital harmony.",
    },
    {
        "question_id": "Q024",
        "category": "Bridal Jewelry Collections",
        "question": "What is the cascading serpent-and-floral gold ornament braided down the length of a South Indian bride's plait called?",
        "options": [
            "Jadai Nagam (Jada Billa)",
            "Kasu Mala",
            "Mookuthi",
            "Attigai",
        ],
        "correct_answer": "Jadai Nagam (Jada Billa)",
        "explanation": "Jadai Nagam consists of articulated golden plaques depicting Lord Krishna, serpents, and floral medallions along the braid.",
    },
    {
        "question_id": "Q025",
        "category": "Traditional Gemstones & Ornaments",
        "question": "Which auspicious nine-gemstone setting represents the nine celestial bodies in Indian heritage jewelry?",
        "options": [
            "Navaratna",
            "Kasu",
            "Poothali",
            "Mullai",
        ],
        "correct_answer": "Navaratna",
        "explanation": "Navaratna combines ruby, pearl, red coral, emerald, yellow sapphire, diamond, blue sapphire, hessonite, and cat's eye.",
    },
    {
        "question_id": "Q026",
        "category": "Traditional Gemstones & Ornaments",
        "question": "In a traditional Navaratna bridal pendant, which gemstone traditionally sits at the very center representing the Sun?",
        "options": [
            "Ruby (Manickam)",
            "Emerald (Marakatham)",
            "Blue Sapphire (Neelam)",
            "Pearl (Muthu)",
        ],
        "correct_answer": "Ruby (Manickam)",
        "explanation": "The Ruby symbolizes Surya (the Sun) and occupies the center of the sacred nine-gem Navaratna arrangement.",
    },
    {
        "question_id": "Q027",
        "category": "Telugu Wedding Jewelry",
        "question": "What is a multi-layered emerald-and-gold South Indian bridal necklace featured prominently in Telugu and Hyderabadi weddings called?",
        "options": [
            "Pachala Haram",
            "Kolusu",
            "Kappu",
            "Netti Chutti",
        ],
        "correct_answer": "Pachala Haram",
        "explanation": "'Pachalu' refers to emeralds in Telugu; a Pachala Haram showcases luminous green emeralds set in 22K gold.",
    },
    {
        "question_id": "Q028",
        "category": "Jewelry Names & Cultural Significance",
        "question": "Which delicate gold nose ornament studded with white stones or diamonds is a signature of Tamil and Kannada brides?",
        "options": [
            "Mookuthi (Besari)",
            "Oddiyanam",
            "Vanki",
            "Kasu Mala",
        ],
        "correct_answer": "Mookuthi (Besari)",
        "explanation": "The Mookuthi (nose pin or ring) adds timeless radiance to the South Indian bridal visage.",
    },
    {
        "question_id": "Q029",
        "category": "Temple Jewelry",
        "question": "Which peacock motif in South Indian temple jewelry symbolizes grace, beauty, and divine protection?",
        "options": [
            "Mayil (Mayura)",
            "Kasu",
            "Mottu",
            "Golusu",
        ],
        "correct_answer": "Mayil (Mayura)",
        "explanation": "Mayil (peacock) carvings frequently crown Nagas chokers, Vanki armlets, and temple pendants.",
    },
    {
        "question_id": "Q030",
        "category": "Traditional Necklace Designs",
        "question": "How is a long 'Haram' traditionally styled with a shorter 'Necklace' or 'Choker' in a South Indian bridal trousseau?",
        "options": [
            "Layered together in graduated lengths for a regal cascade",
            "Worn wrapped around the ankle",
            "Attached only to the back of the saree",
            "Worn as a headband over the veil",
        ],
        "correct_answer": "Layered together in graduated lengths for a regal cascade",
        "explanation": "Brides layer an Attigai or short choker with a mid-length Kasu Mala and a long Manga Mala or Guttapusalu Haram.",
    },
    {
        "question_id": "Q031",
        "category": "Telugu Wedding Jewelry",
        "question": "In Andhra weddings, what are the two round gold or turmeric-threaded discs on the bride's Mangalsutra called?",
        "options": [
            "Pusthelu (Sathamanam)",
            "Bugadi",
            "Mattal",
            "Rakodi",
        ],
        "correct_answer": "Pusthelu (Sathamanam)",
        "explanation": "The twin gold discs (Pusthelu) come from both families, symbolizing the sacred union of two households.",
    },
    {
        "question_id": "Q032",
        "category": "South Indian Traditional Gold Jewelry",
        "question": "Which royal motif featuring two elephants flanking Goddess Lakshmi often forms the centerpiece of a bridal Oddiyanam?",
        "options": [
            "Gajalakshmi",
            "Navagraha",
            "Mottu",
            "Jimikki",
        ],
        "correct_answer": "Gajalakshmi",
        "explanation": "Gajalakshmi depicts Goddess Lakshmi showered by twin elephants, symbolizing royal abundance and protection.",
    },
]

QUIZ_SELECT_COUNT = 10
QUIZ_PASS_SCORE = 8
COUPON_DISCOUNT_PERCENT = 10
COUPON_EXPIRY_DAYS = 30
SECURE_RNG = random.SystemRandom()

# In-memory store used ONLY when LOCAL_DEMO_MODE=true
DEMO_STORE = {
    "users": {},
    "jewelry": {item["item_id"]: dict(item) for item in INITIAL_JEWELRY_CATALOG},
    "wishlist": {},
    "cart": {},
    "orders": {},
    "quiz": {},
    "quiz_questions": {q["question_id"]: dict(q) for q in INITIAL_QUIZ_QUESTIONS},
    "quiz_attempts": {},
    "coupons": {},
}


# ---------------------------------------------------------------------------
# Utility Helpers & Jinja Filters
# ---------------------------------------------------------------------------
def _load_local_store():
    """Load persisted customer, cart, wishlist, order, quiz, and coupon data in LOCAL_DEMO_MODE."""
    if not LOCAL_DEMO_MODE or app.config.get("TESTING"):
        return
    if not os.path.isfile(LOCAL_STORE_PATH):
        return
    try:
        with _LOCAL_STORE_LOCK:
            with open(LOCAL_STORE_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        if isinstance(data, dict):
            for key in _LOCAL_STORE_PERSIST_KEYS:
                if isinstance(data.get(key), dict):
                    DEMO_STORE[key] = data[key]
            logger.info("Loaded persistent local store (%d customer account(s)).", len(DEMO_STORE["users"]))
    except Exception as exc:
        logger.warning("Failed to load local store %s: %s", LOCAL_STORE_PATH, exc)


def _save_local_store():
    """Atomically persist user/account/order/quiz/coupon data to local_store.json in LOCAL_DEMO_MODE."""
    if not LOCAL_DEMO_MODE or app.config.get("TESTING"):
        return
    try:
        with _LOCAL_STORE_LOCK:
            payload = {key: clean_dynamo_value(DEMO_STORE[key]) for key in _LOCAL_STORE_PERSIST_KEYS}
            tmp_path = f"{LOCAL_STORE_PATH}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
            os.replace(tmp_path, LOCAL_STORE_PATH)
    except Exception as exc:
        logger.warning("Failed to persist local store %s: %s", LOCAL_STORE_PATH, exc)


def clean_dynamo_value(val):
    """Recursively convert DynamoDB Decimal values into Python int/float for templates and JSON."""
    if isinstance(val, list):
        return [clean_dynamo_value(v) for v in val]
    if isinstance(val, dict):
        return {k: clean_dynamo_value(v) for k, v in val.items()}
    if isinstance(val, Decimal):
        return int(val) if val % 1 == 0 else float(val)
    return val


@app.template_filter("inr")
def format_inr(value):
    """Format numbers using the Indian numbering system (e.g., ₹4,85,000)."""
    try:
        amount = int(round(float(value)))
    except (TypeError, ValueError):
        return "₹0"
    negative = amount < 0
    s = str(abs(amount))
    if len(s) <= 3:
        formatted = s
    else:
        last_three = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        formatted = ",".join(reversed(parts)) + "," + last_three
    return f"-₹{formatted}" if negative else f"₹{formatted}"


def utc_now_iso():
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def utc_iso_seconds(dt=None):
    """Return strict second-precision UTC ISO-8601 string."""
    target = dt or datetime.now(timezone.utc)
    return target.strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_future_iso(days=COUPON_EXPIRY_DAYS):
    """Return a future UTC ISO-8601 timestamp string."""
    return utc_iso_seconds(datetime.now(timezone.utc) + timedelta(days=days))


def is_timestamp_expired(ts_str):
    """Return True if an ISO timestamp string is in the past."""
    if not ts_str:
        return False
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M UTC"):
        try:
            dt = datetime.strptime(ts_str, fmt).replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) >= dt
        except ValueError:
            continue
    return False


def publish_sns_notification(subject, message):
    """Publish an operational/customer alert to Amazon SNS when SNS_TOPIC_ARN is configured."""
    if LOCAL_DEMO_MODE or not SNS_TOPIC_ARN or sns_client is None:
        logger.info("[SNS Simulated] Subject: %s | Message: %s", subject, message)
        return False
    try:
        sns_client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject[:100],
            Message=message,
        )
        logger.info("SNS notification published: %s", subject)
        return True
    except (BotoCoreError, ClientError) as exc:
        logger.error("Failed to publish SNS notification: %s", exc)
        return False


# ---------------------------------------------------------------------------
# DynamoDB Data Access Layer (via Boto3)
# ---------------------------------------------------------------------------
def get_table(table_name):
    """Return a Boto3 DynamoDB Table resource."""
    return dynamodb.Table(table_name)


def ensure_catalog_seeded():
    """Seed any missing demo items into SriAnandha_Jewelry without overwriting existing rows."""
    if LOCAL_DEMO_MODE:
        return
    try:
        table = get_table(TABLE_JEWELRY)
        scan_res = table.scan(ProjectionExpression="item_id")
        existing_ids = {row["item_id"] for row in scan_res.get("Items", []) if "item_id" in row}
        missing = [item for item in INITIAL_JEWELRY_CATALOG if item["item_id"] not in existing_ids]
        if missing:
            for item in missing:
                try:
                    table.put_item(
                        Item=item,
                        ConditionExpression="attribute_not_exists(item_id)",
                    )
                except ClientError as cond_exc:
                    if cond_exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                        raise
            logger.info("Seeded %d demo jewelry items into %s.", len(missing), TABLE_JEWELRY)
    except (BotoCoreError, ClientError) as exc:
        logger.warning("Could not auto-seed %s (verify table exists & IAM permissions): %s", TABLE_JEWELRY, exc)


def db_get_all_jewelry():
    """Fetch all jewelry items from DynamoDB (or demo store)."""
    if LOCAL_DEMO_MODE:
        items = list(DEMO_STORE["jewelry"].values())
        return sorted(clean_dynamo_value(items), key=lambda x: x["item_id"])
    try:
        table = get_table(TABLE_JEWELRY)
        resp = table.scan()
        items = resp.get("Items", [])
        if not items:
            ensure_catalog_seeded()
            resp = table.scan()
            items = resp.get("Items", [])
        return sorted(clean_dynamo_value(items), key=lambda x: x["item_id"])
    except (BotoCoreError, ClientError) as exc:
        logger.error("DynamoDB scan error on %s (%s) — falling back to built-in exhibition catalog.", TABLE_JEWELRY, exc)
        return sorted(clean_dynamo_value([dict(i) for i in INITIAL_JEWELRY_CATALOG]), key=lambda x: x["item_id"])


def db_get_jewelry_by_id(item_id):
    """Fetch a single jewelry item by its Partition Key (item_id)."""
    if LOCAL_DEMO_MODE:
        item = DEMO_STORE["jewelry"].get(item_id)
        return clean_dynamo_value(item) if item else None
    try:
        resp = get_table(TABLE_JEWELRY).get_item(Key={"item_id": item_id})
        item = resp.get("Item")
        return clean_dynamo_value(item) if item else None
    except (BotoCoreError, ClientError) as exc:
        logger.error("DynamoDB get_item error on %s (%s) — checking built-in catalog.", TABLE_JEWELRY, exc)
        fallback = next((dict(i) for i in INITIAL_JEWELRY_CATALOG if i["item_id"] == item_id), None)
        return clean_dynamo_value(fallback) if fallback else None


def db_get_user(email):
    """Fetch a user profile by Partition Key (email)."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        user = DEMO_STORE["users"].get(email)
        return clean_dynamo_value(user) if user else None
    try:
        resp = get_table(TABLE_USERS).get_item(Key={"email": email})
        user = resp.get("Item")
        return clean_dynamo_value(user) if user else None
    except (BotoCoreError, ClientError) as exc:
        logger.error("DynamoDB get_item error on %s: %s", TABLE_USERS, exc)
        return None


def db_create_user(user_data):
    """Insert a new user into SriAnandha_Users."""
    if LOCAL_DEMO_MODE:
        DEMO_STORE["users"][user_data["email"]] = dict(user_data)
        _save_local_store()
        return True
    get_table(TABLE_USERS).put_item(Item=user_data)
    return True


def db_update_user_coupon(email, coupon_code, quiz_score, expires_at=None):
    """Save the earned 10% quiz discount coupon summary under the user's profile."""
    email = email.strip().lower()
    expires_val = expires_at or utc_future_iso(COUPON_EXPIRY_DAYS)
    if LOCAL_DEMO_MODE:
        user = DEMO_STORE["users"].get(email)
        if user:
            user["quiz_passed"] = True
            user["quiz_score"] = quiz_score
            user["coupon_code"] = coupon_code
            user["coupon_discount"] = COUPON_DISCOUNT_PERCENT
            user["coupon_used"] = False
            user["coupon_issued_at"] = utc_now_iso()
            user["coupon_expires_at"] = expires_val
            _save_local_store()
        return True
    get_table(TABLE_USERS).update_item(
        Key={"email": email},
        UpdateExpression=(
            "SET quiz_passed = :qp, quiz_score = :qs, coupon_code = :cc, "
            "coupon_discount = :cd, coupon_used = :cu, coupon_issued_at = :ci, "
            "coupon_expires_at = :ce"
        ),
        ExpressionAttributeValues={
            ":qp": True,
            ":qs": Decimal(str(quiz_score)),
            ":cc": coupon_code,
            ":cd": Decimal(str(COUPON_DISCOUNT_PERCENT)),
            ":cu": False,
            ":ci": utc_now_iso(),
            ":ce": expires_val,
        },
    )
    return True


def db_mark_coupon_used(email):
    """Mark the user's 10% coupon as redeemed after checkout."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        user = DEMO_STORE["users"].get(email)
        if user:
            user["coupon_used"] = True
            _save_local_store()
        return True
    get_table(TABLE_USERS).update_item(
        Key={"email": email},
        UpdateExpression="SET coupon_used = :cu",
        ExpressionAttributeValues={":cu": True},
    )
    return True


def db_get_wishlist(email):
    """Query all saved wishlist items for a user."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        items = list(DEMO_STORE["wishlist"].get(email, {}).values())
        return clean_dynamo_value(items)
    resp = get_table(TABLE_WISHLIST).query(KeyConditionExpression=Key("user_email").eq(email))
    return clean_dynamo_value(resp.get("Items", []))


def db_add_to_wishlist(email, item):
    """Save a jewelry item to SriAnandha_Wishlist."""
    email = email.strip().lower()
    record = {
        "user_email": email,
        "item_id": item["item_id"],
        "name": item["name"],
        "category": item["category"],
        "metal": item["metal"],
        "price": Decimal(str(item["price"])),
        "weight_grams": Decimal(str(item["weight_grams"])),
        "svg_type": item.get("svg_type", "kasu_mala"),
        "image": item.get("image", ""),
        "added_at": utc_now_iso(),
    }
    if LOCAL_DEMO_MODE:
        DEMO_STORE["wishlist"].setdefault(email, {})[item["item_id"]] = record
        _save_local_store()
        return True
    get_table(TABLE_WISHLIST).put_item(Item=record)
    return True


def db_remove_from_wishlist(email, item_id):
    """Delete an item from SriAnandha_Wishlist."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        DEMO_STORE["wishlist"].get(email, {}).pop(item_id, None)
        _save_local_store()
        return True
    get_table(TABLE_WISHLIST).delete_item(Key={"user_email": email, "item_id": item_id})
    return True


def db_get_cart(email):
    """Query all shopping cart items for a user."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        items = list(DEMO_STORE["cart"].get(email, {}).values())
        return clean_dynamo_value(items)
    resp = get_table(TABLE_CART).query(KeyConditionExpression=Key("user_email").eq(email))
    return clean_dynamo_value(resp.get("Items", []))


def db_add_to_cart(email, item, quantity_delta=1):
    """Add an item to SriAnandha_Cart or increment its quantity."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        user_cart = DEMO_STORE["cart"].setdefault(email, {})
        existing = user_cart.get(item["item_id"])
        new_qty = (int(existing["quantity"]) if existing else 0) + quantity_delta
        user_cart[item["item_id"]] = {
            "user_email": email,
            "item_id": item["item_id"],
            "name": item["name"],
            "category": item["category"],
            "metal": item["metal"],
            "price": Decimal(str(item["price"])),
            "weight_grams": Decimal(str(item["weight_grams"])),
            "svg_type": item.get("svg_type", "kasu_mala"),
            "image": item.get("image", ""),
            "quantity": Decimal(str(new_qty)),
            "updated_at": utc_now_iso(),
        }
        _save_local_store()
        return True

    table = get_table(TABLE_CART)
    existing = table.get_item(Key={"user_email": email, "item_id": item["item_id"]}).get("Item")
    new_qty = (int(existing["quantity"]) if existing else 0) + quantity_delta
    table.put_item(
        Item={
            "user_email": email,
            "item_id": item["item_id"],
            "name": item["name"],
            "category": item["category"],
            "metal": item["metal"],
            "price": Decimal(str(item["price"])),
            "weight_grams": Decimal(str(item["weight_grams"])),
            "svg_type": item.get("svg_type", "kasu_mala"),
            "image": item.get("image", ""),
            "quantity": Decimal(str(new_qty)),
            "updated_at": utc_now_iso(),
        }
    )
    return True


def db_set_cart_quantity(email, item_id, quantity):
    """Set exact quantity in SriAnandha_Cart or remove if quantity <= 0."""
    email = email.strip().lower()
    if quantity <= 0:
        return db_remove_from_cart(email, item_id)
    if LOCAL_DEMO_MODE:
        user_cart = DEMO_STORE["cart"].get(email, {})
        if item_id in user_cart:
            user_cart[item_id]["quantity"] = Decimal(str(quantity))
            user_cart[item_id]["updated_at"] = utc_now_iso()
            _save_local_store()
        return True
    get_table(TABLE_CART).update_item(
        Key={"user_email": email, "item_id": item_id},
        UpdateExpression="SET quantity = :q, updated_at = :u",
        ExpressionAttributeValues={":q": Decimal(str(quantity)), ":u": utc_now_iso()},
    )
    return True


def db_remove_from_cart(email, item_id):
    """Remove an item from SriAnandha_Cart."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        DEMO_STORE["cart"].get(email, {}).pop(item_id, None)
        _save_local_store()
        return True
    get_table(TABLE_CART).delete_item(Key={"user_email": email, "item_id": item_id})
    return True


def db_clear_cart(email):
    """Remove all items from a user's cart after order placement."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        DEMO_STORE["cart"][email] = {}
        _save_local_store()
        return True
    items = db_get_cart(email)
    table = get_table(TABLE_CART)
    with table.batch_writer() as batch:
        for item in items:
            batch.delete_item(Key={"user_email": email, "item_id": item["item_id"]})
    return True


def db_save_quiz_result(email, score, total, passed, coupon_code):
    """Record a quiz attempt in SriAnandha_QuizResults."""
    email = email.strip().lower()
    attempt_id = f"QUIZ-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    record = {
        "user_email": email,
        "attempt_id": attempt_id,
        "score": Decimal(str(score)),
        "total": Decimal(str(total)),
        "passed": passed,
        "coupon_code": coupon_code or "",
        "attempted_at": utc_now_iso(),
    }
    if LOCAL_DEMO_MODE:
        DEMO_STORE["quiz"].setdefault(email, []).append(record)
        _save_local_store()
        return clean_dynamo_value(record)
    get_table(TABLE_QUIZ).put_item(Item=record)
    return clean_dynamo_value(record)


def ensure_quiz_bank_seeded():
    """Seed SriAnandha_QuizQuestions with the 32+ South Indian jewelry questions if empty."""
    if LOCAL_DEMO_MODE:
        return
    try:
        table = get_table(TABLE_QUIZ_QUESTIONS)
        scan_res = table.scan(Limit=1)
        if not scan_res.get("Items"):
            with table.batch_writer() as batch:
                for q in INITIAL_QUIZ_QUESTIONS:
                    batch.put_item(Item=q)
            logger.info("Seeded %d quiz questions into %s.", len(INITIAL_QUIZ_QUESTIONS), TABLE_QUIZ_QUESTIONS)
    except (BotoCoreError, ClientError) as exc:
        logger.warning("Could not auto-seed %s (verify table exists & IAM permissions): %s", TABLE_QUIZ_QUESTIONS, exc)


def db_get_all_quiz_questions():
    """Fetch all valid 4-option questions from SriAnandha_QuizQuestions (minimum 30 questions)."""
    items = None
    if LOCAL_DEMO_MODE:
        items = clean_dynamo_value(list(DEMO_STORE["quiz_questions"].values()))
    else:
        try:
            table = get_table(TABLE_QUIZ_QUESTIONS)
            resp = table.scan()
            raw_items = resp.get("Items", [])
            while "LastEvaluatedKey" in resp:
                resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
                raw_items.extend(resp.get("Items", []))
            if not raw_items:
                ensure_quiz_bank_seeded()
                resp = table.scan()
                raw_items = resp.get("Items", [])
            if raw_items:
                items = clean_dynamo_value(raw_items)
        except (BotoCoreError, ClientError) as exc:
            logger.error("DynamoDB scan error on %s: %s", TABLE_QUIZ_QUESTIONS, exc)

    if not items:
        items = [dict(q) for q in INITIAL_QUIZ_QUESTIONS]

    valid_items = [
        q for q in items
        if q.get("question_id")
        and q.get("question")
        and isinstance(q.get("options"), list)
        and len(q["options"]) == 4
        and q.get("correct_answer") in q["options"]
    ]
    return sorted(valid_items, key=lambda x: x["question_id"])


def db_create_quiz_attempt(attempt_record):
    """Store a newly initialized quiz attempt in SriAnandha_QuizAttempts."""
    record = dict(attempt_record)
    record["user_email"] = record["user_email"].strip().lower()
    if LOCAL_DEMO_MODE:
        DEMO_STORE["quiz_attempts"][record["attempt_id"]] = record
        _save_local_store()
        return True
    get_table(TABLE_QUIZ_ATTEMPTS).put_item(
        Item=record,
        ConditionExpression="attribute_not_exists(attempt_id)",
    )
    return True


def db_get_quiz_attempt(attempt_id):
    """Fetch a quiz attempt by its Partition Key (attempt_id)."""
    if LOCAL_DEMO_MODE:
        attempt = DEMO_STORE["quiz_attempts"].get(attempt_id)
        return clean_dynamo_value(attempt) if attempt else None
    try:
        resp = get_table(TABLE_QUIZ_ATTEMPTS).get_item(Key={"attempt_id": attempt_id})
        item = resp.get("Item")
        return clean_dynamo_value(item) if item else None
    except (BotoCoreError, ClientError) as exc:
        logger.error("DynamoDB get_item error on %s: %s", TABLE_QUIZ_ATTEMPTS, exc)
        return None


def db_submit_quiz_attempt_atomic(attempt_id, user_email, answers, score, percentage, passed, status, coupon_code):
    """Atomically finalize an IN_PROGRESS quiz attempt to prevent duplicate submissions."""
    user_email = user_email.strip().lower()
    submitted_at = utc_iso_seconds()
    if LOCAL_DEMO_MODE:
        attempt = DEMO_STORE["quiz_attempts"].get(attempt_id)
        if not attempt or attempt["user_email"] != user_email or attempt["status"] != "IN_PROGRESS":
            return False
        attempt["answers"] = dict(answers)
        attempt["score"] = Decimal(str(score))
        attempt["percentage"] = Decimal(str(percentage))
        attempt["passed"] = passed
        attempt["status"] = status
        attempt["coupon_code"] = coupon_code or ""
        attempt["submitted_at"] = submitted_at
        _save_local_store()
        return True
    try:
        get_table(TABLE_QUIZ_ATTEMPTS).update_item(
            Key={"attempt_id": attempt_id},
            UpdateExpression=(
                "SET answers = :ans, score = :sc, percentage = :pct, passed = :ps, "
                "#st = :new_st, coupon_code = :cc, submitted_at = :sa"
            ),
            ConditionExpression="attribute_exists(attempt_id) AND user_email = :ue AND #st = :in_prog",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":ans": answers,
                ":sc": Decimal(str(score)),
                ":pct": Decimal(str(percentage)),
                ":ps": passed,
                ":new_st": status,
                ":cc": coupon_code or "",
                ":sa": submitted_at,
                ":ue": user_email,
                ":in_prog": "IN_PROGRESS",
            },
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        raise


def db_get_user_quiz_attempts(email):
    """Fetch all quiz attempts for a user from SriAnandha_QuizAttempts sorted newest first."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        attempts = [
            a for a in DEMO_STORE["quiz_attempts"].values() if a.get("user_email") == email
        ]
        return sorted(clean_dynamo_value(attempts), key=lambda x: x.get("created_at", ""), reverse=True)
    try:
        table = get_table(TABLE_QUIZ_ATTEMPTS)
        resp = table.scan(FilterExpression=Attr("user_email").eq(email))
        items = resp.get("Items", [])
        while "LastEvaluatedKey" in resp:
            resp = table.scan(
                FilterExpression=Attr("user_email").eq(email),
                ExclusiveStartKey=resp["LastEvaluatedKey"],
            )
            items.extend(resp.get("Items", []))
        return sorted(clean_dynamo_value(items), key=lambda x: x.get("created_at", ""), reverse=True)
    except (BotoCoreError, ClientError) as exc:
        logger.error("DynamoDB scan error on %s: %s", TABLE_QUIZ_ATTEMPTS, exc)
        return []


def db_create_coupon_atomic(coupon_record):
    """Persist a newly awarded coupon in SriAnandha_Coupons ensuring uniqueness."""
    if LOCAL_DEMO_MODE:
        code = coupon_record["coupon_code"]
        if code in DEMO_STORE["coupons"]:
            return False
        DEMO_STORE["coupons"][code] = dict(coupon_record)
        _save_local_store()
        return True
    try:
        get_table(TABLE_COUPONS).put_item(
            Item=coupon_record,
            ConditionExpression="attribute_not_exists(coupon_code)",
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        raise


def db_get_coupon(coupon_code):
    """Fetch a coupon from SriAnandha_Coupons by Partition Key (coupon_code)."""
    code = (coupon_code or "").strip().upper()
    if not code:
        return None
    if LOCAL_DEMO_MODE:
        coupon = DEMO_STORE["coupons"].get(code)
        return clean_dynamo_value(coupon) if coupon else None
    try:
        resp = get_table(TABLE_COUPONS).get_item(Key={"coupon_code": code})
        item = resp.get("Item")
        return clean_dynamo_value(item) if item else None
    except (BotoCoreError, ClientError) as exc:
        logger.error("DynamoDB get_item error on %s: %s", TABLE_COUPONS, exc)
        return None


def db_get_user_coupons(email):
    """Return all coupons belonging exclusively to the authenticated user."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        coupons = [
            dict(c) for c in DEMO_STORE["coupons"].values() if c.get("user_email") == email
        ]
        items = clean_dynamo_value(coupons)
    else:
        try:
            table = get_table(TABLE_COUPONS)
            resp = table.scan(FilterExpression=Attr("user_email").eq(email))
            raw = resp.get("Items", [])
            while "LastEvaluatedKey" in resp:
                resp = table.scan(
                    FilterExpression=Attr("user_email").eq(email),
                    ExclusiveStartKey=resp["LastEvaluatedKey"],
                )
                raw.extend(resp.get("Items", []))
            items = clean_dynamo_value(raw)
        except (BotoCoreError, ClientError) as exc:
            logger.error("DynamoDB scan error on %s: %s", TABLE_COUPONS, exc)
            items = []

    for c in items:
        if c.get("status") == "ACTIVE" and is_timestamp_expired(c.get("expires_at", "")):
            c["effective_status"] = "EXPIRED"
        else:
            c["effective_status"] = c.get("status", "ACTIVE")
    return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)


def validate_user_coupon(coupon_code, user_email):
    """Strictly validate coupon existence, user ownership, status, and expiry on the server."""
    code = (coupon_code or "").strip().upper()
    user_email = user_email.strip().lower()
    if not code:
        return None, "Please enter a coupon code."

    coupon = db_get_coupon(code)
    if not coupon:
        return None, f"Coupon '{code}' was not found."
    if coupon.get("user_email", "").strip().lower() != user_email:
        return None, "This coupon does not belong to your account."
    if coupon.get("status") != "ACTIVE":
        return None, f"Coupon '{code}' has already been {coupon.get('status', 'used').lower()}."
    if is_timestamp_expired(coupon.get("expires_at", "")):
        return None, f"Coupon '{code}' has expired."
    return coupon, None


def db_redeem_coupon_atomic(coupon_code, user_email, order_id):
    """Atomically mark an ACTIVE coupon as REDEEMED to prevent double redemption."""
    code = (coupon_code or "").strip().upper()
    user_email = user_email.strip().lower()
    redeemed_at = utc_iso_seconds()
    if LOCAL_DEMO_MODE:
        coupon = DEMO_STORE["coupons"].get(code)
        if not coupon or coupon.get("user_email") != user_email or coupon.get("status") != "ACTIVE":
            return False
        if is_timestamp_expired(coupon.get("expires_at", "")):
            return False
        coupon["status"] = "REDEEMED"
        coupon["redeemed_at"] = redeemed_at
        coupon["redeemed_order_id"] = order_id
        _save_local_store()
        return True
    try:
        get_table(TABLE_COUPONS).update_item(
            Key={"coupon_code": code},
            UpdateExpression="SET #st = :redeemed, redeemed_at = :ra, redeemed_order_id = :oid",
            ConditionExpression="attribute_exists(coupon_code) AND user_email = :ue AND #st = :active",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":redeemed": "REDEEMED",
                ":ra": redeemed_at,
                ":oid": order_id,
                ":ue": user_email,
                ":active": "ACTIVE",
            },
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        raise


def db_create_order(order_data):
    """Save a completed order in SriAnandha_Orders."""
    if LOCAL_DEMO_MODE:
        DEMO_STORE["orders"].setdefault(order_data["user_email"], []).append(order_data)
        _save_local_store()
        return True
    get_table(TABLE_ORDERS).put_item(Item=order_data)
    return True


def db_get_orders(email):
    """Fetch all orders placed by a user from SriAnandha_Orders."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        orders = DEMO_STORE["orders"].get(email, [])
        return sorted(clean_dynamo_value(orders), key=lambda x: x["created_at"], reverse=True)
    resp = get_table(TABLE_ORDERS).query(KeyConditionExpression=Key("user_email").eq(email))
    orders = clean_dynamo_value(resp.get("Items", []))
    return sorted(orders, key=lambda x: x.get("created_at", ""), reverse=True)


def db_get_order_by_id(email, order_id):
    """Fetch a specific order for the logged-in user."""
    email = email.strip().lower()
    if LOCAL_DEMO_MODE:
        for order in DEMO_STORE["orders"].get(email, []):
            if order["order_id"] == order_id:
                return clean_dynamo_value(order)
        return None
    resp = get_table(TABLE_ORDERS).get_item(Key={"user_email": email, "order_id": order_id})
    item = resp.get("Item")
    return clean_dynamo_value(item) if item else None


# ---------------------------------------------------------------------------
# Auth Decorators & Context Processor
# ---------------------------------------------------------------------------
def login_required(view_func):
    """Protect authenticated routes; show friendly login/register prompt to guests."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_email"):
            if session.get("is_guest"):
                flash(
                    "You are currently exploring in Guest Mode. Please register or log in to access personal account features like Profile, Wishlist, Shopping Cart, and saved Coupons.",
                    "warning",
                )
            else:
                flash("Please log in or register to access your Sri Anandha Jewelers account.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapped


def ensure_guest_session():
    """Ensure a clean isolated Guest Mode session exists when a visitor enters as Guest."""
    if not session.get("user_email"):
        session["is_guest"] = True
        if not session.get("guest_id"):
            session["guest_id"] = f"guest-{uuid.uuid4().hex[:8]}"
        else:
            session["guest_id"] = session["guest_id"].strip().lower()
    return session.get("guest_id", "")


def get_quiz_identity():
    """Return (actor_email_or_id, actor_user_id, is_guest_actor) for quiz routes."""
    email = session.get("user_email")
    if email:
        user = db_get_user(email)
        if user:
            return email, user["user_id"], False
        session.pop("user_email", None)
    guest_id = ensure_guest_session()
    return guest_id, guest_id, True


@app.context_processor
def inject_global_context():
    """Inject current user, guest mode state, wishlist count, and cart count into all templates."""
    email = session.get("user_email")
    current_user = None
    wishlist_count = 0
    cart_count = 0
    if email:
        try:
            current_user = db_get_user(email)
            wishlist_count = len(db_get_wishlist(email))
            cart_items = db_get_cart(email)
            cart_count = sum(int(i.get("quantity", 1)) for i in cart_items)
        except Exception as exc:
            logger.debug("Context load error: %s", exc)
    is_guest = bool(session.get("is_guest") and not current_user)
    return {
        "current_user": current_user,
        "is_guest": is_guest,
        "guest_id": session.get("guest_id", "") if is_guest else "",
        "wishlist_count": wishlist_count,
        "cart_count": cart_count,
        "local_demo_mode": LOCAL_DEMO_MODE,
        "aws_region": AWS_REGION,
    }


# ---------------------------------------------------------------------------
# Routes: Welcome Gateway, Guest Mode, Home & Virtual Exhibition
# ---------------------------------------------------------------------------
def _home_context():
    """Build curated showcase sections for the homepage from the live catalog."""
    catalog = db_get_all_jewelry()
    featured = [item for item in catalog if item.get("featured")]
    trending = [item for item in catalog if item.get("is_trending")][:6]
    bestsellers = [item for item in catalog if item.get("is_bestseller")][:6]
    new_arrivals = [item for item in catalog if item.get("is_new")][:6]
    bridal_showcase = [
        item for item in catalog if item["category"] in ("Bridal Collection", "Haram & Mala")
    ][:4]
    temple_pieces = [
        item for item in catalog
        if "temple" in item["name"].lower()
        or "temple" in item["metal"].lower()
        or item["category"] in ("Waist & Arm Ornaments", "Bridal Headpieces")
    ][:4]
    categories = sorted(list({item["category"] for item in catalog}))
    return {
        "featured": featured,
        "categories": categories,
        "total_pieces": len(catalog),
        "trending": trending,
        "bestsellers": bestsellers,
        "new_arrivals": new_arrivals,
        "bridal_showcase": bridal_showcase,
        "temple_pieces": temple_pieces,
    }


@app.route("/")
def index():
    """Show Welcome/Auth Gateway with curated demo showcase & quiz CTA, or full Home once authenticated/Guest."""
    if not session.get("user_email") and not session.get("is_guest"):
        catalog = db_get_all_jewelry()
        showcase = [item for item in catalog if item.get("featured")][:6] or catalog[:6]
        bank = db_get_all_quiz_questions()
        return render_template(
            "welcome.html",
            showcase=showcase,
            total_pieces=len(catalog),
            bank_size=len(bank),
        )
    return render_template("index.html", **_home_context())


@app.route("/home")
def home():
    """Exhibition Home page (redirects unauthenticated first-time visitors to Welcome)."""
    if not session.get("user_email") and not session.get("is_guest"):
        return redirect(url_for("index"))
    return render_template("index.html", **_home_context())


@app.route("/newsletter", methods=["POST"])
def newsletter_subscribe():
    """Handle exhibition preview newsletter subscription requests cleanly."""
    email = request.form.get("newsletter_email", "").strip().lower()
    if not email or "@" not in email:
        flash("Please enter a valid email address to receive exhibition updates.", "error")
    else:
        flash(f"Thank you — {email} has been noted for our next exhibition preview.", "success")
    return redirect(request.referrer or url_for("home"))


@app.route("/guest", methods=["GET", "POST"])
def continue_as_guest():
    """Activate Guest Mode and redirect visitor to the Dashboard."""
    session.clear()
    session["is_guest"] = True
    session["guest_id"] = f"guest-{uuid.uuid4().hex[:8]}"
    flash("Welcome! You are browsing in Guest Mode. Explore our collections and try the Jewelry Quiz!", "info")
    return redirect(url_for("dashboard"))


@app.route("/exhibition")
def exhibition():
    """Browse the full South Indian wedding jewelry exhibition with category, price, & search filters."""
    catalog = db_get_all_jewelry()
    categories = ["All"] + sorted(list({item["category"] for item in catalog}))
    selected_category = request.args.get("category", "All")
    search_query = request.args.get("q", "").strip().lower()
    sort_by = request.args.get("sort", "featured")
    max_price_raw = request.args.get("max_price", "").strip()
    min_price_raw = request.args.get("min_price", "").strip()

    filtered = catalog
    if selected_category and selected_category != "All":
        filtered = [item for item in filtered if item["category"] == selected_category]
    if search_query:
        filtered = [
            item
            for item in filtered
            if search_query in item["name"].lower()
            or search_query in item["category"].lower()
            or search_query in item["metal"].lower()
            or search_query in item["heritage_story"].lower()
            or search_query in item["craftsmanship"].lower()
        ]
    try:
        if min_price_raw:
            min_p = float(min_price_raw)
            filtered = [item for item in filtered if float(item["price"]) >= min_p]
    except ValueError:
        min_price_raw = ""
    try:
        if max_price_raw:
            max_p = float(max_price_raw)
            filtered = [item for item in filtered if float(item["price"]) <= max_p]
    except ValueError:
        max_price_raw = ""

    if sort_by == "price_asc":
        filtered = sorted(filtered, key=lambda x: x["price"])
    elif sort_by == "price_desc":
        filtered = sorted(filtered, key=lambda x: x["price"], reverse=True)
    elif sort_by == "weight_desc":
        filtered = sorted(filtered, key=lambda x: x["weight_grams"], reverse=True)
    elif sort_by == "new_arrivals":
        filtered = sorted(filtered, key=lambda x: (not x.get("is_new", False), x["item_id"]))
    else:
        filtered = sorted(filtered, key=lambda x: (not x.get("featured", False), x["item_id"]))

    wishlist_ids = set()
    if session.get("user_email"):
        wishlist_ids = {w["item_id"] for w in db_get_wishlist(session["user_email"])}

    return render_template(
        "exhibition.html",
        items=filtered,
        categories=categories,
        selected_category=selected_category,
        search_query=request.args.get("q", ""),
        sort_by=sort_by,
        min_price=min_price_raw,
        max_price=max_price_raw,
        wishlist_ids=wishlist_ids,
    )


@app.route("/jewelry/<item_id>")
def jewelry_detail(item_id):
    """Detailed exhibition showcase page for a single heirloom jewelry piece."""
    item = db_get_jewelry_by_id(item_id)
    if not item:
        flash("That exhibition piece could not be found.", "error")
        return redirect(url_for("exhibition"))
    related = [
        piece
        for piece in db_get_all_jewelry()
        if piece["category"] == item["category"] and piece["item_id"] != item_id
    ][:3]
    in_wishlist = False
    if session.get("user_email"):
        in_wishlist = any(w["item_id"] == item_id for w in db_get_wishlist(session["user_email"]))
    return render_template("jewelry_detail.html", item=item, related=related, in_wishlist=in_wishlist)


# ---------------------------------------------------------------------------
# Routes: Authentication (Register, Login, Logout)
# ---------------------------------------------------------------------------
def _claim_pending_guest_coupon(email, user_id):
    """If a Guest user passed the Heritage Quiz before registering/logging in, save that coupon to their account."""
    pending = session.pop("pending_guest_coupon", None)
    if not pending or not isinstance(pending, dict):
        return None
    code = (pending.get("coupon_code") or "").strip().upper()
    expires_at = pending.get("expires_at") or utc_future_iso(COUPON_EXPIRY_DAYS)
    if not code or is_timestamp_expired(expires_at):
        return None
    coupon_record = {
        "coupon_code": code,
        "user_id": user_id,
        "user_email": email,
        "attempt_id": pending.get("attempt_id", "GUEST-TRANSFER"),
        "discount_percentage": Decimal(str(COUPON_DISCOUNT_PERCENT)),
        "status": "ACTIVE",
        "created_at": utc_iso_seconds(),
        "expires_at": expires_at,
        "redeemed_at": "",
        "redeemed_order_id": "",
    }
    try:
        if db_create_coupon_atomic(coupon_record):
            db_update_user_coupon(email, code, int(pending.get("score", QUIZ_PASS_SCORE)), expires_at=expires_at)
            return code
    except (BotoCoreError, ClientError) as exc:
        logger.warning("Could not claim pending guest coupon %s: %s", code, exc)
    return None


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new customer account in SriAnandha_Users."""
    if session.get("user_email"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([full_name, email, phone, password]):
            flash("Please complete all required fields.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("register.html")

        if db_get_user(email):
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for("login"))

        new_user = {
            "email": email,
            "user_id": f"USR-{uuid.uuid4().hex[:8].upper()}",
            "role": "customer",
            "full_name": full_name,
            "phone": phone,
            "address": address,
            "password_hash": generate_password_hash(password),
            "quiz_passed": False,
            "quiz_score": Decimal("0"),
            "coupon_code": "",
            "coupon_discount": Decimal("0"),
            "coupon_used": False,
            "created_at": utc_now_iso(),
        }
        try:
            db_create_user(new_user)
            publish_sns_notification(
                "Sri Anandha Jewelers: New Patron Registered",
                f"Welcome {full_name} ({email}) to the Sri Anandha Virtual Bridal Exhibition.",
            )
            session.pop("is_guest", None)
            session.pop("guest_id", None)
            session.permanent = True
            session["user_email"] = email
            claimed = _claim_pending_guest_coupon(email, new_user["user_id"])
            if claimed:
                flash(
                    f"Vanakkam {full_name}! Account created and your earned 10% Quiz Coupon ({claimed}) has been saved.",
                    "success",
                )
            else:
                flash(f"Vanakkam {full_name}! Your account has been created.", "success")
            return redirect(url_for("dashboard"))
        except (BotoCoreError, ClientError) as exc:
            logger.error("Registration failed: %s", exc)
            flash("Unable to register right now. Verify DynamoDB table configuration.", "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing customer using SriAnandha_Users."""
    if session.get("user_email"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db_get_user(email)

        if user and check_password_hash(user["password_hash"], password):
            session.pop("is_guest", None)
            session.pop("guest_id", None)
            session.permanent = True
            session["user_email"] = email
            claimed = _claim_pending_guest_coupon(email, user.get("user_id", email))
            if claimed:
                flash(
                    f"Welcome back, {user['full_name']}! Your 10% Quiz Coupon ({claimed}) has been saved to your account.",
                    "success",
                )
            else:
                flash(f"Welcome back, {user['full_name']}!", "success")
            next_url = request.args.get("next") or url_for("dashboard")
            return redirect(next_url)

        flash("Invalid email address or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Log out the current user."""
    session.clear()
    flash("You have been logged out safely.", "success")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Routes: Wishlist & Move to Cart
# ---------------------------------------------------------------------------
@app.route("/wishlist")
@login_required
def wishlist():
    """Display the user's saved bridal jewelry wishlist."""
    items = db_get_wishlist(session["user_email"])
    return render_template("wishlist.html", items=items)


@app.route("/wishlist/add/<item_id>", methods=["POST"])
@login_required
def add_to_wishlist(item_id):
    """Save an exhibition piece to the user's wishlist."""
    item = db_get_jewelry_by_id(item_id)
    if not item:
        flash("Jewelry piece not found.", "error")
        return redirect(url_for("exhibition"))
    db_add_to_wishlist(session["user_email"], item)
    flash(f"Saved '{item['name']}' to your Wishlist.", "success")
    return redirect(request.referrer or url_for("wishlist"))


@app.route("/wishlist/move-to-cart/<item_id>", methods=["POST"])
@login_required
def move_wishlist_to_cart(item_id):
    """Move a saved piece from Wishlist directly into the Shopping Cart."""
    item = db_get_jewelry_by_id(item_id)
    if item:
        db_add_to_cart(session["user_email"], item, quantity_delta=1)
        db_remove_from_wishlist(session["user_email"], item_id)
        flash(f"Moved '{item['name']}' from Wishlist to your Shopping Cart.", "success")
    else:
        flash("Unable to locate that jewelry piece.", "error")
    return redirect(url_for("cart"))


@app.route("/wishlist/remove/<item_id>", methods=["POST"])
@login_required
def remove_from_wishlist(item_id):
    """Remove an item from the user's wishlist."""
    db_remove_from_wishlist(session["user_email"], item_id)
    flash("Removed item from your Wishlist.", "success")
    return redirect(url_for("wishlist"))


# ---------------------------------------------------------------------------
# Routes: Shopping Cart
# ---------------------------------------------------------------------------
@app.route("/cart")
@login_required
def cart():
    """View Shopping Cart items, totals, and coupon eligibility."""
    email = session["user_email"]
    items = db_get_cart(email)
    subtotal = sum(float(i["price"]) * int(i.get("quantity", 1)) for i in items)
    user_coupons = db_get_user_coupons(email)
    active_coupons = [c for c in user_coupons if c.get("effective_status") == "ACTIVE"]
    eligible_coupon = active_coupons[0]["coupon_code"] if active_coupons else None
    return render_template(
        "cart.html",
        items=items,
        subtotal=subtotal,
        eligible_coupon=eligible_coupon,
        active_coupons=active_coupons,
    )


@app.route("/cart/add/<item_id>", methods=["POST"])
@login_required
def add_to_cart(item_id):
    """Add an item to the Shopping Cart with optional quantity."""
    item = db_get_jewelry_by_id(item_id)
    if not item:
        flash("Jewelry piece not found.", "error")
        return redirect(url_for("exhibition"))
    try:
        qty = max(1, min(10, int(request.form.get("quantity", 1))))
    except (TypeError, ValueError):
        qty = 1
    db_add_to_cart(session["user_email"], item, quantity_delta=qty)
    flash(f"Added {qty} x '{item['name']}' to your Shopping Cart.", "success")
    return redirect(request.referrer or url_for("cart"))


@app.route("/cart/update/<item_id>", methods=["POST"])
@login_required
def update_cart(item_id):
    """Update item quantity in the Shopping Cart."""
    try:
        quantity = int(request.form.get("quantity", 1))
    except ValueError:
        quantity = 1
    db_set_cart_quantity(session["user_email"], item_id, quantity)
    flash("Shopping Cart updated.", "success")
    return redirect(url_for("cart"))


@app.route("/cart/remove/<item_id>", methods=["POST"])
@login_required
def remove_from_cart(item_id):
    """Remove an item from the Shopping Cart."""
    db_remove_from_cart(session["user_email"], item_id)
    flash("Item removed from your Shopping Cart.", "success")
    return redirect(url_for("cart"))


# ---------------------------------------------------------------------------
# Routes: South Indian Traditional Jewelry Quiz (30+ Bank, 10 Random, 8/10 Pass)
# ---------------------------------------------------------------------------
@app.route("/quiz")
def quiz():
    """Quiz landing hub accessible to both registered users and guest visitors."""
    actor_id, _, is_guest_actor = get_quiz_identity()
    user = None if is_guest_actor else db_get_user(actor_id)
    bank = db_get_all_quiz_questions()
    attempts = db_get_user_quiz_attempts(actor_id)
    coupons = [] if is_guest_actor else db_get_user_coupons(actor_id)
    active_coupons = [c for c in coupons if c.get("effective_status") == "ACTIVE"]
    return render_template(
        "quiz.html",
        attempt=None,
        questions=[],
        bank_size=len(bank),
        select_count=QUIZ_SELECT_COUNT,
        pass_score=QUIZ_PASS_SCORE,
        user=user,
        is_guest_actor=is_guest_actor,
        attempts=attempts,
        active_coupons=active_coupons,
    )


@app.route("/quiz/start", methods=["POST"])
def quiz_start():
    """Randomly sample 10 unique questions from the 30+ bank for either registered or guest users."""
    actor_id, actor_user_id, is_guest_actor = get_quiz_identity()

    bank = db_get_all_quiz_questions()
    if len(bank) < QUIZ_SELECT_COUNT:
        flash("Quiz question bank is temporarily unavailable.", "error")
        return redirect(url_for("quiz"))

    selected = SECURE_RNG.sample(bank, QUIZ_SELECT_COUNT)
    question_ids = [q["question_id"] for q in selected]
    shuffled_options = {
        q["question_id"]: SECURE_RNG.sample(list(q["options"]), len(q["options"]))
        for q in selected
    }

    attempt_id = f"ATT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    attempt_record = {
        "attempt_id": attempt_id,
        "user_id": actor_user_id,
        "user_email": actor_id,
        "is_guest": is_guest_actor,
        "question_ids": question_ids,
        "shuffled_options": shuffled_options,
        "answers": {},
        "score": Decimal("0"),
        "total": Decimal(str(QUIZ_SELECT_COUNT)),
        "percentage": Decimal("0"),
        "passed": False,
        "status": "IN_PROGRESS",
        "coupon_code": "",
        "created_at": utc_iso_seconds(),
        "submitted_at": "",
    }

    try:
        db_create_quiz_attempt(attempt_record)
    except (BotoCoreError, ClientError) as exc:
        err_code = getattr(exc, "response", {}).get("Error", {}).get("Code", type(exc).__name__)
        logger.error("Failed to create quiz attempt (%s): %s", err_code, exc)
        flash(f"Unable to initialize quiz attempt ({err_code}). Please check AWS DynamoDB table '{TABLE_QUIZ_ATTEMPTS}' or run in local demo mode.", "error")
        return redirect(url_for("quiz"))

    return redirect(url_for("quiz_attempt", attempt_id=attempt_id))


@app.route("/quiz/attempt/<attempt_id>")
def quiz_attempt(attempt_id):
    """Display the single-question-at-a-time quiz interface without exposing correct answers."""
    actor_id, _, is_guest_actor = get_quiz_identity()
    attempt = db_get_quiz_attempt(attempt_id)
    if not attempt:
        flash("Quiz attempt not found.", "error")
        return redirect(url_for("quiz"))
    if attempt.get("user_email") != actor_id:
        flash("Unauthorized access to another patron's quiz attempt.", "error")
        return redirect(url_for("quiz")), 403
    if attempt.get("status") != "IN_PROGRESS":
        return redirect(url_for("quiz_result", attempt_id=attempt_id))

    bank_map = {q["question_id"]: q for q in db_get_all_quiz_questions()}
    display_questions = []
    for qid in attempt.get("question_ids", []):
        q = bank_map.get(qid)
        if not q:
            continue
        # Only pass safe display fields — NEVER expose correct_answer or explanation
        display_questions.append(
            {
                "question_id": qid,
                "category": q.get("category", "South Indian Heritage"),
                "question": q["question"],
                "options": attempt.get("shuffled_options", {}).get(qid, q["options"]),
            }
        )

    return render_template(
        "quiz.html",
        attempt=attempt,
        questions=display_questions,
        bank_size=len(bank_map),
        select_count=len(display_questions),
        pass_score=QUIZ_PASS_SCORE,
        user=None if is_guest_actor else db_get_user(actor_id),
        is_guest_actor=is_guest_actor,
        attempts=[],
        active_coupons=[],
    )


@app.route("/quiz/submit", methods=["POST"])
def quiz_submit():
    """Validate and score a quiz attempt on the server; award 10% coupon to registered winners."""
    actor_id, actor_user_id, is_guest_actor = get_quiz_identity()
    user = None if is_guest_actor else db_get_user(actor_id)
    attempt_id = request.form.get("attempt_id", "").strip()
    attempt = db_get_quiz_attempt(attempt_id)

    if not attempt:
        flash("Invalid quiz attempt ID.", "error")
        return redirect(url_for("quiz"))
    if attempt.get("user_email") != actor_id:
        flash("Unauthorized quiz submission attempt.", "error")
        return redirect(url_for("quiz")), 403
    if attempt.get("status") != "IN_PROGRESS":
        flash("This quiz attempt has already been submitted.", "info")
        return redirect(url_for("quiz_result", attempt_id=attempt_id))

    question_ids = attempt.get("question_ids", [])
    shuffled_options = attempt.get("shuffled_options", {})
    bank_map = {q["question_id"]: q for q in db_get_all_quiz_questions()}

    submitted_answers = {}
    score = 0
    for qid in question_ids:
        chosen = request.form.get(f"ans_{qid}", "").strip()
        allowed_opts = shuffled_options.get(qid, [])
        if chosen and chosen not in allowed_opts:
            chosen = ""
        submitted_answers[qid] = chosen
        q = bank_map.get(qid)
        if q and chosen and chosen == q["correct_answer"]:
            score += 1

    total = len(question_ids) or QUIZ_SELECT_COUNT
    percentage = int(round((score / total) * 100))
    passed = score >= QUIZ_PASS_SCORE
    new_status = "PASSED" if passed else "FAILED"

    coupon_code = ""
    expires_at = ""
    if passed:
        coupon_code = f"SAJ10-{uuid.uuid4().hex[:6].upper()}"
        expires_at = utc_future_iso(COUPON_EXPIRY_DAYS)

    # Atomically finalize the attempt BEFORE creating coupon so duplicate POSTs cannot mint extra coupons
    try:
        updated = db_submit_quiz_attempt_atomic(
            attempt_id=attempt_id,
            user_email=actor_id,
            answers=submitted_answers,
            score=score,
            percentage=percentage,
            passed=passed,
            status=new_status,
            coupon_code=coupon_code,
        )
    except (BotoCoreError, ClientError) as exc:
        logger.error("Failed to submit quiz attempt %s: %s", attempt_id, exc)
        flash("Unable to record your quiz submission. Please try again.", "error")
        return redirect(url_for("quiz_attempt", attempt_id=attempt_id))

    if not updated:
        flash("This quiz attempt has already been submitted.", "info")
        return redirect(url_for("quiz_result", attempt_id=attempt_id))

    if passed and not is_guest_actor:
        coupon_record = {
            "coupon_code": coupon_code,
            "user_id": actor_user_id,
            "user_email": actor_id,
            "attempt_id": attempt_id,
            "discount_percentage": Decimal(str(COUPON_DISCOUNT_PERCENT)),
            "status": "ACTIVE",
            "created_at": utc_iso_seconds(),
            "expires_at": expires_at,
            "redeemed_at": "",
            "redeemed_order_id": "",
        }
        created = db_create_coupon_atomic(coupon_record)
        if not created:
            coupon_code = f"SAJ10-{uuid.uuid4().hex[:6].upper()}"
            coupon_record["coupon_code"] = coupon_code
            db_create_coupon_atomic(coupon_record)

        db_update_user_coupon(actor_id, coupon_code, score, expires_at=expires_at)
        publish_sns_notification(
            "Sri Anandha Jewelers: Quiz Passed - 10% Coupon Issued",
            f"Patron {user['full_name']} ({actor_id}) scored {score}/{total} ({percentage}%) and unlocked coupon {coupon_code} (10% OFF).",
        )
        flash(f"Congratulations! You scored {score}/{total} and earned 10% OFF ({coupon_code}).", "success")
    elif passed and is_guest_actor:
        session["pending_guest_coupon"] = {
            "coupon_code": coupon_code,
            "attempt_id": attempt_id,
            "score": score,
            "expires_at": expires_at,
        }
        flash(
            f"Congratulations! You scored {score}/{total} ({percentage}%) and earned coupon {coupon_code}. Register or log in to save it to your account!",
            "success",
        )
    else:
        flash(f"You scored {score}/{total} ({percentage}%). Score {QUIZ_PASS_SCORE}/{total} to pass!", "warning")

    if not is_guest_actor:
        db_save_quiz_result(actor_id, score, total, passed, coupon_code)
    return redirect(url_for("quiz_result", attempt_id=attempt_id))


@app.route("/quiz/result/<attempt_id>")
def quiz_result(attempt_id):
    """Display the scored quiz result, awarded coupon (if registered & passed), or explanations."""
    actor_id, _, is_guest_actor = get_quiz_identity()
    attempt = db_get_quiz_attempt(attempt_id)
    if not attempt:
        flash("Quiz result not found.", "error")
        return redirect(url_for("quiz"))
    if attempt.get("user_email") != actor_id:
        flash("Unauthorized access to another patron's quiz result.", "error")
        return redirect(url_for("quiz")), 403
    if attempt.get("status") == "IN_PROGRESS":
        return redirect(url_for("quiz_attempt", attempt_id=attempt_id))

    bank_map = {q["question_id"]: q for q in db_get_all_quiz_questions()}
    answers = attempt.get("answers", {})
    breakdown = []
    for qid in attempt.get("question_ids", []):
        q = bank_map.get(qid)
        if not q:
            continue
        user_ans = answers.get(qid, "")
        breakdown.append(
            {
                "question_id": qid,
                "category": q.get("category", "South Indian Heritage"),
                "question": q["question"],
                "user_answer": user_ans or "No answer selected",
                "correct_answer": q["correct_answer"],
                "is_correct": bool(user_ans and user_ans == q["correct_answer"]),
                "explanation": q.get("explanation", ""),
            }
        )

    coupon = None
    if attempt.get("coupon_code"):
        if not is_guest_actor:
            coupon = db_get_coupon(attempt.get("coupon_code"))
            if coupon and coupon.get("user_email") != actor_id:
                coupon = None
        elif attempt.get("passed"):
            pending = session.get("pending_guest_coupon") or {}
            coupon = {
                "coupon_code": attempt.get("coupon_code"),
                "discount_percentage": COUPON_DISCOUNT_PERCENT,
                "expires_at": pending.get("expires_at") or utc_future_iso(COUPON_EXPIRY_DAYS),
                "status": "GUEST_PREVIEW",
            }

    return render_template(
        "quiz_result.html",
        attempt=attempt,
        breakdown=breakdown,
        coupon=coupon,
        pass_score=QUIZ_PASS_SCORE,
        is_guest_actor=is_guest_actor,
    )


@app.route("/my-coupons")
@login_required
def my_coupons():
    """Display all 10% quiz coupons earned by the authenticated patron."""
    email = session["user_email"]
    user = db_get_user(email)
    coupons = db_get_user_coupons(email)
    attempts = db_get_user_quiz_attempts(email)
    return render_template(
        "my_coupons.html",
        user=user,
        coupons=coupons,
        attempts=attempts,
    )


# ---------------------------------------------------------------------------
# Routes: Checkout & Order Confirmation
# ---------------------------------------------------------------------------
@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    """Review cart, validate & redeem earned 10% quiz coupon, and place order into SriAnandha_Orders."""
    email = session["user_email"]
    items = db_get_cart(email)
    if not items:
        flash("Your Shopping Cart is empty. Add an exhibition piece before checking out.", "warning")
        return redirect(url_for("exhibition"))

    user = db_get_user(email)
    subtotal = sum(float(i["price"]) * int(i.get("quantity", 1)) for i in items)
    user_coupons = db_get_user_coupons(email)
    active_coupons = [c for c in user_coupons if c.get("effective_status") == "ACTIVE"]
    has_active_coupon = bool(active_coupons)
    default_active_code = active_coupons[0]["coupon_code"] if active_coupons else ""

    applied_coupon = ""
    discount_amount = 0.0

    # Pre-check coupon on GET (?coupon=CODE or ?auto=1)
    requested_coupon = (
        request.form.get("coupon_code", "").strip().upper()
        if request.method == "POST"
        else request.args.get("coupon", "").strip().upper()
    )
    if request.method == "GET":
        candidate = requested_coupon or (default_active_code if request.args.get("auto") == "1" else "")
        if candidate:
            valid_coupon, err_msg = validate_user_coupon(candidate, email)
            if valid_coupon:
                applied_coupon = valid_coupon["coupon_code"]
                pct = float(valid_coupon.get("discount_percentage", COUPON_DISCOUNT_PERCENT))
                discount_amount = round(subtotal * (pct / 100.0), 2)
            elif requested_coupon:
                flash(err_msg, "warning")

    final_total = max(0.0, round(subtotal - discount_amount, 2))

    if request.method == "POST":
        shipping_name = request.form.get("shipping_name", "").strip()
        shipping_phone = request.form.get("shipping_phone", "").strip()
        shipping_address = request.form.get("shipping_address", "").strip()
        delivery_city = request.form.get("delivery_city", "").strip()
        wedding_date = request.form.get("wedding_date", "").strip()
        payment_method = request.form.get("payment_method", "Insured Vault Transfer / UPI")

        # Determine which coupon code (if any) the customer wants to apply
        use_checkbox_coupon = request.form.get("apply_quiz_coupon") == "yes"
        selected_active = request.form.get("selected_coupon_code", "").strip().upper() or default_active_code
        candidate_code = requested_coupon or (selected_active if use_checkbox_coupon else "")

        if candidate_code:
            valid_coupon, err_msg = validate_user_coupon(candidate_code, email)
            if not valid_coupon:
                flash(err_msg, "error")
                return render_template(
                    "checkout.html",
                    items=items,
                    user=user,
                    subtotal=subtotal,
                    has_active_coupon=has_active_coupon,
                    active_coupons=active_coupons,
                    applied_coupon="",
                    discount_amount=0.0,
                    final_total=subtotal,
                )
            applied_coupon = valid_coupon["coupon_code"]
            pct = float(valid_coupon.get("discount_percentage", COUPON_DISCOUNT_PERCENT))
            discount_amount = round(subtotal * (pct / 100.0), 2)
        else:
            applied_coupon = ""
            discount_amount = 0.0

        final_total = max(0.0, round(subtotal - discount_amount, 2))

        if not all([shipping_name, shipping_phone, shipping_address, delivery_city]):
            flash("Please fill in all delivery details to complete your order.", "error")
            return render_template(
                "checkout.html",
                items=items,
                user=user,
                subtotal=subtotal,
                has_active_coupon=has_active_coupon,
                active_coupons=active_coupons,
                applied_coupon=applied_coupon,
                discount_amount=discount_amount,
                final_total=final_total,
            )

        order_id = f"ORD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        # Atomically redeem coupon BEFORE recording order to guarantee zero double-redemption
        if applied_coupon:
            redeemed_ok = db_redeem_coupon_atomic(applied_coupon, email, order_id)
            if not redeemed_ok:
                flash(f"Coupon '{applied_coupon}' could not be redeemed (already used or expired).", "error")
                return redirect(url_for("checkout"))

        order_items = [
            {
                "item_id": i["item_id"],
                "name": i["name"],
                "category": i["category"],
                "quantity": Decimal(str(i.get("quantity", 1))),
                "unit_price": Decimal(str(i["price"])),
            }
            for i in items
        ]

        order_record = {
            "user_email": email,
            "order_id": order_id,
            "customer_name": shipping_name,
            "customer_phone": shipping_phone,
            "shipping_address": f"{shipping_address}, {delivery_city}",
            "wedding_date": wedding_date or "Not specified",
            "payment_method": payment_method,
            "items": order_items,
            "subtotal": Decimal(str(round(subtotal, 2))),
            "coupon_applied": applied_coupon,
            "discount_amount": Decimal(str(round(discount_amount, 2))),
            "total_amount": Decimal(str(round(final_total, 2))),
            "status": "Confirmed - Insured Dispatch Pending",
            "created_at": utc_now_iso(),
        }

        db_create_order(order_record)
        if applied_coupon and user and user.get("coupon_code") == applied_coupon:
            db_mark_coupon_used(email)
        db_clear_cart(email)

        publish_sns_notification(
            f"Sri Anandha Jewelers: Order Confirmed ({order_id})",
            (
                f"Order {order_id} placed by {shipping_name} ({email}).\n"
                f"Total Paid: {format_inr(final_total)} | Coupon: {applied_coupon or 'None'}\n"
                f"Delivery Address: {shipping_address}, {delivery_city}"
            ),
        )
        flash(f"Order {order_id} confirmed! Thank you for choosing Sri Anandha Jewelers.", "success")
        return redirect(url_for("order_success", order_id=order_id))

    return render_template(
        "checkout.html",
        items=items,
        user=user,
        subtotal=subtotal,
        has_active_coupon=has_active_coupon,
        active_coupons=active_coupons,
        applied_coupon=applied_coupon,
        discount_amount=discount_amount,
        final_total=final_total,
    )


@app.route("/order-success/<order_id>")
@login_required
def order_success(order_id):
    """Display the order confirmation certificate."""
    order = db_get_order_by_id(session["user_email"], order_id)
    if not order:
        flash("Order receipt not found.", "error")
        return redirect(url_for("dashboard"))
    return render_template("order_success.html", order=order)


# ---------------------------------------------------------------------------
# Routes: User Dashboard, Profile & Health Check
# ---------------------------------------------------------------------------
@app.route("/dashboard")
def dashboard():
    """Dashboard for registered patrons (full features) or Guest visitors (public collection & quiz)."""
    email = session.get("user_email")
    if email:
        user = db_get_user(email)
        if not user:
            session.pop("user_email", None)
            return redirect(url_for("index"))
        wishlist_items = db_get_wishlist(email)
        cart_items = db_get_cart(email)
        orders = db_get_orders(email)
        coupons = db_get_user_coupons(email)
        quiz_attempts = db_get_user_quiz_attempts(email)
        catalog = db_get_all_jewelry()
        featured = [item for item in catalog if item.get("featured")][:3]
        return render_template(
            "dashboard.html",
            is_guest_dashboard=False,
            user=user,
            wishlist_items=wishlist_items,
            cart_items=cart_items,
            orders=orders,
            coupons=coupons,
            quiz_attempts=quiz_attempts,
            featured=featured,
        )

    if session.get("is_guest"):
        guest_id = ensure_guest_session()
        catalog = db_get_all_jewelry()
        featured = [item for item in catalog if item.get("featured")][:3]
        quiz_attempts = db_get_user_quiz_attempts(guest_id)
        return render_template(
            "dashboard.html",
            is_guest_dashboard=True,
            user=None,
            wishlist_items=[],
            cart_items=[],
            orders=[],
            coupons=[],
            quiz_attempts=quiz_attempts,
            featured=featured,
        )

    flash("Please log in, register, or continue as a Guest to enter the exhibition.", "warning")
    return redirect(url_for("index"))


@app.route("/profile")
@login_required
def profile():
    """Protected Patron Profile page (registered users only)."""
    email = session["user_email"]
    user = db_get_user(email)
    coupons = db_get_user_coupons(email)
    orders = db_get_orders(email)
    quiz_attempts = db_get_user_quiz_attempts(email)
    return render_template(
        "profile.html",
        user=user,
        coupons=coupons,
        orders_count=len(orders),
        attempts_count=len(quiz_attempts),
    )


@app.route("/media/<path:filename>")
def serve_media(filename):
    """Serve curated jewelry showroom photography from the media directory."""
    media_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")
    return send_from_directory(media_dir, filename)


@app.route("/health")
def health():
    """EC2 / Load Balancer health check endpoint."""
    return jsonify(
        {
            "status": "healthy",
            "service": "Sri Anandha Jewelers Virtual Exhibition",
            "aws_region": AWS_REGION,
            "local_demo_mode": LOCAL_DEMO_MODE,
            "sns_configured": bool(SNS_TOPIC_ARN),
        }
    )


# ---------------------------------------------------------------------------
# Application Entrypoint
# ---------------------------------------------------------------------------
if LOCAL_DEMO_MODE:
    _load_local_store()


if __name__ == "__main__":
    ensure_catalog_seeded()
    ensure_quiz_bank_seeded()
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)

