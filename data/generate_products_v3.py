#!/usr/bin/env python3
"""Generate data/products_v3.json — 5,000 English ecommerce records for Day 4."""

import json
import random
import math
from pathlib import Path

random.seed(42)

# ---------------------------------------------------------------------------
# Brand pools
# ---------------------------------------------------------------------------
BRANDS = {
    "electronics": [
        "Sony", "Anker", "Bose", "JBL", "Samsung", "LG", "Apple", "Sennheiser",
        "Jabra", "Philips", "Panasonic", "Logitech", "Razer", "Corsair", "Asus",
        "Dell", "HP", "Lenovo", "Acer", "MSI", "SteelSeries", "HyperX", "Turtle Beach",
        "Audio-Technica", "Shure", "Rode", "Elgato", "Belkin", "Ugreen", "Baseus",
        "Xiaomi", "OnePlus", "Google", "Amazon", "Garmin", "Fitbit", "Polar",
        "Amazfit", "Wyze", "TP-Link", "Netgear", "Ubiquiti",
    ],
    "fashion": [
        "Nike", "Adidas", "Levi's", "Zara", "H&M", "Uniqlo", "Gap", "Calvin Klein",
        "Tommy Hilfiger", "Ralph Lauren", "North Face", "Patagonia", "Columbia",
        "Under Armour", "New Balance", "Puma", "Reebok", "Vans", "Converse",
        "Timberland", "Clarks", "Steve Madden", "Coach", "Kate Spade", "Michael Kors",
        "Fossil", "Lululemon", "Athleta", "Free People", "ASOS", "Banana Republic",
        "J.Crew", "Brooks Brothers", "Theory", "Eileen Fisher", "Madewell",
        "Everlane", "Allbirds", "Vuori", "Rhone",
    ],
    "home_goods": [
        "Instant Pot", "KitchenAid", "Cuisinart", "Breville", "OXO", "Lodge",
        "Le Creuset", "All-Clad", "Ninja", "Vitamix", "Dyson", "iRobot", "Shark",
        "Rubbermaid", "Sterilite", "IKEA", "West Elm", "Pottery Barn", "Crate & Barrel",
        "Williams Sonoma", "Zwilling", "Wusthof", "Global", "Victorinox",
        "Casper", "Purple", "Saatva", "Brooklinen", "Parachute", "Tuft & Needle",
        "Hydro Flask", "Stanley", "YETI", "Nalgene", "Contigo",
    ],
    "sports": [
        "Nike", "Adidas", "Under Armour", "Patagonia", "North Face", "Columbia",
        "Salomon", "Merrell", "Brooks", "ASICS", "New Balance", "Saucony",
        "Hoka", "On Running", "Altra", "Oakley", "Garmin", "Suunto", "Coros",
        "Wahoo", "Peloton", "NordicTrack", "Bowflex", "TRX", "Rogue",
        "CAP Barbell", "Yes4All", "Manduka", "Lululemon", "Gymshark",
        "Titleist", "Callaway", "TaylorMade", "Ping", "Wilson",
    ],
    "beauty": [
        "CeraVe", "Neutrogena", "The Ordinary", "Paula's Choice", "La Roche-Posay",
        "Cetaphil", "Olay", "L'Oreal", "Maybelline", "NYX", "e.l.f.", "Fenty Beauty",
        "Charlotte Tilbury", "NARS", "Urban Decay", "Too Faced", "Tarte",
        "IT Cosmetics", "Drunk Elephant", "Tatcha", "Sunday Riley", "Kiehl's",
        "Origins", "Fresh", "Clinique", "Estee Lauder", "Shiseido", "SK-II",
        "Bioderma", "Avene", "Aveeno", "Eucerin", "Vanicream", "First Aid Beauty",
    ],
}

# ---------------------------------------------------------------------------
# Electronics templates
# ---------------------------------------------------------------------------

ELECTRONICS_SUBCATEGORIES = [
    "Wireless Headphones", "True Wireless Earbuds", "Over-Ear Headphones",
    "Noise-Cancelling Headphones", "Gaming Headsets", "Bluetooth Speakers",
    "Portable Speakers", "Soundbars", "Laptops", "Ultrabooks", "Gaming Laptops",
    "Tablets", "Smart Watches", "Fitness Trackers", "Wireless Chargers",
    "Power Banks", "USB-C Hubs", "Mechanical Keyboards", "Gaming Mice",
    "Webcams", "Ring Lights", "Smart Home Hubs", "Streaming Devices",
    "Noise-Cancelling Earbuds", "Sports Earbuds", "Studio Monitors",
    "Microphones", "Dash Cams", "Action Cameras", "E-Readers",
]

ELEC_CONN = [
    "Bluetooth 5.0", "Bluetooth 5.1", "Bluetooth 5.2", "Bluetooth 5.3",
    "Wi-Fi 6", "Wi-Fi 6E", "USB-C", "USB-A", "3.5mm + Bluetooth 5.3",
    "Multipoint Bluetooth 5.3", "NFC + Bluetooth 5.2",
]

ELEC_KEY_FEATURES = [
    "Active Noise Cancellation", "Hybrid ANC", "Transparency Mode",
    "Spatial Audio", "aptX HD codec", "LDAC support",
    "Water-resistant IPX4", "Water-resistant IPX5", "Waterproof IPX7",
    "Fast Charge (10 min = 3 hrs)", "Fast Charge (15 min = 5 hrs)",
    "USB-C charging", "Foldable design", "Voice Assistant support",
    "Touch controls", "Multi-device pairing", "Ambient sound mode",
    "EQ customisation app", "Bone conduction", "Open-back design",
    "OLED display", "Haptic feedback", "GPS tracking", "Heart rate monitor",
    "Blood oxygen sensor", "ECG monitor", "Sleep tracking",
    "Mechanical switches (Cherry MX Red)", "RGB backlighting",
    "Wireless + wired dual mode", "60Hz+ display", "AMOLED display",
    "Thunderbolt 4 port", "MicroSD slot", "Stylus support",
    "1080p webcam", "4K recording", "Gimbal stabilisation",
    "Night vision", "Loop recording", "128GB internal storage",
]

