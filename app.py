from flask import Flask, render_template, redirect, url_for, request, session, flash, jsonify
from config import Config, get_db_connection
from models import User, Projet, Indicateur
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
import os
from datetime import timedelta

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = os.urandom(24)
app.permanent_session_lifetime = timedelta(hours=2)

# Décorateurs d'authentification
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Veuillez vous connecter', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Veuillez vous connecter', 'error')
                return redirect(url_for('login'))
            
            user_role = session.get('user_role')
            if isinstance(roles, list):
                if user_role not in roles:
                    flash('Accès non autorisé', 'error')
                    return redirect(url_for('dashboard'))
            else:
                if user_role != roles:
                    flash('Accès non autorisé', 'error')
                    return redirect(url_for('dashboard'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# ==================== ROUTES PUBLIQUES ====================
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/presentation')
def presentation():
    return render_template('presentation.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        print(f"🔐 Tentative de connexion: {email}")
        
        try:
            connection = mysql.connector.connect(
                host='localhost',
                user='root',
                password='Mdere1&',
                database='ImpactTracker'
            )
            cursor = connection.cursor(dictionary=True)
            
            cursor.execute("SELECT * FROM Utilisateur WHERE courriel = %s", (email,))
            user = cursor.fetchone()
            
            if user and check_password_hash(user['mot_de_passe_hash'], password):
                session['user_id'] = user['id']
                session['user_name'] = user['nom_complet']
                session['user_role'] = user['role']
                session['user_email'] = user['courriel']
                
                print(f"✅ Connexion réussie: {user['nom_complet']} ({user['role']})")
                
                cursor.close()
                connection.close()
                
                flash('Connexion réussie!', 'success')
                
                if user['role'] == 'ADMINISTRATEUR':
                    return redirect(url_for('dashboard_admin'))
                elif user['role'] == 'CHEF_PROJET':
                    return redirect(url_for('dashboard_chef'))
                else:
                    return redirect(url_for('dashboard_donateur'))
            else:
                print("❌ Email ou mot de passe incorrect")
                flash('Email ou mot de passe incorrect', 'error')
                
        except mysql.connector.Error as e:
            print(f"❌ Erreur base de données: {e}")
            flash('Erreur de connexion à la base de données', 'error')
        finally:
            if 'connection' in locals() and connection.is_connected():
                cursor.close()
                connection.close()
    
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    user_role = session.get('user_role')
    
    if user_role == 'ADMINISTRATEUR':
        return redirect(url_for('dashboard_admin'))
    elif user_role == 'CHEF_PROJET':
        return redirect(url_for('dashboard_chef'))
    elif user_role == 'DONATEUR':
        return redirect(url_for('dashboard_donateur'))
    else:
        flash('Rôle utilisateur non reconnu', 'error')
        return redirect(url_for('login'))

# ==================== ADMINISTRATEUR ====================
@app.route('/dashboard_admin')
@login_required
@role_required('ADMINISTRATEUR')
def dashboard_admin():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # === STATISTIQUES ===
        cursor.execute("SELECT COUNT(*) as total_chefs_projet FROM Utilisateur WHERE role = 'CHEF_PROJET'")
        total_chefs_projet = cursor.fetchone()['total_chefs_projet']
        
        cursor.execute("SELECT COUNT(*) as total_projets FROM Projet")
        total_projets = cursor.fetchone()['total_projets']
        
        cursor.execute("SELECT COALESCE(SUM(montant), 0) as total_dons FROM DonProjet")
        total_dons_result = cursor.fetchone()
        total_dons = float(total_dons_result['total_dons']) if total_dons_result and total_dons_result['total_dons'] is not None else 0.0
        
        cursor.execute("SELECT COUNT(*) as total_donateurs FROM Utilisateur WHERE role = 'DONATEUR'")
        total_donateurs = cursor.fetchone()['total_donateurs']
        
        # === DONNÉES EXISTANTES ===
        cursor.execute("""
            SELECT p.*, u.nom_complet, u.courriel,
                   (SELECT COALESCE(SUM(montant), 0) FROM DonProjet WHERE id_projet = p.id) as total_dons,
                   (SELECT COUNT(*) FROM Indicateur WHERE id_projet = p.id) as nombre_indicateurs
            FROM Projet p
            LEFT JOIN Utilisateur u ON p.id_chef_projet = u.id
            ORDER BY p.date_creation DESC
        """)
        projets = cursor.fetchall()
        
        cursor.execute("""
            SELECT u.*, p.nom as projet_nom
            FROM Utilisateur u
            LEFT JOIN Projet p ON u.id = p.id_chef_projet
            WHERE u.role = 'CHEF_PROJET'
            ORDER BY u.date_creation DESC
        """)
        chefs_projet = cursor.fetchall()
        
        cursor.execute("""
            SELECT u.*, COALESCE(SUM(dp.montant), 0) as total_dons
            FROM Utilisateur u
            LEFT JOIN DonProjet dp ON u.id = dp.id_donateur
            WHERE u.role = 'DONATEUR'
            GROUP BY u.id
            ORDER BY u.date_creation DESC
        """)
        donateurs = cursor.fetchall()
        
        # Données pour les modales
        cursor.execute("SELECT * FROM Projet WHERE id_chef_projet IS NULL")
        projets_sans_chef = cursor.fetchall()
        
        cursor.execute("SELECT * FROM Utilisateur WHERE role = 'CHEF_PROJET' AND id NOT IN (SELECT id_chef_projet FROM Projet WHERE id_chef_projet IS NOT NULL)")
        chefs_projet_sans_projet = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard_admin.html',
                             total_chefs_projet=total_chefs_projet,
                             total_projets=total_projets,
                             total_dons=total_dons,
                             total_donateurs=total_donateurs,
                             projets=projets,
                             chefs_projet=chefs_projet,
                             donateurs=donateurs,
                             projets_sans_chef=projets_sans_chef,
                             chefs_projet_sans_projet=chefs_projet_sans_projet)
                             
    except Exception as e:
        flash(f'Erreur lors du chargement du dashboard: {e}', 'error')
        return render_template('dashboard_admin.html',
                             total_chefs_projet=0,
                             total_projets=0,
                             total_dons=0.0,
                             total_donateurs=0,
                             projets=[],
                             chefs_projet=[],
                             donateurs=[],
                             projets_sans_chef=[],
                             chefs_projet_sans_projet=[])

@app.route('/create_chef_projet', methods=['POST'])
@login_required
@role_required('ADMINISTRATEUR')
def create_chef_projet():
    print("=== DÉBUT create_chef_projet ===")
    
    if 'user_id' not in session or session.get('user_role') != 'ADMINISTRATEUR':
        flash('❌ Accès non autorisé', 'error')
        return redirect(url_for('login'))
    
    nom_complet = request.form.get('nom_complet', '').strip()
    courriel = request.form.get('courriel', '').strip()
    mot_de_passe = request.form.get('mot_de_passe', '').strip()
    nom_projet = request.form.get('nom_projet', '').strip()
    
    if not nom_complet or not courriel or not mot_de_passe or not nom_projet:
        flash('❌ Tous les champs sont obligatoires', 'error')
        return redirect(url_for('dashboard_admin'))
    
    try:
        print("Tentative de connexion à la base...")
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM Utilisateur WHERE courriel = %s", (courriel,))
        if cursor.fetchone():
            flash('❌ Cet email est déjà utilisé', 'error')
            return redirect(url_for('dashboard_admin'))
        
        print("Création chef de projet...")
        cursor.execute("""
            INSERT INTO Utilisateur (nom_complet, courriel, mot_de_passe_hash, role)
            VALUES (%s, %s, %s, 'CHEF_PROJET')
        """, (nom_complet, courriel, generate_password_hash(mot_de_passe)))
        
        chef_id = cursor.lastrowid
        print(f"Chef créé avec ID: {chef_id}")
        
        print("Création projet...")
        cursor.execute("""
            INSERT INTO Projet (nom, id_chef_projet)
            VALUES (%s, %s)
        """, (nom_projet, chef_id))
        
        projet_id = cursor.lastrowid
        print(f"Projet créé avec ID: {projet_id}")
        
        try:
            cursor.execute("""
                INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
                VALUES (%s, 'CREATION_CHEF_PROJET', %s)
            """, (session['user_id'], chef_id))
            
            cursor.execute("""
                INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
                VALUES (%s, 'CREATION_PROJET', %s)
            """, (session['user_id'], projet_id))
        except Exception as audit_error:
            print("JournalAudit non disponible:", audit_error)
        
        conn.commit()
        print("✅ Commit réussi!")
        
        flash(f'✅ Chef "{nom_complet}" et projet "{nom_projet}" créés avec succès!', 'success')
        
    except Exception as e:
        print(f"❌ ERREUR: {e}")
        if 'conn' in locals():
            conn.rollback()
        flash(f'❌ Erreur: {str(e)}', 'error')
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()
    
    print("=== FIN create_chef_projet ===")
    return redirect(url_for('dashboard_admin'))

@app.route('/delete_projet')
@login_required
@role_required('ADMINISTRATEUR')
def delete_projet():
    projet_id = request.args.get('id')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM Projet WHERE id = %s", (projet_id,))
        
        cursor.execute("""
            INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
            VALUES (%s, 'SUPPRESSION_PROJET', %s)
        """, (session['user_id'], projet_id))
        
        conn.commit()
        flash('Projet supprimé avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de la suppression du projet: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_admin'))

@app.route('/delete_chef_projet')
@login_required
@role_required('ADMINISTRATEUR')
def delete_chef_projet():
    chef_id = request.args.get('id')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT courriel FROM Utilisateur WHERE id = %s", (chef_id,))
        chef = cursor.fetchone()
        
        if chef and chef['courriel'] == 'admin@impact.com':
            flash('❌ Impossible de supprimer le compte administrateur principal!', 'error')
            return redirect(url_for('dashboard_admin'))
        
        cursor.execute("SELECT COUNT(*) as nb_projets FROM Projet WHERE id_chef_projet = %s", (chef_id,))
        result = cursor.fetchone()
        
        if result['nb_projets'] > 0:
            flash('Impossible de supprimer ce chef de projet : un projet lui est assigné!', 'error')
            return redirect(url_for('dashboard_admin'))
        
        cursor.execute("DELETE FROM Utilisateur WHERE id = %s", (chef_id,))
        
        cursor.execute("""
            INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
            VALUES (%s, 'SUPPRESSION_CHEF_PROJET', %s)
        """, (session['user_id'], chef_id))
        
        conn.commit()
        flash('Chef de projet supprimé avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de la suppression du chef de projet: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_admin'))

