"""Curated reference data so seeded products read like a real pharma catalog.

Faker supplies variety (manufacturer names, brand syllables are mixed randomly),
but generic names, dosage forms and indications come from these lists so that
`q` searches and chatbot retrieval behave meaningfully.
"""

REGIONS = [
    "Philippines",
    "Southeast Asia",
    "East Asia",
    "South Asia",
    "Europe",
    "North America",
]

MANUFACTURER_SUFFIXES = [
    "Pharmaceuticals",
    "Laboratories",
    "Life Sciences",
    "Healthcare",
    "Therapeutics",
    "Pharma",
    "Biologics",
    "Generics",
]

# Packs per dosage form.
SOLID_PACKS = ["10s", "20s", "30s", "100s"]
LIQUID_PACKS = ["60ml", "120ml"]
TOPICAL_PACKS = ["5g", "15g", "30g"]
DROP_PACKS = ["5ml", "10ml"]

PACKS = {
    "tablet": SOLID_PACKS,
    "caplet": SOLID_PACKS,
    "capsule": SOLID_PACKS,
    "softgel": SOLID_PACKS,
    "chewable tablet": SOLID_PACKS,
    "syrup": LIQUID_PACKS,
    "suspension": LIQUID_PACKS,
    "cream": TOPICAL_PACKS,
    "ointment": TOPICAL_PACKS,
    "gel": TOPICAL_PACKS,
    "eye drops": DROP_PACKS,
    "nasal spray": ["10ml", "15ml"],
}

