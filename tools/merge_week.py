#!/usr/bin/env python3
"""Merge one week's flyer extractions into the union catalog data.json.

Usage:
  merge_week.py --prev public/data.json --nib raw/nib.json --icc raw/icc.json
                --apna raw/apna.json --sale-label "Oct 2 - Oct 5, 2026"
                --out public/data.json

Each raw file is a JSON array of {"name": str, "price": float, "unit": str,
"deal": str|None}. Missing raw files are skipped (store gets no prices).

Regular prices (optional): --store2k tools/raw/<date>/store2k.json adds a
separate regular_prices field from New India Bazar's order site (store2k.com,
a public Shopify products.json feed). Matching is any-brand: a regular price
from any brand of the same product counts. Regular prices are shown even when
store2k lists the item out of stock, and they never compete for the Best
badge (the app enforces that). Without --store2k, regular_prices are dropped:
stale regular prices are never shown.

Sale windows (optional): --sale-windows '{"New India Bazar": {"default": {"start": "2026-12-04", "end": "2026-12-17"}, "Produce": {"start": "2026-12-04", "end": "2026-12-07"}}, ...}'
writes a top-level sale_windows object with each store's flyer date ranges
(ISO dates): a default window plus per-category overrides, for flyers whose
sections run different dates (e.g. New India Bazar produce vs grocery). A
plain {"start", "end"} entry is accepted as the store default and normalized
to {"default": ...}. The app marks an item's sale prices stale once the
viewer's local date is past the end of its category's window (the override
when one exists for its store, else the store default); a store with no
window is treated as current (safe default for older data). Without
--sale-windows, no sale_windows field is written.
"""
import argparse, json, re, unicodedata
from collections import defaultdict
from datetime import datetime, timezone, timedelta

STORES = ["New India Bazar", "India Cash & Carry", "ApnaMandi"]

# Catalog categories (also the display order). Per-category sale windows
# are keyed by these names.
CATEGORIES = ["Produce", "Dairy & Frozen", "Rice, Flour & Grains", "Dals, Beans & Lentils",
              "Spices & Masalas", "Oils & Ghee", "Snacks & Sweets", "Pantry", "Household"]

