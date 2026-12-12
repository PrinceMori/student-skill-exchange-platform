DB_CONFIG = {
    "host": "127.0.0.1",
    "user": "root",
    "password": "",
    "database": "student_skill_exchange",
    "port": 3306
}


def get_db_connection():
    import mysql.connector
    return mysql.connector.connect(**DB_CONFIG)