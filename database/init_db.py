import sys
import os
from werkzeug.security import generate_password_hash

# Ajouter le répertoire parent au chemin Python
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mysql.connector

def init_database():
    """Initialise la base de données avec les tables et données de test"""
    
    try:
        # Connexion SANS mot de passe
        connection = mysql.connector.connect(
            host='localhost',
            user='root',
            password='Mdere1&',  # Laissez vide - pas de mot de passe
            auth_plugin='mysql_native_password'  # Important pour MySQL 8+
        )
        cursor = connection.cursor()
        
        # Créer la base de données si elle n'existe pas
        cursor.execute("CREATE DATABASE IF NOT EXISTS ImpactTracker")
        cursor.execute("USE ImpactTracker")
        print("✅ Base de données ImpactTracker créée ou déjà existante")
        
        # Création des tables (votre code existant)
        tables_sql = [
            # Dans la table Utilisateur, ajouter ces colonnes :
"""
CREATE TABLE IF NOT EXISTS Utilisateur (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nom_complet VARCHAR(100) NOT NULL,
    courriel VARCHAR(100) NOT NULL UNIQUE,
    mot_de_passe_hash VARCHAR(255) NOT NULL,
    role ENUM('ADMINISTRATEUR','CHEF_PROJET','DONATEUR') NOT NULL,
    id_created_by INT NULL,  -- ⭐ NOUVEAU: Qui a créé cet utilisateur
    date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (id_created_by) REFERENCES Utilisateur(id)
)
""",
            """
            CREATE TABLE IF NOT EXISTS Projet (
                id INT AUTO_INCREMENT PRIMARY KEY,
                nom VARCHAR(100) NOT NULL,
                id_chef_projet INT,
                date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_chef_projet) REFERENCES Utilisateur(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS DonProjet (
                id INT AUTO_INCREMENT PRIMARY KEY,
                id_donateur INT,
                id_projet INT,
                montant DECIMAL(10,2) NOT NULL,
                date_don TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_donateur) REFERENCES Utilisateur(id),
                FOREIGN KEY (id_projet) REFERENCES Projet(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS Indicateur (
                id INT AUTO_INCREMENT PRIMARY KEY,
                id_projet INT,
                libelle VARCHAR(100) NOT NULL,
                objectif DECIMAL(10,2),
                date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_projet) REFERENCES Projet(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS ValeurIndicateur (
                id INT AUTO_INCREMENT PRIMARY KEY,
                id_indicateur INT,
                valeur DECIMAL(10,2) NOT NULL,
                id_saisi_par INT,
                date_saisie TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_indicateur) REFERENCES Indicateur(id),
                FOREIGN KEY (id_saisi_par) REFERENCES Utilisateur(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS JournalAudit (
                id INT AUTO_INCREMENT PRIMARY KEY,
                id_utilisateur INT,
                action VARCHAR(100) NOT NULL,
                id_entite INT,
                date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_utilisateur) REFERENCES Utilisateur(id)
            )
            """
        ]
        
        for i, sql in enumerate(tables_sql, 1):
            cursor.execute(sql)
            print(f"✅ Table {i}/{len(tables_sql)} créée")
        
        # 🛡️ AJOUT: Création des TRIGGERS pour protéger l'admin
        print("🛡️ Configuration de la protection administrateur...")
        try:
            # Supprimer les triggers s'ils existent déjà
            cursor.execute("DROP TRIGGER IF EXISTS prevent_admin_deletion")
            cursor.execute("DROP TRIGGER IF EXISTS prevent_admin_modification")
            
            # 1. Trigger pour empêcher la SUPPRESSION de l'admin
            cursor.execute("""
            CREATE TRIGGER prevent_admin_deletion 
            BEFORE DELETE ON Utilisateur
            FOR EACH ROW
            BEGIN
                IF OLD.courriel = 'admin@impact.com' THEN
                    SIGNAL SQLSTATE '45000' 
                    SET MESSAGE_TEXT = 'SÉCURITÉ: Impossible de supprimer le compte administrateur principal (admin@impact.com)';
                END IF;
            END
            """)
            print("✅ Protection DELETE activée: admin@impact.com ne peut pas être supprimé")
            
            # 2. NOUVEAU: Trigger pour empêcher TOUTE MODIFICATION de l'admin
            cursor.execute("""
            CREATE TRIGGER prevent_admin_modification 
            BEFORE UPDATE ON Utilisateur
            FOR EACH ROW
            BEGIN
                IF OLD.courriel = 'admin@impact.com' THEN
                    -- Bloquer toute modification de l'email
                    IF NEW.courriel != OLD.courriel THEN
                        SIGNAL SQLSTATE '45000' 
                        SET MESSAGE_TEXT = 'SÉCURITÉ: Impossible de modifier l''email de l''administrateur principal';
                    END IF;
                    
                    -- Bloquer toute modification du rôle
                    IF NEW.role != OLD.role THEN
                        SIGNAL SQLSTATE '45001' 
                        SET MESSAGE_TEXT = 'SÉCURITÉ: Impossible de modifier le rôle de l''administrateur principal';
                    END IF;
                    
                    -- Bloquer toute modification du nom
                    IF NEW.nom_complet != OLD.nom_complet THEN
                        SIGNAL SQLSTATE '45002' 
                        SET MESSAGE_TEXT = 'SÉCURITÉ: Impossible de modifier le nom de l''administrateur principal';
                    END IF;
                    
                    -- Bloquer toute modification de la date de création
                    IF NEW.date_creation != OLD.date_creation THEN
                        SIGNAL SQLSTATE '45003' 
                        SET MESSAGE_TEXT = 'SÉCURITÉ: Impossible de modifier la date de création de l''administrateur principal';
                    END IF;
                END IF;
            END
            """)
            print("✅ Protection UPDATE activée: admin@impact.com ne peut pas être modifié")
            
        except mysql.connector.Error as e:
            print(f"⚠️  Trigger non supporté: {e}")
            print("💡 La protection applicative reste active")
        
        # Vérifier si des données existent déjà
        cursor.execute("SELECT COUNT(*) FROM Utilisateur")
        count_result = cursor.fetchone()
        user_count = count_result[0] if count_result else 0
        
        if user_count == 0:
            # Insérer des utilisateurs de test avec mots de passe HASHÉS
            utilisateurs = [
                ("Admin Principal", "admin@impact.com", generate_password_hash("admin123"), "ADMINISTRATEUR"),
                ("Chef Projet Education", "chef.education@impact.com", generate_password_hash("chef123"), "CHEF_PROJET"),
                ("Chef Projet Sante", "chef.sante@impact.com", generate_password_hash("chef123"), "CHEF_PROJET"),
                ("Donateur Generous", "donateur1@impact.com", generate_password_hash("don123"), "DONATEUR"),
                ("Donateur Kind", "donateur2@impact.com", generate_password_hash("don123"), "DONATEUR")
            ]
            
            cursor.executemany(
                "INSERT INTO Utilisateur (nom_complet, courriel, mot_de_passe_hash, role) VALUES (%s, %s, %s, %s)",
                utilisateurs
            )
            print("✅ Utilisateurs de test insérés (mots de passe hashés)")
            
            # Insérer des projets
            projets = [
                ("Éducation des enfants défavorisés", 2),
                ("Soins de santé primaires", 3),
                ("Protection de l'environnement", 2)
            ]
            
            cursor.executemany(
                "INSERT INTO Projet (nom, id_chef_projet) VALUES (%s, %s)",
                projets
            )
            print("✅ Projets de test insérés")
            
            # Insérer des dons
            dons = [
                (4, 1, 1500.00),
                (4, 2, 800.00),
                (5, 1, 2000.00),
                (5, 3, 500.00)
            ]
            
            cursor.executemany(
                "INSERT INTO DonProjet (id_donateur, id_projet, montant) VALUES (%s, %s, %s)",
                dons
            )
            print("✅ Dons de test insérés")
            
            # Insérer des indicateurs
            indicateurs = [
                (1, "Nombre d'enfants scolarisés", 500),
                (1, "Taux de réussite scolaire", 85),
                (2, "Nombre de patients soignés", 1000),
                (2, "Taux de satisfaction patients", 90),
                (3, "Nombre d'arbres plantés", 5000),
                (3, "Réduction CO2 (tonnes)", 100)
            ]
            
            cursor.executemany(
                "INSERT INTO Indicateur (id_projet, libelle, objectif) VALUES (%s, %s, %s)",
                indicateurs
            )
            print("✅ Indicateurs de test insérés")
            
            print("🎉 Base de données initialisée avec succès avec des données de test!")
        
        else:
            # 🔥 NOUVEAU: Mettre à jour les mots de passe existants qui ne sont pas hashés
            print(f"🔍 {user_count} utilisateurs existants détectés")
            print("🔄 Vérification et mise à jour des mots de passe...")
            
            # Récupérer tous les utilisateurs
            cursor.execute("SELECT id, courriel, mot_de_passe_hash FROM Utilisateur")
            utilisateurs = cursor.fetchall()
            
            updated_count = 0
            for user_id, email, mdp_hash in utilisateurs:
                # Vérifier si le mot de passe n'est pas hashé ou est en clair
                if mdp_hash is None or not mdp_hash.startswith('pbkdf2:sha256:'):
                    print(f"🔐 Re-hashage du mot de passe pour {email}")
                    
                    # Déterminer le mot de passe original basé sur l'email
                    if email == "admin@impact.com":
                        nouveau_mdp = "admin123"
                    elif "chef" in email:
                        nouveau_mdp = "chef123"
                    elif "donateur" in email:
                        nouveau_mdp = "don123"
                    else:
                        nouveau_mdp = "default123"  # Mot de passe par défaut
                    
                    # Hasher le nouveau mot de passe
                    nouveau_hash = generate_password_hash(nouveau_mdp)
                    
                    # Mettre à jour dans la base
                    cursor.execute(
                        "UPDATE Utilisateur SET mot_de_passe_hash = %s WHERE id = %s",
                        (nouveau_hash, user_id)
                    )
                    updated_count += 1
                    print(f"✅ {email} → Mot de passe maintenant hashé")
                else:
                    print(f"✓ {email} → Déjà hashé")
            
            connection.commit()
            print(f"🎉 {updated_count} mots de passe mis à jour avec succès!")
        
        connection.commit()
        
    except mysql.connector.Error as e:
        print(f"❌ Erreur lors de l'initialisation: {e}")
        print("💡 Essayez de configurer un mot de passe pour MySQL ou utilisez la version SQLite ci-dessous")
        return False
    finally:
        if 'connection' in locals() and connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == "__main__":
    init_database()