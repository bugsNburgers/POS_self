import os
from dotenv import load_dotenv
import mysql.connector
from mysql.connector import pooling

load_dotenv()

config = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "1234"),
    "database": os.getenv("MYSQL_DB", "pos_db"),
}

pool = pooling.MySQLConnectionPool(pool_name="pos_pool", pool_size=5, **config)

def get_conn():
    return pool.get_connection()

def fetch_all(query, params=None):
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params or ())
        rows = cur.fetchall()
        return rows
    finally:
        cur.close(); conn.close()

def fetch_one(query, params=None):
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params or ())
        row = cur.fetchone()
        return row
    finally:
        cur.close(); conn.close()

def execute(query, params=None):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(query, params or ())
        conn.commit()
        return cur.lastrowid
    finally:
        cur.close(); conn.close()

def executemany(query, param_list):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.executemany(query, param_list)
        conn.commit()
        return cur.rowcount
    finally:
        cur.close(); conn.close()