# ---------------------------------------------------------------- name rules
# raw UPPER name -> canonical display name (covers cross-store aliases)
ALIASES = {
    "TINDORA": "Tindora (Ivy Gourd)",
    "ROUND TOMATO": "Round Tomato",
    "TOMATO REGULAR": "Round Tomato",
    "TOMATO ROMA": "Tomato (Roma)",
    "AMERICAN OKRA": "Okra",
    "YELLOW BANANA": "Banana",
    "BANANA": "Banana",
    "POMEGRANATE": "Pomegranate",
    "PERSIMMONS": "Persimmon",
    "MARADOL PAPAYA": "Papaya (Maradol)",
    "PAPAYA MEXICAN": "Papaya (Mexican)",
    "THAI COCONUT": "Coconut (Thai)",
    "PINEAPPLE": "Pineapple",
    "WATERMELON": "Watermelon",
    "CANTALOUPE": "Cantaloupe",
    "AVOCADO": "Avocado",
    "CANDY RED GRAPES": "Grapes (Candy Red)",
    "RED ONION": "Red Onion",
    "RED ONIONS": "Red Onion",
    "WHITE PUMPKIN": "Pumpkin (White)",
    "YELLOW PUMPKIN": "Pumpkin (Yellow)",
    "INDIAN EGGPLANT": "Eggplant (Indian)",
    "CHINESE EGGPLANT": "Eggplant (Chinese)",
    "AMERICAN EGGPLANT": "Eggplant (American)",
    "OPO": "Opo (Bottle Gourd)",
    "SINQUA": "Ridge Gourd (Sinqua)",
    "JAPANESE YAM": "Yam (Japanese)",
    "INDIAN BITTER MELON": "Bitter Gourd (Karela)",
    "KARELA": "Bitter Gourd (Karela)",
    "RED BELL PEPPER (HOT HOUSE)": "Bell Pepper (Red)",
    "RED BELL PEPPER": "Bell Pepper (Red)",
    "YELLOW BELL PEPPER (HOT HOUSE)": "Bell Pepper (Yellow)",
    "ORANGE BELL PEPPER (HOT HOUSE)": "Bell Pepper (Orange)",
    "CHERRY TOMATOES": "Cherry Tomato",
    "GREEN LIMES": "Lime",
    "LIME": "Lime",
    "ROMAINE HEARTS": "Romaine Hearts",
    "GREEN ONIONS": "Green Onion",
    "ASPARAGUS": "Asparagus",
    "ICEBERG LETTUCE": "Iceberg Lettuce",
    "ITALIAN PARSLEY": "Parsley (Italian)",
    "CUCUMBER": "Cucumber",
    "BEETS": "Beet",
    "INDIAN CARROT": "Carrot (Indian)",
    "CILANTRO": "Cilantro",
    "POTATO": "Potato",
    "POTATO WHITE": "Potato (White)",
    "GINGER": "Ginger",
    "SPINACH CELLO": "Spinach",
    "3 ROSE NATURE CARE": "3 Roses Nature Care Tea",
    "HALDIRAM'S FRESH PANEER": "Haldiram's Fresh Paneer",
    "KALVERT'S JEERA MASALA": "Kalvert's Jeera Masala",
    "MTR READY TO EAT": "MTR Ready To Eat",
    "HATHI BREAD 6 COMPARTMEN 125 PLATES": "Hathi 6-Compartment Plates (125)",
    "SUN BRAND COCONUT SHREDDED": "Sun Brand Shredded Coconut",
    "CANDY GRAPES": "Grapes (Candy Red)",
    "MEXICAN PAPAYA": "Papaya (Mexican)",
    "HATHI BRAND GARBONZO BEANS": "Hathi Brand Kabuli Chana",
    "VEER FLEX SEEDS": "Veer Flax Seeds",  # flyer typo; package reads "Flax Seeds (Alsi)"

    "AASHIRVAAD CHAKKI ATTA 10LB": "Aashirvaad Chakki Atta",
    "AASHIRVAAD CHAKKI ATTA 20LB": "Aashirvaad Chakki Atta",
    "BROOKE BOND RED LABEL 900G": "Brooke Bond Red Label",
    "BROOKE BOND RED LABEL 1.8KG": "Brooke Bond Red Label",
    "TAJ MAHAL TEA 450G": "Taj Mahal Tea",
    "TAJ MAHAL TEA 900G": "Taj Mahal Tea",
    "BAVAN JEERA 400G": "Bavan Jeera",
    "BAVAN JEERA 800G": "Bavan Jeera",
    "BANSI POHA THICK 2LB": "Bansi Poha Thick",
    "BANSI POHA THICK 4LB": "Bansi Poha Thick",
    "SPICY WORLD SABUDANA 2LB": "Spicy World Sabudana",
    "SPICY WORLD SABUDANA 4LB": "Spicy World Sabudana",
    "777 GINGELLY OIL 2L": "777 Gingelly Oil",
    "777 GINGELLY OIL 1L": "777 Gingelly Oil",
    "777 GINGELLY OIL 5L": "777 Gingelly Oil",
    "777 DIVINE DEEPAM OIL 500ML": "777 Divine Deepam Oil",
    "777 DIVINE DEEPAM OIL 1L": "777 Divine Deepam Oil",
    "DABUR MUSTARD OIL 1L": "Dabur Mustard Oil",
    "DABUR MUSTARD OIL 5L": "Dabur Mustard Oil",
    "NAYAB PREMIUM SAFFRON 1G": "Nayab Premium Saffron",
    "NAYAB PREMIUM SAFFRON 5G": "Nayab Premium Saffron",
    "ASHOKA GRATED COCONUT 310G": "Ashoka Grated Coconut",
    "ASHOKA GRATED COCONUT 930G": "Ashoka Grated Coconut",
    "MCVITIES DIGESTIVE COOKIES 360G": "McVities Digestive Cookies",
    "MCVITIES DIGESTIVE COOKIES 355G": "McVities Digestive Cookies",
    "HATHI BRAND GARBANZO BEANS": "Hathi Brand Kabuli Chana",
    "HATHI BRAND KABULI CHANA (GARBANZO)": "Hathi Brand Kabuli Chana",
    "HATHI KABULI CHANA": "Hathi Brand Kabuli Chana",
    "HATHI BREAD 6 COMPARTMENT 125 PLATES": "Hathi 6-Compartment Plates (125)",
    "HATHI BREAD COLD PRESSED PEANUT OIL": "Hathi Brand Cold Pressed Peanut Oil",
    "FIELD CUCUMBER": "Cucumber (Field)",
    "YELLOW ONION": "Onion (Yellow)",
    "HALLOWEEN PUMPKIN": "Pumpkin (Halloween)",
    "METHI": "Methi (Fenugreek)",
    "INDIAN OKRA": "Okra (Indian)",
    "KITCHEN XPRESS GRATED COCONUT": "Kitchen Xpress Grated/Shredded Coconut",
    "RED GRAPES": "Grapes (Candy Red)",
    "ORANGE BELL PEPPER": "Bell Pepper (Orange)",
    "AASHIRVAAD CHAKKI": "Aashirvaad Chakki Atta",
    # --- added 2026-10-30: spaced size-suffix / plural / spelling variants from this week's flyers
    "KARACHI'S CHAI BISCUITS": "Karachi Chai Biscuits",
    "KARACHI'S FRUIT BISCUITS": "Karachi Fruit Biscuits",
    "MTR GULAB JAMUN": "Mtr Gulab Jamun Can",
    "AME GUJARATI BAJRI FLOUR": "Ame Gujarati Bajri",
    "AME GUJARATI RAGI FLOUR": "Ame Gujarati Ragi",
    "VEER FESTIVE HAMPER": "Veer Festive Hampers",
    "SHEETAL RAJBHOG ICE CREAM": "Sheetal Rajbhoj Ice Cream",
    "RED LABEL TEA": "Brooke Bond Red Label",
    # --- added 2026-11-06: size-less ICC variants (size lives in the unit field)
    # and folds for legacy dup pairs the size-less names exposed
    "3 ROSES NATURE CARE": "3 Roses Nature Care Tea",
    "3 ROSES NATURE CARE 500GM": "3 Roses Nature Care Tea",
    "BOOST": "Boost 500 Gm",
    "BRITANNIA 50-50": "Britannia 50-50 372Gm",
    "DWARAKA BANANA CHIPS": "Dwaraka Banana Chips 340 Gm",
    "HATHI BRAND FENNEL SEEDS": "Hathi Brand Fennel Seeds 800 Gm",
    "HATHI BRAND KIDNEY BEANS": "Hathi Brand Kidney Beans 4Lb",
    "HATHI BRAND MOONG WHOLE (SMALL)": "Hathi Brand Moong Whole (Small) 4Lb",
    "HATHI BRAND TURMERIC POWDER": "Hathi Brand Turmeric Powder 800 Gm",
    "HATHI BRAND URID WHOLE": "Hathi Brand Urid Whole 4Lb",
    "ICC CASHEW": "Icc Cashew 400 Gm",
    "ICC RAW ALMOND": "Icc Raw Almond 400 Gm",
    "KNORR SOUPS ALL FLAVORS": "Knorr Soups All Flavors 41 Gm",
    "MCVITIE'S DIGESTIVE": "McVities Digestive Cookies",
    "MCVIE'S DIGESTIVE 360 GM": "McVities Digestive Cookies",
    "MIMI SOYA CHUNK": "Mimi Soya Chunk 220 Gm",
    "MTR BADAM DRINK R2D": "Mtr Badam Drink R2D 6 Pc",
    "MTR SAMBAR POWDER": "Mtr Sambar Powder 500 Gm",
    "NUTRELA SOYA CHUNK": "Nutrela Soya Chunk 220 Gm",
    "PRESTIGE ALUMINUM COOKER 2 L": "Prestige Aluminum 2 L Cooker",
    "PRESTIGE ALUMINUM COOKER 3 L": "Prestige Aluminum 3 L Cooker",
    "PRESTIGE STEEL COOKER 2 L": "Prestige Steel 2 L Cooker",
    "PRESTIGE STEEL HANDI COOKER 2 L": "Prestige Steel Handi 2 L Cooker",
    "RED LABEL NATURAL CARE": "Red Label Natural Care",
    "RED LABEL NATURAL CARE 1KG": "Red Label Natural Care",
    "RED LABEL NATURAL CARE 1 KG": "Red Label Natural Care",
    "SHAN GARLIC PASTE": "Shan Garlic Paste 700 Gm",
    "SHAN GINGER PASTE": "Shan Ginger Paste 700 Gm",
    "STEEL SPOONS": "Steel Spoons 6 Pc",
    "SURATI CHAT PAPDI": "Surati Chat Papdi 200 Gm",
    "ASHOKA PUNJABI SAMOSA": "Ashoka Punjabi Samosa 25 Pc",
    "NATURE'S FRUITS SOYA CHAAP": "Nature's Fruits Soya Chaap 1.87 Lb",
    "PARACHUTE COCONUT MILK": "Parachute Coconut Milk 400 Ml",
    "ASHIRWAAD ATTA": "Aashirvaad Chakki Atta",
    "ASHIRWAAD ATTA 20 LB": "Aashirvaad Chakki Atta",
    "GOLDEN GRAIN CHAKKI FRESH ATTA": "Golden Grain Chakki Fresh Atta 20 Lbs",
    "GOLDEN GRAIN CLASSIC EXTRA LONG GRAIN BASMATI RICE": "Golden Grain Classic Basmati",
    "GOLDEN GRAIN CLASSIC EXTRA LONG GRAIN BASMATI RICE 10 LBS": "Golden Grain Classic Basmati",
    "GOLDEN GRAIN PREMIUM EXTRA LONG BASMATI RICE": "Golden Grain Premium Basmati",
    "GOLDEN GRAIN PREMIUM EXTRA LONG BASMATI RICE 10 LB": "Golden Grain Premium Basmati",
    "GOLDEN GRAIN SHARBATI ATTA": "Golden Grain Sharbati Atta 20 Lbs",
    "GOLDEN GRAIN SONA MASOORI RICE": "Golden Grain Sona Masoori Rice 20Lb",
    "HATHI BRAND BASMATI MAMRA": "Hathi Brand Basmati Mamra 400 Gm",
    "HATHI BRAND BESAN": "Hathi Brand Besan 4 Lb",
    "HATHI BRAND CHAKKI ATTA": "Hathi Brand Chakki Atta 20Lb",
    "HATHI BRAND SURATI MAMRA": "Hathi Brand Surati Mamra 400 Gm",
    "LAXMI AGED BASMATI RICE": "Laxmi Aged Basmati Rice 10 Lb",
    "LAXMI COARSE SOOJI": "Laxmi Coarse Sooji 4 Lb",
    "MAGGI VEG ATTA NOODLES": "Maggi Veg Atta Noodles 435 Gm",
    "MTR POHA CUP / MASALA UPMA CUP / POHA KHATTA MEETHA CUP": "Mtr Poha Cup / Masala Upma Cup / Poha Khatta Meetha Cup 80 Gm",
    "MTR RAVA IDLI INSTANT MIX": "Mtr Rava Idli Instant Mix 500 Gm",
    "PATANJALI ATTA CUP NOODLES (CHATPATA)": "Patanjali Atta Cup Noodles (Chatpata) 70 Gm",
    "PATANJALI ATTA CUP NOODLES (YUMMY MASALA)": "Patanjali Atta Cup Noodles (Yummy Masala) 70 Gm",
    "PATANJALI CHATPATA ATTA NOODLES": "Patanjali Chatpata Atta Noodles 240 Gm",
    "PATANJALI CLASSIC ATTA NOODLES": "Patanjali Classic Atta Noodles 240 Gm",
    "SHASTHA IDLY RICE": "Shastha Idly Rice 20 Lb",
    "SHASTHA SONA MASOORI RICE": "Shastha Sona Masoori Rice 20 Lb",
    "HATHI BRAND GARBANZO": "Hathi Brand Kabuli Chana",
    "HATHI BRAND GARBANZO 4 LB": "Hathi Brand Kabuli Chana",
    "HATHI BRAND MASOOR DAL": "Hathi Brand Masoor Dal 4 Lb",
    "HATHI BRAND MOONG DAL WASHED": "Hathi Brand Moong Dal Washed 4 Lb",
    "HATHI BRAND WHOLE INDIAN MASOOR DAL": "Hathi Brand Whole Indian Masoor Dal 4Lb",
    "SIKANDER PEANUT": "Sikander Peanut 400 Gm",
    "EVEREST GINGER GARLIC PASTE": "Everest Ginger Garlic Paste 300 Gm",
    "HATHI BRAND CUMIN SEEDS": "Hathi Brand Cumin Seeds 2Lb",
    "AMUL PURE GHEE": "Amul Pure Ghee 1L",
    "GRAMIYAA PEANUT OIL": "Gramiyaa Peanut Oil 4.43 L",
    "BRITANNIA GOODDAY COOKIES": "Britannia Good Day",
    "BRITANNIA GOODDAY COOKIES 600GM": "Britannia Good Day",
    "GOLDEN BISCUITS ALL FLAVORS": "Golden Biscuits All Flavors 2.5 Lb",
    "LAXMI PHOOL MAKHANA": "Laxmi Phool Makhana 200 Gm",
    "MTR GULAB JAMUN MIX": "Mtr Gulab Jamun Mix 500 Gm",
    "MTR GULAB JAMUN TIN": "Mtr Gulab Jamun Tin 1 Kg",
    "VIDHYA PANI PURI": "Vidhya Pani Puri 260 Gm",
    "AHMED MIXED PICKLE": "Ahmed Mixed Pickle 1 Kg",
    "BRU GREEN LABEL COFFEE": "Bru Green Label Coffee 500 Gm",
    "COTHAS COFFEE SPECIALTY BLEND": "Cothas Coffee Specialty Blend 454 Gm",
    "DEEP PICKLE ALL FLAVORS": "Deep Pickle All Flavors 720 Gm",
    "KISSAN JAM (MIXED FRUIT)": "Kissan Mixed Fruit Jam",
    "KISSAN JAM (MIXED FRUIT) 500 GM": "Kissan Mixed Fruit Jam",
    "MAGGI HOT & SWEET SAUCE": "Maggie Hot & Sweet",
    "MAGGI HOT & SWEET SAUCE 1 KG": "Maggie Hot & Sweet",
    "MAGGI NOODLES": "Maggi Noodles 560 Gm",
    "RED LABEL TEA 1 KG": "Brooke Bond Red Label",
    "RED LABEL TEA 900G": "Brooke Bond Red Label",
    "RED LABEL TEA 900 GM": "Brooke Bond Red Label",
    "RED LABEL TEA 1800G": "Brooke Bond Red Label",
    "RED LABEL TEA 1800 GM": "Brooke Bond Red Label",
    "SURATI PICKLE ALL FLAVORS": "Surati Pickle All Flavors 700 Gm",
    "TATA AGNI TEA": "Tata Agni Tea 1Kg",
    "TATA PREMIUM TEA": "Tata Premium Tea 1Kg",
    "TATA TEA GOLD": "Tata Gold Tea",
    "TATA TEA GOLD 900 GM": "Tata Gold Tea",
    "THREPTIN DISKETTES CHOCOLATE & LITE": "Threptin Diskettes Chocolate & Lite 275 Gm",
    "THUMS UP CAN": "Thums Up Can 24 Pack",
    "TOP RAMEN NOODLES": "Top Ramen Noodles 480 Gm",
    "GREEN BELL PEPPERS": "Green Bell Pepper",
    "DABUR REAL JUICE": "Dabur Real Juice All Variety",
    "ASHOKA PLAIN MALAYSIAN PARATHA": "Ashoka Malaysian Plain Paratha",
    "MIRCH MASALA MALAYSIAN STYLE PLAIN PARATHA": "Mirch Masala Plain Paratha",
    "AASHIRVAAD CHAKKI ATTA 20 LB": "Aashirvaad Chakki Atta",
    "DABUR MUSTARD OIL 1 L": "Dabur Mustard Oil",
    "DABUR MUSTARD OIL 5 L": "Dabur Mustard Oil",
    "VEER MOONG WHOLE 2 LB": "Veer Moong Whole",
    "VEER MOONG WHOLE 4 LB": "Veer Moong Whole",
    "VEER URAD GOTA 2 LB": "Veer Urad Gota",
    "VEER URAD GOTA 4 LB": "Veer Urad Gota",
    "VEER ORGANIC CHANA DAL 2 LB": "Veer Organic Chana Dal",
    "VEER ORGANIC CHANA DAL 4 LB": "Veer Organic Chana Dal",
    "VEER ORGANIC KABULI CHANA 2 LB": "Veer Organic Kabuli Chana",
    "VEER ORGANIC KABULI CHANA 4 LB": "Veer Organic Kabuli Chana",
    "VEER ORGANIC KALA CHANA 2 LB": "Veer Organic Kala Chana",
    "VEER ORGANIC KALA CHANA 4 LB": "Veer Organic Kala Chana",
    "VEER ORGANIC URAD GOTA 2 LB": "Veer Organic Urad Gota",
    "VEER ORGANIC URAD GOTA 4 LB": "Veer Organic Urad Gota",
    "VEER ORGANIC URAD DAL 2 LB": "Veer Organic Urad Dal",
    "VEER ORGANIC URAD DAL CHILKA 4 LB": "Veer Organic Urad Dal Chilka",
    "VEER ORGANIC ARHAR DAL 4 LB": "Veer Organic Arhar Dal",
    "VEER ORGANIC SABUT URAD 4 LB": "Veer Organic Sabut Urad",
    "VEER RICE FLOUR 2 LB": "Veer Rice Flour",
    "VEER RICE FLOUR 4 LB": "Veer Rice Flour",
    "LEMONS": "Lemon",
    "RUSSET POTATOES": "Russet Potato",
    "CARROTS": "Carrot",
    "POTATOES 10 LB BAG": "Potato 10 Lb Bag",
    "WAGH BAKRI PREMIUM TEA 2 LBS": "Wagh Bakri Premium Tea",
    "TATA GOLD TEA 900G": "Tata Gold Tea",
    "TEA INDIA MAMRI ASSAM TEA 907G": "Tea India Mamri Assam Tea",
    "BRU INSTANT COFFEE 200G": "Bru Instant Coffee",
    "AASHIRVAAD CHAKKI ATTA 10 LBS": "Aashirvaad Chakki Atta",
    "AASHIRVAAD CHAKKI ATTA 20 LBS": "Aashirvaad Chakki Atta",
    "SUJATA ATTA MULTIGRAIN 20 LB": "Sujata Atta Multigrain",
    "SHRINATH CHAKKI ATTA 20 LBS": "Shrinath Chakki Atta",
    "SUJATA GOLD ATTA 20 LBS": "Sujata Gold Atta",
    "SUJATA CHAKKI ATTA 10 LBS": "Sujata Chakki Atta 10Lb",
    "SUJATA CHAKKI ATTA 20 LBS": "Sujata Chakki Atta 20 Lb",
    "TELUGU SONA MASOORI 20 LBS": "Telugu Sona Masoori",
    "DECCAN IDLY RICE 20 LBS": "Deccan Idly Rice",
    "DECCAN SONA MASOORI 20 LBS": "Deccan Sona Masoori",
    "SHRINATH SONA MASOORI 20 LBS": "Shrinath Sona Masoori",
    "SHRINATH IDLI RICE 20 LBS": "Shrinath Idli Rice",
    "AMMA'S SONA MASOORI 20 LBS": "Amma's Sona Masoori",
    "NANDI SONA MASOORI 22 LBS": "Nandi Sona Masoori",
    "NANDI IDLI RICE 20 LBS": "Nandi Idli Rice",
    "IDLI RICE 20 LBS": "Idli Rice",
    "KOHINOOR PLATINUM BASMATI 10 LBS": "Kohinoor Platinum Basmati",
    "GOLDEN GRAIN PREMIUM BASMATI 10 LBS": "Golden Grain Premium Basmati",
    "GOLDEN GRAIN CLASSIC BASMATI 10 LBS": "Golden Grain Classic Basmati",
    "KOHINOOR GOLD BASMATI 10 LBS": "Kohinoor Gold Basmati",
    "BAVAN BASMATI RICE 10 LBS": "Bavan Basmati Rice",
    "CLASSIC BASMATI RICE 10 LBS": "Classic Basmati Rice",
    "TELUGU ROASTED UPMA RAVA 4 LBS": "Telugu Roasted Upma Rava",
    "TELUGU ROASTED DALIA SPLITS 4 LBS": "Telugu Roasted Dalia Splits",
    "AASHIRVAAD BESAN 4 LBS": "Aashirvaad Besan",
    "DEEP BESAN 4 LBS": "Deep Besan",
    "TELUGU ORGANIC IDLI RAVA 4 LBS": "Telugu Organic Idli Rava",
    "TELUGU IDLI RAVA 4 LBS": "Telugu Idli Rava 4 Lb",
    "DEEP SOUTH INDIAN IDLI RAVA 4 LBS": "Deep South Indian Idli Rava",
    "DEEP SOUTH INDIAN RICE FLOUR 4 LBS": "Deep South Indian Rice Flour",
    "SPICY WORLD SUJI 4 LBS": "Spicy World Suji",
    "BANSI POHA THICK 2 LBS": "Bansi Poha Thick",
    "BANSI POHA THICK 4 LBS": "Bansi Poha Thick",
    "TELUGU POHA THICK 4 LBS": "Telugu Poha Thick",
    "SPICY WORLD SABUDANA 2 LBS": "Spicy World Sabudana",
    "SPICY WORLD SABUDANA 4 LBS": "Spicy World Sabudana",
    "MCVITIES DIGESTIVE COOKIES 2X 360G": "McVities Digestive Cookies",
    "BRITANNIA GOOD DAY 600G": "Britannia Good Day",
    "BIKANO SOAN PAPDI 250G": "Bikano Soan Papdi",
    "BRITANNIA MARIE GOLD COOKIES 1.2KG": "Britannia Marie Gold Cookies",
    "BRITANNIA BUTTER COOKIES 300G": "Britannia Butter Cookies",
    "BRITANNIA MASKA CHASKA 372G": "Britannia Maska Chaska",
    "ASHOKA JUMBO PUNJABI SAMOSA 1.8KG": "Ashoka Jumbo Punjabi Samosa",
    "MIRCH MASALA PLAIN PARATHA 2KG": "Mirch Masala Plain Paratha",
    "CRISPY TEA RUSK 200G": "Crispy Tea Rusk",
    "CRISPY CAKE RUSK 550G": "Crispy Cake Rusk",
    "PARLE-G GOLD 1KG": "Parle-G Gold",
    "PARLE-G 799G": "Parle-G",
    "PARLE ELAICHI RUSK 1.092 KG": "Parle Elaichi Rusk",
    "ASHOKA GARLIC NAAN 1KG": "Ashoka Garlic Naan",
    "ASHOKA MALABAR PARATHA 1080G": "Ashoka Malabar Paratha",
    "ASHOKA TANDOORI NAAN 1.2KG": "Ashoka Tandoori Naan",
    "ASHOKA MALAYSIAN PLAIN PARATHA 2KG": "Ashoka Malaysian Plain Paratha",
    "ASHOKA ASLI PARATHA 1.2KG": "Ashoka Asli Paratha",
    "DEEP BREAD PAKORA 414G": "Deep Bread Pakora",
    "DEEP HOMESTYLE PARATHA 2 LBS": "Deep Homestyle Paratha",
    "DEEP PUNJABI SAMOSA 1 KG": "Deep Punjabi Samosa",
    "DEEP JUMBO PUNJABI SAMOSA 22.8OZ": "Deep Jumbo Punjabi Samosa",
    "DEEP TANDOORI NAAN 1.2KG": "Deep Tandoori Naan",
    "KAWAN PLAIN PARATHA 2KG": "Kawan Plain Paratha",
    "HALDIRAM'S FRESH PANEER 360G": "Haldiram's Fresh Paneer",
    "HALDIRAM'S FRESH PANEER 800G": "Haldiram's Fresh Paneer",
    "TASTY FRESH PANEER BLOCK 400G": "Tasty Fresh Paneer Block",
    "SACH A2 PANEER 8OZ": "Sach A2 Paneer",
    "SACH PANEER 8OZ": "Sach Paneer",
    "DEEP DAHI YOGURT 5 LBS": "Deep Dahi Yogurt",
    "BIKANO RASMALAI 850G": "Bikano Rasmalai",
    "BIKANO RASEGOLLA GULAB JAMUN 1KG": "Bikano Rasgolla Gulab Jamun",
    "SAHIB FRESH PANEER 5 LBS": "Sahib Fresh Paneer",
    "SARAH WHOLE MILK 1 GAL": "Sarah Whole Milk",
    "HALDIRAM'S RASGULLA GULAB JAMUN 1KG": "Haldiram's Rasgulla Gulab Jamun",
    "AMUL BUTTER SALTED 500G": "Amul Butter Salted",
    "HANS PUNJABI GUR 5 LBS": "Hans Punjabi Gur",
    "DEEP SOUTH INDIAN JAGGERY POWDER 2 LBS": "Deep South Indian Jaggery Powder",
    "MAGGIE NOODLES 560G": "Maggi Noodles 560 Gm",
    "CHING'S VEG HAKKA NOODLES 800G": "Ching's Veg Hakka Noodles",
    "ZULKA PURE CANE SUGAR 4 LBS": "Zulka Pure Cane Sugar",
    "HALDIRAM'S PANI PURI KIT 360G": "Haldiram's Pani Puri Kit",
    "MAGGIE HOT & SWEET 1KG": "Maggie Hot & Sweet",
    "HAJOORI KASHMIRA MASALA JEERA 24 PACK": "Hajoori Kashmira Masala Jeera",
    "DABUR REAL JUICE ALL VARIETY 1 LTR": "Dabur Real Juice All Variety",
    "BANSI GREEN PEAS 2 LBS": "Bansi Green Peas",
    "VERKA SARSON KA SAAG 800G": "Verka Sarson Ka Saag",
    "VERKA SOYA CHAAP 800G": "Verka Soya Chaap",
    "KHAZANA SOYA CHAAP 800G": "Khazana Soya Chaap",
    "ASHOKA SOYA CHAAP 850G": "Ashoka Soya Chaap",
    "DEEP KHAKHRA 7OZ": "Deep Khakhra",
    "APNI MANDI RAW PEANUTS 4 LBS": "Apni Mandi Raw Peanuts",
    "DEEP RAW PEANUTS 4 LBS": "Deep Raw Peanuts",
    "JUMBO RAW CASHEWS 300G": "Jumbo Raw Cashews",
    "KISSAN MIXED FRUIT JAM 500G": "Kissan Mixed Fruit Jam",
    "SHAN GINGER GARLIC PASTE 700G": "Shan Ginger & Garlic Paste 700 Gm",
    "ASHOKA GINGER GARLIC PASTE 700G": "Ashoka Ginger Garlic Paste",
    "VERKA GINGER GARLIC PASTE 750G": "Verka Ginger Garlic Paste",
    "NANAK DESI GHEE 56OZ": "Nanak Desi Ghee",
    "MILKYMIST COW GHEE 1 LTR": "Milkymist Cow Ghee",
    "AMUL DESI GHEE 907G": "Amul Desi Ghee",
    "PATANJALI COW GHEE 905G": "Patanjali Cow Ghee",
    "VERKA DESI GHEE 120OZ": "Verka Desi Ghee",
    "BHANU COLD PRESSED PEANUT OIL 2 LTR": "Bhanu Cold Pressed Peanut Oil",
    "BHANU KACHI GHANI MUSTARD OIL 1 LTR": "Bhanu Kachi Ghani Mustard Oil",
    "VERKA MUSTARD OIL 4 LTR": "Verka Mustard Oil",
    "VERKA PEANUT OIL 4 LTR": "Verka Peanut Oil",
    "PATANJALI MUSTARD OIL 1 LTR": "Patanjali Mustard Oil",
    "DABUR MUSTARD OIL 1 LTR": "Dabur Mustard Oil",
    "DABUR MUSTARD OIL 5 LTR": "Dabur Mustard Oil",
    "777 GINGELLY OIL 1 LTR": "777 Gingelly Oil",
    "777 GINGELLY OIL 2 LTR": "777 Gingelly Oil",
    "777 GINGELLY OIL 5 LTR": "777 Gingelly Oil",
    "777 DIVINE DEEPAM OIL 1 LTR": "777 Divine Deepam Oil",
    "NANDI PEANUT OIL 5 LTR": "Nandi Peanut Oil",
    "NANDI SESAME OIL 5 LTR": "Nandi Sesame Oil",
    "BAVAN KESAR MANGO PULP 850G": "Bavan Kesar Mango Pulp",
    "CYCLE PURE POOJA OIL 500ML": "Cycle Pure Pooja Oil",
    "MEHARBAN PITTED DATES 24OZ": "Meharban Pitted Dates",
    "DEEP PITTED DATES 24OZ": "Deep Pitted Dates",
    "ATUL BAKERY DRYFRUIT KACHORI 400G": "Atul Bakery Dryfruit Kachori",
    "DEEP KHARI ALL VARIETY 7OZ": "Deep Khari All Variety",
    "NESTLE EVERYDAY POWDER 850G": "Nestle Everyday Powder",
    "SHAN PICKLES ALL VARIETY 1KG": "Shan Pickles All Variety",
    "SHAN RECIPE & SEASONING MIX SMALL BOX": "Shan Recipe & Seasoning Mix",
    "HAPPY PANDA TAMARIND SEEDLESS 400G": "Happy Panda Tamarind Seedless",
    "HALDIRAM'S GAJAR HALWA 282G": "Haldiram's Gajar Halwa",
    "HALDIRAM'S KAJU DELIGHT 500G": "Haldiram's Kaju Delight",
    "HALDIRAM'S MOTICHOOR LADOO 360G": "Haldiram's Motichoor Ladoo",
    "CHAOKOH COCONUT MILK 13.5 OZ": "Chaokoh Coconut Milk",
    "CHHEDA'S SNACKS 170G": "Chheda's Snacks",
    "BAMBINO ROASTED VERMICELLI 800G": "Bambino Roasted Vermicelli",
    "BHANU ROASTED CHANA 800G": "Bhanu Roasted Chana",
    "KITCHENXPRESS GRATED COCONUT 312G": "Kitchen Xpress Grated/Shredded Coconut",
    "TELUGU GRATED COCONUT 312G": "Telugu Grated Coconut",
    "TELUGU THATI MUNJALU 300G": "Telugu Thati Munjalu",
    "TELUGU CHINTHA CHIGURU 100G": "Telugu Chintha Chiguru",
    "HANS/HATHI DALS ASSORTED 4 LBS": "Hans/Hathi Dal (Masoor/Chana/Kala Chana/Kabuli)",
    "PRABHUJI ALL VARIETY 900G": "Prabhuji Snacks All Variety",
    "PANEER PAKODA 1.6KG": "Paneer Pakoda",
    # 2026-11-13 run: ApnaMandi prints produce as "Banana Yellow" etc.; ICC
    # no-space size suffixes (1Kg/4Lb/5Ltr) vs spaced catalog names.
    "BANANA YELLOW": "Banana",
    "APPLE GALA SMALL": "Gala Apple",
    "APPLE RED": "Red Apple",
    "GRAPE GREEN": "Green Grapes",
    "COCONUT BROWN": "Coconut",
    "ONION RED LOOSE": "Red Onion",
    "ONION YELLOW": "Onion (Yellow)",
    "CABBAGE GREEN": "Green Cabbage",
    "POTATO RUSSET": "Russet Potato",
    "PUMPKIN WHITE": "Pumpkin (White)",
    "PUMPKIN YELLOW": "Pumpkin (Yellow)",
    "CUCUMBER FIELD": "Cucumber (Field)",
    "GINGER CHINA": "Ginger",
    "ONION GREEN": "Green Onion",
    "SINQWA": "Ridge Gourd (Sinqua)",
    "SPINACH BUNCH": "Spinach",
    "ZUCCHINI GREEN": "Zucchini",
    "TURMERIC YELLOW": "Yellow Turmeric",
    "ONION RED 25LB BAG": "Red Onion 25 Lb Bag",
    "YELLOW ONIONS": "Onion (Yellow)",
    "EGGPLANT INDIAN": "Eggplant (Indian)",
    "THAI CHILLI": "Thai Chili",
    "PAPAYA": "Papaya (Mexican)",  # ICC prints plain "Papaya"; last week it was Mexican Papaya $0.85/lb, now $0.89/lb
    "RED LABEL TEA 1KG": "Brooke Bond Red Label",
    "THUMS UP 24 PACK": "Thums Up Can 24 Pack",
    "KISSAN MIXED FRUIT JAM 500GM": "Kissan Mixed Fruit Jam",
    "CHING'S VEG HAKKA NOODLES 840GM": "Ching's Hakka Noodles 840Gm",
    "TELUGU IDLI RAVA 4LB": "Telugu Idli Rava 4 Lb",
    "ASHOKA PUNJABI SAMOSA 25PC": "Ashoka Punjabi Samosa 25 Pc",
    "HATHI BRAND BESAN 4LB": "Hathi Brand Besan 4 Lb",
    "SHASTHA SONA MASOORI RICE 20LB": "Shastha Sona Masoori Rice 20 Lb",
    "LAXMI AGED BASMATI RICE 10LB": "Laxmi Aged Basmati Rice 10 Lb",
    "GOLDEN GRAIN PREMIUM EXTRA LONG GRAIN BASMATI RICE 10LB": "Golden Grain Premium Extra Long Grain Basmati Rice 10 Lbs",
    "LAXMI MUSTARD OIL 5LTR": "Laxmi Mustard Oil 5Lt",
    "HATHI BRAND MUSTARD OIL 5LTR": "Hathi Brand Mustard Oil 5Lt",
    "HATHI BRAND PEANUT OIL 2L": "Hathi Brand Peanut Oil 2 L",
    "TATA GOLD 900GM": "Tata Gold Tea",
    "RED LABEL NATURAL CARE TEA 1KG": "Red Label Natural Care",
    "DABUR MUSTARD OIL 5LTR": "Dabur Mustard Oil 5Lt",
    "DEEP SI JAGGERY POWDER 2LB": "Deep Si Jaggery Powder",
    "TASTY FRESH PANEER BLOCK 400GM": "Tasty Fresh Paneer Block",
    "ASHOKA JUMBO PUNJABI SAMOSA 25PCS": "Ashoka Jumbo Punjabi Samosa",
    "ASHOKA TANDOORI NAAN FP 1275GM": "Ashoka Tandoori Naan 1275 Gm",
    "TELUGU GRATED COCONUT 312GM": "Telugu Grated Coconut",
    "ASHOKA SOYA CHAAP 850GM": "Ashoka Soya Chaap",
    "HAPPY PANDA SEEDLESS TAMARIND 400GM": "Happy Panda Seedless Tamarind",
    "BAMBINO ROASTED VERMICELLI 800GM": "Bambino Roasted Vermicelli",
    "BHANU KACHI GHANI MUSTARD OIL 1LTR": "Bhanu Kachi Ghani Mustard Oil",
    "SPICY WORLD SUJI 4LB": "Spicy World Suji",
    "HALDIRAM'S PANIPURI 360GM": "Haldiram's Panipuri",
    "SHRINATH CHAKKI ATTA 20LB": "Shrinath Chakki Atta",
    "GOLDEN GRAIN PREMIUM LONG GRAIN BASMATI (GREEN) 10LB": "Golden Grain Premium Long Grain Basmati",
    "GOLDEN GRAIN CLASSIC LONG GRAIN BASMATI (BLUE) 10LB": "Golden Grain Classic Long Grain Basmati",
    "MEHARBAN MANGO JUICE, LYCHEE, GUAVA 3LTR": "Meharban Juice 3 Ltr",
    "BAVAN MANGO PULP 850GM": "Bavan Mango Pulp",
    "VERKA SARSON SAAG 800GM": "Verka Sarson Ka Saag",
    "AMUL GHEE 907GM": "Amul Ghee",
    "CRISPY CAKE RUSK 550GM": "Crispy Cake Rusk",
    "PARLE ELAICHI RUSK 1092GM": "Parle Elaichi Rusk",
    "CRISPY TEA TOAST 200GM": "Crispy Tea Toast",
    "TELUGU CHINTA CHIGURU LEAVES 100GM": "Telugu Chintha Chiguru",
    "DEEP JUMBO SAMOSA 15 PCS": "Deep Jumbo Punjabi Samosa",
    "DEEP BESAN 4LB": "Deep Besan",
    # legacy twin: catalog held both "Sujata Chakki Atta 20 Lb" and "20Lb";
    # fold the no-space variant into the spaced one (2026-11-13).
    "SUJATA CHAKKI ATTA 20LB": "Sujata Chakki Atta 20 Lb",
    # --- added 2026-11-20: NIB back after a blank week; Apna/ICC spelling
    # and no-space size-suffix variants (Gm/Ltr/Lb) vs spaced catalog names.
    "CHILLY JALAPENO": "Chilli Jalapeño",  # ICC lists both spellings, same $1.39/lb
    "EGGPLANT AMERICAN": "Eggplant (American)",  # fold legacy "Eggplant American" forward
    "DAIKON (MOOLI)": "Daikon",
    "ANAR (POMEGRANATE)": "Pomegranate (Anar)",
    "GREEN PEAR": "Pear Green",
    "FUJI APPLES": "Fuji Apple",
    "D'ANJOU PEARS": "D'Anjou Pear",
    "RED APPLES": "Red Apple",
    "GREEN GRAPE": "Green Grapes",
    "GOLDEN KIWI": "Gold Kiwi",
    "YELLOW KADDU": "Pumpkin (Yellow)",
    "TURNIP SACK": "Turnip",
    "YAM": "Yam (Japanese)",
    "CELLO SPINACH": "Spinach",
    "CHINA GINGER": "Ginger",
    "BROWN COCONUT": "Coconut",
    "POTATO 5LB": "Potato 5 Lb Bag",
    "VEER MAKHANA MINT": "Veer Mint Makhana",
    "VEER MAKHANA PERI PERI": "Veer Peri Peri Makhana",
    "AASHIRVAAD CHAKKI WHOLE WHEAT FLOUR": "Aashirvaad Chakki Atta",
    "AMMA'S SONA MASOORI 20LB": "Amma's Sona Masoori",
    "AMMA'S KITCHEN SONA MASOORI RICE 20LB": "Amma's Kitchen Sona Masoori Rice",
    "BAVAN BASMATI RICE 10LB": "Bavan Basmati Rice",
    "KHAZANA ORGANIC IDLY RICE 10LBS": "Khazana Organic Idly Rice",
    "NANDI IDLI RICE 20LB": "Nandi Idli Rice",
    "NANDI SONA MASOORI 22LB (20+2)": "Nandi Sona Masoori",
    "ROYAL BASMATI RICE 20LB": "Royal Basmati Rice",
    "SUJATA ATTA MULTIGRAIN 10LB": "Sujata Atta Multigrain",
    "TELUGU POHA THICK 4LB": "Telugu Poha Thick",
    "TELUGU ROASTED DALIA SPLIT 4LB": "Telugu Roasted Dalia Split",
    "BANSI IQ GREEN PEAS 2LB": "Bansi Green Peas",
    "ASHOKA GINGER GARLIC PASTE 700GM": "Ashoka Ginger Garlic Paste",
    "ASHOKA GRATED COCONUT 310GM": "Ashoka Grated Coconut",
    "ASHOKA GRATED COCONUT 930GM": "Ashoka Grated Coconut",
    "VERKA GINGER GARLIC PASTE 750GM": "Verka Ginger Garlic Paste",
    "ASHOKA GARLIC NAAN 2LB": "Ashoka Garlic Naan",
    "ASHOKA TANDOORI NAAN 2LB": "Ashoka Tandoori Naan",
    "CHAOKOH COCONUT MILK 400ML": "Chaokoh Coconut Milk",
    "KHAZANA SOYA CHAAP 800GM": "Khazana Soya Chaap",
    "PRAN PLAIN PARATHA 2.4KG": "Pran Plain Paratha",
    "MTR SAMBAR POWDER 500GM": "Mtr Sambar Powder 500 Gm",
    "MAGGI NOODLES 560GM": "Maggi Noodles 560 Gm",
    "TAMICON TAMARIND 500GM": "Tamicon Tamarind",
    "BHANU ROASTED CHANA 800GM": "Bhanu Roasted Chana",
    "HATHI BRAND WHOLE CUMIN 32OZ": "Hathi Brand Cumin Whole",
    "HATHI GARBANZOS": "Hathi Brand Kabuli Chana",
    "EVEREST GINGER GARLIC PASTE 300GM": "Everest Ginger Garlic Paste 300 Gm",
    "GOLDEN GRAIN SHARBATI ATTA 20 LB": "Golden Grain Sharbati Atta 20 Lbs",
    "777 GINGELLY OIL 1LTR": "777 Gingelly Oil",
    "777 GINGELLY OIL 2LTR": "777 Gingelly Oil",
    "777 GINGELLY OIL 5LTR": "777 Gingelly Oil",
    "DABUR MUSTARD OIL 1LTR": "Dabur Mustard Oil",
    "HATHI BRAND COLD PRESSED PEANUT OIL 2L": "Hathi Brand Cold Pressed Peanut Oil",
    "LAXMI MUSTARD OIL 5L": "Laxmi Mustard Oil 5Lt",
    "TATA GOLD TEA 900GM": "Tata Gold Tea",
    "TATA TEA PREMIUM 1KG": "Tata Premium Tea 1Kg",
    "WAGH BAKRI TEA": "Wagh Bakri",
    "WAGH BAKRI PREMIUM TEA 1KG": "Wagh Bakri Premium Tea",
    "WAGH BAKRI MASALA CHAI TEA BAGS": "Wagh Bakri Masala Tea Bags",
    "KISSAN MIXED FRUIT JAM 700GM": "Kissan Mixed Fruit Jam",
    "BRU INSTANT COFFEE CHICORY 200GM": "Bru Instant Coffee",
    "MAAZA LYCHEE, GUAVA, MANGO JUICE 1LTR": "Maaza Juice (Guava/Mango/Lychee)",
    "BROOKE BOND RED LABEL LOOSE LEAF BLACK TEA 1.8KG": "Brooke Bond Red Label",
    "BROOKE BOND RED LABEL LOOSE LEAF BLACK TEA 900GM": "Brooke Bond Red Label",
    "THUMS UP 24CANS": "Thums Up Can 24 Pack",
    "BRITANNIA BUTTER COOKIES 300GM": "Britannia Butter Cookies",
    "BRITANNIA GOOD DAY CASHEW 600GM": "Britannia Good Day",
    "BRITANNIA GOOD DAY PISTA & ALMONDS 600GM": "Britannia Good Day",
    "BRITANNIA GOOD DAY BUTTER COOKIES 600GM": "Britannia Good Day",
    "BRITANNIA MARIE GOLD 1.2KG": "Britannia Marie Gold",
    "BRITANNIA 50:50 MASKA CHASKA 372GM": "Britannia 50-50 372Gm",
    "KARACHI'S OSMANIA BISCUITS": "Karachi Osmania Biscuits",
    "NIB RATLAMI SEV": "Ratlami Sev",
    "PARLE RUSK REAL ELACHI 300GM": "Parle Elaichi Rusk",
    "TELUGU CHINTHA CHIGURU LEAVES 100GM": "Telugu Chintha Chiguru",
    "TELUGU THATI MUNJALU 300GM": "Telugu Thati Munjalu",
    "ATUL DRY FRUIT KACHORI 400G": "Atul Bakery Dryfruit Kachori",
    # --- added 2026-11-27: size-less / descriptor variants vs spaced catalog names
    "SAFFRON": "Saffron (The Gathering Of Saffron)",  # NIB $59.99/1oz, same as last week's Gathering of Saffron
    "FROOTI MANGO": "Frooti Mango 200Ml",  # Apna $7.99/200ml (was $8.99)
    "PARLE G ORIGINAL": "Parle G Original 799Gm",  # Apna lists 799g $2.99 and 56g 6-for-$0.99; keep 799g
    "PARLE GLUCO BISCUITS": "Parle Gluco Biscuits 56.4 Gms",
    "HATHI BRAND PEANUT OIL": "Hathi Brand Peanut Oil 2 L",
    "NANAK GHEE": "Nanak Desi Ghee",  # Apna 56oz jar = 1.65612 L, same as Desi Ghee 56oz
    "SHRINATH WHOLE WHEAT FLOUR": "Shrinath Chakki Atta",  # chakki atta = whole wheat flour, same 20 lb
    "SHRINATH SONA MASOORI RICE": "Shrinath Sona Masoori",
    "SUN BRAND BESAN": "Sun Brand Chana Besan 4Lb",
    "VEER PUNJABI BESAN 20 LB": "Veer Punjabi Besan",
    "VEER PUNJABI BESAN 40 LB": "Veer Punjabi Besan",
    "GOLDEN GRAIN CLASSIC EXTRA LONG BASMATI RICE": "Golden Grain Classic Extra Long Basmati Rice 10Lb",
    "HATHI BRAND GARBANZOS": "Hathi Brand Kabuli Chana",
    "ATUL DRY FRUIT KACHORI": "Atul Bakery Dryfruit Kachori",
    "PARLE RUSK REAL ELACHI": "Parle Elaichi Rusk",
    "VERKA SARSON SAAG": "Verka Sarson Ka Saag",
    "BRITANNIA GOOD DAY BUTTER COOKIES": "Britannia Good Day",
    "BRITANNIA GOOD DAY CASHEW": "Britannia Good Day",
    "BRITANNIA GOOD DAY PISTA & ALMONDS": "Britannia Good Day",
    "HALDIRAM'S PANEER": "Haldiram's Fresh Paneer",  # Apna 800g $11.99 = Fresh Paneer 800g
    "MEHARBAN MANGO JUICE, LYCHEE, GUAVA": "Meharban Juice 3 Ltr",
    "RED LABEL NATURAL CARE TEA": "Red Label Natural Care",
    "JALAPEÑO": "Chilli Jalapeño",
    "LONG GREEN BEANS": "Long Beans",
    "LOOSE CARROT": "Carrot",
    "MANDARIN WITH LEAVES": "Mandarin With Leaf",
    # --- added 2026-12-04: size-less / "Family Pack" / spelling variants
    "MINT FRESH": "Mint",  # ICC "Mint Fresh" bunch = Mint
    "ASHOKA GARLIC NAAN FAMILY PACK": "Ashoka Garlic Naan",  # ICC 1020g FP = same size
    "ASHOKA PLAIN MALAYSIAN PARATHA FAMILY PACK": "Ashoka Malaysian Plain Paratha",  # ICC 25 pc FP
    "ASHOKA TANDOORI NAAN FAMILY PACK": "Ashoka Tandoori Naan",  # ICC 1275g FP
    "AHMED MIXED AND MANGO PICKLE": "Ahmed Mixed & Mango Pickle",  # "and" vs "&"
    "VEER ORGANIC WHITE RICE": "Veer Organic White Basmati Rice",  # NIB shorthand, same 10 lb $8.99
    "ASHOKA TANDOORI GARLIC NAN FP": "Ashoka Tandoori Garlic Naan Fp 1020Gm",  # Apna "Nan" = Naan
    "ASHOKA TANDOORI NAN FP": "Ashoka Tandoori Naan 1275 Gm",  # Apna 1275g FP
    "BANSI IQ GREEN PEAS": "Bansi Green Peas",  # Apna size-less, size lives in unit
    "IDHYAM SESAME OIL": "Idhayam Gingelly Oil",  # Apna spelling; gingelly = sesame, same 5 L
    "MAGGI HOT N SWEET SAUCE": "Maggi Hot & Sweet",  # Apna 1 kg $3.49 = NIB365 sauce
    "PERSIAN CUCUMBERS": "Persian Pickle",  # Apna plural vs NIB pickling-cucumber label, both $/lb
    "POTATOES": "Potato",  # Apna size-less; 5/10 lb bags fold to Potato, cheaper per-lb wins
    "REAL JUICES": "Dabur Real Juice All Variety",  # Apna 1 L $2.49
    "SHAN PICKLES": "Shan Pickles All Variety",  # Apna size-less, 1 kg jar
    "SINQUA (SPONGE GOURD)": "Ridge Gourd (Sinqua)",
    "TATA GOLD": "Tata Gold Tea",  # Apna size-less, 900g
    "TURNIPS": "Turnip",
    "VIDHYA PANIPURI": "Vidhya Pani Puri 260 Gm",  # Apna one-word spelling
    "YELLOW PUMPKIN (KADU)": "Pumpkin (Yellow)",
    # --- added 2026-12-18: size-less / word-order / spelling variants
    "ASHOKA MALABARI PARATHA": "Ashoka Malabari Paratha Fp 1080Gm",  # Apna 1080g, same FP
    "ASHOKA TANDOORI GARLIC NAAN": "Ashoka Tandoori Garlic Naan Fp 1020Gm",  # Apna 1020g, same FP
    "RED ONION MEDIUM": "Red Onion 25 Lb Bag",  # NIB 25 lb bag
    "INDIA CARROT": "Carrot (Indian)",
    "JALAPENO CHILLI": "Chilli Jalapeño",
    "LONG OPO": "Opo Long",
    "BLUEBERRY": "Blueberries",
    "5AAB BROWN CANE SUGAR": "5Aab Cane Sugar Brown",  # word order
    "HATHI MOONG WHOLE": "Hathi Brand Moong Whole (Small) 4Lb",  # Apna 4 lb
    "PARLE-G ORIGINAL BISCUITS": "Parle-G",  # Apna 56.4g small pack, 6 for 99¢
    "KITCHEN XPRESS SHREDDED COCONUT": "Kitchen Xpress Grated/Shredded Coconut",
}