ELEC_PRODUCTS = [
    # (name_template, subcategory, battery_range, weight_range, price_range)
    ("Wireless ANC Over-Ear Headphones {feat}", "Over-Ear Headphones", (20, 80), (200, 380), (49, 399)),
    ("True Wireless Earbuds {feat}", "True Wireless Earbuds", (6, 36), (50, 80), (29, 279)),
    ("Noise-Cancelling Earbuds {feat}", "Noise-Cancelling Earbuds", (5, 30), (45, 75), (49, 349)),
    ("Gaming Headset {feat}", "Gaming Headsets", (15, 40), (250, 450), (39, 249)),
    ("Sports Bluetooth Earbuds {feat}", "Sports Earbuds", (6, 32), (40, 70), (29, 179)),
    ("Portable Bluetooth Speaker {feat}", "Portable Speakers", (10, 24), (300, 900), (29, 299)),
    ("Waterproof Outdoor Speaker {feat}", "Portable Speakers", (12, 30), (400, 1200), (49, 349)),
    ("Smart Watch {feat}", "Smart Watches", (5, 21), (35, 55), (99, 499)),
    ("Fitness Tracker {feat}", "Fitness Trackers", (5, 14), (28, 50), (29, 199)),
    ("USB-C Power Bank {feat}", "Power Banks", (0, 0), (150, 450), (19, 99)),
    ("Mechanical Gaming Keyboard {feat}", "Mechanical Keyboards", (0, 0), (800, 1400), (49, 199)),
    ("Wireless Gaming Mouse {feat}", "Gaming Mice", (40, 80), (60, 120), (39, 159)),
    ("USB-C Multiport Hub {feat}", "USB-C Hubs", (0, 0), (80, 180), (19, 89)),
    ("1080p Streaming Webcam {feat}", "Webcams", (0, 0), (100, 250), (39, 199)),
    ("Ring Light {feat}", "Ring Lights", (0, 0), (400, 1200), (29, 129)),
    ("Condenser USB Microphone {feat}", "Microphones", (0, 0), (250, 600), (39, 199)),
    ("E-Reader {feat}", "E-Readers", (0, 0), (160, 230), (79, 249)),
    ("Ultrabook Laptop {feat}", "Ultrabooks", (8, 18), (900, 1400), (499, 1599)),
    ("Gaming Laptop {feat}", "Gaming Laptops", (4, 10), (1800, 2800), (699, 1999)),
    ("Android Tablet {feat}", "Tablets", (8, 14), (400, 700), (149, 699)),
    ("Wireless Charging Pad {feat}", "Wireless Chargers", (0, 0), (80, 200), (19, 69)),
    ("Front-Facing Dash Cam {feat}", "Dash Cams", (0, 0), (80, 180), (49, 199)),
    ("Action Camera {feat}", "Action Cameras", (90, 180), (60, 130), (99, 499)),
    ("Soundbar with Subwoofer {feat}", "Soundbars", (0, 0), (2000, 5000), (79, 599)),
]

ELEC_USE_CASES = [
    "for frequent travelers", "for remote workers", "for commuters",
    "for gym workouts", "for gaming sessions", "for studio recording",
    "for conference calls", "for outdoor adventures", "for cyclists",
    "for runners", "for long-haul flights", "for home office use",
    "for students", "for content creators", "for photographers",
    "for sleeping and relaxation", "for meditation sessions", "for office workers",
    "for professionals", "for casual listening", "for work-from-home setups",
    "for athletes training daily", "for travel and commuting",
]

ELEC_FEATS = [
    "60-Hour Battery", "40-Hour Battery", "30-Hour Battery", "72-Hour Battery",
    "ANC Pro", "Hybrid ANC", "LDAC Hi-Res", "aptX HD",
    "IPX7 Waterproof", "IPX5 Water-Resistant",
    "Spatial Audio", "USB-C Fast Charge", "Multipoint",
    "120Hz AMOLED", "4K Recording", "Wi-Fi 6E", "Thunderbolt 4",
]

# ---------------------------------------------------------------------------
# Fashion templates
# ---------------------------------------------------------------------------

FASHION_SUBCATEGORIES = [
    "Running Shoes", "Trail Running Shoes", "Casual Sneakers", "Dress Shoes",
    "Boots", "Sandals", "Slip-Ons", "Loafers",
    "Slim Jeans", "Relaxed Jeans", "Straight Jeans", "Cargo Pants",
    "Chinos", "Jogger Pants", "Shorts", "Leggings",
    "T-Shirts", "Polo Shirts", "Button-Down Shirts", "Hoodies",
    "Zip-Up Sweatshirts", "Crew Neck Sweatshirts", "Bomber Jackets",
    "Puffer Jackets", "Rain Jackets", "Softshell Jackets", "Fleece Jackets",
    "Dresses", "Midi Skirts", "Maxi Skirts", "Blazers",
    "Backpacks", "Crossbody Bags", "Tote Bags", "Duffel Bags",
    "Messenger Bags", "Laptop Bags", "Wallets",
]

