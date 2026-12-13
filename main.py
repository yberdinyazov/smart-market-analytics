from my_sql import MySQLDatabase

my_SQL = MySQLDatabase()

my_SQL.connection()
my_SQL.create_tables()
my_SQL.load_products_from_json("products.json")
my_SQL.close()