def canonical_name(raw: str) -> str:
    key = re.sub(r"\s+", " ", raw.strip().upper())
    if key in ALIASES:
        return ALIASES[key]
    # default: title case, keep parentheticals tidy, fix "'S" artifacts
    name = key.title()
    name = re.sub(r"'S\b", "'s", name)
    return name

def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s

# ------------------------------------------------------------ category rules
# Exact-name overrides for items no keyword can classify (e.g. coffee
# blends whose flyer name omits the word "coffee").
CATEGORY_OVERRIDES = {
    "Bru Super Strong": "Pantry",
    "Continental Special Smooth & Rich": "Pantry",
    # --- added 2026-12-18: keyword rules misfire on these names
    "Cadbury Dairy Milk": "Snacks & Sweets",  # "milk" keyword
    "Cadbury Dairy Milk Fruit & Nut": "Snacks & Sweets",
    "Cadbury Dairy Milk Whole Nut": "Snacks & Sweets",
    "Milky Mist Cow Ghee": "Oils & Ghee",  # "milk" hits before "ghee"
    "Haldiram's Milk Cake": "Snacks & Sweets",
    "Haldiram's Dodha Burfee": "Snacks & Sweets",
    "Haldiram's Mathura Peda": "Snacks & Sweets",
    "Haldiram's Motichoor Laddoo": "Snacks & Sweets",
    "G Pulla Reddy Karam Powder Or Podi": "Spices & Masalas",
    "G Pulla Reddy Sweet": "Snacks & Sweets",
    "Hathi Urad Whole": "Dals, Beans & Lentils",  # no urad/moong keyword
    "Nib Garlic Bhakarwadi": "Snacks & Sweets",  # rule has "bakarwadi" (no h)
    "Nib Black Pepper Mathi": "Snacks & Sweets",
    "Knorr Chatt Patta Noodles": "Pantry",  # "atta" substring in "Chatt Patta"
    "Pachranga Soya Chaap In Brine": "Pantry",  # tinned, not frozen
    "Roasted Peanut": "Snacks & Sweets",
    "Parle-G": "Snacks & Sweets",  # no keyword; was sitting in Produce
    "5Aab Cane Sugar Brown": "Pantry",
    "Haldiram's Gajar Halwa": "Snacks & Sweets",
    "Hathi Brand Moong Whole (Small) 4Lb": "Dals, Beans & Lentils",
    "Red Label Natural Care": "Pantry",  # tea; name omits "tea"
    "Veer Chilli Powder": "Spices & Masalas",
    "Veer Turmeric Powder": "Spices & Masalas",
    "Veer Pearled Barnyard Millet": "Rice, Flour & Grains",
    "Veer Pearled Little Millet": "Rice, Flour & Grains",
    "Verka Ginger Garlic Paste": "Pantry",
    "Verka Sarson Ka Saag": "Pantry",  # canned
    "Delreal Organic Coconut Dates": "Pantry",
    "Delreal Organic Medjool Dates": "Pantry",
    "Meharban Medjool Dates": "Pantry",
}