FASHION_MATERIALS = [
    "100% Organic Cotton", "Merino Wool", "Recycled Polyester",
    "Premium Leather", "Vegan Leather", "Ripstop Nylon",
    "4-way Stretch Fabric", "Moisture-Wicking Polyester",
    "Breathable Mesh", "French Terry Cotton", "Bamboo Blend",
    "Gore-Tex", "DWR-coated Nylon", "Pima Cotton", "Linen Blend",
    "Cashmere Blend", "Technical Fleece", "Sherpa Fleece",
    "Denim (11oz)", "Stretch Denim", "Cordura Nylon",
    "Suede", "Full-Grain Leather", "Canvas",
]

FASHION_FITS = [
    "Slim Fit", "Regular Fit", "Relaxed Fit", "Athletic Fit",
    "Tailored Fit", "Oversized", "Wide-Leg", "Straight Cut",
    "High-Waist", "Mid-Rise", "Low-Rise", "Cropped",
]

FASHION_OCCASIONS = [
    "Everyday Casual", "Office Wear", "Outdoor Adventures",
    "Running and Training", "Travel", "Evening Out",
    "Beach and Resort", "Hiking and Trekking", "Cycling",
    "Yoga and Pilates", "Gym and Fitness", "Business Casual",
    "Weekend Casual", "Smart Casual", "Formal Events",
]

FASHION_SIZES = [
    "XS–3XL", "S–XXL", "S–XL", "XS–XXL", "5–13 (US Men's)", "6–11 (US Women's)",
    "28–38 waist", "00–18", "XS–XL (Inclusive sizing)", "S–4XL",
]

FASHION_PRODUCTS = [
    ("Slim-Fit {material} Jeans", "Slim Jeans", (39, 149)),
    ("Relaxed {material} Cargo Pants", "Cargo Pants", (35, 129)),
    ("High-Waist {material} Leggings", "Leggings", (25, 119)),
    ("Waterproof {material} Trail Running Shoes", "Trail Running Shoes", (79, 249)),
    ("Cushioned Road Running Shoes", "Running Shoes", (65, 199)),
    ("Premium {material} Sneakers", "Casual Sneakers", (45, 179)),
    ("Quilted {material} Puffer Jacket", "Puffer Jackets", (59, 299)),
    ("Waterproof {material} Rain Jacket", "Rain Jackets", (69, 349)),
    ("Softshell {material} Hiking Jacket", "Softshell Jackets", (79, 299)),
    ("Oversized {material} Hoodie", "Hoodies", (35, 129)),
    ("Moisture-Wicking {material} T-Shirt", "T-Shirts", (19, 79)),
    ("Stretch {material} Chinos", "Chinos", (39, 139)),
    ("Anti-Odour {material} Polo Shirt", "Polo Shirts", (29, 99)),
    ("Packable {material} Tote Bag", "Tote Bags", (19, 149)),
    ("{material} Crossbody Bag", "Crossbody Bags", (29, 249)),
    ("Anti-Theft {material} Backpack", "Backpacks", (39, 199)),
    ("Minimalist {material} Wallet", "Wallets", (19, 89)),
    ("Fleece-Lined {material} Boots", "Boots", (59, 249)),
    ("Breathable {material} Sandals", "Sandals", (25, 99)),
    ("{material} Midi Dress", "Dresses", (29, 199)),
    ("Tailored {material} Blazer", "Blazers", (59, 299)),
    ("Insulated {material} Duffel Bag", "Duffel Bags", (39, 199)),
    ("Premium {material} Button-Down Shirt", "Button-Down Shirts", (35, 149)),
    ("{material} Zip-Up Sweatshirt", "Zip-Up Sweatshirts", (35, 129)),
]

# ---------------------------------------------------------------------------
# Home goods templates
# ---------------------------------------------------------------------------

HOME_SUBCATEGORIES = [
    "Non-Stick Cookware", "Cast Iron Cookware", "Stainless Steel Cookware",
    "Coffee Makers", "Espresso Machines", "Electric Kettles", "Blenders",
    "Air Fryers", "Instant Pots", "Food Processors",
    "Knife Sets", "Cutting Boards", "Baking Sheets",
    "Storage Containers", "Closet Organizers", "Drawer Organizers",
    "Robot Vacuums", "Cordless Vacuums", "Steam Mops",
    "Duvet Covers", "Sheet Sets", "Pillows", "Mattress Toppers",
    "Scented Candles", "Essential Oil Diffusers", "Air Purifiers",
    "Indoor Plants", "Planters", "Wall Art", "Throw Blankets",
    "Bathroom Organizers", "Over-Door Organizers",
]

HOME_MATERIALS = [
    "Hard-Anodized Aluminum", "Cast Iron", "Stainless Steel",
    "Ceramic Non-Stick", "Carbon Steel", "Enamelled Cast Iron",
    "Borosilicate Glass", "BPA-Free Tritan", "Bamboo",
    "Solid Oak", "Walnut Wood", "Recycled Plastic",
    "Egyptian Cotton (400TC)", "Tencel Lyocell", "Microfiber",
    "Memory Foam", "Latex", "Polypropylene",
    "Tempered Glass", "Powder-Coated Steel", "Food-Grade Silicone",
]

HOME_ROOM_TYPES = [
    "Kitchen", "Bedroom", "Living Room", "Bathroom",
    "Home Office", "Dining Room", "Laundry Room",
    "Garage", "Entryway", "Pantry", "Any Room",
]

HOME_KEY_FEATURES = [
    "Oven-safe to 500°F", "Dishwasher-safe", "Induction compatible",
    "HEPA filter", "CADR 300 cfm", "Whisper-quiet motor",
    "HEPA + activated carbon filter", "UV-C sterilisation",
    "Self-cleaning function", "15 pressure-cooking programs",
    "1200W motor", "1800W heating element",
    "Anti-fingerprint coating", "Scratch-resistant surface",
    "Folds flat for storage", "Stackable design",
    "Airtight silicone seal", "Leak-proof lid",
    "10-year warranty", "Lifetime warranty",
    "BPA-free certified", "FDA-approved materials",
    "Energy Star certified", "Low noise < 40dB",
]

