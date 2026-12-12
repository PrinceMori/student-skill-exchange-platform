import mysql.connector

try:

    db = mysql.connector.connect(
        host="127.0.0.1",
        user="root",
        password="",
        database="student_skill_exchange",
        port=3306
    )

    print("================================")
    print("MySQL Connection Successful")
    print("================================")

    cursor = db.cursor()

    cursor.execute("SELECT DATABASE()")

    result = cursor.fetchone()

    print("Database:", result[0])

    cursor.execute("SHOW TABLES")

    tables = cursor.fetchall()

    print("\nTables:")

    for table in tables:
        print("-", table[0])

    cursor.close()
    db.close()

except mysql.connector.Error as e:

    print("================================")
    print("MySQL Connection Failed")
    print("================================")

    print("Error:", e)