def categorize(name: str, raw_cat: str) -> str:
    if name in CATEGORY_OVERRIDES:
        return CATEGORY_OVERRIDES[name]
    n = name.lower()
    rc = (raw_cat or "").lower()
    if any(k in n for k in ["paneer", "butter", "ice cream", "kulfi", "yogurt", "dahi", "cheese", "milk", "paratha", "parantha", "samosa", "chaap", "tikki", "naan", "pakora", "grated coconut"]):
        return "Dairy & Frozen"
    # drinks are pantry even when listed under a frozen/sweets section
    if any(k in n for k in ["drink", "frooti", "limca", "maaza", "boost", "horlicks", "bournvita", "thums", "thumps"]):
        return "Pantry"
    # non-food items by name (cleaners, cookware, utensils, serveware) -> Household
    if any(k in n for k in ["bleach", "disinfectant", "cleaner", "dish liquid", "thermos", "mug set", "serving set", "serving plate", "cooker", "zara", "panja", "server", "multi surface"]):
        return "Household"
    # new non-food flyer sections (cookware, appliances, pooja/diwali) -> Household
    if any(k in rc for k in ["cookware", "appliance", "household", "pooja", "diwali", "decor", "gift", "utensil", "dinner", "mandir", "idol"]):
        return "Household"
    if "beverage" in rc:
        return "Pantry"
    if "frozen" in rc:
        return "Dairy & Frozen"
    # "Khatta Meetha" namkeen contains "atta" as a substring — keep namkeen
    # out of Rice, Flour & Grains (poha dishes stay there)
    if "khatta meetha" in n and "poha" not in n:
        return "Snacks & Sweets"
    if any(k in n for k in ["basmati", "atta", "besan", "bajri", "ragi", "maida", "rice", "poha", "mamra", "sago", "sabudana", "dalia", "sooji", "rava", "semolina", "vermicelli", "upma", "sona masoori"]):
        return "Rice, Flour & Grains"
    # nankhatai/kachori are snacks even when the name mentions ghee
    if any(k in n for k in ["nankhatai", "kachori"]):
        return "Snacks & Sweets"
    if any(k in n for k in ["oil", "ghee"]):
        return "Oils & Ghee"
    if any(k in n for k in ["dal", "chana", "toor", "garbanzo", "chickpea", "peas", "peanut", "rajma"]):
        return "Dals, Beans & Lentils"
    if any(k in n for k in ["boondi", "petha", "mixture", "sev", "puri", "gulab jamun", "snack", "bakarwadi", "rusk", "biscuit", "cookie", "cracker", "marie", "good day", "krack", "monaco", "pie", "bhujia", "bhel", "gathiya", "farsan", "bhuga", "papdi", "ras malai", "rasmalai", "rasgulla", "rasgolla", "chips", "namkeen", "chivda", "chakli", "murukku", "chegodi", "janthika"]) or ("makhana" in n and "pasta" not in n):
        return "Snacks & Sweets"
    if any(k in n for k in ["tea", "coffee", "jam", "noodle", "pasta", "sauce", "mayonnaise", "maggi", "chings", "tamarind", "pickle", "ready to eat", "thums", "cola", "soda", "juice", "rooh afza", "sharbat", "pulp", "jaggery", "shakkar", "kolhauri", "heinz", "salt"]) or "shredded" in n or "desiccated" in n:
        return "Pantry"
    if any(k in n for k in ["masala", "hing", "elaichi", "jeera", "cumin", "everest", "kitchen king", "pav bhaji", "saffron", "amchur", "asafoetida", "sukku"]):
        return "Spices & Masalas"
    if any(k in n for k in ["plate"]):
        return "Household"
    if "fruit" in rc or "vegetable" in rc or "farmer" in rc or "market" in rc:
        return "Produce"
    return "Produce"

