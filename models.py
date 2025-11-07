from config import get_db_connection
import hashlib

class User:
    @staticmethod
    def get_by_email(email):
        """Récupère un utilisateur par son email"""
        conn = get_db_connection()
        if not conn:
            return None
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM Utilisateur WHERE courriel = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        return user

    @staticmethod
    def verify_password(stored_hash, password):
        """Vérifie le mot de passe (version simplifiée)"""
        # En production, utiliser bcrypt ou argon2
        return stored_hash == password  # À remplacer par du vrai hash

    @staticmethod
    def get_by_id(user_id):
        """Récupère un utilisateur par son ID"""
        conn = get_db_connection()
        if not conn:
            return None
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM Utilisateur WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        return user

class Projet:
    @staticmethod
    def get_all():
        """Récupère tous les projets"""
        conn = get_db_connection()
        if not conn:
            return []
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT p.*, u.nom_complet as chef_nom 
            FROM Projet p 
            LEFT JOIN Utilisateur u ON p.id_chef_projet = u.id
            ORDER BY p.date_creation DESC
        """)
        projets = cursor.fetchall()
        cursor.close()
        conn.close()
        return projets

    @staticmethod
    def get_by_chef(chef_id):
        """Récupère les projets d'un chef de projet"""
        conn = get_db_connection()
        if not conn:
            return []
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT p.*, u.nom_complet as chef_nom 
            FROM Projet p 
            LEFT JOIN Utilisateur u ON p.id_chef_projet = u.id
            WHERE p.id_chef_projet = %s
            ORDER BY p.date_creation DESC
        """, (chef_id,))
        projets = cursor.fetchall()
        cursor.close()
        conn.close()
        return projets

    @staticmethod
    def get_by_id(projet_id):
        """Récupère un projet par son ID"""
        conn = get_db_connection()
        if not conn:
            return None
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT p.*, u.nom_complet as chef_nom 
            FROM Projet p 
            LEFT JOIN Utilisateur u ON p.id_chef_projet = u.id
            WHERE p.id = %s
        """, (projet_id,))
        projet = cursor.fetchone()
        cursor.close()
        conn.close()
        return projet

class Indicateur:
    @staticmethod
    def get_by_projet(projet_id):
        """Récupère les indicateurs d'un projet"""
        conn = get_db_connection()
        if not conn:
            return []
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT i.*, 
                   (SELECT valeur FROM ValeurIndicateur vi 
                    WHERE vi.id_indicateur = i.id 
                    ORDER BY vi.date_saisie DESC LIMIT 1) as derniere_valeur
            FROM Indicateur i 
            WHERE i.id_projet = %s
            ORDER BY i.date_creation DESC
        """, (projet_id,))
        indicateurs = cursor.fetchall()
        cursor.close()
        conn.close()
        return indicateurs

    @staticmethod
    def ajouter(projet_id, libelle, objectif):
        """Ajoute un nouvel indicateur"""
        conn = get_db_connection()
        if not conn:
            return False
            
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO Indicateur (id_projet, libelle, objectif) VALUES (%s, %s, %s)",
                (projet_id, libelle, objectif)
            )
            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"Erreur ajout indicateur: {e}")
            return False
        finally:
            cursor.close()
            conn.close()
class Indicateur:
    @staticmethod
    def ajouter(id_projet, libelle, objectif=None):
        """Ajouter un nouvel indicateur"""
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO Indicateur (id_projet, libelle, objectif) VALUES (%s, %s, %s)",
                (id_projet, libelle, objectif)
            )
            conn.commit()
            cursor.close()
            conn.close()
            return True
        except Exception as e:
            print(f"Erreur ajout indicateur: {e}")
            return False

    @staticmethod
    def get_by_projet(projet_id):
        """Récupérer tous les indicateurs d'un projet"""
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT * FROM Indicateur WHERE id_projet = %s ORDER BY date_creation DESC",
                (projet_id,)
            )
            indicateurs = cursor.fetchall()
            cursor.close()
            conn.close()
            return indicateurs
        except Exception as e:
            print(f"Erreur récupération indicateurs: {e}")
            return []

class Projet:
    @staticmethod
    def get_by_chef(chef_id):
        """Récupérer tous les projets d'un chef"""
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT * FROM Projet WHERE id_chef_projet = %s ORDER BY date_creation DESC",
                (chef_id,)
            )
            projets = cursor.fetchall()
            cursor.close()
            conn.close()
            return projets
        except Exception as e:
            print(f"Erreur récupération projets: {e}")
            return []