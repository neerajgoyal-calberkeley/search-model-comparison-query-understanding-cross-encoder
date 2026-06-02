"""Generate 5,000 synthetic ecommerce product records across 5 categories."""

import json
import random
from pathlib import Path

random.seed(42)

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def pick(lst):
    return random.choice(lst)

def pick_n(lst, lo, hi):
    return random.sample(lst, k=random.randint(lo, min(hi, len(lst))))

def rand_price(lo, hi):
    endings = [0.99, 0.49, 0.95, 0.00]
    base = random.uniform(lo, hi)
    base = round(base, 0)
    return round(base + pick(endings) - (0 if pick(endings) == 0.00 else 0), 2)

def rand_rating():
    # Skew toward 3.5–4.8
    return round(random.triangular(1.0, 5.0, 4.2), 1)

def rand_reviews():
    # Log-normal distribution
    return int(random.lognormvariate(5.5, 1.8))

def rand_in_stock():
    return random.random() > 0.12  # ~88% in stock


# ---------------------------------------------------------------------------
# ELECTRONICS
# ---------------------------------------------------------------------------

ELEC_BRANDS = [
    "Sony", "Samsung", "Apple", "Bose", "JBL", "LG", "Dell", "HP",
    "Lenovo", "Asus", "Anker", "Jabra", "Sennheiser", "Google", "Amazon",
    "Razer", "Logitech", "Canon", "Nikon", "GoPro", "Philips", "Panasonic",
    "Microsoft", "Acer", "MSI",
]