# ----------------------------------------------------------------- emoji map
EMOJI_RULES = [
    ("tomato", "🍅"), ("banana", "🍌"), ("pomegranate", "🍎"), ("persimmon", "🍑"),
    ("papaya", "🍈"), ("coconut", "🥥"), ("pineapple", "🍍"), ("watermelon", "🍉"),
    ("cantaloupe", "🍈"), ("avocado", "🥑"), ("grape", "🍇"), ("onion", "🧅"),
    ("pumpkin", "🎃"), ("eggplant", "🍆"), ("opo", "🥒"), ("bottle gourd", "🥒"),
    ("ridge gourd", "🥒"), ("sinqua", "🥒"), ("yam", "🍠"), ("bitter gourd", "🥒"),
    ("karela", "🥒"), ("bell pepper", "🫑"), ("cherry", "🍒"), ("lime", "🟢"),
    ("lemon", "🍋"), ("romaine", "🥬"), ("lettuce", "🥬"), ("green onion", "🌱"),
    ("asparagus", "🌱"), ("parsley", "🌿"), ("cilantro", "🌿"), ("cucumber", "🥒"),
    ("beet", "🫜"), ("carrot", "🥕"), ("potato", "🥔"), ("ginger", "🫚"),
    ("spinach", "🍃"), ("tindora", "🥒"), ("okra", "🌿"), ("mango", "🥭"),
    ("chili", "🌶️"), ("atta", "🌾"), ("flour", "🌾"), ("besan", "🌾"),
    ("rice", "🍚"), ("poha", "🍚"), ("dal", "🥣"), ("chana", "🥣"),
    ("toor", "🥣"), ("peas", "🫛"), ("peanut", "🥜"), ("rajma", "🫘"),
    ("masala", "🌶️"), ("hing", "🧂"), ("jeera", "🌿"), ("cumin", "🌿"),
    ("pickle", "🫙"), ("oil", "🛢️"), ("ghee", "🧈"), ("boondi", "🍿"),
    ("petha", "🍬"), ("mixture", "🥨"), ("sev", "🍿"), ("ice cream", "🍨"),
    ("kulfi", "🍨"), ("paneer", "🧀"), ("butter", "🧈"), ("tea", "🍵"),
    ("coffee", "☕"), ("jam", "🍓"), ("noodle", "🍜"), ("pasta", "🍝"),
    ("sauce", "🥫"), ("tamarind", "🫐"), ("plate", "🍽️"), ("sago", "⚪"),
    ("sabudana", "⚪"), ("coconut", "🥥"),
    ("thums", "🥤"), ("cola", "🥤"), ("soda", "🥤"), ("juice", "🧃"),
    ("rooh afza", "🧃"), ("paratha", "🫓"), ("parantha", "🫓"),
    ("samosa", "🥟"), ("chaap", "🍢"), ("rusk", "🍞"),
    ("biscuit", "🍪"), ("marie", "🍪"), ("good day", "🍪"),
    ("cracker", "🍪"), ("krack", "🍪"), ("monaco", "🍪"),
    ("jaggery", "🟤"), ("shakkar", "🟤"),
    ("olive oil", "🫒"), ("sooji", "🌾"), ("rava", "🌾"),
    ("vermicelli", "🍜"), ("panipuri", "🫓"), ("pulp", "🥭"),
    ("bakarwadi", "🍪"), ("mint", "🌿"), ("celery", "🥬"),
    ("chayote", "🥒"), ("rapini", "🥦"), ("methi", "🌿"),
    ("bok choy", "🥬"), ("strawberr", "🍓"), ("kharbooja", "🍈"),
]
CAT_EMOJI = {
    "Produce": "🥬", "Dairy & Frozen": "🧊", "Rice, Flour & Grains": "🍚",
    "Dals, Beans & Lentils": "🥣", "Spices & Masalas": "🌶️", "Oils & Ghee": "🛢️",
    "Snacks & Sweets": "🍪", "Pantry": "🥫", "Household": "🍽️",
}

