import os
from math import ceil
from flask import Flask, render_template, request, session, redirect, url_for
from my_sql import MySQLDatabase

app = Flask(__name__)

# Sepet tarayıcı çerez oturumunda saklanır (DB'ye dokunmaz)
app.secret_key = os.environ.get("SECRET_KEY", "smart-market-dev-secret")


def get_cart_count():
    """Sepetteki toplam ürün adedi."""
    return sum(session.get("cart", {}).values())


def get_favorites():
    """Favori ürün id'leri (session, tarayıcı çerezinde saklanır)."""
    return session.get("favorites", [])


def page_numbers(current, total):
    """Sayfalama çubuğu için: 1 … 4 5 6 … 25"""
    if total <= 7:
        return list(range(1, total + 1))
    nums = {1, total, current - 1, current, current + 1}
    nums = sorted(n for n in nums if 1 <= n <= total)
    result = []
    prev = 0
    for n in nums:
        if n - prev > 1:
            result.append("...")
        result.append(n)
        prev = n
    return result

@app.route("/")
def index():
    selected_currency = request.args.get("currency", "BYN")
    selected_brands = request.args.getlist("brand")
    selected_category = request.args.get("category", "").strip()
    min_price = request.args.get("min_price", "")
    max_price = request.args.get("max_price", "")

    page = request.args.get("page", 1, type=int)
    per_page = 12

    db = MySQLDatabase()
    db.connection()
    
    rates = db.sync_nbrb_rates()
    categories = db.get_categories()
    brands = db.get_brands(selected_category or None)
    total_count = db.count_filtered_products(selected_brands, min_price, max_price, category=selected_category or None)
    total_pages = max(1, ceil(total_count / per_page))
    page = max(1, min(page, total_pages))
    urunler = db.get_products_page(selected_brands, min_price, max_price, page, per_page, category=selected_category or None)
    db.close()

    rate = rates.get(selected_currency, 1.0)
    for u in urunler:
        converted = float(u["price_byn"]) / rate
        # Rusça format: Her 3 basamakta bir boşluk bırakır (Örn: 102 911.76)
        u["display_price"] = f"{converted:,.2f}".replace(",", " ")

    start = (page - 1) * per_page + 1
    end = start + len(urunler) - 1 if urunler else 0

    return render_template(
        "index.html",
        products=urunler,
        currency=selected_currency,
        selected_brands=selected_brands,
        min_price=min_price,
        max_price=max_price,
        rates=rates,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
        total_count=total_count,
        page_numbers=page_numbers(page, total_pages),
        range_start=start,
        range_end=end,
        cart_count=get_cart_count(),
        favorites=get_favorites(),
        categories=categories,
        brands=brands,
        selected_category=selected_category
    )

@app.route("/cart")
def cart():
    selected_currency = request.args.get("currency", "BYN")
    cart_data = session.get("cart", {})

    cart_items = []
    subtotal = 0.0
    cart_count = sum(cart_data.values())

    if cart_data:
        db = MySQLDatabase()
        db.connection()
        rates = db.sync_nbrb_rates()
        urunler = db.get_products_by_ids([int(pid) for pid in cart_data])
        db.close()

        rate = rates.get(selected_currency, 1.0)
        for u in urunler:
            qty = cart_data.get(str(u["id"]), 1)
            converted = float(u["price_byn"]) / rate
            line_total = converted * qty
            subtotal += line_total
            # Aynı Rusça format (index.html ile uyumlu)
            cart_items.append({
                "product": u,
                "qty": qty,
                "display_price": f"{converted:,.2f}".replace(",", " "),
                "line_total": f"{line_total:,.2f}".replace(",", " "),
            })

        cart_items.sort(key=lambda i: i["product"]["name"])

    return render_template(
        "cart.html",
        cart_items=cart_items,
        currency=selected_currency,
        cart_count=cart_count,
        display_subtotal=f"{subtotal:,.2f}".replace(",", " "),
    )


@app.route("/cart/add", methods=["POST"])
def cart_add():
    product_id = request.form.get("product_id", type=int)
    if product_id:
        cart = session.get("cart", {})
        key = str(product_id)
        cart[key] = cart.get(key, 0) + 1
        session["cart"] = cart

    # Aynı sayfaya dön (sadece kendi sitemizin linklerine izin ver)
    next_url = request.form.get("next", "")
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("index"))


@app.route("/cart/remove", methods=["POST"])
def cart_remove():
    product_id = request.form.get("product_id", type=int)
    if product_id:
        cart = session.get("cart", {})
        cart.pop(str(product_id), None)
        session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/cart/update", methods=["POST"])
def cart_update():
    product_id = request.form.get("product_id", type=int)
    quantity = request.form.get("quantity", type=int)
    if product_id:
        cart = session.get("cart", {})
        key = str(product_id)
        if key in cart:
            if quantity and quantity > 0:
                cart[key] = quantity
            else:
                cart.pop(key, None)
        session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/favorite/toggle", methods=["POST"])
def favorite_toggle():
    product_id = request.form.get("product_id", type=int)
    if product_id:
        favs = session.get("favorites", [])
        if product_id in favs:
            favs.remove(product_id)
        else:
            favs.append(product_id)
        session["favorites"] = favs

    # Aynı sayfaya dön (sadece kendi sitemizin linklerine izin ver)
    next_url = request.form.get("next", "")
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("index"))


@app.route("/profile")
def profile():
    selected_currency = request.args.get("currency", "BYN")
    fav_ids = get_favorites()
    fav_items = []

    if fav_ids:
        db = MySQLDatabase()
        db.connection()
        rates = db.sync_nbrb_rates()
        urunler = db.get_products_by_ids(fav_ids)
        db.close()

        rate = rates.get(selected_currency, 1.0)
        for u in urunler:
            converted = float(u["price_byn"]) / rate
            fav_items.append({
                "product": u,
                "display_price": f"{converted:,.2f}".replace(",", " "),
            })
        fav_items.sort(key=lambda i: i["product"]["name"])

    return render_template(
        "profile.html",
        cart_count=get_cart_count(),
        favorites=fav_items,
        currency=selected_currency
    )


@app.route("/admin")
def admin():
    db = MySQLDatabase()
    db.connection()
    categories = db.get_categories()
    brands = db.get_brands()
    db.close()
    return render_template(
        "admin.html",
        cart_count=get_cart_count(),
        categories=categories,
        brands=brands
    )

if __name__ == "__main__":
    app.run(debug=True)