HOME_DIMENSIONS = [
    '12"W x 8"D x 3"H', '15"W x 10"D x 5"H', '10" diameter',
    '12" diameter', '6-qt capacity', '8-qt capacity',
    '28"W x 20"D x 10"H', '24"W x 18"D x 8"H',
    'King (108"W x 98"L)', 'Queen (90"W x 96"L)',
    'Full (80"W x 84"L)', 'Twin (66"W x 96"L)',
    '3-pc set (6", 8", 10")', '5-pc set (7", 9", 11", 13", 5qt)',
    '12"x18" shelf', '24"x36" surface',
]

HOME_PRODUCTS = [
    ("Non-Stick {material} Fry Pan", "Non-Stick Cookware", (29, 199)),
    ("{material} Dutch Oven", "Cast Iron Cookware", (39, 399)),
    ("{material} Knife Block Set", "Knife Sets", (49, 299)),
    ("Programmable Drip Coffee Maker", "Coffee Makers", (29, 199)),
    ("Semi-Automatic Espresso Machine", "Espresso Machines", (99, 699)),
    ("Variable Temperature Electric Kettle", "Electric Kettles", (29, 99)),
    ("High-Speed {material} Blender", "Blenders", (39, 399)),
    ("XL Air Fryer with Digital Display", "Air Fryers", (49, 199)),
    ("Multi-Use Pressure Cooker", "Instant Pots", (59, 199)),
    ("Food-Safe {material} Storage Set", "Storage Containers", (19, 89)),
    ("Modular Closet Organizer System", "Closet Organizers", (39, 199)),
    ("Robot Vacuum with Auto-Empty Base", "Robot Vacuums", (149, 699)),
    ("Cordless Stick Vacuum", "Cordless Vacuums", (79, 499)),
    ("{material} Sheet Set", "Sheet Sets", (29, 189)),
    ("Cooling {material} Pillow", "Pillows", (29, 129)),
    ("{material} Mattress Topper", "Mattress Toppers", (49, 299)),
    ("HEPA Air Purifier for Large Rooms", "Air Purifiers", (79, 499)),
    ("Essential Oil Ultrasonic Diffuser", "Essential Oil Diffusers", (19, 89)),
    ("{material} Throw Blanket", "Throw Blankets", (19, 99)),
    ("{material} Bamboo Cutting Board", "Cutting Boards", (19, 79)),
    ("Over-Door {material} Organizer", "Over-Door Organizers", (19, 89)),
    ("Stain-Resistant {material} Baking Sheet Set", "Baking Sheets", (19, 79)),
    ("Drawer Organizer Tray Set", "Drawer Organizers", (19, 69)),
]

# ---------------------------------------------------------------------------
# Sports templates
# ---------------------------------------------------------------------------

SPORTS_SUBCATEGORIES = [
    "Running Shoes", "Trail Running Shoes", "Hiking Boots", "Cycling Shoes",
    "Yoga Mats", "Resistance Bands", "Foam Rollers", "Pull-Up Bars",
    "Adjustable Dumbbells", "Kettlebells", "Barbell Sets", "Weight Benches",
    "Jump Ropes", "Battle Ropes", "TRX Suspension Trainers",
    "Cycling Helmets", "Cycling Gloves", "Cycling Jerseys",
    "Hiking Backpacks", "Hydration Packs", "Trekking Poles",
    "Swim Goggles", "Swim Caps", "Wetsuits", "Paddle Boards",
    "Tennis Rackets", "Pickleball Paddles", "Golf Gloves",
    "Compression Sleeves", "Athletic Socks", "Sports Bras",
]

SPORTS_ACTIVITIES = [
    "Road Running", "Trail Running", "Marathon Training", "Hiking",
    "Backpacking", "Rock Climbing", "Cycling", "Mountain Biking",
    "Swimming", "Open-Water Swimming", "Yoga", "Pilates",
    "CrossFit", "Weightlifting", "HIIT Training", "Tennis",
    "Pickleball", "Golf", "Basketball", "Football",
    "Skiing", "Snowboarding", "Stand-Up Paddleboarding",
    "Kayaking", "Triathlon", "General Fitness",
]

SPORTS_KEY_FEATURES = [
    "Zero-drop sole for natural gait", "Cushioned midsole",
    "Carbon fibre plate for propulsion", "Wide toe box",
    "GORE-TEX waterproof membrane", "Vibram outsole",
    "6mm drop heel", "Maximum stack height (38mm)",
    "Recycled materials", "Adjustable weight 5–52.5 lbs",
    "Anti-slip base", "Extra-thick 6mm cushioning",
    "Eco-certified natural rubber", "TPE foam (eco-friendly)",
    "High-density foam for deep tissue", "Textured surface",
    "Resistance levels: Extra Light to XXX Heavy",
    "Holds 300 lbs capacity", "Quick-adjust mechanism",
    "Antimicrobial treatment", "Reflective trim",
    "Low-profile design", "Ergonomic grip",
]