def emoji_for(name: str, category: str) -> str:
    n = name.lower()
    for kw, em in EMOJI_RULES:
        if kw in n:
            return em
    return CAT_EMOJI.get(category, "🛒")

# ------------------------------------------------------------------ units
LB_PER_KG = 2.20462
G_PER_LB = 453.592

def parse_unit(price: float, unit: str, deal: str | None):
    """-> (adv_unit, std_unit, std_price, clean_deal, pack_note)"""
    u = (unit or "").strip().lower()
    deal = (deal or "").strip() or None
    # deal sometimes embedded in unit, e.g. "ea (4 for $1.00)"
    m_deal = re.search(r"\(([^)]*for[^)]*)\)", u)
    if m_deal:
        deal = m_deal.group(1)
        u = re.sub(r"\s*\([^)]*\)", "", u).strip()

    pack_note = None
    def per_lb(total_lb: float, adv: str):
        pn = f"{adv} for ${price:g}"
        return adv, "lb", round(price / total_lb, 3), deal, pn

    # explicit weight packs: "10 lb bag", "4lb", "25lb bag"
    m = re.match(r"^(\d+(?:\.\d+)?)\s*lbs?\b\s*(bag|pack)?$", u)
    if m:
        qty = float(m.group(1))
        adv = f"{m.group(1)} lb bag" if m.group(2) else f"{m.group(1)} lb pack"
        if qty == 1 and not m.group(2):
            return "lb", "lb", round(price, 3), deal, None
        return per_lb(qty, adv)
    if u in ("lb", "lbs", "/lb", "per lb"):
        return "lb", "lb", round(price, 3), deal, None
    if u in ("ea", "each", "/ea"):
        return "ea", "ea", round(price, 3), deal, None
    if u in ("bunch", "bunches"):
        return "bunch", "bunch", round(price, 3), deal, None

    # metric weights: "500gm", "1kg", "400 gm pack", "1.2 kg jar", "8 oz pack"
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(kg|gm|g)\b\s*(pack|bag|box|jar|can|bottle|pouch)?$", u)
    oz = False
    if not m:
        m2 = re.match(r"^(\d+(?:\.\d+)?)\s*oz\b\s*(pack|bag|box|pouch)?$", u)
        if m2:
            m, oz = m2, True
    if m:
        mult = 1000 if m.group(2) == "kg" else (28.3495 if oz else 1)
        grams = float(m.group(1)) * mult
        kind = ((m.group(3) if m.lastindex and m.lastindex >= 3 else None) or "pack").strip()
        if oz:
            adv = f"{grams:.0f}g {kind}"
        else:
            adv = f"{m.group(1)}g {kind}" if m.group(2) != "kg" else f"{m.group(1)} kg {kind}"
        if grams >= 900:
            return per_lb(grams / G_PER_LB, adv)
        return adv, "100g", round(price / grams * 100, 3), deal, None

    # volume: "5ltr", "5l", "4.43l", "2000 ml bottle", "128 oz bottle"
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(fl oz|oz|ltr|ltr\.|l|ml)\b\s*(bottle|jar|can)?$", u)
    if m:
        if m.group(2) in ("oz", "fl oz"):
            liters = float(m.group(1)) * 0.0295735
        else:
            liters = float(m.group(1)) * (0.001 if m.group(2) == "ml" else 1)
        kind = (m.group(3) or "bottle").strip()
        adv = f"{liters:g} L {kind}"
        pack_note = f"{adv} for ${price:g}"
        return adv, "L", round(price / liters, 3), deal, pack_note

    # count packs: "box", "pack", "packet", "jar", "bottle", "tray", "pkt of 3 pcs", "pack of 125 plates"
    if u in ("box", "pack", "packet", "pkt", "jar", "bottle", "tray", "bag", "can"):
        std = {"packet": "pack", "pkt": "pack"}.get(u, u)
        return std, std, round(price, 3), deal, None
    m = re.match(r"^(pack|pkt|box) of (\d+) (pcs|pieces|plates)$", u)
    if m:
        adv = f"pack of {m.group(2)} {m.group(3)}"
        return adv, adv, round(price, 3), deal, None
    m = re.match(r"^pkt of (\d+) pcs$", u)
    if m:
        adv = f"pack of {m.group(1)}"
        return adv, adv, round(price, 3), deal, None

    # fallback: keep as-is
    return unit.strip() or "ea", unit.strip() or "ea", round(price, 3), deal, None

# ------------------------------------------------------- store2k regulars
# Regular (non-sale) prices from New India Bazar's order site, store2k.com
# (Shopify products.json feed, fetched by tools/fetch_store2k.py).
#
# Matching: store2k titles are brand-specific ("Laxmi Sona Masoori Rice
# 20LB") while catalog items are deduped ("Sona Masoori Rice"). We normalize
# both sides (strip brand + pack size, singularize, fix misspellings) and
# match on token-set equality in three tiers:
#   A  same brand + exact product key
#   B  any brand + exact product key
#   C  any brand + loose key (qualifiers dropped: RICE, ORGANIC, KARELA,
#      ROOT, GUJARATI, PREMIUM, INSTANT, MIX, CLASSIC, TRADITIONAL, ULTIMA;
#      "SOUTH INDIAN" phrase dropped; "WHOLE WHEAT" == "CHAKKI")
# plus an explicit OVERRIDES table for judgment calls (grade-claim basmatis,
# flyer-alias alignment). Pack sizes must agree within 8% when the catalog
# item has an explicit size. Variant ranking: per-lb first for Produce (a
# bulk bag's $/lb can undercut the per-lb shelf price), then unit-size match,
# then non-organic, then smaller pack, then cheapest stdPrice.
# Out-of-stock variants are kept: the price is the in-store shelf price.
# The field written is separate from sale prices and never affects the Best
# badge (the app only uses it as a display / cart-total fallback).

