import mysql.connector
import config
connection=mysql.connector.connect(host=config.Host, user=config.User, password=config.Password, database=config.Name, port=config.Port)

class MySQLDatabase:
    def __init__(self):
        self.__host=config.Host
        self.__user=config.User
        self.__password=config.Password
        self.__database=config.Name
        self.__port=config.Port
        self.__connection=None
        self.__cursor=None
    def connection(self):
        self.__connection=mysql.connector.connect(
                host=self.__host,
                user=self.__user,
                password=self.__password,
                database=self.__database
        )
        if self.__connection.is_connected():
            self.__cursor=self.__connection.cursor()
            print("Connection Sucessfully")
        else:
            print("Connection Failed")
   