# Each generic: (generic name, requires prescription, [(form, [strengths])]).
# Each category: brand syllable suffixes, indications, base price range (PHP), generics.
CATEGORIES = {
    "Analgesics": {
        "suffixes": ["gesic", "fen", "dol", "pain", "algin"],
        "indications": [
            "relief of mild to moderate pain such as headache, toothache and muscle pain",
            "reduction of fever and relief of body aches",
            "relief of dysmenorrhea and post-operative pain",
            "management of pain associated with arthritis and inflammation",
        ],
        "price": (3, 60),
        "generics": [
            ("Paracetamol", False, [("tablet", ["500mg"]), ("caplet", ["500mg", "650mg"]), ("syrup", ["120mg/5ml", "250mg/5ml"])]),
            ("Ibuprofen", False, [("tablet", ["200mg", "400mg"]), ("suspension", ["100mg/5ml"])]),
            ("Mefenamic Acid", False, [("capsule", ["250mg", "500mg"])]),
            ("Naproxen Sodium", False, [("tablet", ["275mg", "550mg"])]),
            ("Ibuprofen + Paracetamol", False, [("caplet", ["200mg/325mg"])]),
            ("Celecoxib", True, [("capsule", ["100mg", "200mg"])]),
            ("Tramadol", True, [("capsule", ["50mg"])]),
        ],
    },
    "Antibiotics": {
        "suffixes": ["cillin", "mycin", "cef", "biotic", "bac"],
        "indications": [
            "treatment of bacterial infections of the respiratory tract",
            "treatment of urinary tract and skin infections caused by susceptible bacteria",
            "treatment of ear, nose and throat infections",
        ],
        "price": (10, 180),
        "generics": [
            ("Amoxicillin", True, [("capsule", ["250mg", "500mg"]), ("suspension", ["125mg/5ml", "250mg/5ml"])]),
            ("Co-Amoxiclav", True, [("tablet", ["625mg", "1g"]), ("suspension", ["228mg/5ml"])]),
            ("Azithromycin", True, [("tablet", ["250mg", "500mg"]), ("suspension", ["200mg/5ml"])]),
            ("Cefalexin", True, [("capsule", ["250mg", "500mg"])]),
            ("Cefuroxime", True, [("tablet", ["250mg", "500mg"])]),
            ("Ciprofloxacin", True, [("tablet", ["250mg", "500mg"])]),
            ("Clindamycin", True, [("capsule", ["150mg", "300mg"])]),
            ("Doxycycline", True, [("capsule", ["100mg"])]),
        ],
    },
    "Antihypertensives": {
        "suffixes": ["tens", "pril", "sartan", "vasc", "press"],
        "indications": [
            "management of hypertension to reduce the risk of stroke and heart attack",
            "treatment of high blood pressure alone or with other antihypertensives",
            "management of hypertension and heart failure",
        ],
        "price": (8, 90),
        "generics": [
            ("Amlodipine", True, [("tablet", ["5mg", "10mg"])]),
            ("Losartan Potassium", True, [("tablet", ["50mg", "100mg"])]),
            ("Telmisartan", True, [("tablet", ["40mg", "80mg"])]),
            ("Enalapril", True, [("tablet", ["5mg", "10mg", "20mg"])]),
            ("Metoprolol Tartrate", True, [("tablet", ["50mg", "100mg"])]),
            ("Hydrochlorothiazide", True, [("tablet", ["12.5mg", "25mg"])]),
            ("Losartan + Hydrochlorothiazide", True, [("tablet", ["50mg/12.5mg", "100mg/25mg"])]),
        ],
    },
    "Antihistamines": {
        "suffixes": ["hist", "zine", "aller", "tadine", "clear"],
        "indications": [
            "relief of allergic rhinitis symptoms such as sneezing and runny nose",
            "relief of itching and hives due to allergies",
            "relief of seasonal and perennial allergy symptoms",
        ],
        "price": (5, 45),
        "generics": [
            ("Cetirizine", False, [("tablet", ["10mg"]), ("syrup", ["5mg/5ml"])]),
            ("Loratadine", False, [("tablet", ["10mg"]), ("syrup", ["5mg/5ml"])]),
            ("Levocetirizine", False, [("tablet", ["5mg"])]),
            ("Fexofenadine", False, [("tablet", ["120mg", "180mg"])]),
            ("Diphenhydramine", False, [("capsule", ["25mg", "50mg"]), ("syrup", ["12.5mg/5ml"])]),
            ("Desloratadine", False, [("tablet", ["5mg"])]),
        ],
    },
    "Vitamins": {
        "suffixes": ["vit", "cee", "plex", "min", "vita"],
        "indications": [
            "daily nutritional supplementation to support immunity",
            "prevention and treatment of vitamin deficiencies",
            "support of energy, nerve function and red blood cell formation",
        ],
        "price": (3, 40),
        "generics": [
            ("Ascorbic Acid", False, [("tablet", ["500mg"]), ("chewable tablet", ["250mg"]), ("syrup", ["100mg/5ml"])]),
            ("Vitamin B Complex", False, [("tablet", ["100mg"]), ("capsule", ["100mg"])]),
            ("Multivitamins + Minerals", False, [("tablet", ["1 tab"]), ("syrup", ["5ml dose"])]),
            ("Ferrous Sulfate + Folic Acid", False, [("capsule", ["200mg/400mcg"])]),
            ("Vitamin D3", False, [("softgel", ["1000IU", "2000IU"])]),
            ("Zinc Sulfate", False, [("syrup", ["20mg/5ml"]), ("tablet", ["20mg"])]),
        ],
    },
    "Antacids": {
        "suffixes": ["acid", "gel", "zol", "calm", "eze"],
        "indications": [
            "relief of heartburn, acid indigestion and upset stomach",
            "treatment of gastric and duodenal ulcers and acid reflux",
            "relief of hyperacidity and gastroesophageal reflux symptoms",
        ],
        "price": (4, 70),
        "generics": [
            ("Aluminum Hydroxide + Magnesium Hydroxide", False, [("chewable tablet", ["200mg/100mg"]), ("suspension", ["200mg/100mg per 5ml"])]),
            ("Calcium Carbonate", False, [("chewable tablet", ["500mg"])]),
            ("Omeprazole", True, [("capsule", ["20mg", "40mg"])]),
            ("Esomeprazole", True, [("tablet", ["20mg", "40mg"])]),
            ("Famotidine", False, [("tablet", ["20mg", "40mg"])]),
            ("Sodium Alginate + Sodium Bicarbonate", False, [("suspension", ["500mg/267mg per 10ml"])]),
        ],
    },
    "Cough & Cold": {
        "suffixes": ["tuss", "flu", "cof", "solv", "neza"],
        "indications": [
            "relief of productive cough by loosening phlegm",
            "relief of nasal congestion, runny nose and other colds symptoms",
            "relief of dry, irritating cough",
        ],
        "price": (4, 50),
        "generics": [
            ("Carbocisteine", False, [("capsule", ["500mg"]), ("syrup", ["250mg/5ml"])]),
            ("Ambroxol", False, [("tablet", ["30mg"]), ("syrup", ["15mg/5ml", "30mg/5ml"])]),
            ("Guaifenesin", False, [("syrup", ["100mg/5ml"]), ("capsule", ["200mg"])]),
            ("Phenylephrine + Chlorphenamine + Paracetamol", False, [("tablet", ["10mg/2mg/500mg"])]),
            ("Dextromethorphan", False, [("syrup", ["15mg/5ml"])]),
            ("Lagundi Leaf", False, [("tablet", ["300mg", "600mg"]), ("syrup", ["300mg/5ml"])]),
        ],
    },
    "Dermatologicals": {
        "suffixes": ["derm", "cort", "skin", "cutis", "zone"],
        "indications": [
            "relief of itching and inflammation of the skin such as eczema and dermatitis",
            "treatment of minor skin infections, cuts and burns",
            "treatment of acne and oily skin",
        ],
        "price": (20, 250),
        "generics": [
            ("Hydrocortisone", False, [("cream", ["1%"])]),
            ("Betamethasone Valerate", True, [("cream", ["0.1%"]), ("ointment", ["0.1%"])]),
            ("Mupirocin", True, [("ointment", ["2%"])]),
            ("Fusidic Acid", True, [("cream", ["2%"])]),
            ("Benzoyl Peroxide", False, [("gel", ["2.5%", "5%"])]),
            ("Silver Sulfadiazine", True, [("cream", ["1%"])]),
        ],
    },
    "Ophthalmologicals": {
        "suffixes": ["ocu", "opti", "vis", "lens", "tear"],
        "indications": [
            "relief of eye redness, dryness and irritation",
            "treatment of bacterial conjunctivitis and eye infections",
            "relief of itchy, watery eyes due to allergies",
        ],
        "price": (60, 400),
        "generics": [
            ("Carboxymethylcellulose", False, [("eye drops", ["0.5%"])]),
            ("Tetrahydrozoline", False, [("eye drops", ["0.05%"])]),
            ("Tobramycin", True, [("eye drops", ["0.3%"])]),
            ("Moxifloxacin", True, [("eye drops", ["0.5%"])]),
            ("Olopatadine", True, [("eye drops", ["0.1%", "0.2%"])]),
            ("Timolol Maleate", True, [("eye drops", ["0.25%", "0.5%"])]),
        ],
    },
    "Antidiabetics": {
        "suffixes": ["glu", "met", "dia", "insu", "gly"],
        "indications": [
            "improvement of blood sugar control in adults with type 2 diabetes",
            "management of type 2 diabetes together with diet and exercise",
        ],
        "price": (6, 120),
        "generics": [
            ("Metformin", True, [("tablet", ["500mg", "850mg", "1g"])]),
            ("Gliclazide", True, [("tablet", ["30mg", "80mg"])]),
            ("Glimepiride", True, [("tablet", ["1mg", "2mg", "4mg"])]),
            ("Sitagliptin", True, [("tablet", ["50mg", "100mg"])]),
            ("Metformin + Sitagliptin", True, [("tablet", ["50mg/500mg", "50mg/1000mg"])]),
            ("Empagliflozin", True, [("tablet", ["10mg", "25mg"])]),
        ],
    },
    "Antifungals": {
        "suffixes": ["fungi", "zol", "tinea", "myc", "derm"],
        "indications": [
            "treatment of fungal skin infections such as athlete's foot and ringworm",
            "treatment of vaginal and oral yeast infections",
            "treatment of fungal nail and scalp infections",
        ],
        "price": (15, 300),
        "generics": [
            ("Clotrimazole", False, [("cream", ["1%"])]),
            ("Ketoconazole", False, [("cream", ["2%"]), ("tablet", ["200mg"])]),
            ("Miconazole", False, [("cream", ["2%"]), ("gel", ["2%"])]),
            ("Terbinafine", False, [("cream", ["1%"]), ("tablet", ["250mg"])]),
            ("Fluconazole", True, [("capsule", ["50mg", "150mg"])]),
            ("Nystatin", True, [("suspension", ["100,000IU/ml"])]),
        ],
    },
    "Cardiovascular": {
        "suffixes": ["card", "statin", "cor", "vasc", "rhythm"],
        "indications": [
            "reduction of LDL cholesterol and cardiovascular risk",
            "prevention of blood clots in patients at risk of heart attack or stroke",
            "management of angina and heart failure",
        ],
        "price": (8, 150),
        "generics": [
            ("Atorvastatin", True, [("tablet", ["10mg", "20mg", "40mg"])]),
            ("Rosuvastatin", True, [("tablet", ["10mg", "20mg"])]),
            ("Simvastatin", True, [("tablet", ["20mg", "40mg"])]),
            ("Clopidogrel", True, [("tablet", ["75mg"])]),
            ("Aspirin (low dose)", False, [("tablet", ["80mg", "100mg"])]),
            ("Isosorbide Mononitrate", True, [("tablet", ["30mg", "60mg"])]),
            ("Trimetazidine", True, [("tablet", ["35mg"])]),
        ],
    },
}

BRAND_PREFIXES = [
    "Bio", "Neo", "Medi", "Cura", "Vita", "Allo", "Zen", "Nova", "Celo", "Tri",
    "Ultra", "Pro", "Rex", "Duo", "Max", "Flo", "Lum", "Sana", "Ora", "Exa",
    "Kal", "Mira", "Pura", "Revi", "Sol", "Tera", "Vel", "Xan", "Ami", "Dyna",
]

BRAND_TAGS = ["", "", "", "", "", " Forte", " FR", " Plus", " XR", " Kids", " Max"]

DESCRIPTION_EXTRAS = [
    "Manufactured under cGMP-certified facilities.",
    "Each batch is quality-tested for potency and purity.",
    "Store below 30°C, protected from light and moisture.",
    "Trusted by pharmacies and hospitals nationwide.",
    "Formulated for fast onset and consistent results.",
    "Available in hospital and retail pack sizes.",
]