ELEC_SUBS = {
    "Headphones": {
        "names": [
            "{brand} {adj} Over-Ear Headphones",
            "{brand} Wireless {adj} Headphones",
            "{brand} {adj} Noise-Cancelling Headphones",
            "{brand} {adj} On-Ear Headphones",
            "{brand} True Wireless Earbuds {model}",
            "{brand} {adj} In-Ear Monitors",
        ],
        "adj": ["Studio Pro", "Elite", "Comfort", "Bass+", "HD", "Premier", "Ultra", "Precision", "Clarity", "Sonic"],
        "tags_pool": ["headphones", "wireless", "bluetooth", "noise cancelling", "earbuds", "audio", "stereo", "hi-fi"],
        "attrs": lambda: {
            "connectivity": pick(["Bluetooth 5.0", "Bluetooth 5.2", "Wired 3.5mm", "USB-C", "Wireless 2.4GHz"]),
            "battery_life": pick(["20 hrs", "30 hrs", "40 hrs", "50 hrs", "8 hrs", "12 hrs"]),
            "driver_size": pick(["30mm", "40mm", "50mm", "9.2mm", "10mm"]),
            "color": pick(["Black", "White", "Silver", "Midnight Blue", "Rose Gold", "Space Gray"]),
            "noise_cancellation": pick(["Active", "Passive", "Hybrid ANC", "None"]),
            "weight": f"{random.randint(140, 380)}g",
        },
        "desc": lambda n, b, a: (
            f"The {n} deliver{'' if 'Earbuds' not in n else ''} premium {pick(['crystal-clear', 'immersive', 'rich', 'powerful'])} sound "
            f"engineered for {pick(['audiophiles', 'commuters', 'gamers', 'music lovers', 'professionals'])}. "
            f"Featuring {a.get('noise_cancellation', 'passive')} noise cancellation and {a.get('battery_life', '30 hrs')} battery life, "
            f"they're built for all-day comfort. "
            f"Compatible with iOS and Android via the {b} companion app."
        ),
    },
    "Smartphones": {
        "names": [
            "{brand} {model} 5G",
            "{brand} {model} Pro",
            "{brand} {model} Ultra",
            "{brand} {model} Lite",
            "{brand} {model} Plus",
        ],
        "model": ["X20", "Z9", "A55", "Note12", "Pixel8", "Galaxy S", "Edge+", "V60", "Find X", "Reno10"],
        "adj": [],
        "tags_pool": ["smartphone", "5G", "android", "ios", "mobile phone", "camera phone", "unlocked"],
        "attrs": lambda: {
            "display": pick(["6.1\" AMOLED", "6.4\" OLED", "6.7\" LCD", "6.8\" AMOLED 120Hz", "5.4\" Retina"]),
            "storage": pick(["64GB", "128GB", "256GB", "512GB", "1TB"]),
            "ram": pick(["4GB", "6GB", "8GB", "12GB", "16GB"]),
            "camera": pick(["48MP", "64MP", "108MP", "50MP+12MP", "200MP"]),
            "battery": pick(["4000mAh", "4500mAh", "5000mAh", "5500mAh"]),
            "color": pick(["Phantom Black", "Ivory White", "Sky Blue", "Forest Green", "Titanium"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} packs a {a.get('display', '6.4-inch OLED')} display and a {a.get('camera', '64MP')} camera system "
            f"into a sleek, premium design. "
            f"With {a.get('ram', '8GB')} RAM and {a.get('storage', '128GB')} of storage, multitasking is seamless. "
            f"The {a.get('battery', '5000mAh')} battery with fast-charge support keeps you powered through the day."
        ),
    },
    "Laptops": {
        "names": [
            "{brand} {model} Laptop {spec}",
            "{brand} {model} Notebook",
            "{brand} {model} Pro Laptop",
            "{brand} {model} Ultrabook",
            "{brand} {model} Gaming Laptop",
        ],
        "model": ["ProBook", "IdeaPad", "XPS", "VivoBook", "ThinkPad", "Aspire", "ZenBook", "Spectre", "Inspiron", "Pavilion"],
        "spec": ["14\"", "15.6\"", "13.3\"", "16\"", "17.3\""],
        "adj": [],
        "tags_pool": ["laptop", "notebook", "computer", "ultrabook", "portable", "work from home", "gaming"],
        "attrs": lambda: {
            "processor": pick(["Intel Core i5", "Intel Core i7", "AMD Ryzen 5", "AMD Ryzen 7", "Apple M2", "Intel Core i9"]),
            "ram": pick(["8GB", "16GB", "32GB", "64GB"]),
            "storage": pick(["256GB SSD", "512GB SSD", "1TB SSD", "2TB SSD"]),
            "display": pick(["14\" FHD IPS", "15.6\" 4K OLED", "13.3\" QHD", "16\" FHD 144Hz"]),
            "battery_life": pick(["8 hrs", "10 hrs", "12 hrs", "15 hrs", "18 hrs"]),
            "weight": f"{round(random.uniform(1.2, 2.8), 1)}kg",
        },
        "desc": lambda n, b, a: (
            f"The {n} is powered by an {a.get('processor', 'Intel Core i7')} with {a.get('ram', '16GB')} RAM "
            f"and a {a.get('storage', '512GB SSD')} for lightning-fast performance. "
            f"Its {a.get('display', '15.6-inch FHD')} display delivers vivid visuals for work and entertainment. "
            f"Up to {a.get('battery_life', '10 hrs')} of battery life keeps you productive on the go."
        ),
    },
    "Tablets": {
        "names": [
            "{brand} {model} Tablet",
            "{brand} {model} Tab {spec}",
            "{brand} {model} Pad",
            "{brand} Tab {model}",
        ],
        "model": ["Pro", "Air", "Lite", "Ultra", "S8", "M6", "Fire", "MediaPad"],
        "spec": ["10\"", "11\"", "12.9\"", "8.7\"", "13.5\""],
        "adj": [],
        "tags_pool": ["tablet", "ipad", "android tablet", "drawing tablet", "e-reader", "portable display"],
        "attrs": lambda: {
            "display": pick(["10.1\" LCD", "11\" OLED", "12.9\" Liquid Retina", "8.7\" FHD"]),
            "storage": pick(["32GB", "64GB", "128GB", "256GB"]),
            "battery": pick(["7000mAh", "8200mAh", "10000mAh", "11000mAh"]),
            "connectivity": pick(["Wi-Fi", "Wi-Fi + Cellular", "5G"]),
            "os": pick(["iPadOS 17", "Android 13", "Android 14", "Fire OS"]),
            "color": pick(["Space Gray", "Silver", "Black", "Blue", "Green"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} features a {a.get('display', '11-inch OLED')} display perfect for streaming, reading, and creative work. "
            f"Running on {a.get('os', 'Android 14')} with {a.get('connectivity', 'Wi-Fi')} connectivity, "
            f"it's your all-in-one portable companion. "
            f"Paired with {b} accessories for a complete productivity setup."
        ),
    },
    "Cameras": {
        "names": [
            "{brand} {model} Mirrorless Camera",
            "{brand} {model} DSLR Camera",
            "{brand} {model} Action Camera",
            "{brand} {model} Point & Shoot",
            "{brand} {model} Vlogging Camera",
        ],
        "model": ["Alpha", "EOS R", "Z6", "OM-5", "HERO12", "PowerShot", "Lumix", "Fuji X"],
        "adj": [],
        "tags_pool": ["camera", "photography", "mirrorless", "DSLR", "4K video", "vlogging", "action cam"],
        "attrs": lambda: {
            "sensor": pick(["24MP Full Frame", "20MP APS-C", "45MP Full Frame", "12MP 1/2.3\"", "26MP APS-C"]),
            "video": pick(["4K 30fps", "4K 60fps", "8K 30fps", "1080p 120fps", "4K 120fps"]),
            "stabilization": pick(["5-axis IBIS", "OIS", "Digital EIS", "None"]),
            "battery_shots": f"{random.randint(200, 900)} shots",
            "weight": f"{random.randint(130, 860)}g",
            "color": pick(["Black", "Silver", "Black & Silver"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} packs a {a.get('sensor', '24MP')} sensor capable of recording {a.get('video', '4K 30fps')} video "
            f"with {a.get('stabilization', '5-axis IBIS')} for silky smooth footage. "
            f"Designed for both beginners and professionals, it offers intuitive controls and excellent low-light performance. "
            f"Get up to {a.get('battery_shots', '400 shots')} per charge."
        ),
    },
    "Smart Home": {
        "names": [
            "{brand} Smart {device} Hub",
            "{brand} {device} Smart Plug",
            "{brand} Smart {device}",
            "{brand} WiFi {device}",
        ],
        "device": ["Speaker", "Display", "Doorbell", "Thermostat", "Light Bulb", "Security Camera", "Lock", "Switch"],
        "adj": [],
        "tags_pool": ["smart home", "alexa", "google home", "wifi", "voice control", "automation", "iot"],
        "attrs": lambda: {
            "voice_assistant": pick(["Alexa", "Google Assistant", "Siri", "Alexa & Google"]),
            "connectivity": pick(["Wi-Fi 6", "Zigbee", "Z-Wave", "Bluetooth + Wi-Fi", "Wi-Fi 5"]),
            "color": pick(["White", "Black", "Charcoal", "Sand"]),
            "power": pick(["Wired", "Battery", "Solar", "USB-C"]),
            "hub_required": pick(["No", "Yes", "Optional"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} integrates seamlessly with {a.get('voice_assistant', 'Alexa')} for hands-free control of your home. "
            f"Using {a.get('connectivity', 'Wi-Fi')} connectivity, setup takes under two minutes via the {b} app. "
            f"Works with hundreds of smart home devices for a fully automated living experience."
        ),
    },
    "Gaming": {
        "names": [
            "{brand} {model} Gaming Mouse",
            "{brand} {model} Mechanical Keyboard",
            "{brand} {model} Gaming Headset",
            "{brand} {model} Gaming Monitor",
            "{brand} {model} Controller",
            "{brand} {model} Gaming Chair",
        ],
        "model": ["Pro X", "Elite", "Viper", "DeathAdder", "Apex", "G Pro", "Huntsman", "Arctis", "Kraken"],
        "adj": [],
        "tags_pool": ["gaming", "rgb", "esports", "mechanical keyboard", "gaming mouse", "fps", "streaming"],
        "attrs": lambda: {
            "dpi": pick(["16000 DPI", "25600 DPI", "8000 DPI", "20000 DPI", "12000 DPI"]),
            "rgb": pick(["RGB Chroma", "RGB", "16.8M color RGB", "No RGB"]),
            "connectivity": pick(["Wired USB", "Wireless 2.4GHz", "Wired + Wireless", "Bluetooth"]),
            "color": pick(["Black", "White", "Black & Green", "Black & Red"]),
            "polling_rate": pick(["125Hz", "500Hz", "1000Hz", "8000Hz"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is engineered for competitive gamers demanding precision and speed. "
            f"Featuring {a.get('rgb', 'RGB')} lighting and {a.get('connectivity', 'Wired USB')} connectivity "
            f"for zero-latency performance. "
            f"Compatible with PC, Mac, and major gaming consoles."
        ),
    },
    "Wearables": {
        "names": [
            "{brand} {model} Smartwatch",
            "{brand} {model} Fitness Tracker",
            "{brand} {model} Smart Band",
            "{brand} {model} GPS Watch",
        ],
        "model": ["Watch", "Band", "Fit", "Sense", "Versa", "Fenix", "Forerunner", "Vivoactive"],
        "adj": [],
        "tags_pool": ["smartwatch", "fitness tracker", "heart rate", "gps", "sleep tracking", "wearable", "health"],
        "attrs": lambda: {
            "display": pick(["1.4\" AMOLED", "1.2\" LCD", "1.6\" OLED", "0.95\" OLED"]),
            "battery_life": pick(["5 days", "7 days", "14 days", "21 days", "2 days"]),
            "water_resistance": pick(["5ATM", "3ATM", "10ATM", "IP68"]),
            "sensors": pick(["HR + SpO2 + GPS", "HR + GPS", "HR + SpO2 + ECG", "HR only"]),
            "color": pick(["Midnight", "Starlight", "Graphite", "Pink", "Blue", "Green"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} tracks your health 24/7 with {a.get('sensors', 'HR + SpO2 + GPS')} monitoring. "
            f"Its {a.get('display', '1.4-inch AMOLED')} display is easily readable in direct sunlight, "
            f"and the {a.get('water_resistance', '5ATM')} water resistance means you never have to take it off. "
            f"Battery lasts up to {a.get('battery_life', '7 days')} on a single charge."
        ),
    },
    "Speakers": {
        "names": [
            "{brand} {model} Bluetooth Speaker",
            "{brand} {model} Portable Speaker",
            "{brand} Soundbar {model}",
            "{brand} {model} Home Speaker",
            "{brand} {model} Party Speaker",
        ],
        "model": ["Charge", "Flip", "Xtreme", "Boom", "Pulse", "Go", "Clip", "Revolve"],
        "adj": [],
        "tags_pool": ["speaker", "bluetooth speaker", "portable audio", "soundbar", "bass", "wireless", "waterproof"],
        "attrs": lambda: {
            "wattage": pick(["10W", "20W", "30W", "60W", "100W", "200W"]),
            "battery_life": pick(["8 hrs", "12 hrs", "20 hrs", "24 hrs", "30 hrs"]),
            "waterproof": pick(["IP67", "IP68", "IPX5", "IPX7", "Not rated"]),
            "connectivity": pick(["Bluetooth 5.0", "Bluetooth 5.2", "Wi-Fi + Bluetooth", "AirPlay 2 + Bluetooth"]),
            "color": pick(["Black", "Blue", "Red", "Teal", "Sand", "Camo"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} delivers {a.get('wattage', '20W')} of powerful, room-filling sound with deep bass. "
            f"With {a.get('waterproof', 'IP67')} waterproofing and {a.get('battery_life', '12 hrs')} battery life, "
            f"it's perfect for outdoor adventures. "
            f"Connect via {a.get('connectivity', 'Bluetooth 5.0')} for seamless pairing with any device."
        ),
    },
    "Monitors": {
        "names": [
            "{brand} {spec} {type} Monitor",
            "{brand} {spec} Gaming Monitor",
            "{brand} {spec} 4K Monitor",
            "{brand} {spec} Curved Monitor",
            "{brand} Ultrawide {spec} Monitor",
        ],
        "spec": ["24\"", "27\"", "32\"", "34\"", "27\" QHD", "32\" 4K"],
        "type": ["IPS", "VA", "OLED", "Mini-LED"],
        "adj": [],
        "tags_pool": ["monitor", "display", "4K", "gaming monitor", "ultrawide", "HDR", "144hz"],
        "attrs": lambda: {
            "resolution": pick(["1920x1080", "2560x1440", "3840x2160", "3440x1440", "5120x2160"]),
            "refresh_rate": pick(["60Hz", "75Hz", "144Hz", "165Hz", "240Hz", "360Hz"]),
            "panel": pick(["IPS", "VA", "OLED", "Mini-LED IPS", "TN"]),
            "hdr": pick(["HDR400", "HDR600", "HDR1000", "True HDR", "None"]),
            "ports": pick(["HDMI 2.0 + DP 1.4", "HDMI 2.1 + DP 1.4", "USB-C + HDMI + DP", "4x USB-C"]),
            "response_time": pick(["1ms", "4ms", "0.5ms", "1ms GtG"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} features a {a.get('resolution', '2560x1440')} {a.get('panel', 'IPS')} panel "
            f"with a blazing {a.get('refresh_rate', '144Hz')} refresh rate for ultra-smooth visuals. "
            f"{a.get('hdr', 'HDR400')} support ensures stunning contrast and color accuracy. "
            f"Connectivity includes {a.get('ports', 'HDMI 2.0 + DP 1.4')} for versatile device hookup."
        ),
    },
}

def gen_electronics(idx):
    sub = pick(list(ELEC_SUBS.keys()))
    data = ELEC_SUBS[sub]
    brand = pick(ELEC_BRANDS)
    tmpl = pick(data["names"])

    replacements = {"brand": brand}
    for key in ["adj", "model", "spec", "type", "device"]:
        pool = data.get(key, [])
        if pool:
            replacements[key] = pick(pool)
        elif key in tmpl:
            replacements[key] = ""

    name = tmpl.format(**replacements).strip().replace("  ", " ")
    attrs = data["attrs"]()
    desc = data["desc"](name, brand, attrs)
    tags = pick_n(data["tags_pool"], 3, 5)

    price = rand_price(9.99, 1999.99)
    # weight cheaper items more
    if random.random() < 0.5:
        price = rand_price(9.99, 299.99)

    return {
        "id": f"P-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "Electronics",
        "subcategory": sub,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_in_stock(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ---------------------------------------------------------------------------
# FASHION
# ---------------------------------------------------------------------------

FASHION_BRANDS = [
    "Nike", "Adidas", "Zara", "H&M", "Levi's", "Gap", "Calvin Klein",
    "Tommy Hilfiger", "Ralph Lauren", "Uniqlo", "Gucci", "Puma",
    "Under Armour", "Reebok", "New Balance", "Columbia", "Patagonia",
    "Vans", "Converse", "Coach", "Kate Spade", "Fossil", "Timberland",
    "Carhartt", "Wrangler",
]

FASHION_SUBS = {
    "T-Shirts": {
        "names": [
            "{brand} Classic {adj} T-Shirt",
            "{brand} {adj} Graphic Tee",
            "{brand} Everyday {adj} T-Shirt",
            "{brand} {adj} Crew Neck Tee",
        ],
        "adj": ["Cotton", "Premium", "Vintage", "Essential", "Slim Fit", "Relaxed", "Oversized"],
        "tags_pool": ["t-shirt", "tee", "casual wear", "cotton", "graphic tee", "unisex"],
        "attrs": lambda: {
            "material": pick(["100% Cotton", "95% Cotton 5% Elastane", "Organic Cotton", "Pima Cotton", "Poly-Cotton Blend"]),
            "fit": pick(["Slim Fit", "Regular Fit", "Relaxed Fit", "Oversized"]),
            "color": pick(["White", "Black", "Navy", "Gray", "Red", "Green", "Blue", "Pink", "Yellow"]),
            "size_range": "XS-3XL",
            "care": "Machine Wash Cold",
        },
        "desc": lambda n, b, a: (
            f"The {n} is crafted from {a.get('material', '100% Cotton')} for all-day comfort and breathability. "
            f"Available in a {a.get('fit', 'Regular Fit')} silhouette, it pairs effortlessly with any outfit. "
            f"Machine washable and built to keep its shape wear after wear."
        ),
    },
    "Jeans": {
        "names": [
            "{brand} {adj} Jeans",
            "{brand} {adj} Denim Pants",
            "{brand} {adj} Skinny Jeans",
            "{brand} {adj} Straight-Leg Jeans",
            "{brand} {adj} Relaxed Fit Jeans",
        ],
        "adj": ["501", "511", "512", "Slim", "Skinny", "Straight", "Bootcut", "Athletic", "Distressed", "High-Rise"],
        "tags_pool": ["jeans", "denim", "pants", "bottoms", "stretch denim", "casual"],
        "attrs": lambda: {
            "material": pick(["100% Cotton Denim", "Stretch Denim 98% Cotton 2% Elastane", "Selvedge Denim"]),
            "fit": pick(["Slim", "Skinny", "Straight", "Bootcut", "Relaxed", "Tapered"]),
            "rise": pick(["Mid-Rise", "High-Rise", "Low-Rise"]),
            "color": pick(["Indigo Blue", "Dark Wash", "Light Wash", "Black", "Stone Wash", "Raw Denim"]),
            "size_range": "28x30 – 40x34",
        },
        "desc": lambda n, b, a: (
            f"The {n} are made from {a.get('material', 'Stretch Denim')} for the perfect balance of style and comfort. "
            f"The {a.get('rise', 'Mid-Rise')} {a.get('fit', 'Slim')} cut flatters all body types. "
            f"Built with reinforced stitching at stress points for lasting durability."
        ),
    },
    "Dresses": {
        "names": [
            "{brand} {adj} Midi Dress",
            "{brand} {adj} Wrap Dress",
            "{brand} {adj} Maxi Dress",
            "{brand} {adj} Mini Dress",
            "{brand} {adj} Bodycon Dress",
            "{brand} {adj} A-Line Dress",
        ],
        "adj": ["Floral", "Striped", "Solid", "Printed", "Linen", "Silk-Touch", "Boho", "Elegant", "Casual"],
        "tags_pool": ["dress", "women's fashion", "midi", "maxi", "summer dress", "formal", "casual dress"],
        "attrs": lambda: {
            "material": pick(["Chiffon", "Linen", "Jersey Knit", "Satin", "Viscose", "Silk Blend"]),
            "silhouette": pick(["A-Line", "Wrap", "Bodycon", "Shift", "Fit & Flare"]),
            "length": pick(["Mini", "Midi", "Maxi", "Knee-Length"]),
            "color": pick(["Floral Print", "Navy", "White", "Black", "Dusty Rose", "Sage Green", "Burgundy", "Terracotta"]),
            "closure": pick(["Zip Back", "Button Front", "Tie Wrap", "Pullover"]),
            "size_range": "XS-XXL",
        },
        "desc": lambda n, b, a: (
            f"The {n} flows beautifully in {a.get('material', 'Chiffon')} with a flattering {a.get('silhouette', 'A-Line')} silhouette. "
            f"At {a.get('length', 'Midi')} length, it transitions seamlessly from day to evening. "
            f"The {a.get('closure', 'Zip Back')} closure ensures a secure, customizable fit."
        ),
    },
    "Sneakers": {
        "names": [
            "{brand} {model} Sneakers",
            "{brand} {model} Casual Shoes",
            "{brand} {model} Low-Top Sneakers",
            "{brand} {model} High-Top Sneakers",
            "{brand} {model} Lifestyle Shoes",
        ],
        "model": ["Air Max", "Ultra Boost", "Chuck Taylor", "Stan Smith", "Air Force 1", "Superstar",
                  "Old Skool", "Gel-Lyte", "574", "Suede"],
        "adj": [],
        "tags_pool": ["sneakers", "shoes", "casual shoes", "streetwear", "athletic", "leather shoes"],
        "attrs": lambda: {
            "upper_material": pick(["Canvas", "Leather", "Mesh + Synthetic", "Suede", "Knit"]),
            "sole": pick(["Rubber Outsole", "Gum Sole", "EVA Midsole", "Boost Foam", "React Foam"]),
            "closure": pick(["Lace-Up", "Slip-On", "Velcro + Lace"]),
            "color": pick(["White", "Black", "White/Red", "Navy/White", "All Black", "Triple White", "Colorblock"]),
            "size_range": "US 5–15",
            "gender": pick(["Men's", "Women's", "Unisex"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} feature a {a.get('upper_material', 'Canvas')} upper and {a.get('sole', 'Rubber Outsole')} "
            f"for long-lasting comfort and iconic style. "
            f"The {a.get('closure', 'Lace-Up')} design ensures a snug, supportive fit. "
            f"A wardrobe staple that pairs with everything from jeans to sweats."
        ),
    },
    "Running Shoes": {
        "names": [
            "{brand} {model} Running Shoes",
            "{brand} {model} Road Running Shoes",
            "{brand} {model} Trail Running Shoes",
            "{brand} {model} Performance Runners",
        ],
        "model": ["Pegasus", "Ghost", "Gel-Nimbus", "Fresh Foam", "Kinvara", "Clifton", "Bondi", "Wave Rider"],
        "adj": [],
        "tags_pool": ["running shoes", "marathon", "trail running", "athletic footwear", "cushioning", "performance"],
        "attrs": lambda: {
            "cushioning": pick(["Max Cushion", "Moderate Cushion", "Minimal", "Responsive"]),
            "drop": pick(["0mm", "4mm", "8mm", "10mm", "12mm"]),
            "terrain": pick(["Road", "Trail", "Road/Trail", "Track"]),
            "upper": pick(["Engineered Mesh", "Knit Mesh", "Woven", "Breathable Mesh"]),
            "color": pick(["Black/White", "Blue/Orange", "Pink/White", "Neon Green", "Red/Black", "Gray/Yellow"]),
            "size_range": "US 5–15",
        },
        "desc": lambda n, b, a: (
            f"The {n} are built for {a.get('terrain', 'Road')} running with {a.get('cushioning', 'Moderate Cushion')} "
            f"and a {a.get('drop', '8mm')} heel drop for natural stride. "
            f"The {a.get('upper', 'Engineered Mesh')} upper provides breathability and a secure locked-in feel. "
            f"Ideal for daily training, tempo runs, and race day."
        ),
    },
    "Jackets": {
        "names": [
            "{brand} {adj} Jacket",
            "{brand} {adj} Puffer Jacket",
            "{brand} {adj} Windbreaker",
            "{brand} {adj} Rain Jacket",
            "{brand} {adj} Fleece Jacket",
            "{brand} {adj} Bomber Jacket",
        ],
        "adj": ["Down-Fill", "Lightweight", "Waterproof", "Insulated", "Performance", "Heritage", "Tech", "Quilted"],
        "tags_pool": ["jacket", "outerwear", "puffer", "windbreaker", "rain jacket", "fleece", "winter coat"],
        "attrs": lambda: {
            "material": pick(["Nylon Shell / Down Fill", "Polyester", "Gore-Tex", "Fleece", "Wool Blend"]),
            "insulation": pick(["700-fill Down", "Synthetic PrimaLoft", "Fleece", "None"]),
            "water_resistance": pick(["DWR Coating", "Waterproof", "Water-Resistant", "Not Rated"]),
            "closure": pick(["Full Zip", "Half Zip", "Snap Buttons", "Hidden Zip"]),
            "color": pick(["Black", "Navy", "Olive", "Red", "Gray", "Tan", "Forest Green", "Puffer Blue"]),
            "size_range": "XS-3XL",
        },
        "desc": lambda n, b, a: (
            f"The {n} is constructed from {a.get('material', 'Nylon Shell / Down Fill')} "
            f"with {a.get('water_resistance', 'DWR Coating')} for all-weather protection. "
            f"Lightweight and packable, it stuffs into its own chest pocket for easy travel. "
            f"A {a.get('closure', 'Full Zip')} front and adjustable hem seal in warmth on the coldest days."
        ),
    },
    "Hoodies": {
        "names": [
            "{brand} {adj} Hoodie",
            "{brand} {adj} Pullover Hoodie",
            "{brand} {adj} Zip-Up Hoodie",
            "{brand} {adj} Fleece Hoodie",
        ],
        "adj": ["Classic", "Tech Fleece", "Essential", "Vintage", "Club", "Premium", "Heavyweight"],
        "tags_pool": ["hoodie", "sweatshirt", "fleece", "pullover", "casual", "streetwear", "athleisure"],
        "attrs": lambda: {
            "material": pick(["80% Cotton 20% Polyester", "French Terry", "Tech Fleece", "Heavyweight 400GSM Cotton"]),
            "closure": pick(["Pullover", "Full Zip", "Half Zip"]),
            "pocket": pick(["Kangaroo Pocket", "Zip Pocket", "No Pocket"]),
            "color": pick(["Black", "White", "Gray", "Navy", "Burgundy", "Forest Green", "Pink", "Beige"]),
            "fit": pick(["Regular", "Slim", "Oversized", "Relaxed"]),
            "size_range": "XS-3XL",
        },
        "desc": lambda n, b, a: (
            f"The {n} is made from {a.get('material', '80% Cotton 20% Polyester')} for a soft, cozy feel. "
            f"Featuring a {a.get('pocket', 'Kangaroo Pocket')} and {a.get('closure', 'Pullover')} design, "
            f"it's your go-to layering piece for cooler days. "
            f"The {a.get('fit', 'Regular')} fit works great on its own or under a jacket."
        ),
    },
    "Handbags": {
        "names": [
            "{brand} {adj} Tote Bag",
            "{brand} {adj} Shoulder Bag",
            "{brand} {adj} Crossbody Bag",
            "{brand} {adj} Clutch",
            "{brand} {adj} Backpack Purse",
            "{brand} {adj} Satchel",
        ],
        "adj": ["Leather", "Vegan Leather", "Canvas", "Woven", "Quilted", "Structured", "Mini", "Oversized"],
        "tags_pool": ["handbag", "purse", "tote", "shoulder bag", "crossbody", "leather bag", "women's accessories"],
        "attrs": lambda: {
            "material": pick(["Full-Grain Leather", "Vegan Leather", "Canvas", "Quilted Nylon", "Woven Straw"]),
            "interior": pick(["1 main zip compartment", "2 compartments + zip pocket", "3 interior pockets"]),
            "strap": pick(["Removable Shoulder Strap", "Chain Strap", "Top Handle Only", "Adjustable Crossbody Strap"]),
            "hardware": pick(["Gold-tone", "Silver-tone", "Antique Brass", "Gunmetal"]),
            "color": pick(["Tan", "Black", "White", "Camel", "Cognac", "Red", "Navy", "Blush"]),
            "dimensions": f'{random.randint(10,18)}"W x {random.randint(8,14)}"H',
        },
        "desc": lambda n, b, a: (
            f"The {n} is crafted from {a.get('material', 'Full-Grain Leather')} with {a.get('hardware', 'Gold-tone')} hardware "
            f"for a polished, timeless look. "
            f"The interior features {a.get('interior', '2 compartments + zip pocket')} to keep your essentials organized. "
            f"Comes with a {a.get('strap', 'Removable Shoulder Strap')} for versatile carrying options."
        ),
    },
    "Sunglasses": {
        "names": [
            "{brand} {model} Sunglasses",
            "{brand} {model} Polarized Sunglasses",
            "{brand} {model} Sport Sunglasses",
            "{brand} {model} Aviator Sunglasses",
            "{brand} {model} Wayfarer Sunglasses",
        ],
        "model": ["Classic", "Retro", "Sport Pro", "Aviator 50", "Clubmaster", "Ray-Style", "Shield"],
        "adj": [],
        "tags_pool": ["sunglasses", "UV protection", "polarized", "eyewear", "shades", "fashion accessories"],
        "attrs": lambda: {
            "lens": pick(["Polarized", "UV400", "Mirrored Polarized", "Photochromic", "Non-Polarized UV400"]),
            "frame_material": pick(["Acetate", "Metal", "TR-90 Nylon", "Titanium"]),
            "frame_shape": pick(["Aviator", "Wayfarer", "Round", "Cat-Eye", "Shield", "Rectangle", "Oval"]),
            "color": pick(["Black/Smoke", "Gold/Brown", "Tortoise/Green", "Silver/Blue Mirror", "Black/Rose Gold"]),
            "fit": pick(["Small", "Medium", "Large"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} combine {a.get('frame_material', 'Acetate')} frames with {a.get('lens', 'Polarized')} lenses "
            f"for superior clarity and protection. "
            f"The {a.get('frame_shape', 'Aviator')} shape suits most face types for a universally flattering look. "
            f"Includes a hard case and cleaning cloth."
        ),
    },
    "Watches": {
        "names": [
            "{brand} {model} Watch",
            "{brand} {model} Chronograph Watch",
            "{brand} {model} Automatic Watch",
            "{brand} {model} Field Watch",
            "{brand} {model} Dress Watch",
        ],
        "model": ["Classic", "Heritage", "Pilot", "Diver 200", "Explorer", "Sapphire", "Vintage"],
        "adj": [],
        "tags_pool": ["watch", "timepiece", "chronograph", "automatic", "luxury watch", "men's watch", "women's watch"],
        "attrs": lambda: {
            "movement": pick(["Quartz", "Automatic", "Hand-Wind Mechanical", "Solar Quartz"]),
            "case_material": pick(["Stainless Steel", "Titanium", "Rose Gold PVD", "Brushed Steel"]),
            "case_diameter": f"{random.randint(36,44)}mm",
            "water_resistance": pick(["30m", "50m", "100m", "200m", "300m"]),
            "strap": pick(["Leather Band", "Stainless Bracelet", "NATO Strap", "Rubber Strap", "Mesh Bracelet"]),
            "crystal": pick(["Sapphire Crystal", "Mineral Crystal", "Hardlex Crystal"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} houses a precise {a.get('movement', 'Quartz')} movement in a {a.get('case_material', 'Stainless Steel')} "
            f"{a.get('case_diameter', '40mm')} case with {a.get('crystal', 'Sapphire Crystal')} glass. "
            f"Water resistant to {a.get('water_resistance', '100m')}, it's as practical as it is elegant. "
            f"The {a.get('strap', 'Leather Band')} adds a refined finishing touch."
        ),
    },
}

def gen_fashion(idx):
    sub = pick(list(FASHION_SUBS.keys()))
    data = FASHION_SUBS[sub]
    brand = pick(FASHION_BRANDS)
    tmpl = pick(data["names"])

    replacements = {"brand": brand}
    for key in ["adj", "model"]:
        pool = data.get(key, [])
        if pool:
            replacements[key] = pick(pool)
        elif key in tmpl:
            replacements[key] = ""

    name = tmpl.format(**replacements).strip().replace("  ", " ")
    attrs = data["attrs"]()
    desc = data["desc"](name, brand, attrs)
    tags = pick_n(data["tags_pool"], 3, 5)

    price = rand_price(4.99, 499.99)
    if random.random() < 0.6:
        price = rand_price(14.99, 149.99)

    return {
        "id": f"P-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "Fashion",
        "subcategory": sub,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_in_stock(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ---------------------------------------------------------------------------
# HOME
# ---------------------------------------------------------------------------

HOME_BRANDS = [
    "IKEA", "Cuisinart", "KitchenAid", "Dyson", "Rubbermaid", "OXO",
    "Calphalon", "Le Creuset", "Instant Pot", "Pyrex", "Lodge", "All-Clad",
    "Shark", "iRobot", "Philips", "Breville", "Nespresso", "Keurig",
    "Vitamix", "Ninja", "Hamilton Beach", "Casper", "Purple", "Parachute",
    "Crate & Barrel",
]

HOME_SUBS = {
    "Cookware": {
        "names": [
            "{brand} {adj} {piece}",
            "{brand} {piece} Set",
            "{brand} {adj} {piece} Set",
            "{brand} Hard-Anodized {piece}",
        ],
        "piece": ["Skillet", "Saucepan", "Dutch Oven", "Wok", "Frying Pan", "Grill Pan",
                  "Stock Pot", "Cookware Set", "Saute Pan"],
        "adj": ["Nonstick", "Stainless Steel", "Cast Iron", "Ceramic", "Tri-Ply", "Carbon Steel"],
        "tags_pool": ["cookware", "nonstick", "kitchen", "cooking", "oven safe", "induction compatible"],
        "attrs": lambda: {
            "material": pick(["Hard-Anodized Aluminum", "Stainless Steel", "Cast Iron", "Ceramic", "Carbon Steel"]),
            "coating": pick(["PTFE Nonstick", "Ceramic Nonstick", "Enamel Coated", "Uncoated"]),
            "compatibility": pick(["All Stovetops inc. Induction", "Gas & Electric", "All Stovetops"]),
            "oven_safe_to": pick(["350°F", "400°F", "450°F", "500°F"]),
            "dishwasher_safe": pick(["Yes", "No", "Hand Wash Recommended"]),
            "color": pick(["Black", "Silver", "Red", "Blue", "Teal", "Matte Black"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is constructed from {a.get('material', 'Hard-Anodized Aluminum')} "
            f"with a durable {a.get('coating', 'PTFE Nonstick')} coating for effortless food release. "
            f"Compatible with {a.get('compatibility', 'All Stovetops inc. Induction')}, "
            f"it's oven safe up to {a.get('oven_safe_to', '450°F')}. "
            f"Dishwasher safe: {a.get('dishwasher_safe', 'No')}."
        ),
    },
    "Bedding": {
        "names": [
            "{brand} {adj} {piece}",
            "{brand} {adj} {piece} Set",
            "{brand} {piece} — {adj}",
        ],
        "piece": ["Comforter", "Sheet Set", "Duvet Cover", "Pillow", "Mattress Pad",
                  "Weighted Blanket", "Quilt", "Bed-in-a-Bag"],
        "adj": ["Cotton Percale", "Bamboo", "Linen", "Organic Cotton", "Microfiber", "Down Alternative", "300TC", "500TC"],
        "tags_pool": ["bedding", "sheets", "comforter", "duvet", "pillow", "sleep", "bedroom"],
        "attrs": lambda: {
            "material": pick(["100% Organic Cotton", "Bamboo Viscose", "Microfiber", "French Linen", "Percale Cotton"]),
            "thread_count": pick(["200TC", "300TC", "400TC", "500TC", "800TC"]),
            "fill_power": pick(["N/A", "600FP Down", "700FP Down", "Synthetic Fill"]),
            "size": pick(["Twin", "Full", "Queen", "King", "Cal King"]),
            "color": pick(["White", "Ivory", "Gray", "Navy", "Sage Green", "Blush", "Charcoal"]),
            "care": "Machine Wash Cold, Tumble Dry Low",
        },
        "desc": lambda n, b, a: (
            f"The {n} is woven from {a.get('material', '100% Organic Cotton')} with a {a.get('thread_count', '300TC')} "
            f"for a crisp, cool feel. "
            f"Available in {a.get('size', 'Queen')} size in {a.get('color', 'White')} and several colorways. "
            f"OEKO-TEX certified and {a.get('care', 'Machine Wash Cold')}."
        ),
    },
    "Furniture": {
        "names": [
            "{brand} {adj} {piece}",
            "{brand} {piece} — {adj}",
            "{brand} {piece} with {feature}",
        ],
        "piece": ["Bookshelf", "Coffee Table", "Side Table", "Dresser", "TV Stand",
                  "Bar Cart", "Storage Ottoman", "Accent Chair", "Desk"],
        "feature": ["Storage", "Shelves", "Drawer", "Wheels", "Glass Top"],
        "adj": ["Modern", "Rustic", "Mid-Century", "Industrial", "Minimalist", "Farmhouse", "Scandinavian"],
        "tags_pool": ["furniture", "living room", "bedroom", "home decor", "modern", "storage"],
        "attrs": lambda: {
            "material": pick(["Solid Wood", "MDF + Veneer", "Metal Frame + Wood", "Engineered Wood", "Acacia Wood"]),
            "finish": pick(["White", "Walnut", "Oak", "Black", "Natural", "Espresso", "Gray"]),
            "dimensions": f"{random.randint(24,72)}\"W x {random.randint(12,36)}\"D x {random.randint(18,72)}\"H",
            "assembly": pick(["Required", "Minimal Assembly", "No Assembly"]),
            "weight_capacity": f"{random.randint(50,500)} lbs",
        },
        "desc": lambda n, b, a: (
            f"The {n} is crafted from {a.get('material', 'Solid Wood')} with a {a.get('finish', 'Walnut')} finish "
            f"that complements any interior style. "
            f"Dimensions: {a.get('dimensions', '48in W x 16in D x 30in H')} — ideal for most living spaces. "
            f"Supports up to {a.get('weight_capacity', '200 lbs')}; {a.get('assembly', 'Required')}."
        ),
    },
    "Lighting": {
        "names": [
            "{brand} {adj} {type}",
            "{brand} {type} — {adj}",
            "{brand} LED {type}",
        ],
        "type": ["Floor Lamp", "Table Lamp", "Pendant Light", "Ceiling Fan with Light",
                 "Wall Sconce", "Desk Lamp", "LED Strip Light", "Smart Bulb"],
        "adj": ["Modern", "Industrial", "Arc", "Adjustable", "Dimmable", "Smart", "Nordic"],
        "tags_pool": ["lighting", "lamp", "LED", "smart light", "home decor", "dimmable", "ceiling light"],
        "attrs": lambda: {
            "bulb_type": pick(["LED E26", "LED GU10", "Smart LED", "Integrated LED", "Incandescent E26"]),
            "lumens": pick(["400lm", "800lm", "1200lm", "1600lm", "2400lm"]),
            "color_temp": pick(["2700K Warm White", "3000K Soft White", "4000K Cool White", "5000K Daylight", "Tunable 2700K–6500K"]),
            "dimmable": pick(["Yes", "No", "Smart Dimming"]),
            "finish": pick(["Matte Black", "Brushed Nickel", "Brass", "White", "Chrome"]),
            "shade_material": pick(["Linen", "Metal", "Glass", "Fabric", "N/A"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} uses {a.get('bulb_type', 'LED E26')} technology to emit {a.get('lumens', '800lm')} "
            f"of {a.get('color_temp', '2700K Warm White')} light. "
            f"The {a.get('finish', 'Matte Black')} finish and {a.get('shade_material', 'Linen')} shade add a designer touch. "
            f"Dimmable: {a.get('dimmable', 'Yes')}."
        ),
    },
    "Small Appliances": {
        "names": [
            "{brand} {adj} {appliance}",
            "{brand} {appliance} {spec}",
            "{brand} {appliance}",
        ],
        "appliance": ["Air Fryer", "Coffee Maker", "Blender", "Toaster Oven", "Instant Pot",
                      "Stand Mixer", "Food Processor", "Juicer", "Electric Kettle", "Waffle Maker",
                      "Rice Cooker", "Espresso Machine"],
        "spec": ["Pro", "Plus", "Deluxe", "XL", "Smart", "Digital"],
        "adj": ["Digital", "Smart", "Compact", "Professional", "12-Cup", "6-Qt"],
        "tags_pool": ["kitchen appliance", "cooking", "coffee", "blender", "air fryer", "instant pot", "smart kitchen"],
        "attrs": lambda: {
            "capacity": pick(["1.5L", "2L", "3L", "4L", "5L", "6L", "8L", "12 cups"]),
            "wattage": pick(["800W", "1000W", "1200W", "1500W", "1800W", "2000W"]),
            "settings": pick(["3 speed settings", "7 preset programs", "10 speed + pulse", "Manual + Auto"]),
            "color": pick(["Black", "Silver", "White", "Red", "Empire Red", "Matte Black"]),
            "dishwasher_safe_parts": pick(["Yes", "Some parts", "No"]),
            "warranty": pick(["1-Year", "3-Year", "Limited Lifetime"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} operates at {a.get('wattage', '1200W')} with a {a.get('capacity', '4L')} capacity "
            f"— perfect for families and meal preppers. "
            f"Choose from {a.get('settings', '7 preset programs')} for versatile cooking results. "
            f"Backed by a {a.get('warranty', '1-Year')} warranty and removable dishwasher-safe parts."
        ),
    },
    "Bath": {
        "names": [
            "{brand} {adj} {item}",
            "{brand} {item} Set",
            "{brand} {adj} {item} Set",
        ],
        "item": ["Bath Towel", "Hand Towel", "Shower Curtain", "Bath Mat", "Towel Set", "Bath Rug"],
        "adj": ["Egyptian Cotton", "Turkish Cotton", "Bamboo", "Quick-Dry", "Plush", "Waffle-Weave"],
        "tags_pool": ["bath", "towel", "bathroom", "cotton", "shower curtain", "bath mat", "home essentials"],
        "attrs": lambda: {
            "material": pick(["100% Egyptian Cotton", "Turkish Cotton", "Bamboo-Cotton Blend", "Microfiber"]),
            "gsm": pick(["400 GSM", "500 GSM", "600 GSM", "700 GSM", "800 GSM"]),
            "color": pick(["White", "Gray", "Navy", "Sage", "Blush", "Charcoal", "Sand"]),
            "size": pick(["Bath Towel 30x54\"", "Hand Towel 16x28\"", "Set of 4", "Set of 6"]),
            "care": "Machine Wash Warm, Tumble Dry Low",
        },
        "desc": lambda n, b, a: (
            f"The {n} is woven from {a.get('material', 'Turkish Cotton')} at {a.get('gsm', '600 GSM')} "
            f"for ultra-soft, absorbent luxury. "
            f"Available in {a.get('size', 'Bath Towel 30x54in')} in a range of timeless colors. "
            f"{a.get('care', 'Machine Wash Warm, Tumble Dry Low')} for easy care."
        ),
    },
    "Storage": {
        "names": [
            "{brand} {adj} {item}",
            "{brand} {item} Organizer",
            "{brand} {adj} {item} Set",
        ],
        "item": ["Storage Bins", "Shelf Organizer", "Drawer Organizer", "Closet System",
                 "Under-Bed Storage", "Pantry Organizer", "Cube Storage", "File Box"],
        "adj": ["Stackable", "Collapsible", "Clear", "Bamboo", "Fabric", "Modular", "Heavy-Duty"],
        "tags_pool": ["storage", "organizer", "closet", "pantry", "declutter", "home organization"],
        "attrs": lambda: {
            "material": pick(["Polypropylene", "Bamboo", "Fabric + Steel Frame", "Clear Acrylic", "Woven Seagrass"]),
            "dimensions": f"{random.randint(6,24)}\"W x {random.randint(6,20)}\"D x {random.randint(4,18)}\"H",
            "color": pick(["Clear", "White", "Gray", "Natural", "Black", "Ivory"]),
            "set_count": pick(["Set of 2", "Set of 4", "Set of 6", "Single", "Set of 3"]),
            "stackable": pick(["Yes", "No"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is made from {a.get('material', 'Polypropylene')} and designed to maximize space efficiency. "
            f"Comes as a {a.get('set_count', 'Set of 4')} and is {a.get('stackable', 'Yes')} stackable. "
            f"Perfect for closets, pantries, and under-sink storage."
        ),
    },
    "Decor": {
        "names": [
            "{brand} {adj} {item}",
            "{brand} {item} — {adj}",
        ],
        "item": ["Wall Art", "Throw Pillow", "Throw Blanket", "Candle", "Vase", "Picture Frame",
                 "Mirror", "Clock", "Decorative Tray", "Faux Plant"],
        "adj": ["Boho", "Modern", "Abstract", "Rustic", "Minimalist", "Geometric", "Coastal", "Farmhouse"],
        "tags_pool": ["home decor", "wall art", "throw pillow", "candle", "vase", "interior design", "decor"],
        "attrs": lambda: {
            "material": pick(["Canvas", "Ceramic", "Glass", "Wood", "Metal", "Cotton Knit", "Wax"]),
            "dimensions": f"{random.randint(5,48)}\" x {random.randint(5,48)}\"",
            "color": pick(["Neutral", "Earth Tones", "Black & White", "Terracotta", "Sage", "Navy", "Blush"]),
            "style": pick(["Modern", "Boho", "Coastal", "Farmhouse", "Minimalist", "Eclectic"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is crafted from {a.get('material', 'Canvas')} with a {a.get('style', 'Modern')} aesthetic "
            f"that elevates any room. "
            f"Measuring {a.get('dimensions', '18in x 18in')}, it works as a standalone piece or grouped in a gallery wall. "
            f"Pairs beautifully with neutral and {a.get('color', 'Earth Tones')} color palettes."
        ),
    },
    "Cleaning": {
        "names": [
            "{brand} {adj} {tool}",
            "{brand} {tool}",
            "{brand} {tool} {spec}",
        ],
        "tool": ["Robot Vacuum", "Cordless Vacuum", "Steam Mop", "Air Purifier",
                 "Spin Mop", "Scrub Brush Set", "Vacuum Cleaner", "Lint Roller"],
        "spec": ["Pro", "Plus", "Max", "Elite", "Smart", "HEPA"],
        "adj": ["HEPA", "Cordless", "Robot", "Self-Emptying", "Bagless", "Upright"],
        "tags_pool": ["cleaning", "vacuum", "robot vacuum", "air purifier", "mop", "home cleaning"],
        "attrs": lambda: {
            "suction": pick(["2000Pa", "2500Pa", "4000Pa", "6000Pa", "20kPa"]),
            "runtime": pick(["45 min", "60 min", "90 min", "120 min", "180 min"]),
            "filtration": pick(["HEPA H13", "HEPA H11", "Multi-layer", "Washable Filter"]),
            "noise_level": pick(["55dB", "60dB", "65dB", "70dB"]),
            "dustbin": pick(["0.5L", "0.8L", "1.2L", "2L", "Auto-empty station"]),
            "connectivity": pick(["WiFi + App", "None", "Bluetooth", "WiFi + Voice Control"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} delivers {a.get('suction', '2500Pa')} of suction power with {a.get('filtration', 'HEPA H13')} filtration "
            f"to capture 99.97% of fine particles. "
            f"Up to {a.get('runtime', '90 min')} of runtime per charge with automatic recharge. "
            f"Control via {a.get('connectivity', 'WiFi + App')} for scheduled cleaning from anywhere."
        ),
    },
    "Kitchenware": {
        "names": [
            "{brand} {adj} {item}",
            "{brand} {item} Set",
            "{brand} {adj} {item} Set",
        ],
        "item": ["Knife Set", "Cutting Board", "Mixing Bowl Set", "Measuring Cups", "Utensil Set",
                 "Colander", "Salad Bowl", "Baking Sheet", "Silicone Spatula Set", "Whisk Set"],
        "adj": ["Stainless Steel", "Bamboo", "Silicone", "Glass", "Ceramic", "BPA-Free", "Professional"],
        "tags_pool": ["kitchenware", "cooking tools", "knife", "cutting board", "baking", "kitchen essentials"],
        "attrs": lambda: {
            "material": pick(["German Stainless Steel", "Bamboo", "BPA-Free Silicone", "Borosilicate Glass", "Acacia Wood"]),
            "set_count": pick(["Set of 3", "Set of 5", "Set of 6", "Set of 8", "Set of 10", "Single"]),
            "dishwasher_safe": pick(["Yes", "No", "Top Rack Only"]),
            "color": pick(["Silver", "Black", "Natural Wood", "White", "Multicolor"]),
            "oven_safe": pick(["Yes up to 425°F", "No", "Yes up to 350°F"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is made from {a.get('material', 'German Stainless Steel')} for professional-level performance in the home kitchen. "
            f"Comes as a {a.get('set_count', 'Set of 5')}; dishwasher safe: {a.get('dishwasher_safe', 'Yes')}. "
            f"Ergonomic handles and balanced weight reduce hand fatigue during extended prep sessions."
        ),
    },
}

def gen_home(idx):
    sub = pick(list(HOME_SUBS.keys()))
    data = HOME_SUBS[sub]
    brand = pick(HOME_BRANDS)
    tmpl = pick(data["names"])

    replacements = {"brand": brand}
    for key in ["adj", "piece", "item", "type", "appliance", "spec", "feature", "tool"]:
        pool = data.get(key, [])
        if pool:
            replacements[key] = pick(pool)
        elif key in tmpl:
            replacements[key] = ""

    name = tmpl.format(**{k: v for k, v in replacements.items() if f"{{{k}}}" in tmpl}).strip().replace("  ", " ")
    attrs = data["attrs"]()
    desc = data["desc"](name, brand, attrs)
    tags = pick_n(data["tags_pool"], 3, 5)

    price = rand_price(9.99, 899.99)
    if random.random() < 0.5:
        price = rand_price(9.99, 199.99)

    return {
        "id": f"P-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "Home",
        "subcategory": sub,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_in_stock(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ---------------------------------------------------------------------------
# SPORTS
# ---------------------------------------------------------------------------

SPORTS_BRANDS = [
    "Nike", "Adidas", "Under Armour", "Reebok", "New Balance", "Puma",
    "Brooks", "ASICS", "Columbia", "The North Face", "Patagonia", "Salomon",
    "Arc'teryx", "Garmin", "Polar", "Bowflex", "Rogue", "TRX", "Manduka",
    "Gaiam", "Yeti", "CamelBak", "Osprey", "Black Diamond", "Callaway",
]

SPORTS_SUBS = {
    "Fitness Equipment": {
        "names": [
            "{brand} {adj} {item}",
            "{brand} {item} {spec}",
            "{brand} {item}",
        ],
        "item": ["Resistance Bands", "Dumbbells", "Kettlebell", "Pull-Up Bar", "Foam Roller",
                 "Jump Rope", "Barbell", "Weight Plate Set", "Ab Roller", "Bench Press"],
        "spec": ["Pro", "Set", "Pair", "Set of 3", "Heavy Duty"],
        "adj": ["Adjustable", "Heavy-Duty", "Neoprene", "Cast Iron", "Rubber-Coated"],
        "tags_pool": ["fitness", "gym", "weights", "resistance bands", "home gym", "workout", "strength training"],
        "attrs": lambda: {
            "weight": pick(["5 lbs", "10 lbs", "15 lbs", "20 lbs", "25 lbs", "35 lbs", "Set 5-50 lbs"]),
            "material": pick(["Cast Iron", "Rubber-Coated Cast Iron", "Neoprene", "Latex", "Steel"]),
            "grip": pick(["Knurled", "Textured Rubber", "Smooth", "Ergonomic"]),
            "color": pick(["Black", "Chrome", "Red/Black", "Gray"]),
            "warranty": pick(["1-Year", "3-Year", "Lifetime"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is built from {a.get('material', 'Cast Iron')} for long-lasting durability in home and commercial gyms. "
            f"The {a.get('grip', 'Knurled')} handle ensures a secure grip during intense sessions. "
            f"Backed by a {a.get('warranty', '1-Year')} warranty."
        ),
    },
    "Yoga": {
        "names": [
            "{brand} {adj} Yoga Mat",
            "{brand} {adj} Yoga Block",
            "{brand} Yoga {item}",
            "{brand} {adj} Yoga Strap",
        ],
        "item": ["Mat", "Block Set", "Strap", "Bolster", "Wheel", "Bag"],
        "adj": ["Non-Slip", "Eco", "Premium", "Extra-Thick", "Travel", "Printed", "Cork"],
        "tags_pool": ["yoga", "yoga mat", "meditation", "flexibility", "stretching", "pilates", "wellness"],
        "attrs": lambda: {
            "material": pick(["Natural Rubber", "TPE", "Cork", "PVC", "Jute + PER"]),
            "thickness": pick(["3mm", "4mm", "5mm", "6mm", "8mm"]),
            "dimensions": pick(["68\" x 24\"", "72\" x 24\"", "72\" x 26\"", "74\" x 26\""]),
            "texture": pick(["Smooth", "Textured", "Micro-dot Grip", "Dual-Layer Grip"]),
            "color": pick(["Purple", "Blue", "Black", "Green", "Pink", "Coral", "Mandala Print"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is crafted from {a.get('material', 'Natural Rubber')} at {a.get('thickness', '5mm')} thickness "
            f"for the perfect balance of cushioning and ground feel. "
            f"The {a.get('texture', 'Micro-dot Grip')} surface keeps you stable in every pose. "
            f"Dimensions: {a.get('dimensions', '72in x 24in')}."
        ),
    },
    "Cycling": {
        "names": [
            "{brand} {adj} Bike Helmet",
            "{brand} {adj} Cycling Jersey",
            "{brand} {adj} Bike Lock",
            "{brand} {adj} Cycling Gloves",
            "{brand} {adj} Cycling Shorts",
            "{brand} {adj} Bike Saddle",
        ],
        "adj": ["Aero", "Lightweight", "Road", "MTB", "Performance", "Endurance"],
        "tags_pool": ["cycling", "bike", "bicycle", "road bike", "mountain bike", "cycling gear", "commuter"],
        "attrs": lambda: {
            "material": pick(["Carbon Fiber Shell", "EPS Foam + Polycarbonate", "MIPS Technology", "Merino Wool", "Lycra"]),
            "certification": pick(["CPSC Certified", "CE EN1078", "ASTM F1447", "N/A"]),
            "ventilation": pick(["22 vents", "16 vents", "8 vents", "Aerodynamic"]),
            "size_range": pick(["S/M/L/XL", "One Size Fits Most", "S-XXL"]),
            "color": pick(["Black", "White", "Red", "Blue/Black", "Team Edition"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is engineered from {a.get('material', 'EPS Foam + Polycarbonate')} "
            f"and {a.get('certification', 'CPSC Certified')} for safety you can trust. "
            f"Aerodynamic design with {a.get('ventilation', '22 vents')} for maximum airflow on long rides. "
            f"Available in sizes {a.get('size_range', 'S/M/L/XL')}."
        ),
    },
    "Running Gear": {
        "names": [
            "{brand} {adj} Running Shorts",
            "{brand} {adj} Running Tights",
            "{brand} {adj} Running Jacket",
            "{brand} {adj} Running Vest",
            "{brand} {adj} Running Socks",
            "{brand} {adj} Running Belt",
        ],
        "adj": ["Reflective", "Compression", "Lightweight", "Moisture-Wicking", "Thermal", "Wind-Resistant"],
        "tags_pool": ["running", "running gear", "marathon", "jogging", "athletic apparel", "moisture wicking"],
        "attrs": lambda: {
            "fabric": pick(["Dri-FIT Polyester", "Climalite", "HeatGear", "Coolmax", "Merino Wool Blend"]),
            "inseam": pick(["3\"", "5\"", "7\"", "9\"", "Full Length"]),
            "pockets": pick(["1 zip pocket", "2 side pockets", "No pockets", "3 pockets"]),
            "fit": pick(["Standard", "Compression", "Loose", "Slim"]),
            "color": pick(["Black", "Navy", "Gray", "Royal Blue", "Neon Yellow", "Pink"]),
            "reflective": pick(["Yes", "No", "360° Reflective"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is made from {a.get('fabric', 'Dri-FIT Polyester')} to wick sweat and keep you cool mile after mile. "
            f"The {a.get('fit', 'Standard')} fit with a {a.get('inseam', '5in')} inseam offers unrestricted movement. "
            f"Reflective elements: {a.get('reflective', 'Yes')} for low-light visibility."
        ),
    },
    "Swimming": {
        "names": [
            "{brand} {adj} Swim Goggles",
            "{brand} {adj} Swimsuit",
            "{brand} {adj} Swim Cap",
            "{brand} {adj} Wetsuit",
            "{brand} {adj} Swim Fins",
        ],
        "adj": ["Anti-Fog", "Competition", "Triathlon", "Training", "Open Water", "UV-Resistant"],
        "tags_pool": ["swimming", "swim goggles", "swimwear", "triathlon", "pool", "open water", "aquatic"],
        "attrs": lambda: {
            "material": pick(["Silicone", "Latex", "Neoprene 3mm", "Polyester Blend", "PBT Polyester"]),
            "uv_protection": pick(["UPF 50+", "UPF 30+", "None"]),
            "lens_type": pick(["Mirrored", "Clear", "Tinted", "Polarized", "N/A"]),
            "size_range": pick(["XS-XL", "One Size", "S/M/L", "Sized by head circumference"]),
            "color": pick(["Black", "Blue", "Red", "Blue/White", "Aqua", "Orange"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is constructed from {a.get('material', 'Silicone')} for a comfortable, watertight seal. "
            f"UV protection rated {a.get('uv_protection', 'UPF 50+')} for open-water and outdoor pool use. "
            f"Fits sizes {a.get('size_range', 'S/M/L')}."
        ),
    },
    "Outdoor": {
        "names": [
            "{brand} {adj} Backpack",
            "{brand} {adj} Hiking Boots",
            "{brand} {adj} Trekking Poles",
            "{brand} {adj} Sleeping Bag",
            "{brand} {adj} Tent",
            "{brand} {adj} Hydration Pack",
        ],
        "adj": ["50L", "30L", "Waterproof", "Ultralight", "4-Season", "2-Person", "Day"],
        "tags_pool": ["hiking", "outdoor", "camping", "backpacking", "trekking", "trail", "wilderness"],
        "attrs": lambda: {
            "capacity": pick(["20L", "30L", "40L", "50L", "65L", "1.5L reservoir"]),
            "material": pick(["Ripstop Nylon", "Dyneema", "210D Nylon", "Gore-Tex", "Polycotton"]),
            "weight": f"{round(random.uniform(0.4, 3.2), 2)}kg",
            "rain_cover": pick(["Included", "Not Included", "Integrated"]),
            "color": pick(["Black", "Forest Green", "Navy", "Red", "Orange", "Khaki", "Camo"]),
            "warranty": pick(["1-Year", "Lifetime", "Limited Lifetime"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is built from {a.get('material', 'Ripstop Nylon')} weighing just {a.get('weight', '1.2kg')} "
            f"with a {a.get('capacity', '40L')} capacity for multi-day adventures. "
            f"Rain cover {a.get('rain_cover', 'Included')} for all-weather protection. "
            f"Backed by a {a.get('warranty', 'Lifetime')} warranty."
        ),
    },
    "Team Sports": {
        "names": [
            "{brand} {adj} Soccer Ball",
            "{brand} {adj} Basketball",
            "{brand} {adj} Football",
            "{brand} {adj} Volleyball",
            "{brand} {adj} Baseball Glove",
            "{brand} {adj} Tennis Racket",
        ],
        "adj": ["Match", "Training", "Pro", "Official", "Competition", "Youth", "Indoor", "Outdoor"],
        "tags_pool": ["sports", "ball", "soccer", "basketball", "tennis", "team sports", "outdoor game"],
        "attrs": lambda: {
            "size": pick(["Size 3", "Size 4", "Size 5", "Full Size", "Youth"]),
            "material": pick(["PU Leather", "Genuine Leather", "Rubber", "Composite Leather", "Nylon"]),
            "surface": pick(["Indoor", "Outdoor", "All-Surface", "Court", "Turf"]),
            "pressure": pick(["FIFA Approved", "FIBA Approved", "Recreational Grade", "Match Grade"]),
            "color": pick(["Black/White", "Orange", "White", "Yellow", "Blue/White", "Red/Blue"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is made from {a.get('material', 'PU Leather')} for consistent performance on {a.get('surface', 'All-Surface')} courts. "
            f"Size {a.get('size', '5')} with {a.get('pressure', 'Match Grade')} quality approval. "
            f"Durable construction maintains shape and feel game after game."
        ),
    },
    "Water Sports": {
        "names": [
            "{brand} {adj} Stand-Up Paddleboard",
            "{brand} {adj} Kayak",
            "{brand} {adj} Life Vest",
            "{brand} {adj} Wetsuit",
            "{brand} {adj} Snorkel Set",
            "{brand} {adj} Surfboard",
        ],
        "adj": ["Inflatable", "Hard Shell", "USCG Approved", "Eco", "Beginner", "Pro"],
        "tags_pool": ["water sports", "paddleboard", "kayak", "surfing", "swimming", "beach", "watersports"],
        "attrs": lambda: {
            "material": pick(["Drop-Stitch PVC", "Fiberglass", "Polyethylene", "Neoprene 3mm", "Foam"]),
            "weight_capacity": f"{random.randint(200, 400)} lbs",
            "dimensions": f"{random.randint(8, 12)}' x {random.randint(28, 36)}\"",
            "includes": pick(["Paddle + Pump + Leash", "Paddle + Bag", "Fins + Snorkel + Mask", "Nothing extra"]),
            "color": pick(["Blue", "Teal", "Yellow", "Red", "White", "Orange"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is crafted from {a.get('material', 'Drop-Stitch PVC')} with a {a.get('weight_capacity', '300 lbs')} capacity. "
            f"Measuring {a.get('dimensions', '10ft x 32in')}, it offers excellent stability for all skill levels. "
            f"Kit includes: {a.get('includes', 'Paddle + Pump + Leash')}."
        ),
    },
    "Golf": {
        "names": [
            "{brand} {adj} Golf Driver",
            "{brand} {adj} Golf Iron Set",
            "{brand} {adj} Golf Putter",
            "{brand} {adj} Golf Bag",
            "{brand} {adj} Golf Glove",
            "{brand} {adj} Golf Balls",
        ],
        "adj": ["Tour", "Game-Improvement", "Forged", "Titanium", "Lightweight", "Custom Fit"],
        "tags_pool": ["golf", "golf club", "golf bag", "golf balls", "putting", "driving range"],
        "attrs": lambda: {
            "material": pick(["Titanium", "Stainless Steel", "Carbon Composite", "Forged Steel", "Leather"]),
            "loft": pick(["9°", "10.5°", "12°", "3-iron to PW", "35\" Blade"]),
            "flex": pick(["Regular", "Stiff", "Senior", "Ladies"]),
            "handedness": pick(["Right Hand", "Left Hand"]),
            "color": pick(["Black", "Silver/Black", "White/Gold", "Tour Blue"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is engineered from {a.get('material', 'Titanium')} with a {a.get('loft', '10.5°')} loft "
            f"for maximum distance and forgiveness. "
            f"Available in {a.get('flex', 'Regular')} flex for {a.get('handedness', 'Right Hand')} players. "
            f"Tour-inspired design with a premium feel at address."
        ),
    },
    "Winter Sports": {
        "names": [
            "{brand} {adj} Ski Jacket",
            "{brand} {adj} Ski Goggles",
            "{brand} {adj} Ski Helmet",
            "{brand} {adj} Snowboard Pants",
            "{brand} {adj} Ski Gloves",
            "{brand} {adj} Base Layer",
        ],
        "adj": ["Waterproof", "Insulated", "OTG", "MIPS", "Heated", "Merino Wool"],
        "tags_pool": ["skiing", "snowboarding", "winter sports", "snow gear", "ski jacket", "mountain"],
        "attrs": lambda: {
            "material": pick(["20K/20K Waterproof Fabric", "Gore-Tex Pro", "10K/10K", "Neoprene", "Merino Wool"]),
            "insulation": pick(["200g Thinsulate", "Down Fill 600FP", "Primaloft Silver", "None"]),
            "lens": pick(["Spherical S2 Lens", "Cylindrical S1-S3", "Photochromic", "N/A"]),
            "fit": pick(["Regular", "Athletic", "Slim"]),
            "color": pick(["Black", "White/Blue", "Red/Black", "Teal", "Orange/Black", "Navy"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} uses {a.get('material', '20K/20K Waterproof Fabric')} to keep you dry on the mountain. "
            f"Insulation: {a.get('insulation', '200g Thinsulate')} for warmth without bulk. "
            f"Designed for {a.get('fit', 'Regular')} fit with articulated joints for full range of motion."
        ),
    },
}

def gen_sports(idx):
    sub = pick(list(SPORTS_SUBS.keys()))
    data = SPORTS_SUBS[sub]
    brand = pick(SPORTS_BRANDS)
    tmpl = pick(data["names"])

    replacements = {"brand": brand}
    for key in ["adj", "item", "spec", "model"]:
        pool = data.get(key, [])
        if pool:
            replacements[key] = pick(pool)
        elif f"{{{key}}}" in tmpl:
            replacements[key] = ""

    try:
        name = tmpl.format(**replacements).strip().replace("  ", " ")
    except KeyError:
        name = tmpl.replace("{brand}", brand).replace("{adj}", "").strip()

    attrs = data["attrs"]()
    desc = data["desc"](name, brand, attrs)
    tags = pick_n(data["tags_pool"], 3, 5)

    price = rand_price(7.99, 599.99)
    if random.random() < 0.5:
        price = rand_price(14.99, 149.99)

    return {
        "id": f"P-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "Sports",
        "subcategory": sub,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_in_stock(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ---------------------------------------------------------------------------
# BEAUTY
# ---------------------------------------------------------------------------

BEAUTY_BRANDS = [
    "L'Oreal", "Maybelline", "NYX", "CeraVe", "Neutrogena", "The Ordinary",
    "Fenty Beauty", "MAC", "Clinique", "Olay", "Revlon", "e.l.f.",
    "Urban Decay", "NARS", "Too Faced", "Cetaphil", "La Roche-Posay",
    "Drunk Elephant", "Paula's Choice", "Tatcha", "Sunday Riley",
    "The Inkey List", "Glow Recipe", "Rare Beauty", "Charlotte Tilbury",
]

BEAUTY_SUBS = {
    "Skincare": {
        "names": [
            "{brand} {adj} {product}",
            "{brand} {product} with {ingredient}",
            "{brand} {adj} {product} Serum",
            "{brand} {product} Cream",
        ],
        "product": ["Moisturizer", "Face Serum", "Eye Cream", "Face Wash", "Toner", "Exfoliant",
                    "Retinol Serum", "Vitamin C Serum", "Hyaluronic Acid Serum", "Night Cream"],
        "ingredient": ["Vitamin C", "Retinol", "Niacinamide", "Hyaluronic Acid", "Peptides", "Ceramides", "AHA/BHA"],
        "adj": ["Hydrating", "Anti-Aging", "Brightening", "SPF 30", "Oil-Free", "Gentle", "Daily"],
        "tags_pool": ["skincare", "moisturizer", "serum", "anti-aging", "hydration", "face care", "vitamin C"],
        "attrs": lambda: {
            "skin_type": pick(["All Skin Types", "Dry", "Oily", "Combination", "Sensitive"]),
            "key_ingredients": pick(["Hyaluronic Acid + Niacinamide", "Retinol 0.3%", "Vitamin C 15%",
                                      "Ceramides + Peptides", "AHA 10% + BHA 2%", "Bakuchiol"]),
            "size": pick(["30ml", "50ml", "60ml", "100ml", "150ml"]),
            "spf": pick(["None", "SPF 15", "SPF 30", "SPF 50"]),
            "fragrance_free": pick(["Yes", "No"]),
            "dermatologist_tested": pick(["Yes", "No"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is formulated with {a.get('key_ingredients', 'Hyaluronic Acid')} to visibly improve "
            f"{pick(['texture', 'tone', 'hydration', 'firmness', 'radiance'])} over time. "
            f"Suitable for {a.get('skin_type', 'All Skin Types')}, fragrance-free: {a.get('fragrance_free', 'Yes')}. "
            f"Dermatologist tested: {a.get('dermatologist_tested', 'Yes')}."
        ),
    },
    "Makeup": {
        "names": [
            "{brand} {adj} {product}",
            "{brand} {product} — {shade_desc} Shade",
            "{brand} Long-Wear {product}",
            "{brand} {product} Palette",
        ],
        "product": ["Foundation", "Concealer", "Mascara", "Lipstick", "Eyeshadow Palette",
                    "Highlighter", "Blush", "Setting Spray", "Primer", "Bronzer", "Eyeliner"],
        "shade_desc": ["Nude", "Bold", "Natural", "Deep", "Fair", "Medium", "Universal"],
        "adj": ["Full-Coverage", "Buildable", "Volumizing", "Waterproof", "Matte", "Dewy", "Sheer"],
        "tags_pool": ["makeup", "foundation", "mascara", "lipstick", "eyeshadow", "beauty", "cosmetics"],
        "attrs": lambda: {
            "finish": pick(["Matte", "Dewy", "Satin", "Glossy", "Natural", "Radiant"]),
            "coverage": pick(["Sheer", "Light-to-Medium", "Medium", "Full", "Buildable"]),
            "shade_range": pick(["40 shades", "20 shades", "12 shades", "30 shades", "Universal"]),
            "long_wear": pick(["Up to 24 hrs", "Up to 16 hrs", "Up to 12 hrs", "All Day"]),
            "spf": pick(["None", "SPF 15", "SPF 20", "SPF 30"]),
            "cruelty_free": pick(["Yes", "No"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} delivers a {a.get('finish', 'Satin')} finish with {a.get('coverage', 'Full')} coverage "
            f"that lasts {a.get('long_wear', 'Up to 24 hrs')}. "
            f"Available in {a.get('shade_range', '40 shades')} to suit every skin tone. "
            f"Cruelty-free: {a.get('cruelty_free', 'Yes')}; SPF: {a.get('spf', 'None')}."
        ),
    },
    "Haircare": {
        "names": [
            "{brand} {adj} {product}",
            "{brand} {product} for {hair_type} Hair",
            "{brand} {product}",
        ],
        "product": ["Shampoo", "Conditioner", "Hair Mask", "Leave-In Conditioner", "Hair Oil",
                    "Dry Shampoo", "Heat Protectant", "Hair Serum", "Scalp Treatment"],
        "hair_type": ["Dry", "Damaged", "Color-Treated", "Curly", "Fine", "Thick", "Oily"],
        "adj": ["Hydrating", "Strengthening", "Volumizing", "Smoothing", "Clarifying", "Repairing"],
        "tags_pool": ["haircare", "shampoo", "conditioner", "hair mask", "curly hair", "hair growth", "frizz"],
        "attrs": lambda: {
            "hair_type": pick(["All Hair Types", "Curly", "Fine/Thin", "Thick/Coarse", "Color-Treated", "Damaged"]),
            "key_ingredients": pick(["Argan Oil + Keratin", "Biotin + Collagen", "Coconut Oil + Shea",
                                      "Rice Water + Niacinamide", "Olaplex Bond Builder"]),
            "size": pick(["200ml", "250ml", "500ml", "1L", "946ml"]),
            "sulfate_free": pick(["Yes", "No"]),
            "paraben_free": pick(["Yes", "No"]),
            "scent": pick(["Coconut", "Rose", "Mint", "Unscented", "Citrus", "Vanilla"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is enriched with {a.get('key_ingredients', 'Argan Oil + Keratin')} to nourish "
            f"and strengthen {a.get('hair_type', 'All Hair Types')} hair. "
            f"Sulfate-free: {a.get('sulfate_free', 'Yes')} — gentle enough for daily use. "
            f"Lightly scented with {a.get('scent', 'Coconut')} for a refreshing wash experience."
        ),
    },
    "Fragrance": {
        "names": [
            "{brand} {adj} Eau de Parfum",
            "{brand} {adj} Eau de Toilette",
            "{brand} {name_type} Perfume",
            "{brand} {name_type} Cologne",
        ],
        "name_type": ["Signature", "Limited Edition", "Intense", "Sport", "Summer"],
        "adj": ["Floral", "Woody", "Fresh", "Citrus", "Oriental", "Aquatic", "Gourmand"],
        "tags_pool": ["fragrance", "perfume", "cologne", "eau de parfum", "scent", "beauty", "gift"],
        "attrs": lambda: {
            "concentration": pick(["Eau de Parfum (EDP)", "Eau de Toilette (EDT)", "Parfum", "Eau de Cologne (EDC)"]),
            "size": pick(["30ml", "50ml", "75ml", "100ml", "125ml"]),
            "top_notes": pick(["Bergamot + Lemon", "Rose + Jasmine", "Black Pepper + Ginger",
                               "Mandarin + Pink Pepper", "Sea Salt + Melon"]),
            "base_notes": pick(["Sandalwood + Musk", "Amber + Vanilla", "Cedar + Vetiver",
                                 "Patchouli + Oakmoss", "Tonka Bean + White Musk"]),
            "longevity": pick(["4-6 hrs", "6-8 hrs", "8-12 hrs", "12+ hrs"]),
            "gender": pick(["Women's", "Men's", "Unisex"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} opens with vibrant {a.get('top_notes', 'Bergamot + Lemon')} and dries down to a warm "
            f"{a.get('base_notes', 'Sandalwood + Musk')} base. "
            f"A {a.get('concentration', 'Eau de Parfum (EDP)')} with up to {a.get('longevity', '8-12 hrs')} of sillage. "
            f"Available in {a.get('size', '50ml')} — an ideal gift for any occasion."
        ),
    },
    "Nail Care": {
        "names": [
            "{brand} {adj} Nail Polish",
            "{brand} Gel {adj} Nail Polish",
            "{brand} {adj} Nail Treatment",
            "{brand} Nail {product}",
        ],
        "product": ["Strengthener", "Growth Serum", "Cuticle Oil", "Polish Remover"],
        "adj": ["Long-Wear", "Quick-Dry", "Gel Formula", "Breathable", "Non-Toxic", "Shimmer"],
        "tags_pool": ["nail polish", "nail care", "gel nails", "manicure", "pedicure", "nail art", "beauty"],
        "attrs": lambda: {
            "finish": pick(["Glossy", "Matte", "Shimmer", "Glitter", "Chrome", "Holographic"]),
            "wear": pick(["Up to 7 days", "Up to 10 days", "Up to 14 days", "Up to 21 days"]),
            "size": pick(["8ml", "10ml", "15ml", "18ml"]),
            "free_of": pick(["5-Free", "7-Free", "10-Free", "Non-Toxic"]),
            "cruelty_free": pick(["Yes", "No"]),
            "color_family": pick(["Nudes", "Reds", "Pinks", "Corals", "Blues", "Neutrals", "Darks", "Glitters"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} delivers a salon-quality {a.get('finish', 'Glossy')} finish lasting {a.get('wear', 'Up to 7 days')} "
            f"with chip-resistant formula. "
            f"Formulated {a.get('free_of', '7-Free')} — free from harmful chemicals. "
            f"Quick-dry formula sets in minutes for fuss-free application."
        ),
    },
    "Body Care": {
        "names": [
            "{brand} {adj} Body Lotion",
            "{brand} {adj} Body Scrub",
            "{brand} {adj} Body Oil",
            "{brand} {adj} Body Butter",
            "{brand} {adj} Hand Cream",
            "{brand} {adj} Shower Gel",
        ],
        "adj": ["Hydrating", "Nourishing", "Firming", "Brightening", "Exfoliating", "Sensitive Skin"],
        "tags_pool": ["body care", "lotion", "moisturizer", "body scrub", "skincare", "self care", "body butter"],
        "attrs": lambda: {
            "key_ingredients": pick(["Shea Butter + Vitamin E", "Coconut Oil + Aloe", "Collagen + Hyaluronic Acid",
                                      "Coffee + Brown Sugar", "Argan Oil + Rose"]),
            "size": pick(["200ml", "250ml", "400ml", "500ml", "8 oz", "12 oz"]),
            "skin_type": pick(["All Skin Types", "Dry", "Sensitive", "Normal to Dry"]),
            "scent": pick(["Lavender", "Vanilla", "Unscented", "Citrus", "Rose", "Eucalyptus"]),
            "cruelty_free": pick(["Yes", "No"]),
            "vegan": pick(["Yes", "No"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is formulated with {a.get('key_ingredients', 'Shea Butter + Vitamin E')} to deeply moisturize "
            f"and nourish {a.get('skin_type', 'All Skin Types')} skin. "
            f"Lightly scented with {a.get('scent', 'Lavender')}, it absorbs quickly without a greasy residue. "
            f"Cruelty-free: {a.get('cruelty_free', 'Yes')}, Vegan: {a.get('vegan', 'Yes')}."
        ),
    },
    "Sun Care": {
        "names": [
            "{brand} {adj} Sunscreen SPF {spf}",
            "{brand} {adj} Sunscreen",
            "{brand} SPF {spf} {product}",
            "{brand} Mineral {product} SPF {spf}",
        ],
        "product": ["Sunscreen", "Face Sunscreen", "Sport Sunscreen", "Tinted Sunscreen"],
        "spf": ["30", "50", "50+", "70", "100"],
        "adj": ["Mineral", "Chemical", "Broad Spectrum", "Water-Resistant", "Tinted", "Daily"],
        "tags_pool": ["sunscreen", "SPF", "sun protection", "UV", "mineral sunscreen", "skincare"],
        "attrs": lambda: {
            "spf": pick(["SPF 30", "SPF 50", "SPF 50+", "SPF 70"]),
            "type": pick(["Mineral (Zinc Oxide)", "Chemical", "Mineral/Chemical Hybrid"]),
            "water_resistance": pick(["40 min", "80 min", "Not water-resistant"]),
            "finish": pick(["Matte", "Natural", "Dewy", "Invisible"]),
            "size": pick(["88ml", "100ml", "150ml", "200ml"]),
            "reef_safe": pick(["Yes", "No"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} provides {a.get('spf', 'SPF 50')} broad-spectrum UVA/UVB protection using "
            f"{a.get('type', 'Mineral (Zinc Oxide)')} actives. "
            f"Water-resistant up to {a.get('water_resistance', '80 min')} for beach and sport use. "
            f"Reef safe: {a.get('reef_safe', 'Yes')} — a responsible choice for everyday sun protection."
        ),
    },
    "Tools": {
        "names": [
            "{brand} {adj} Hair Dryer",
            "{brand} {adj} Hair Straightener",
            "{brand} {adj} Curling Iron",
            "{brand} {adj} Face Roller",
            "{brand} {adj} Electric Facial Cleansing Brush",
            "{brand} {adj} Gua Sha Set",
        ],
        "adj": ["Ionic", "Professional", "Ceramic", "Titanium", "Smart", "Cordless", "Rose Quartz"],
        "tags_pool": ["beauty tools", "hair dryer", "straightener", "curling iron", "face roller", "facial tools"],
        "attrs": lambda: {
            "technology": pick(["Ionic Technology", "Ceramic Tourmaline", "Titanium Plates", "Infrared Heat"]),
            "heat_settings": pick(["2 settings", "3 settings", "5 settings", "6 settings + cool shot"]),
            "wattage": pick(["1000W", "1200W", "1600W", "1875W", "2000W"]),
            "cord_length": pick(["6 ft", "9 ft", "Cordless"]),
            "color": pick(["Black", "Rose Gold", "White", "Purple", "Silver"]),
            "voltage": pick(["110-240V", "110V", "Dual Voltage"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} uses {a.get('technology', 'Ionic Technology')} to reduce frizz and add brilliant shine. "
            f"Featuring {a.get('heat_settings', '3 settings')} heat settings at {a.get('wattage', '1875W')} "
            f"for fast, salon-quality results. "
            f"The {a.get('cord_length', '9 ft')} swivel cord prevents tangles during styling."
        ),
    },
    "Men's Grooming": {
        "names": [
            "{brand} {adj} Shaving Cream",
            "{brand} {adj} Electric Shaver",
            "{brand} {adj} Beard Trimmer",
            "{brand} {adj} Face Wash for Men",
            "{brand} {adj} Aftershave Balm",
            "{brand} {adj} Beard Oil",
        ],
        "adj": ["Precision", "Sensitive Skin", "Foil", "Rotary", "Cordless", "Moisturizing"],
        "tags_pool": ["men's grooming", "shaving", "beard", "electric shaver", "skincare for men", "grooming"],
        "attrs": lambda: {
            "skin_type": pick(["All Skin Types", "Sensitive", "Normal to Oily"]),
            "runtime": pick(["60 min", "90 min", "120 min", "Not applicable"]),
            "key_ingredients": pick(["Aloe Vera + Chamomile", "Charcoal + Tea Tree", "Shea Butter + Vitamin E",
                                      "Glycerin + Witch Hazel"]),
            "size": pick(["100ml", "150ml", "200ml", "250ml"]),
            "waterproof": pick(["Yes", "No", "IPX7"]),
            "color": pick(["Black", "Silver", "Gunmetal", "Blue"]),
        },
        "desc": lambda n, b, a: (
            f"The {n} is formulated with {a.get('key_ingredients', 'Aloe Vera + Chamomile')} for a smooth, "
            f"irritation-free shave suited to {a.get('skin_type', 'All Skin Types')} skin types. "
            f"Waterproof: {a.get('waterproof', 'Yes')} for use in the shower. "
            f"The {a.get('size', '150ml')} size is perfect for travel or home use."
        ),
    },
}

def gen_beauty(idx):
    sub = pick(list(BEAUTY_SUBS.keys()))
    data = BEAUTY_SUBS[sub]
    brand = pick(BEAUTY_BRANDS)
    tmpl = pick(data["names"])

    replacements = {"brand": brand}
    for key in ["adj", "product", "ingredient", "name_type", "hair_type", "shade_desc", "spf"]:
        pool = data.get(key, [])
        if pool:
            replacements[key] = pick(pool)
        elif f"{{{key}}}" in tmpl:
            replacements[key] = ""

    try:
        name = tmpl.format(**replacements).strip().replace("  ", " ")
    except KeyError:
        name = tmpl.replace("{brand}", brand).strip()

    attrs = data["attrs"]()
    desc = data["desc"](name, brand, attrs)
    tags = pick_n(data["tags_pool"], 3, 5)

    price = rand_price(3.99, 249.99)
    if random.random() < 0.6:
        price = rand_price(7.99, 79.99)

    return {
        "id": f"P-{idx:04d}",
        "name": name,
        "brand": brand,
        "category": "Beauty",
        "subcategory": sub,
        "price": price,
        "rating": rand_rating(),
        "review_count": rand_reviews(),
        "in_stock": rand_in_stock(),
        "description": desc,
        "attributes": attrs,
        "tags": tags,
    }


# ---------------------------------------------------------------------------
# MAIN GENERATION
# ---------------------------------------------------------------------------

def generate_all():
    generators = [
        (1000, gen_electronics),
        (1000, gen_fashion),
        (1000, gen_home),
        (1000, gen_sports),
        (1000, gen_beauty),
    ]

    products = []
    idx = 1
    for count, gen_fn in generators:
        for _ in range(count):
            products.append(gen_fn(idx))
            idx += 1

    random.shuffle(products)

    # Re-assign IDs after shuffle to maintain uniqueness
    for i, p in enumerate(products, start=1):
        p["id"] = f"P-{i:04d}"

    return products


def build_summary(products):
    from collections import Counter, defaultdict

    cat_counts = Counter(p["category"] for p in products)
    brand_counts = Counter(p["brand"] for p in products)

    price_ranges = defaultdict(lambda: {"min": float("inf"), "max": 0, "avg": 0, "count": 0})
    for p in products:
        cat = p["category"]
        pr = price_ranges[cat]
        pr["min"] = min(pr["min"], p["price"])
        pr["max"] = max(pr["max"], p["price"])
        pr["avg"] += p["price"]
        pr["count"] += 1

    for cat in price_ranges:
        pr = price_ranges[cat]
        pr["avg"] = round(pr["avg"] / pr["count"], 2)
        pr["min"] = round(pr["min"], 2)
        pr["max"] = round(pr["max"], 2)
        del pr["count"]

    in_stock_count = sum(1 for p in products if p["in_stock"])

    return {
        "total_products": len(products),
        "category_counts": dict(cat_counts),
        "price_ranges_by_category": {k: dict(v) for k, v in price_ranges.items()},
        "top_50_brands": dict(brand_counts.most_common(50)),
        "in_stock_count": in_stock_count,
        "out_of_stock_count": len(products) - in_stock_count,
    }


if __name__ == "__main__":
    out_dir = Path(__file__).parent
    products_path = out_dir / "products.json"
    summary_path = out_dir / "products_summary.json"

    print("Generating 5,000 product records...")
    products = generate_all()

    print(f"Writing {products_path} ...")
    with open(products_path, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)

    print(f"Writing {summary_path} ...")
    summary = build_summary(products)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\nDone.")
    print(f"  Total records : {summary['total_products']}")
    for cat, cnt in sorted(summary['category_counts'].items()):
        pr = summary['price_ranges_by_category'][cat]
        print(f"  {cat:12s} : {cnt} products  |  price ${pr['min']:.2f}–${pr['max']:.2f}  avg ${pr['avg']:.2f}")
    print(f"  In stock      : {summary['in_stock_count']} / {summary['total_products']}")
