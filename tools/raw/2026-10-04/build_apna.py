#!/usr/bin/env python3
"""Build raw/apna.json from the ApnaMandi flyer extraction (Oct 2-4, 2026).

Source: browser extraction of https://flyer.apnimandi.us/fremont
("2 Oct Fremont Flyer" PDF, 12 pages). Tuples: (name, price, unit, deal).
"""
import json

RAW = [
    # FRESH FRUITS (page 2)
    ("Strawberries", 0.99, "box", None),
    ("Lime", 0.33, "ea", "3 for 99c"),
    ("Pomegranate", 0.99, "lb", None),
    ("Candy Grapes", 0.99, "lb", None),
    ("Mexican Papaya", 0.99, "lb", None),
    ("Kharbooja", 1.89, "ea", None),
    # FRESH VEGETABLES (page 3)
    ("Mint", 0.49, "ea", None),
    ("Bok Choy", 0.59, "lb", None),
    ("Yellow Onion", 0.59, "lb", None),
    ("Red Onion", 0.59, "lb", None),
    ("Red Bell Pepper", 0.69, "lb", None),
    ("Celery", 0.79, "ea", None),
    ("Sinqua", 0.79, "lb", None),
    ("Halloween Pumpkin", 0.79, "lb", None),
    ("Chayote", 0.89, "lb", None),
    ("Chinese Eggplant", 0.89, "lb", None),
    ("Field Cucumber", 0.89, "lb", None),
    ("Green Onion", 0.99, "ea", None),
    ("Cilantro", 0.495, "ea", "2 for 99c"),
    ("Orange Bell Pepper", 0.99, "lb", None),
    ("Karela", 0.99, "lb", None),
    # FRESH VEGETABLES (page 4)
    ("Indian Eggplant", 0.99, "lb", None),
    ("Ginger", 0.99, "lb", None),
    ("Opo", 1.09, "lb", None),
    ("Spinach", 1.19, "ea", None),
    ("Methi", 1.29, "ea", None),
    ("Potato", 1.29, "5 lb bag", None),
    ("Rapini", 1.49, "ea", None),
    ("Indian Okra", 1.99, "lb", None),
    ("Potato", 2.49, "10 lb bag", None),
    # SUPER FRESH DEALS (page 5)
    ("Aashirvaad Chakki Atta", 14.99, "20 lb bag", None),
    ("Aashirvaad Chakki Atta", 8.99, "10 lb bag", None),
    ("Thums Up", 15.99, "pack of 24", None),
    ("Ching's Hakka Noodles", 4.99, "840g pack", None),
    ("Haldiram's Panipuri", 4.49, "360g pack", None),
    ("Sach Paneer", 3.99, "8 oz pack", None),
    ("Patanjali Atta Noodles", 1.99, "240g pack", None),
    ("Cothas Speciality Blend Coffee", 2.99, "184g pack", "2 for $4.99"),
    ("Sach Paneer A2", 4.99, "8 oz pack", None),
    # GROCERY DEALS (page 6)
    ("Brooke Bond Red Label Tea", 9.99, "900g pack", None),
    ("Bambino Roasted Vermicelli", 1.99, "650g jar", None),
    ("Maggi Masala Noodles", 3.99, "560g pack", None),
    ("Chitale Bakarwadi", 2.99, "250g pack", None),
    ("Tata Gold Tea", 8.99, "900g pack", None),
    ("Falak Extreme Basmati Rice", 13.99, "10 lb bag", None),
    ("Falak Sella Extra Long Basmati Rice", 13.99, "10 lb bag", None),
    ("Khazana Soya Chaap", 3.49, "800g pack", None),
    ("Prabhuji Snacks", 5.99, "900g pack", None),
    ("Bansi Green Peas", 3.49, "2 lb bag", None),
    ("Pran Plain Paratha", 6.99, "2.4 kg pack", None),
    ("Hathi Brand Kala Chana", 3.99, "4 lb bag", None),
    ("Hathi Brand Kabuli Chana", 3.99, "4 lb bag", None),
    ("Hathi Brand Chana Dal", 3.99, "4 lb bag", None),
    # PRICE DROP (page 7)
    ("Patanjali Mustard Oil", 4.99, "1 L bottle", None),
    ("Crispy Cake Rusk", 4.99, "550g pack", None),
    ("Haldiram's Fresh Paneer", 6.99, "360g pack", None),
    ("Haldiram's Fresh Paneer", 13.99, "800g pack", None),
    ("Haldiram's Cocktail Samosa", 13.99, "1.4 kg pack", None),
    ("Kissan Mixed Fruit Jam", 3.99, "500g jar", None),
    ("Meharban Mango Lychee Guava Juice", 4.49, "3 L pack", None),
    ("Kitchen Xpress Grated Coconut", 2.99, "312g pack", None),
    ("Saffola Gold Oil", 16.99, "5 L bottle", None),
    ("Apni Mandi Raw Peanut", 5.99, "4 lb bag", None),
    ("Bavan Cumin Seed (Jeera)", 3.49, "400g pack", None),
    ("Happy Panda Seedless Tamarind", 3.49, "400g pack", None),
    ("Bavan Mango Pulp", 11.99, "pack of 6", None),
    ("Rooh Afza", 3.49, "800 ml bottle", None),
    # WOW PRICE (page 8)
    ("LG Hing", 2.99, "100g pack", None),
    ("Deep Maida", 4.99, "4 lb bag", None),
    ("Ashoka Jumbo Punjabi Samosa", 13.99, "1875g pack", None),
    ("Ashoka Asli Parantha", 7.49, "1200g pack", None),
    ("Ashoka Samosa (No Garlic No Onion)", 13.99, "pack of 45", None),
    ("Britannia Marie Gold", 3.49, "600g pack", None),
    ("Milky Mist Ghee", 11.99, "905g jar", None),
    ("Britannia Good Day Pista Almond", 5.99, "600g pack", None),
    ("Spicy World Sooji", 4.99, "4 lb bag", None),
    ("Dabur Mustard Oil", 20.99, "5 L bottle", None),
    # SUPER SALE (page 9)
    ("Sabah Organic Extra Virgin Olive Oil", 10.49, "1 L bottle", None),
    ("Sabah Extra Virgin Olive Oil", 9.99, "1 L bottle", None),
    ("Lombardi Canola Avocado Oil", 9.49, "2 L bottle", None),
    ("Lombardi Canola Olive Oil", 9.49, "2 L bottle", None),
    ("Mazola Corn Oil", 14.99, "128 oz bottle", None),
    ("Anand Jaggery (Shakkar)", 7.49, "1 kg pack", None),
    # COOKD / TEA (page 10)
    ("Cookd Masala (Assorted)", 2.29, "50g pack", None),
    ("Cookd Biryani Masala (Assorted)", 5.99, "255g pack", None),
    ("Cookd Ambur Biryani Kit", 6.99, "505g pack", "Buy 1 Get 1 Free"),
    ("Hans Shakkar", 3.29, "1 kg pack", None),
    ("Anand Kolhauri Granules", 7.99, "1 kg pack", None),
    ("Leo Coffee House Blend", 7.99, "500g pack", None),
    ("Wagh Bakri Premium Black Tea", 9.49, "1 kg jar", None),
    ("Ahmad Tea Gunpowder", 7.99, "500g pack", None),
    ("Best Green Tea", 4.49, "250g pack", None),
    # DEALS (page 11)
    ("Tetley Black Tea", 8.99, "450g pack", None),
    ("Britannia Good Day Cashew", 2.79, "231g pack", None),
    ("Britannia Sweet & Salty Crackers", 3.79, "372g pack", None),
    ("Parle Krack Jack", 4.29, "480g pack", None),
    ("Parle Monaco Classic", 3.49, "379.8g pack", None),
    ("Rich Chocolate Pie", 4.79, "300g pack", None),
    ("Bikaji Snacks", 1.89, "200g pack", None),
    ("Organic Mandya Dal Combo (Toor/Black Dal/Urad)", 9.99, "1 kg pack", "Buy 1 Get 1 Free"),
    ("Organic Mandya Kala Chana Chana Dal", 6.49, "1 kg pack", "Buy 1 Get 1 Free"),
    ("Organic Mandya Dal Combo (Chana/Moong/Masoor)", 7.99, "1 kg pack", "Buy 1 Get 1 Free"),
]

items = [{"name": n, "price": p, "unit": u, "deal": d, "category": "ApnaMandi Flyer"}
         for n, p, u, d in RAW]
with open("tools/raw/2026-10-04/apna.json", "w") as f:
    json.dump(items, f)
print(f"wrote {len(items)} apna items")