@app.route('/delete_donateur')
@login_required
@role_required('ADMINISTRATEUR')
def delete_donateur():
    donateur_id = request.args.get('id')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT COUNT(*) as nb_dons FROM DonProjet WHERE id_donateur = %s", (donateur_id,))
        result = cursor.fetchone()
        
        if result['nb_dons'] > 0:
            flash('Impossible de supprimer ce donateur : il a déjà effectué des dons!', 'error')
            return redirect(url_for('dashboard_admin'))
        
        cursor.execute("DELETE FROM Utilisateur WHERE id = %s", (donateur_id,))
        
        cursor.execute("""
            INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
            VALUES (%s, 'SUPPRESSION_DONATEUR', %s)
        """, (session['user_id'], donateur_id))
        
        conn.commit()
        flash('Donateur supprimé avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de la suppression du donateur: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_admin'))

# ==================== CHEF DE PROJET ====================
# ==================== CHEF DE PROJET ====================
from datetime import datetime
from werkzeug.security import generate_password_hash

@app.route('/dashboard_chef')
@login_required
@role_required('CHEF_PROJET')
def dashboard_chef():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Récupérer les projets du chef connecté
        cursor.execute("""
            SELECT p.*, 
                   COALESCE((SELECT SUM(montant) FROM DonProjet WHERE id_projet = p.id), 0) as total_dons,
                   COALESCE((SELECT COUNT(*) FROM Indicateur WHERE id_projet = p.id), 0) as nombre_indicateurs
            FROM Projet p
            WHERE p.id_chef_projet = %s
            ORDER BY p.date_creation DESC
        """, (session['user_id'],))
        mes_projets = cursor.fetchall()
        mes_projets_count = len(mes_projets)
        
        # Récupérer les donateurs associés aux projets du chef
        cursor.execute("""
            SELECT DISTINCT u.*, 
                   COALESCE(SUM(dp.montant), 0) as total_dons
            FROM Utilisateur u
            JOIN DonProjet dp ON u.id = dp.id_donateur
            JOIN Projet p ON dp.id_projet = p.id
            WHERE u.role = 'DONATEUR' AND p.id_chef_projet = %s
            GROUP BY u.id
            ORDER BY u.date_creation DESC
        """, (session['user_id'],))
        mes_donateurs = cursor.fetchall()
        mes_donateurs_count = len(mes_donateurs)
        
        # Calculer le total des dons pour ce chef de projet
        cursor.execute("""
            SELECT COALESCE(SUM(dp.montant), 0) as total_dons_chef
            FROM DonProjet dp
            JOIN Projet p ON dp.id_projet = p.id
            WHERE p.id_chef_projet = %s
        """, (session['user_id'],))
        total_dons_result = cursor.fetchone()
        total_dons_chef = float(total_dons_result['total_dons_chef']) if total_dons_result and total_dons_result['total_dons_chef'] is not None else 0.0
        
        # Calculer le total des indicateurs pour les projets du chef
        cursor.execute("""
            SELECT COALESCE(COUNT(i.id), 0) as total_indicateurs
            FROM Indicateur i
            JOIN Projet p ON i.id_projet = p.id
            WHERE p.id_chef_projet = %s
        """, (session['user_id'],))
        total_indicateurs_result = cursor.fetchone()
        total_indicateurs = total_indicateurs_result['total_indicateurs'] if total_indicateurs_result else 0
        
        # Récupérer les dons récents pour les projets du chef
        cursor.execute("""
            SELECT dp.*, u.nom_complet as nom_donateur, p.nom as nom_projet
            FROM DonProjet dp
            JOIN Utilisateur u ON dp.id_donateur = u.id
            JOIN Projet p ON dp.id_projet = p.id
            WHERE p.id_chef_projet = %s
            ORDER BY dp.date_don DESC
            LIMIT 10
        """, (session['user_id'],))
        dons_recents = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard_chef.html',
                             mes_projets=mes_projets,
                             mes_projets_count=mes_projets_count,
                             mes_donateurs=mes_donateurs,
                             mes_donateurs_count=mes_donateurs_count,
                             total_dons_chef=total_dons_chef,
                             total_indicateurs=total_indicateurs,
                             dons_recents=dons_recents)
                             
    except Exception as e:
        print(f"❌ Erreur dans dashboard_chef: {e}")
        flash(f'Erreur lors du chargement du dashboard: {e}', 'error')
        return render_template('dashboard_chef.html',
                             mes_projets=[],
                             mes_projets_count=0,
                             mes_donateurs=[],
                             mes_donateurs_count=0,
                             total_dons_chef=0.0,
                             total_indicateurs=0,
                             dons_recents=[])