# store2k product-title brands (first tokens), kept in sync with the titles
# actually seen on store2k. Brand words are never singularized.
STORE2K_BRANDS_2 = {"GOLDEN GRAIN", "HATHI BRAND", "KITCHEN XPRESS", "SPICY WORLD",
                    "MIRCH MASALA", "BROOKE BOND", "HAPPY PANDA", "NEW INDIA BAZAR",
                    "GRAND SWEETS", "HALDIRAMS", "APNI MANDI", "TEA INDIA",
                    "ROYAL CHEFS", "DAILY DELIGHT", "TOP RAMEN", "CAPTAIN COOK",
                    "HAPPY LEAF", "KITCHEN KING", "AMMAS KITCHEN", "ANNAMS KITCHEN"}
STORE2K_BRANDS_1 = {"AASHIRVAAD", "SUJATA", "LAXMI", "VEER", "SHASTHA", "ROYAL", "NIB",
                    "BANSI", "DEEP", "AMUL", "PATANJALI", "KHAZANA", "EVEREST", "MTR",
                    "BRITANNIA", "PARLE", "BIKANO", "ASHOKA", "SURATI", "TATA", "TAJ",
                    "MAGGI", "SHAN", "KISSAN", "DABUR", "VERKA", "NANAK", "BAVAN",
                    "TELUGU", "DECCAN", "SHRINATH", "AMMAS", "NANDI", "KOHINOOR",
                    "SIKANDER", "SIKANDAR", "HANS", "PRAN", "KAWAN", "MEHARBAN",
                    "CHAOKOH", "NESTLE", "BRU", "THUMS", "KITCHENXPRESS", "HATHI",
                    "WAGH", "BAKRI", "COTHAS", "ZEBRA", "ZAFARANI", "INDIA", "GATE",
                    "SHER", "VRUDHI", "SGB", "BALAJI", "CONTADINA", "HEINZ",
                    "KNORR", "LAYS", "DELIGHT", "MAGGIE", "CHINGS",
                    "TAMICON", "BAMBINO", "BHANU", "CYCLE", "ATUL",
                    "KARACHIS", "CRISPY", "SHEETAL", "SARAH", "SACH",
                    "TASTY", "SAHIB", "MILKYMIST", "GRAMIYAA",
                    "DWARAKA", "MIMI", "NUTRELA", "PRESTIGE", "KALVERTS",
                    "HEM", "ZED", "HAPPY", "GHAR", "MDH", "MANTRA",
                    "CLOVER", "PACHRANGA", "AACHI", "GODREJ", "HORIZON", "GANESH",
                    "GANGA", "PARACHUTE", "LIJJAT", "NYLE", "GOPI", "SHEEL",
                    "KAROUN", "CHAKRA", "BADSHAH", "DIYA", "MEERA", "CRYSTAL",
                    "GOPAL", "SWAD", "DHANRAJ", "BRAR", "DINOS", "MORTON",
                    "SAFFOLA", "FORTUNE", "DHARA", "SUN", "GEMINI", "LOHANA",
                    "AME", "AMMANANNA", "A1", "AI", "DAAWAT", "EVERYDAY", "CLASSIC",
                    "FALAK", "RAVI", "VADILAL", "JALPUR"}
_STORE2K_BRAND_WORDS = {w for b in STORE2K_BRANDS_1 | STORE2K_BRANDS_2 for w in b.split()}

_STORE2K_SIZE_RE = re.compile(
    r"\(\s*[^)]*\d[^)]*\)|\b\d+(?:\.\d+)?\s*(?:LB|LBS|KG|G|GM|GMS|ML|LTR|LTRS|L|OZ|FL\s*OZ|PC|PCS|CT|BUNCH|PACKET|PACK)\b"
    r"(?:\s*(?:BAG|PACK))?|\b\d+\s*(?:PACK|PC|PCS|PLATES)\b|\b2X\b", re.I)
_STORE2K_SIZE_EXTRACT = re.compile(r"(\d+(?:\.\d+)?)\s*(LB|LBS|KG|G|GM|GMS|ML|LTR|LTRS|L|OZ|PC|PCS|BUNCH|PACKET|PACK)\b", re.I)
_STORE2K_GRAMS = {"LB": 453.592, "LBS": 453.592, "KG": 1000.0, "G": 1.0, "GM": 1.0,
                  "GMS": 1.0, "ML": 1.0, "LTR": 1000.0, "LTRS": 1000.0, "L": 1000.0, "OZ": 28.3495}
_STORE2K_DROPPABLE = {"RICE", "ORGANIC", "KARELA", "ROOT", "GUJARATI", "PREMIUM",
                      "INSTANT", "MIX", "CLASSIC", "TRADITIONAL", "ULTIMA"}
_STORE2K_ALWAYS_DROP = {"WITH", "OF", "AND", "THE", "REGULAR", "EACH", "FRESH"}
_STORE2K_SYNONYMS = {"SERANO": "SERRANO", "CHILLY": "CHILLI", "XTRA": "EXTRA",
                     "BEETROOT": "BEET", "MELON": "GOURD", "IDLY": "IDLI", "EX": "EXTRA",
                     "JUWAR": "JOWAR"}
# explicit catalog item -> store2k product title (judgment calls, reviewable)
STORE2K_OVERRIDES = {
    "Banana": "Banana Yellow 1 LB",  # flyer alias BANANA YELLOW -> Banana
    "Veer 1121 Classic Basmati Rice": "Veer Classic 1121 Xtra Long Grain Basmati Rice 10 LB",
    "Golden Grain Classic Extra Long Basmati Rice 10Lb": "Veer Classic 1121 Xtra Long Grain Basmati Rice 10 LB",
    "Golden Grain Classic Extra Long Grain Basmati Rice 20Lb": "Veer Classic 1121 Xtra Long Grain Basmati Rice 20 LB",
    "Golden Grain Classic Long Grain Basmati": "Veer Basmati Rice 10 LB",
    "Hathi Brand Extra Long Grain Basmati Rice": "Veer Classic 1121 Xtra Long Grain Basmati Rice 10 LB",
    "Hathi Brand Extra Long Grain Basmati Rice 10 Lb": "Veer Classic 1121 Xtra Long Grain Basmati Rice 10 LB",
    "Golden Grain Premium Long Grain Basmati": "Veer Basmati Rice 10 LB",
    "Falak Extreme Basmati Rice": "Veer Basmati Rice 10 LB",
    # grade-claim basmatis: the claim (aged / extra-long / gold / platinum /
    # low-GI / "new edition") is a line label, not a different rice variety.
    "Laxmi Aged Basmati Rice 10 Lb": "Veer Basmati Rice 10 LB",
    "Laxmi Extra Long Basmati 10 Lb": "Veer Classic 1121 Xtra Long Grain Basmati Rice 10 LB",
    "Laxmi Extra Long Basmati Rice": "Veer Classic 1121 Xtra Long Grain Basmati Rice 10 LB",
    "Kohinoor Gold Basmati": "Veer Basmati Rice 10 LB",
    "Kohinoor Platinum Basmati": "Veer Basmati Rice 10 LB",
    "Parliament Low Gi Basmati Rice": "Veer Basmati Rice 10 LB",
    "Royal Basmati (New Edition)": "Veer Basmati Rice 10 LB",
}

def _s2k_fold(text: str) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return s.upper().replace("'", "")

def _s2k_tokens(text: str) -> list:
    s = _s2k_fold(text)
    s = s.replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    out = []
    for t in s.split():
        if t in _STORE2K_ALWAYS_DROP or t.isdigit() or len(t) == 1:
            continue
        t = _STORE2K_SYNONYMS.get(t, t)
        # never singularize a brand word (AMMAS, CHINGS, ... are possessives)
        if t not in _STORE2K_BRAND_WORDS:
            if t.endswith("IES") and len(t) > 4:
                t = t[:-3] + "Y"
            elif t.endswith("OES") and len(t) > 4:
                t = t[:-2]
            elif t.endswith("S") and len(t) > 3 and not t.endswith(("SS", "US")):
                t = t[:-1]
        out.append(t)
    # phrase rules: WHOLE WHEAT FLOUR == CHAKKI ATTA; WHOLE WHEAT == CHAKKI
    res = []
    i = 0
    while i < len(out):
        if out[i:i + 3] == ["WHOLE", "WHEAT", "FLOUR"]:
            res += ["CHAKKI", "ATTA"]
            i += 3
        elif out[i:i + 2] == ["WHOLE", "WHEAT"]:
            res.append("CHAKKI")
            i += 2
        else:
            res.append(out[i])
            i += 1
    return res

def _s2k_strip_size(text: str) -> str:
    return _STORE2K_SIZE_RE.sub(" ", _s2k_fold(text))

def _s2k_extract_size_grams(text: str):
    m = None
    for m in _STORE2K_SIZE_EXTRACT.finditer(_s2k_fold(text)):
        pass
    if not m:
        return None, None
    qty, unit = float(m.group(1)), m.group(2).upper()
    if unit in ("PC", "PCS", "BUNCH", "PACKET", "PACK"):
        return None, f"{qty:g} {unit.lower()}"
    return qty * _STORE2K_GRAMS[unit], None

def _s2k_brand_and_rest(text: str):
    toks = _s2k_tokens(_s2k_strip_size(text))
    joined = " ".join(toks)
    for b in sorted(STORE2K_BRANDS_2, key=len, reverse=True):
        if joined.startswith(b):
            return b, joined[len(b):].strip()
    if toks and toks[0] in STORE2K_BRANDS_1:
        return toks[0], " ".join(toks[1:])
    return None, joined

def _s2k_loose_tokens(toks: list) -> list:
    """Drop loose qualifiers + the SOUTH INDIAN phrase."""
    out = []
    i = 0
    while i < len(toks):
        if toks[i] == "SOUTH" and i + 1 < len(toks) and toks[i + 1] == "INDIAN":
            i += 2
            continue
        if toks[i] not in _STORE2K_DROPPABLE:
            out.append(toks[i])
        i += 1
    return out

def _s2k_keys(name: str):
    brand, rest = _s2k_brand_and_rest(name)
    strict = frozenset(_s2k_tokens(rest))
    loose = frozenset(_s2k_loose_tokens(_s2k_tokens(rest)))
    g, cnt = _s2k_extract_size_grams(name)
    return brand, strict, loose, g, cnt

def _s2k_unit_for(entry) -> str:
    """Synthesize a parse_unit-friendly unit from the title's size token
    (authoritative; store2k's grams field is wrong for some products)."""
    title = entry["product"]
    m = None
    for m in _STORE2K_SIZE_EXTRACT.finditer(_s2k_fold(title)):
        pass
    if m:
        qty, unit = float(m.group(1)), m.group(2).upper()
        if unit in ("LB", "LBS"):
            return "lb" if qty == 1 else f"{qty:g} lb bag"
        if unit in ("KG",):
            return f"{qty:g} kg pack"
        if unit in ("G", "GM", "GMS"):
            return f"{qty:g}g pack"
        if unit in ("ML",):
            return f"{qty:g} ml bottle"
        if unit in ("LTR", "LTRS", "L"):
            return f"{qty:g} L bottle"
        if unit in ("OZ",):
            return f"{qty:g} oz pack"
        if unit == "BUNCH":
            return "bunch"
        return "ea"
    g = entry.get("grams") or 0
    if g <= 0:
        return "ea"
    if abs(g - 454) < 30:
        return "lb"
    if g >= 100:
        return f"{g:.0f}g pack"
    return "ea"

