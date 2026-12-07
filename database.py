
import mysql.connector


def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="123456789",
        database="bookease_db"
    )


def execute_query(query, values=None, fetch=False):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(query, values or ())

        if fetch:
            result = cursor.fetchall()
            return result

        connection.commit()
        return cursor.lastrowid

    finally:
        cursor.close()
        connection.close()


