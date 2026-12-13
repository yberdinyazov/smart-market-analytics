from dotenv import load_dotenv
import os

load_dotenv()

Host=os.getenv("DB_HOST" )
Port=os.getenv("DB_PORT")
Name=os.getenv("DB_NAME")
User=os.getenv( "DB_USER" )
Password=os.getenv("DB_PASSWORD")