SPORTS_PRODUCTS = [
    ("Max-Cushion Road Running Shoe", "Running Shoes", (69, 249)),
    ("Waterproof Trail Running Shoe", "Trail Running Shoes", (89, 249)),
    ("GTX Hiking Boot", "Hiking Boots", (99, 299)),
    ("Extra-Thick Non-Slip Yoga Mat", "Yoga Mats", (29, 149)),
    ("Adjustable Resistance Band Set", "Resistance Bands", (19, 79)),
    ("High-Density Foam Roller", "Foam Rollers", (19, 69)),
    ("Adjustable Dumbbell Set", "Adjustable Dumbbells", (99, 499)),
    ("Competition Kettlebell", "Kettlebells", (29, 149)),
    ("Olympic Barbell and Weight Set", "Barbell Sets", (99, 499)),
    ("Foldable Adjustable Weight Bench", "Weight Benches", (79, 299)),
    ("Speed Jump Rope with Steel Cable", "Jump Ropes", (19, 69)),
    ("Heavy Battle Rope", "Battle Ropes", (39, 149)),
    ("Full-Body TRX Suspension Trainer", "TRX Suspension Trainers", (59, 199)),
    ("MIPS Certified Road Cycling Helmet", "Cycling Helmets", (49, 249)),
    ("Padded Cycling Gloves", "Cycling Gloves", (19, 79)),
    ("Moisture-Wicking Cycling Jersey", "Cycling Jerseys", (39, 179)),
    ("Ultralight Hiking Backpack", "Hiking Backpacks", (69, 299)),
    ("Hydration Running Vest", "Hydration Packs", (39, 159)),
    ("Collapsible Carbon Trekking Poles", "Trekking Poles", (49, 199)),
    ("Anti-Fog Swim Goggles", "Swim Goggles", (19, 59)),
    ("Full-Sleeve Triathlon Wetsuit", "Wetsuits", (99, 499)),
    ("Inflatable Stand-Up Paddle Board", "Paddle Boards", (199, 499)),
    ("Professional Tennis Racket", "Tennis Rackets", (39, 299)),
    ("Graphite Pickleball Paddle", "Pickleball Paddles", (39, 199)),
    ("Compression Calf Sleeves", "Compression Sleeves", (19, 59)),
    ("Padded Sports Bra", "Sports Bras", (25, 99)),
]

# ---------------------------------------------------------------------------
# Beauty templates
# ---------------------------------------------------------------------------

BEAUTY_SUBCATEGORIES = [
    "Moisturisers", "Serums", "Sunscreens", "Eye Creams",
    "Face Washes", "Exfoliants", "Toners", "Face Masks",
    "Foundations", "Concealers", "Blushes", "Highlighters",
    "Lipsticks", "Lip Glosses", "Eyeshadow Palettes", "Mascaras",
    "Shampoos", "Conditioners", "Hair Masks", "Dry Shampoos",
    "Hair Serums", "Leave-In Conditioners",
    "Body Washes", "Body Lotions", "Body Scrubs",
    "Perfumes", "Deodorants", "Setting Sprays",
]

BEAUTY_SKIN_TYPES = [
    "All Skin Types", "Dry Skin", "Oily Skin", "Combination Skin",
    "Sensitive Skin", "Acne-Prone Skin", "Mature Skin",
    "Normal Skin", "Dry and Sensitive Skin", "Oily and Acne-Prone",
]

BEAUTY_INGREDIENTS = [
    "Hyaluronic Acid", "Niacinamide (10%)", "Retinol (0.3%)",
    "Vitamin C (15%)", "Glycolic Acid (7%)", "Salicylic Acid (2%)",
    "Ceramides", "Peptides", "Collagen", "Squalane",
    "Bakuchiol", "Tranexamic Acid", "Azelaic Acid",
    "Zinc Oxide (20%)", "Titanium Dioxide", "SPF 50 broad-spectrum",
    "Argan Oil", "Rosehip Oil", "Jojoba Oil", "Marula Oil",
    "Centella Asiatica", "Panthenol", "Allantoin",
    "Caffeine (5%)", "Lactic Acid", "Mandelic Acid",
    "Blue Light Protection Complex", "Prebiotic Complex",
]

BEAUTY_PRODUCTS = [
    ("Daily Moisturising Face Cream", "Moisturisers", (9, 89)),
    ("Brightening Vitamin C Serum", "Serums", (14, 99)),
    ("Mineral Sunscreen SPF 50", "Sunscreens", (12, 59)),
    ("Retinol Eye Cream", "Eye Creams", (14, 79)),
    ("Gentle Hydrating Face Wash", "Face Washes", (9, 49)),
    ("AHA/BHA Exfoliating Toner", "Toners", (12, 59)),
    ("Brightening Sheet Face Mask", "Face Masks", (9, 39)),
    ("Full-Coverage Foundation", "Foundations", (12, 59)),
    ("Buildable Coverage Concealer", "Concealers", (9, 39)),
    ("Satin Matte Lipstick", "Lipsticks", (9, 39)),
    ("Volumising Mascara", "Mascaras", (9, 29)),
    ("Neutral Eyeshadow Palette", "Eyeshadow Palettes", (12, 59)),
    ("Sulphate-Free Shampoo", "Shampoos", (9, 49)),
    ("Deep Conditioning Hair Mask", "Hair Masks", (9, 49)),
    ("Hair Growth Serum", "Hair Serums", (14, 79)),
    ("Nourishing Body Lotion", "Body Lotions", (9, 49)),
    ("Exfoliating Body Scrub", "Body Scrubs", (9, 39)),
    ("Long-Lasting Eau de Parfum", "Perfumes", (29, 119)),
    ("48-Hour Deodorant Stick", "Deodorants", (9, 19)),
    ("Hydrating Setting Spray", "Setting Sprays", (9, 29)),
    ("Lightweight Leave-In Conditioner", "Leave-In Conditioners", (9, 39)),
    ("Blush and Highlight Palette", "Highlighters", (12, 49)),
]

# ---------------------------------------------------------------------------
# Description builders
# ---------------------------------------------------------------------------