# Créer un donateur avec don initial
@app.route('/creer_donateur_chef', methods=['POST'])
@login_required
@role_required('CHEF_PROJET')
def creer_donateur_chef():
    try:
        nom_complet = request.form['nom_complet']
        email = request.form['email']
        password = request.form['password']
        montant_don = float(request.form['montant_don'])
        projet_id = int(request.form['projet_id'])
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Vérifier que le projet appartient bien au chef connecté
        cursor.execute("SELECT id FROM Projet WHERE id = %s AND id_chef_projet = %s", 
                      (projet_id, session['user_id']))
        if not cursor.fetchone():
            flash('Projet non trouvé ou accès non autorisé', 'error')
            return redirect(url_for('dashboard_chef'))
        
        # Vérifier si l'email existe déjà
        cursor.execute("SELECT id FROM Utilisateur WHERE courriel = %s", (email,))
        if cursor.fetchone():
            flash('Cet email est déjà utilisé', 'error')
            return redirect(url_for('dashboard_chef'))
        
        # Créer le donateur
        cursor.execute(
            "INSERT INTO Utilisateur (nom_complet, courriel, mot_de_passe_hash, role, id_created_by, date_creation) VALUES (%s, %s, %s, %s, %s, NOW())",
            (nom_complet, email, generate_password_hash(password), 'DONATEUR', session['user_id'])
        )
        
        donateur_id = cursor.lastrowid
        
        # Créer le don associé
        cursor.execute(
            "INSERT INTO DonProjet (montant, date_don, id_donateur, id_projet) VALUES (%s, NOW(), %s, %s)",
            (montant_don, donateur_id, projet_id)
        )
        
        # Journal d'audit
        try:
            cursor.execute("""
                INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
                VALUES (%s, 'CREATION_DONATEUR', %s)
            """, (session['user_id'], donateur_id))
            
            cursor.execute("""
                INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
                VALUES (%s, 'CREATION_DON', %s)
            """, (session['user_id'], cursor.lastrowid))
        except Exception as audit_error:
            print("JournalAudit non disponible:", audit_error)
        
        conn.commit()
        flash(f'Donateur "{nom_complet}" créé avec succès avec un don de {montant_don}€!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de la création: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_chef'))

