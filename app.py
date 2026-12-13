from flask import Flask, render_template, request
from my_sql import MySQLDatabase

app = Flask(__name__)

@app.route("/")
def index():
    selected_currency = request.args.get("currency", "BYN")
    selected_brands = request.args.getlist("brand")
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")

    db = MySQLDatabase()
    db.connection()
    
    rates = db.sync_nbrb_rates()
    urunler = db.get_filtered_products(selected_brands, min_price, max_price)
    db.close()

    rate = rates.get(selected_currency, 1.0)
    for u in urunler:
        converted = float(u["price_byn"]) / rate
        # Rusça format: Her 3 basamakta bir boşluk bırakır (Örn: 102 911.76)
        u["display_price"] = f"{converted:,.2f}".replace(",", " ")

    return render_template(
        "index.html",
        products=urunler,
        currency=selected_currency,
        selected_brands=selected_brands,
        min_price=min_price,
        max_price=max_price,
        rates=rates
    )

@app.route("/cart")
def cart():
    return render_template("cart.html")

@app.route("/profile")
def profile():
    return render_template("profile.html")

@app.route("/admin")
def admin():
    return render_template("admin.html")

if __name__ == "__main__":
    app.run(debug=True)