def make_elec_description(name, brand, subcat, battery, weight, conn, feature, use_case, price):
    sentences = []
    sentences.append(
        f"The {brand} {name} is engineered {use_case}, "
        f"delivering {feature.lower()} in a lightweight {weight}g frame."
    )
    if battery > 0:
        sentences.append(
            f"The {battery}-hour battery life ensures all-day use, and USB-C fast charging restores power in under 90 minutes."
        )
    else:
        sentences.append(
            f"Weighing just {weight}g and measuring a compact footprint, it is designed for portable daily use."
        )
    sentences.append(
        f"Connectivity via {conn} ensures stable pairing with up to two devices simultaneously."
    )
    if price > 300:
        sentences.append(
            f"Premium build quality and {random.choice(['foldable design', 'brushed aluminium chassis', 'matte finish'])} "
            f"make it a long-term investment for professionals and enthusiasts alike."
        )
    else:
        sentences.append(
            f"An ideal choice for students and everyday users seeking reliable performance at an accessible price point."
        )
    return " ".join(sentences)


def make_fashion_description(name, brand, subcat, material, fit, occasion, sizes):
    sentences = []
    sentences.append(
        f"The {brand} {name} is crafted from {material.lower()}, cut in a {fit.lower()} profile "
        f"designed for {occasion.lower()}."
    )
    care = random.choice(["Machine wash cold, tumble dry low.", "Hand wash recommended; lay flat to dry.", "Machine wash on delicate cycle."])
    perk = random.choice([
        "Four-way stretch fabric moves with your body, while moisture-wicking technology keeps you dry during active wear.",
        "Breathable construction regulates temperature, making it ideal for all-day comfort whether commuting or training.",
        "Reinforced seams and preshrunk fabric ensure long-lasting shape retention through repeated washing.",
    ])
    sentences.append(f"{perk} {care}")
    sentences.append(
        f"Available in sizes {sizes}; the {material.lower()} construction is suitable for everyday wear and professional settings alike."
    )
    if random.random() > 0.4:
        sentences.append(
            f"Made with {random.choice(['recycled materials', 'sustainably sourced fibres', 'bluesign-certified fabric'])}, "
            f"this piece reflects {brand}'s commitment to responsible manufacturing."
        )
    return " ".join(sentences)


def make_home_description(name, brand, subcat, material, dims, room, feature):
    sentences = []
    sentences.append(
        f"The {brand} {name} is constructed from {material.lower()}, purpose-built for the {room.lower()} "
        f"and weighing in at compact dimensions of {dims}."
    )
    sentences.append(
        f"Key engineering highlights include {feature.lower()}, making this model stand out for busy households."
    )
    sentences.append(
        f"Ideal for home cooks, minimalists, and professional organizers who demand reliable, daily-use durability."
    )
    if random.random() > 0.4:
        sentences.append(
            f"Backed by a {random.choice(['1-year', '2-year', 'lifetime limited'])} warranty and BPA-free certified materials."
        )
    return " ".join(sentences)


def make_sports_description(name, brand, subcat, activity, waterproof, weight, feature):
    sentences = []
    wp_str = "fully waterproof (IPX7 rated)" if waterproof else "water-resistant with DWR coating"
    sentences.append(
        f"The {brand} {name} weighs just {weight}g and is engineered specifically for {activity.lower()}, "
        f"with {wp_str} construction."
    )
    sentences.append(
        f"{feature.capitalize()} gives athletes and outdoor enthusiasts peak performance "
        f"whether training for a race or tackling long-distance adventures."
    )
    sentences.append(
        f"Reflective trim and reinforced stress points ensure visibility and longevity across high-mileage training blocks."
    )
    if random.random() > 0.4:
        sentences.append(
            f"Compatible with Garmin, Strava, and Apple Health; includes a manufacturer's {random.choice(['1-year', '2-year'])} warranty."
        )
    return " ".join(sentences)


def make_beauty_description(name, brand, subcat, skin_type, ingredient, size_ml, cruelty_free):
    sentences = []
    cf_str = "cruelty-free, vegan formula" if cruelty_free else "dermatologist-tested formula"
    # Normalise skin_type to a searchable target-audience phrase
    audience_map = {
        "All Skin Types": "all skin types, including sensitive and acne-prone skin",
        "Dry Skin": "dry skin prone to flaking and tightness",
        "Oily Skin": "oily and acne-prone skin that struggles with shine",
        "Combination Skin": "combination skin with an oily T-zone",
        "Sensitive Skin": "sensitive skin prone to redness and irritation",
        "Acne-Prone Skin": "acne-prone skin and blemish-prone complexions",
        "Mature Skin": "mature skin showing fine lines and loss of firmness",
        "Normal Skin": "normal skin types seeking a daily maintenance routine",
        "Dry and Sensitive Skin": "dry, sensitive skin that needs gentle hydration",
        "Oily and Acne-Prone": "oily, acne-prone skin requiring oil-control",
    }
    audience_str = audience_map.get(skin_type, f"{skin_type.lower()}")
    sentences.append(
        f"The {brand} {name} is a {cf_str} formulated for {audience_str}."
    )
    sentences.append(
        f"With {ingredient.lower()} as the hero active, each {size_ml}ml bottle delivers targeted treatment "
        f"for uneven tone, dehydration, and visible signs of ageing."
    )
    sentences.append(
        f"Approximately {int(size_ml * 1.5)} applications per bottle; apply morning and evening after cleansing for best results."
    )
    if random.random() > 0.4:
        sentences.append(
            f"Free from parabens, sulphates, and synthetic fragrances; suitable for daily use even on reactive skin."
        )
    return " ".join(sentences)


# ---------------------------------------------------------------------------
# Tag builders
# ---------------------------------------------------------------------------