# API pour récupérer les données d'un donateur
@app.route('/api/donateur/<int:donateur_id>')
@login_required
@role_required('CHEF_PROJET')
def api_donateur(donateur_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Vérifier que le donateur est associé aux projets du chef
        cursor.execute("""
            SELECT DISTINCT u.*
            FROM Utilisateur u
            JOIN DonProjet dp ON u.id = dp.id_donateur
            JOIN Projet p ON dp.id_projet = p.id
            WHERE u.id = %s AND p.id_chef_projet = %s AND u.role = 'DONATEUR'
        """, (donateur_id, session['user_id']))
        
        donateur = cursor.fetchone()
        
        if not donateur:
            return jsonify({'error': 'Donateur non trouvé ou accès non autorisé'}), 404
        
        return jsonify({
            'id': donateur['id'],
            'nom_complet': donateur['nom_complet'],
            'courriel': donateur['courriel']
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

# Modifier un donateur
@app.route('/modifier_donateur', methods=['POST'])
@login_required
@role_required('CHEF_PROJET')
def modifier_donateur():
    try:
        donateur_id = request.form['donateur_id']
        nom_complet = request.form['nom_complet']
        email = request.form['email']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Vérifier que le donateur est associé aux projets du chef
        cursor.execute("""
            SELECT DISTINCT u.id
            FROM Utilisateur u
            JOIN DonProjet dp ON u.id = dp.id_donateur
            JOIN Projet p ON dp.id_projet = p.id
            WHERE u.id = %s AND p.id_chef_projet = %s AND u.role = 'DONATEUR'
        """, (donateur_id, session['user_id']))
        
        if not cursor.fetchone():
            flash('Donateur non trouvé ou accès non autorisé', 'error')
            return redirect(url_for('dashboard_chef'))
        
        # Vérifier si le nouvel email n'est pas déjà utilisé par un autre utilisateur
        cursor.execute("SELECT id FROM Utilisateur WHERE courriel = %s AND id != %s", (email, donateur_id))
        if cursor.fetchone():
            flash('Cet email est déjà utilisé par un autre utilisateur', 'error')
            return redirect(url_for('dashboard_chef'))
        
        # Mettre à jour le donateur
        cursor.execute("""
            UPDATE Utilisateur 
            SET nom_complet = %s, courriel = %s 
            WHERE id = %s
        """, (nom_complet, email, donateur_id))
        
        # Journal d'audit
        try:
            cursor.execute("""
                INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
                VALUES (%s, 'MODIFICATION_DONATEUR', %s)
            """, (session['user_id'], donateur_id))
        except Exception as audit_error:
            print("JournalAudit non disponible:", audit_error)
        
        conn.commit()
        flash('Donateur modifié avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors de la modification: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_chef'))

# Route pour les indicateurs (à adapter selon votre structure)
@app.route('/indicateurs_projet/<int:projet_id>')
@login_required
@role_required('CHEF_PROJET')
def indicateurs_projet(projet_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Vérifier que le projet appartient au chef connecté
        cursor.execute("SELECT id FROM Projet WHERE id = %s AND id_chef_projet = %s", 
                      (projet_id, session['user_id']))
        if not cursor.fetchone():
            flash('Projet non trouvé ou accès non autorisé', 'error')
            return redirect(url_for('dashboard_chef'))
        
        # Récupérer les indicateurs du projet
        cursor.execute("""
            SELECT * FROM Indicateur 
            WHERE id_projet = %s 
            ORDER BY date_creation DESC
        """, (projet_id,))
        indicateurs = cursor.fetchall()
        
        # Récupérer les infos du projet
        cursor.execute("SELECT nom FROM Projet WHERE id = %s", (projet_id,))
        projet = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('indicateurs_projet.html',
                             projet=projet,
                             indicateurs=indicateurs,
                             projet_id=projet_id)
                             
    except Exception as e:
        flash(f'Erreur: {e}', 'error')
        return redirect(url_for('dashboard_chef'))
# ==================== DONATEUR ====================
# ==================== DONATEUR ====================
@app.route('/dashboard_donateur')
@login_required
@role_required('DONATEUR')
def dashboard_donateur():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # 1. Récupérer le chef de projet qui a créé ce donateur
        cursor.execute("SELECT id_created_by FROM Utilisateur WHERE id = %s", (session['user_id'],))
        result = cursor.fetchone()
        
        chef_id = result['id_created_by'] if result else None
        
        # 2. Calculer le TOTAL des dons de ce donateur (tous projets confondus)
        cursor.execute("""
            SELECT COALESCE(SUM(montant), 0) as total_dons
            FROM DonProjet 
            WHERE id_donateur = %s
        """, (session['user_id'],))
        total_dons_result = cursor.fetchone()
        total_dons = float(total_dons_result['total_dons']) if total_dons_result else 0.0
        
        # 3. Récupérer les projets SOUTENUS par ce donateur
        cursor.execute("""
            SELECT p.*, 
                   u.nom_complet as chef_nom,
                   SUM(dp.montant) as montant_total,
                   COUNT(dp.id) as nombre_dons
            FROM Projet p
            JOIN DonProjet dp ON p.id = dp.id_projet
            JOIN Utilisateur u ON p.id_chef_projet = u.id
            WHERE dp.id_donateur = %s
            GROUP BY p.id
            ORDER BY dp.date_don DESC
        """, (session['user_id'],))
        projets_soutenus = cursor.fetchall()
        nombre_projets_soutenus = len(projets_soutenus)
        
        # 4. Récupérer TOUS les projets disponibles dans la base de données
        cursor.execute("""
            SELECT p.*, 
                   u.nom_complet as chef_nom,
                   (SELECT COUNT(*) FROM Indicateur WHERE id_projet = p.id) as nb_indicateurs
            FROM Projet p
            JOIN Utilisateur u ON p.id_chef_projet = u.id
            ORDER BY p.date_creation DESC
        """)
        tous_les_projets = cursor.fetchall()
        
        # 5. Récupérer les infos du chef de projet
        chef_info = None
        if chef_id:
            cursor.execute("SELECT nom_complet, courriel FROM Utilisateur WHERE id = %s", (chef_id,))
            chef_info = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return render_template('dashboard_donateur.html',
                             total_dons=total_dons,
                             projets_soutenus=projets_soutenus,
                             nombre_projets_soutenus=nombre_projets_soutenus,
                             projets=tous_les_projets,
                             chef_info=chef_info)
                             
    except Exception as e:
        print(f"❌ Erreur dans dashboard_donateur: {e}")
        flash(f'Erreur lors du chargement du dashboard: {e}', 'error')
        return render_template('dashboard_donateur.html',
                             total_dons=0.0,
                             projets_soutenus=[],
                             nombre_projets_soutenus=0,
                             projets=[],
                             chef_info=None)

# Route pour faire un don
@app.route('/faire_don', methods=['POST'])
@login_required
@role_required('DONATEUR')
def faire_don():
    try:
        projet_id = int(request.form['projet_id'])
        montant = float(request.form['montant'])
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Vérifier que le projet existe
        cursor.execute("SELECT id FROM Projet WHERE id = %s", (projet_id,))
        if not cursor.fetchone():
            flash('Projet non trouvé', 'error')
            return redirect(url_for('dashboard_donateur'))
        
        # Créer le don
        cursor.execute(
            "INSERT INTO DonProjet (id_donateur, id_projet, montant) VALUES (%s, %s, %s)",
            (session['user_id'], projet_id, montant)
        )
        
        # Journal d'audit
        try:
            cursor.execute("""
                INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
                VALUES (%s, 'DON_PROJET', %s)
            """, (session['user_id'], cursor.lastrowid))
        except Exception as audit_error:
            print("JournalAudit non disponible:", audit_error)
        
        conn.commit()
        flash(f'Don de {montant}€ effectué avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'Erreur lors du don: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_donateur'))
# ==================== ROUTES POUR LA MODIFICATION ====================

@app.route('/get_chef_projet/<int:id>')
@login_required
@role_required('ADMINISTRATEUR')
def get_chef_projet_data(id):
    """Récupérer les données d'un chef de projet pour édition"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM Utilisateur WHERE id = %s", (id,))
        chef = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not chef:
            return jsonify({'error': 'Chef non trouvé'}), 404
            
        return jsonify({
            'id': chef['id'],
            'nom_complet': chef['nom_complet'],
            'courriel': chef['courriel']
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/edit_chef_projet/<int:id>', methods=['POST'])
@login_required
@role_required('ADMINISTRATEUR')
def edit_chef_projet_route(id):
    """Modifier un chef de projet"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        nom_complet = request.form['nom_complet']
        courriel = request.form['courriel']
        nouveau_mdp = request.form.get('mot_de_passe')
        
        # Vérifier si l'email existe déjà pour un autre utilisateur
        cursor.execute("SELECT id FROM Utilisateur WHERE courriel = %s AND id != %s", (courriel, id))
        if cursor.fetchone():
            flash('❌ Cet email est déjà utilisé par un autre utilisateur', 'error')
            return redirect(url_for('dashboard_admin'))
        
        if nouveau_mdp:
            cursor.execute("""
                UPDATE Utilisateur 
                SET nom_complet = %s, courriel = %s, mot_de_passe_hash = %s 
                WHERE id = %s
            """, (nom_complet, courriel, generate_password_hash(nouveau_mdp), id))
        else:
            cursor.execute("""
                UPDATE Utilisateur 
                SET nom_complet = %s, courriel = %s 
                WHERE id = %s
            """, (nom_complet, courriel, id))
        
        # Journal d'audit
        cursor.execute("""
            INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
            VALUES (%s, 'MODIFICATION_CHEF_PROJET', %s)
        """, (session['user_id'], id))
        
        conn.commit()
        flash('✅ Chef de projet modifié avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'❌ Erreur lors de la modification: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_admin'))

@app.route('/edit_projet/<int:id>', methods=['POST'])
@login_required
@role_required('ADMINISTRATEUR')
def edit_projet(id):
    """Modifier un projet"""
    try:
        nom_projet = request.form['nom_projet']
        chef_projet_id = request.form.get('chef_projet_id')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if chef_projet_id:
            cursor.execute("""
                UPDATE Projet 
                SET nom = %s, id_chef_projet = %s 
                WHERE id = %s
            """, (nom_projet, chef_projet_id, id))
        else:
            cursor.execute("""
                UPDATE Projet 
                SET nom = %s 
                WHERE id = %s
            """, (nom_projet, id))
        
        # Journal d'audit
        cursor.execute("""
            INSERT INTO JournalAudit (id_utilisateur, action, id_entite)
            VALUES (%s, 'MODIFICATION_PROJET', %s)
        """, (session['user_id'], id))
        
        conn.commit()
        flash('✅ Projet modifié avec succès!', 'success')
        
    except Exception as e:
        conn.rollback()
        flash(f'❌ Erreur lors de la modification du projet: {e}', 'error')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('dashboard_admin'))
@app.route('/logout')
def logout():
    session.clear()
    flash('Vous avez été déconnecté avec succès', 'info')
    return redirect(url_for('home'))

if __name__ == '__main__':
    print("🚀 Lancement de l'application Impact Tracker...")
    print("📍 Accédez à: http://localhost:5000")
    print("👤 Comptes de test:")
    print("   - Admin: admin@impact.com / admin123")
    print("   - Chef Projet: chef.education@impact.com / chef123") 
    print("   - Donateur: donateur1@impact.com / don123")
    app.run(debug=True)