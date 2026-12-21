import json
import requests
import mysql.connector
import config

class MySQLDatabase:
    def __init__(self):
        self.__host = config.Host
        self.__user = config.User
        self.__password = config.Password
        self.__database = config.Name
        self.__port = config.Port
        self.__connection = None
        self.__cursor = None

    def connection(self):
        self.__connection = mysql.connector.connect(
            host=self.__host,
            user=self.__user,
            password=self.__password,
            database=self.__database,
            port=self.__port
        )
        if self.__connection.is_connected():
            self.__cursor = self.__connection.cursor()
            print("Connection Successfully")
        else:
            print("Connection Failed")

    def create_tables(self):
        queries = [
            """
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role ENUM('customer', 'admin') DEFAULT 'customer',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                brand VARCHAR(100),
                category VARCHAR(100) DEFAULT 'Смартфоны',
                price_byn DECIMAL(10, 2) NOT NULL,
                stock INT DEFAULT 50
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS exchange_rates (
                id INT AUTO_INCREMENT PRIMARY KEY,
                currency_code VARCHAR(10) NOT NULL,
                rate_to_byn DECIMAL(10, 4) NOT NULL,
                scale INT DEFAULT 1,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS favorites (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                product_id INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                currency_used VARCHAR(10) DEFAULT 'BYN',
                exchange_rate_applied DECIMAL(10, 4) DEFAULT 1.0000,
                total_amount DECIMAL(12, 2) NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INT AUTO_INCREMENT PRIMARY KEY,
                order_id INT NOT NULL,
                product_id INT NOT NULL,
                quantity INT NOT NULL,
                unit_price DECIMAL(10, 2) NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            )
            """
        ]

        for query in queries:
            self.__cursor.execute(query)

        self.__connection.commit()
        print("All 6 tables created successfully!")

    def load_products_from_json(self, json_file="laptops.json"):
        self.__cursor.execute("SELECT COUNT(*) FROM products")
        count = self.__cursor.fetchone()[0]
        if count > 0:
            print(f"Products table already has {count} items. Skipping insert.")
            return

        with open(json_file, "r", encoding="utf-8") as file:
            data = json.load(file)

        brands = ["Apple", "Samsung", "Xiaomi", "POCO", "Honor", "Huawei", "Realme", "Tecno", "Infinix", "OnePlus", "Google", "Motorola", "Nokia", "Vivo", "Oppo"]
        products_to_insert = []

        for item in data:
            if "model" not in item or "price" not in item:
                continue

            name = item["model"].strip()
            try:
                price_byn = float(str(item["price"]).replace(" ", "").replace(",", "."))
            except ValueError:
                continue

            detected_brand = "Other"
            for b in brands:
                if b.lower() in name.lower():
                    detected_brand = b
                    break

            products_to_insert.append((name, detected_brand, price_byn))

        if products_to_insert:
            insert_query = "INSERT INTO products (name, brand, price_byn) VALUES (%s, %s, %s)"
            self.__cursor.executemany(insert_query, products_to_insert)
            self.__connection.commit()
            print(f"{len(products_to_insert)} products inserted successfully!")

    def get_all_products(self):
        dict_cursor = self.__connection.cursor(dictionary=True)
        dict_cursor.execute("SELECT * FROM products")
        products = dict_cursor.fetchall()
        dict_cursor.close()
        return products

    def sync_nbrb_rates(self):
        self.__cursor.execute("""
            SELECT currency_code, rate_to_byn, scale 
            FROM exchange_rates 
            WHERE fetched_at >= NOW() - INTERVAL 1 HOUR
            ORDER BY id DESC LIMIT 2
        """)
        recent_rows = self.__cursor.fetchall()
        
        if len(recent_rows) == 2:
            rates_dict = {"BYN": 1.0}
            for code, rate, scale in recent_rows:
                rates_dict[code] = float(rate) / int(scale)
            return rates_dict

       
        currencies = {"USD": 431, "RUB": 456}
        rates_dict = {"BYN": 1.0}

        try:
            for code, cur_id in currencies.items():
                url = "https://" + "api.nbrb.by/exrates/rates/" + str(cur_id)
                resp = requests.get(url, timeout=4).json()
                rate = float(resp["Cur_OfficialRate"])
                scale = int(resp["Cur_Scale"])
                
                self.__cursor.execute(
                    "INSERT INTO exchange_rates (currency_code, rate_to_byn, scale) VALUES (%s, %s, %s)",
                    (code, rate, scale)
                )
                rates_dict[code] = rate / scale
            self.__connection.commit()
        except Exception as e:
            print("NBRB API Hatası:", e)
            rates_dict = {"BYN": 1.0, "USD": 3.25, "RUB": 0.034}

        return rates_dict


    def get_filtered_products(self, brands=None, min_price=None, max_price=None):
        dict_cursor = self.__connection.cursor(dictionary=True)
        query = "SELECT * FROM products WHERE 1=1"
        params = []

        if brands:
            placeholders = ", ".join(["%s"] * len(brands))
            query += f" AND brand IN ({placeholders})"
            params.extend(brands)

        if min_price:
            query += " AND price_byn >= %s"
            params.append(float(min_price))

        if max_price:
            query += " AND price_byn <= %s"
            params.append(float(max_price))

        dict_cursor.execute(query, params)
        products = dict_cursor.fetchall()
        dict_cursor.close()
        return products

    # --- Yeni metodlar: sayfalama ve sepet için (mevcut metodlara dokunulmadı) ---

    def count_filtered_products(self, brands=None, min_price=None, max_price=None, category=None):
        dict_cursor = self.__connection.cursor(dictionary=True)
        query = "SELECT COUNT(*) AS total FROM products WHERE 1=1"
        params = []

        if category:
            query += " AND category = %s"
            params.append(category)

        if brands:
            placeholders = ", ".join(["%s"] * len(brands))
            query += f" AND brand IN ({placeholders})"
            params.extend(brands)

        if min_price:
            query += " AND price_byn >= %s"
            params.append(float(min_price))

        if max_price:
            query += " AND price_byn <= %s"
            params.append(float(max_price))

        dict_cursor.execute(query, params)
        row = dict_cursor.fetchone()
        dict_cursor.close()
        return row["total"] if row else 0

    def get_products_page(self, brands=None, min_price=None, max_price=None, page=1, per_page=12, category=None):
        dict_cursor = self.__connection.cursor(dictionary=True)
        query = "SELECT * FROM products WHERE 1=1"
        params = []

        if category:
            query += " AND category = %s"
            params.append(category)

        if brands:
            placeholders = ", ".join(["%s"] * len(brands))
            query += f" AND brand IN ({placeholders})"
            params.extend(brands)

        if min_price:
            query += " AND price_byn >= %s"
            params.append(float(min_price))

        if max_price:
            query += " AND price_byn <= %s"
            params.append(float(max_price))

        offset = (page - 1) * per_page
        query += " LIMIT %s OFFSET %s"
        params.extend([per_page, offset])

        dict_cursor.execute(query, params)
        products = dict_cursor.fetchall()
        dict_cursor.close()
        return products

    def get_products_by_ids(self, ids):
        if not ids:
            return []
        dict_cursor = self.__connection.cursor(dictionary=True)
        placeholders = ", ".join(["%s"] * len(ids))
        dict_cursor.execute(f"SELECT * FROM products WHERE id IN ({placeholders})", list(ids))
        products = dict_cursor.fetchall()
        dict_cursor.close()
        return products

    def get_categories(self):
        """Veritabanındaki farklı kategorileri listeler (ör. Смартфоны, Ноутбуки)."""
        dict_cursor = self.__connection.cursor(dictionary=True)
        dict_cursor.execute(
            "SELECT DISTINCT category FROM products "
            "WHERE category IS NOT NULL AND category != '' ORDER BY category"
        )
        rows = dict_cursor.fetchall()
        dict_cursor.close()
        return [r["category"] for r in rows]

    def get_brands(self, category=None):
        """Farklı markaları listeler; kategori verilirse sadece o kategoridekiler."""
        dict_cursor = self.__connection.cursor(dictionary=True)
        query = "SELECT DISTINCT brand FROM products WHERE brand IS NOT NULL AND brand != ''"
        params = []
        if category:
            query += " AND category = %s"
            params.append(category)
        query += " ORDER BY brand"
        dict_cursor.execute(query, params)
        rows = dict_cursor.fetchall()
        dict_cursor.close()
        return [r["brand"] for r in rows]

    def load_products_from_json_with_category(self, json_file, category):
        """Kategori belirterek JSON yükler (ör. load_products_from_json('laptops.json', 'Ноутбуки')).
        Mevcut load_products_from_json metoduna dokunulmadı."""
        self.__cursor.execute("SELECT COUNT(*) FROM products WHERE category = %s", (category,))
        count = self.__cursor.fetchone()[0]
        if count > 0:
            print(f"Category '{category}' already has {count} items. Skipping insert.")
            return

        with open(json_file, "r", encoding="utf-8") as file:
            data = json.load(file)

        brands = [
            "Apple", "Samsung", "Xiaomi", "POCO", "Honor", "Huawei", "Realme", "Tecno",
            "Infinix", "OnePlus", "Google", "Motorola", "Nokia", "Vivo", "Oppo",
            "HP", "Lenovo", "ASUS", "Acer", "Dell", "MSI", "Microsoft", "Razer",
            "Gigabyte", "Lenovo", "Huawei", "JBL", "Sony", "Xiaomi",
        ]
        products_to_insert = []

        for item in data:
            if "model" not in item or "price" not in item:
                continue

            name = item["model"].strip()
            try:
                price_byn = float(str(item["price"]).replace(" ", "").replace(",", "."))
            except ValueError:
                continue

            detected_brand = "Other"
            for b in brands:
                if b.lower() in name.lower():
                    detected_brand = b
                    break

            products_to_insert.append((name, detected_brand, price_byn, category))

        if products_to_insert:
            insert_query = "INSERT INTO products (name, brand, price_byn, category) VALUES (%s, %s, %s, %s)"
            self.__cursor.executemany(insert_query, products_to_insert)
            self.__connection.commit()
            print(f"{len(products_to_insert)} products inserted into category '{category}' successfully!")

    def close(self):
        if self.__cursor:
            self.__cursor.close()
        if self.__connection and self.__connection.is_connected():
            self.__connection.close()
            print("Connection closed")