def elec_tags(subcat, feature, conn, weight, battery):
    tags = [subcat.lower(), feature.lower()[:30]]
    if battery > 0:
        tags.append(f"{battery}-hour battery")
    tags.append(f"{weight}g")
    tags.extend(random.sample([
        "wireless", "bluetooth", "usb-c", "fast charge", "noise cancelling",
        "water resistant", "foldable", "multipoint", "hi-res audio",
        "gaming", "portable", "lightweight", "ergonomic",
    ], k=random.randint(2, 5)))
    return list(dict.fromkeys(tags))[:10]


def fashion_tags(subcat, material, fit, occasion, brand):
    tags = [subcat.lower(), material.lower()[:20], fit.lower(), occasion.lower()[:20]]
    tags.extend(random.sample([
        "stretch", "breathable", "moisture-wicking", "sustainable", "recycled",
        "waterproof", "packable", "anti-odour", "quick-dry", "uv-protection",
        "slim fit", "relaxed fit", "oversized", "layering",
    ], k=random.randint(2, 4)))
    return list(dict.fromkeys(tags))[:10]


def home_tags(subcat, material, room, feature):
    tags = [subcat.lower(), material.lower()[:20], room.lower()]
    tags.extend(random.sample([
        "dishwasher safe", "induction compatible", "oven safe", "bpa-free",
        "non-stick", "stain resistant", "stackable", "airtight",
        "easy clean", "energy efficient", "smart home", "quiet",
    ], k=random.randint(2, 4)))
    return list(dict.fromkeys(tags))[:10]


def sports_tags(subcat, activity, waterproof, feature):
    tags = [subcat.lower(), activity.lower()[:20]]
    if waterproof:
        tags.append("waterproof")
    tags.extend(random.sample([
        "lightweight", "ergonomic", "adjustable", "durable", "grip",
        "reflective", "compression", "anti-slip", "recycled", "carbon fibre",
        "trail", "road", "gym", "outdoor",
    ], k=random.randint(2, 4)))
    return list(dict.fromkeys(tags))[:10]


def beauty_tags(subcat, skin_type, ingredient, cruelty_free):
    tags = [subcat.lower(), skin_type.lower()[:20], ingredient.lower()[:25]]
    if cruelty_free:
        tags.append("cruelty-free")
        tags.append("vegan")
    tags.extend(random.sample([
        "paraben-free", "sulphate-free", "fragrance-free", "dermatologist-tested",
        "spf", "anti-ageing", "brightening", "hydrating", "soothing",
        "acne-fighting", "oil-free", "non-comedogenic",
    ], k=random.randint(2, 4)))
    return list(dict.fromkeys(tags))[:10]


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def make_electronics(start_id, count):
    records = []
    for i in range(count):
        pid = start_id + i
        template = ELEC_PRODUCTS[i % len(ELEC_PRODUCTS)]
        feat_word = random.choice(ELEC_FEATS)
        name_raw = template[0].replace("{feat}", feat_word)
        subcat = template[1]
        batt_range = template[2]
        weight_range = template[3]
        price_range = template[4]

        brand = random.choice(BRANDS["electronics"])
        battery = random.randint(*batt_range) if batt_range[0] > 0 else 0
        weight = random.randint(*weight_range)
        conn = random.choice(ELEC_CONN)
        feature = random.choice(ELEC_KEY_FEATURES)
        use_case = random.choice(ELEC_USE_CASES)
        price = random.randint(*price_range)
        rating = round(random.uniform(3.5, 5.0), 1)
        reviews = random.randint(5, 85000)
        in_stock = random.random() > 0.08

        name = f"{brand} {name_raw}"[:80]
        desc = make_elec_description(name_raw, brand, subcat, battery, weight, conn, feature, use_case, price)
        tags = elec_tags(subcat, feature, conn, weight, battery)

        attrs = {
            "battery_life_hours": battery if battery > 0 else None,
            "weight_grams": weight,
            "connectivity": conn,
            "key_feature": feature,
        }

        records.append({
            "id": f"en3_{pid:05d}",
            "name": name,
            "brand": brand,
            "category": "electronics",
            "subcategory": subcat,
            "price": price,
            "rating": rating,
            "review_count": reviews,
            "in_stock": in_stock,
            "description": desc,
            "attributes": attrs,
            "tags": tags,
        })
    return records


def make_fashion(start_id, count):
    records = []
    for i in range(count):
        pid = start_id + i
        template = FASHION_PRODUCTS[i % len(FASHION_PRODUCTS)]
        name_template = template[0]
        subcat = template[1]
        price_range = template[2]

        brand = random.choice(BRANDS["fashion"])
        material = random.choice(FASHION_MATERIALS)
        fit = random.choice(FASHION_FITS)
        occasion = random.choice(FASHION_OCCASIONS)
        sizes = random.choice(FASHION_SIZES)
        price = random.randint(*price_range)
        rating = round(random.uniform(3.4, 5.0), 1)
        reviews = random.randint(5, 60000)
        in_stock = random.random() > 0.1

        name_raw = name_template.replace("{material}", material.split()[0])
        name = f"{brand} {name_raw}"[:80]
        desc = make_fashion_description(name_raw, brand, subcat, material, fit, occasion, sizes)
        tags = fashion_tags(subcat, material, fit, occasion, brand)

        attrs = {
            "material": material,
            "fit": fit,
            "occasion": occasion,
            "sizes_available": sizes,
        }

        records.append({
            "id": f"en3_{pid:05d}",
            "name": name,
            "brand": brand,
            "category": "fashion",
            "subcategory": subcat,
            "price": price,
            "rating": rating,
            "review_count": reviews,
            "in_stock": in_stock,
            "description": desc,
            "attributes": attrs,
            "tags": tags,
        })
    return records


