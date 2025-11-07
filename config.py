import os
from datetime import timedelta

class Config:
    SECRET_KEY = 'votre_cle_secrete_tres_longue_et_complexe_ici'
    
    # Configuration MySQL
    MYSQL_HOST = 'localhost'
    MYSQL_USER = 'root'
    MYSQL_PASSWORD = 'Mdere1&'  # Votre mot de passe MySQL
    MYSQL_DB = 'ImpactTracker'
    MYSQL_PORT = 3306
    
    # Session configuration
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    
    # Upload configuration
    UPLOAD_FOLDER = 'static/uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size

def get_db_connection():
    """Établit une connexion manuelle à MySQL"""
    import mysql.connector
    from mysql.connector import Error
    
    try:
        connection = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DB,
            port=Config.MYSQL_PORT
        )
        return connection
    except Error as e:
        print(f"Erreur de connexion à MySQL: {e}")
        return None