def _s2k_size_compatible(item_g, var_g):
    if item_g is None or var_g is None:
        return True
    return abs(var_g - item_g) / max(item_g, 1) <= 0.08

def _s2k_unit_sizes_of(item):
    sizes = set()
    for u in item.get("units", []):
        ug, _ = _s2k_extract_size_grams(u)
        if ug:
            sizes.add(round(ug))
        elif u.strip().lower() in ("lb",):
            sizes.add(454)
    return sizes

def apply_store2k(items: list, store2k_path: str) -> dict:
    """Match store2k regular prices onto catalog items in place.

    Returns {"matched": int, "tiers": {"A": n, "B": n, "C": n, "OVERRIDE": n}}.
    Items that lose their match (delisted on store2k) drop the field.
    """
    raw = json.load(open(store2k_path))
    entries = raw["entries"] if isinstance(raw, dict) else raw

    cat_idx = []
    for it in items:
        brand, strict, loose, g, cnt = _s2k_keys(it["name"])
        cat_idx.append({"item": it, "brand": brand, "strict": strict, "loose": loose,
                        "size_g": g, "count": cnt})

    s2k_idx = []
    for e in entries:
        try:
            price = float(e["price"])
        except (TypeError, ValueError, KeyError):
            continue
        brand, strict, loose, g, cnt = _s2k_keys(e["product"])
        if g is None and e.get("grams"):
            g = float(e["grams"])
        unit = _s2k_unit_for(e)
        adv, std_unit, std_price, _deal, _pack = parse_unit(price, unit, None)
        s2k_idx.append({"entry": e, "brand": brand, "strict": strict, "loose": loose,
                        "size_g": g, "count": cnt, "adv_unit": adv,
                        "std_unit": std_unit, "std_price": std_price})

    by_strict: dict = defaultdict(list)
    by_loose: dict = defaultdict(list)
    by_title: dict = {}
    for s in s2k_idx:
        if s["strict"]:
            by_strict[s["strict"]].append(s)
        if s["loose"]:
            by_loose[s["loose"]].append(s)
        by_title[s["entry"]["product"]] = s

    def pick(pool, ci):
        usizes = _s2k_unit_sizes_of(ci["item"])
        is_produce = ci["item"]["category"] == "Produce"
        def rank(s):
            per_lb = 0 if (is_produce and s["size_g"] and abs(s["size_g"] - 454) < 30) else 1
            unit_match = 0 if (s["size_g"] and round(s["size_g"]) in usizes) else 1
            organic = 0 if "ORGANIC" not in s["entry"]["product"].upper() else 1
            return (per_lb, unit_match, organic, s["size_g"] or 0, s["std_price"])
        return sorted(pool, key=rank)[0]

    def match_item(ci):
        name = ci["item"]["name"]
        if name in STORE2K_OVERRIDES:
            s = by_title.get(STORE2K_OVERRIDES[name])
            if s and _s2k_size_compatible(ci["size_g"], s["size_g"]):
                return "OVERRIDE", s
        for tier in ("A", "B", "C"):
            if tier == "A":
                pool = [s for s in by_strict.get(ci["strict"], [])
                        if ci["brand"] and s["brand"] == ci["brand"]]
            elif tier == "B":
                pool = by_strict.get(ci["strict"], [])
            else:
                pool = by_loose.get(ci["loose"], [])
            pool = [s for s in pool if _s2k_size_compatible(ci["size_g"], s["size_g"])]
            if not pool:
                continue
            return tier, pick(pool, ci)
        return None, None

    tiers = {"A": 0, "B": 0, "C": 0, "OVERRIDE": 0}
    matched = 0
    for ci in cat_idx:
        tier, ch = match_item(ci)
        item = ci["item"]
        item.pop("regular_prices", None)
        if not ch:
            continue
        e = ch["entry"]
        item["regular_prices"] = {"New India Bazar": {
            "price": round(float(e["price"]), 2),
            "unit": ch["adv_unit"],
            "stdUnit": ch["std_unit"],
            "stdPrice": ch["std_price"],
            "available": bool(e.get("available", True)),
        }}
        # the regular unit must be pickable in the cart, or totals can't match it
        if ch["adv_unit"] not in item["units"]:
            item["units"] = sorted(set(item["units"]) | {ch["adv_unit"]})
        tiers[tier] += 1
        matched += 1
    return {"matched": matched, "tiers": tiers}

# ------------------------------------------------------------------- merge
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prev", default=None)
    ap.add_argument("--nib", default=None)
    ap.add_argument("--icc", default=None)
    ap.add_argument("--apna", default=None)
    ap.add_argument("--sale-label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--store2k", default=None,
                    help="store2k raw JSON (tools/raw/<date>/store2k.json); "
                         "recomputes regular_prices, else drops them")
    ap.add_argument("--sale-windows", default=None,
                    help="JSON mapping store name -> {\"default\": {\"start\": "
                         "\"YYYY-MM-DD\", \"end\": \"YYYY-MM-DD\"}, <category>: "
                         "{...}} flyer date ranges; a plain {\"start\", \"end\"} "
                         "entry is the store default; written as top-level "
                         "sale_windows")
    a = ap.parse_args()

    sale_windows = None
    if a.sale_windows:
        try:
            parsed = json.loads(a.sale_windows)
        except json.JSONDecodeError as e:
            raise SystemExit(f"--sale-windows is not valid JSON: {e}")
        if not isinstance(parsed, dict):
            raise SystemExit("--sale-windows must be a JSON object keyed by store name")

        def window_or_exit(value, where):
            if not isinstance(value, dict):
                raise SystemExit(f"--sale-windows {where} must be "
                                 '{"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}')
            try:
                datetime.strptime(value["start"], "%Y-%m-%d")
                datetime.strptime(value["end"], "%Y-%m-%d")
            except (KeyError, TypeError, ValueError):
                raise SystemExit(f"--sale-windows {where} needs start/end as YYYY-MM-DD dates")
            return {"start": value["start"], "end": value["end"]}

        sale_windows = {}
        for store, entry in parsed.items():
            if store not in STORES:
                print(f"warning: --sale-windows entry for unknown store {store!r} ignored")
                continue
            if not isinstance(entry, dict):
                raise SystemExit(f"--sale-windows for {store!r} must be a window or a "
                                 '{"default": ..., <category>: ...} object')
            # Legacy plain window {"start", "end"} = the store default.
            if "start" in entry or "end" in entry:
                sale_windows[store] = {"default": window_or_exit(entry, f"for {store!r}")}
                continue
            # Rich shape: {"default": {...}, "<category>": {...}, ...}
            rich = {}
            for key, value in entry.items():
                if key == "default":
                    rich["default"] = window_or_exit(value, f"for {store!r} default")
                elif key in CATEGORIES:
                    rich[key] = window_or_exit(value, f"for {store!r} category {key!r}")
                else:
                    print(f"warning: --sale-windows category {key!r} for {store!r} "
                          "is not a catalog category, ignored")
            if rich:
                sale_windows[store] = rich

    prev_items: dict[str, dict] = {}
    if a.prev:
        try:
            raw_prev = json.load(open(a.prev))["items"]
            for it in raw_prev:
                # fold legacy ids through canonical_name so old variants merge
                nid = slug(canonical_name(it.get("name", ""))) or it.get("id")
                if nid in prev_items:
                    old = prev_items[nid]
                    units = sorted(set(old.get("units", [])) | set(it.get("units", [])))
                    prices = dict(old.get("prices", {}))
                    for s, p in (it.get("prices") or {}).items():
                        if s not in prices or not prices[s]:
                            prices[s] = p
                    old["units"], old["prices"] = units, prices
                else:
                    it = dict(it)
                    it["id"] = nid
                    it["name"] = canonical_name(it.get("name", ""))
                    prev_items[nid] = it
        except (FileNotFoundError, KeyError):
            pass

    raw_by_store: dict[str, list[dict]] = {}
    for store, path in [("New India Bazar", a.nib), ("India Cash & Carry", a.icc), ("ApnaMandi", a.apna)]:
        if path:
            try:
                raw_by_store[store] = json.load(open(path))
            except FileNotFoundError:
                raw_by_store[store] = []
        else:
            raw_by_store[store] = []

    # normalize each store's items; keep best per-lb when a store lists 2 packs
    norm: dict[str, dict[str, dict]] = {s: {} for s in STORES}  # store -> item_id -> price dict
    meta: dict[str, dict] = {}  # item_id -> {name, category}
    for store, raws in raw_by_store.items():
        for r in raws:
            try:
                price = float(r["price"])
            except (TypeError, ValueError):
                continue
            name = canonical_name(str(r.get("name", "")))
            if not name:
                continue
            iid = slug(name)
            cat = categorize(name, str(r.get("category", "")))
            if iid not in meta:
                meta[iid] = {"name": name, "category": cat}
            adv_unit, std_unit, std_price, deal, pack_note = parse_unit(price, str(r.get("unit", "")), r.get("deal"))
            entry = {"price": round(price, 2), "unit": adv_unit, "stdUnit": std_unit,
                     "stdPrice": std_price}
            if deal:
                entry["deal"] = deal
            if pack_note:
                entry["pack"] = pack_note
            cur = norm[store].get(iid)
            # keep the cheaper stdPrice when duplicated
            if cur is None or (cur["stdUnit"] == std_unit and std_price < cur["stdPrice"]):
                norm[store][iid] = entry

    # union of ids: previous catalog + this week's
    all_ids = set(prev_items) | set(meta)
    items = []
    for iid in sorted(all_ids):
        if iid in meta:
            name, category = meta[iid]["name"], meta[iid]["category"]
        else:
            name, category = prev_items[iid]["name"], prev_items[iid]["category"]
        prices = {s: norm[s].get(iid) for s in STORES}
        units = sorted({p["unit"] for p in prices.values() if p})
        if not units:
            units = prev_items.get(iid, {}).get("units", ["ea"])
        else:
            # keep previously seen units too (union)
            prev_u = prev_items.get(iid, {}).get("units", [])
            units = sorted(set(units) | set(prev_u))
        items.append({
            "id": iid,
            "name": name,
            "category": category,
            "emoji": emoji_for(name, category),
            "units": units,
            "prices": prices,
        })
        # No fresh store2k file: regular_prices are dropped, never carried over.
        # Stale regular prices are never shown.

    # category order for stable display
    cat_order = CATEGORIES
    items.sort(key=lambda i: (cat_order.index(i["category"]) if i["category"] in cat_order else 99, i["name"]))

    from zoneinfo import ZoneInfo
    pacific = ZoneInfo("America/Los_Angeles")  # correct PDT/PST offset by date
    if a.store2k:
        stats = apply_store2k(items, a.store2k)
        print(f"store2k regular prices: {stats['matched']}/{len(items)} items "
              f"(tiers {stats['tiers']})")
    out = {
        "updated_at": datetime.now(pacific).isoformat(timespec="minutes"),
        "sale_label": a.sale_label,
        "stores": STORES,
        "items": items,
    }
    if sale_windows is not None:
        out["sale_windows"] = sale_windows
    with open(a.out, "w") as f:
        json.dump(out, f)
    n_priced = sum(1 for i in items if any(v for v in i["prices"].values()))
    print(f"wrote {a.out}: {len(items)} items ({n_priced} with prices this week)")

if __name__ == "__main__":
    main()