def make_home_goods(start_id, count):
    records = []
    for i in range(count):
        pid = start_id + i
        template = HOME_PRODUCTS[i % len(HOME_PRODUCTS)]
        name_template = template[0]
        subcat = template[1]
        price_range = template[2]

        brand = random.choice(BRANDS["home_goods"])
        material = random.choice(HOME_MATERIALS)
        dims = random.choice(HOME_DIMENSIONS)
        room = random.choice(HOME_ROOM_TYPES)
        feature = random.choice(HOME_KEY_FEATURES)
        price = random.randint(*price_range)
        rating = round(random.uniform(3.5, 5.0), 1)
        reviews = random.randint(5, 70000)
        in_stock = random.random() > 0.1

        name_raw = name_template.replace("{material}", material.split()[0])
        name = f"{brand} {name_raw}"[:80]
        desc = make_home_description(name_raw, brand, subcat, material, dims, room, feature)
        tags = home_tags(subcat, material, room, feature)

        attrs = {
            "material": material,
            "dimensions": dims,
            "room_type": room,
            "key_feature": feature,
        }

        records.append({
            "id": f"en3_{pid:05d}",
            "name": name,
            "brand": brand,
            "category": "home_goods",
            "subcategory": subcat,
            "price": price,
            "rating": rating,
            "review_count": reviews,
            "in_stock": in_stock,
            "description": desc,
            "attributes": attrs,
            "tags": tags,
        })
    return records


def make_sports(start_id, count):
    records = []
    for i in range(count):
        pid = start_id + i
        template = SPORTS_PRODUCTS[i % len(SPORTS_PRODUCTS)]
        name_raw = template[0]
        subcat = template[1]
        price_range = template[2]

        brand = random.choice(BRANDS["sports"])
        activity = random.choice(SPORTS_ACTIVITIES)
        waterproof = random.random() > 0.5
        weight = random.randint(80, 1200)
        feature = random.choice(SPORTS_KEY_FEATURES)
        price = random.randint(*price_range)
        rating = round(random.uniform(3.5, 5.0), 1)
        reviews = random.randint(5, 50000)
        in_stock = random.random() > 0.1

        name = f"{brand} {name_raw}"[:80]
        desc = make_sports_description(name_raw, brand, subcat, activity, waterproof, weight, feature)
        tags = sports_tags(subcat, activity, waterproof, feature)

        attrs = {
            "activity": activity,
            "waterproof": waterproof,
            "weight_grams": weight,
            "key_feature": feature,
        }

        records.append({
            "id": f"en3_{pid:05d}",
            "name": name,
            "brand": brand,
            "category": "sports",
            "subcategory": subcat,
            "price": price,
            "rating": rating,
            "review_count": reviews,
            "in_stock": in_stock,
            "description": desc,
            "attributes": attrs,
            "tags": tags,
        })
    return records


def make_beauty(start_id, count):
    records = []
    for i in range(count):
        pid = start_id + i
        template = BEAUTY_PRODUCTS[i % len(BEAUTY_PRODUCTS)]
        name_raw = template[0]
        subcat = template[1]
        price_range = template[2]

        brand = random.choice(BRANDS["beauty"])
        skin_type = random.choice(BEAUTY_SKIN_TYPES)
        ingredient = random.choice(BEAUTY_INGREDIENTS)
        size_ml = random.choice([15, 30, 50, 75, 100, 150, 200, 250])
        cruelty_free = random.random() > 0.35
        price = random.randint(*price_range)
        rating = round(random.uniform(3.4, 5.0), 1)
        reviews = random.randint(5, 40000)
        in_stock = random.random() > 0.1

        name = f"{brand} {name_raw}"[:80]
        desc = make_beauty_description(name_raw, brand, subcat, skin_type, ingredient, size_ml, cruelty_free)
        tags = beauty_tags(subcat, skin_type, ingredient, cruelty_free)

        attrs = {
            "skin_type": skin_type,
            "key_ingredient": ingredient,
            "size_ml": size_ml,
            "cruelty_free": cruelty_free,
        }

        records.append({
            "id": f"en3_{pid:05d}",
            "name": name,
            "brand": brand,
            "category": "beauty",
            "subcategory": subcat,
            "price": price,
            "rating": rating,
            "review_count": reviews,
            "in_stock": in_stock,
            "description": desc,
            "attributes": attrs,
            "tags": tags,
        })
    return records


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    out_path = Path(__file__).parent / "products_v3.json"

    print("Generating electronics (1–1500)...")
    elec = make_electronics(1, 1500)

    print("Generating fashion (1501–3000)...")
    fash = make_fashion(1501, 1500)

    print("Generating home_goods (3001–3750)...")
    home = make_home_goods(3001, 750)

    print("Generating sports (3751–4500)...")
    sports = make_sports(3751, 750)

    print("Generating beauty (4501–5000)...")
    beauty = make_beauty(4501, 500)

    all_products = elec + fash + home + sports + beauty

    print(f"Writing {len(all_products)} records to {out_path}...")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_products, f, ensure_ascii=False, indent=2)

    # -----------------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------------
    summary_path = Path(__file__).parent / "products_v3_summary.json"

    from collections import Counter

    cats = Counter(p["category"] for p in all_products)
    brands_all = Counter(p["brand"] for p in all_products)

    avg_price = {}
    for cat in cats:
        prices = [p["price"] for p in all_products if p["category"] == cat]
        avg_price[cat] = round(sum(prices) / len(prices), 2)

    in_stock_count = sum(1 for p in all_products if p["in_stock"])

    summary = {
        "total_count": len(all_products),
        "count_by_category": dict(cats),
        "avg_price_by_category": avg_price,
        "top_10_brands": [b for b, _ in brands_all.most_common(10)],
        "in_stock_count": in_stock_count,
        "in_stock_pct": round(in_stock_count / len(all_products) * 100, 1),
    }

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("Done.")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
