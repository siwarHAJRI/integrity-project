# data/database.py - VERSION COMPLÈTE CORRIGÉE
import sqlite3
import os
import hashlib
import secrets
import pyotp
from typing import List, Dict, Optional
from datetime import datetime

class Database:
    """Repository unifié pour les documents ET les utilisateurs"""
    
    def __init__(self, db_path: str = 'data/documents.db'):
        self.db_path = db_path
        self._ensure_data_directory()
        print(f"📁 Chemin base de données: {os.path.abspath(self.db_path)}")
        self._init_db()

    def _ensure_data_directory(self):
        """Crée le dossier data avec les bonnes permissions"""
        data_dir = os.path.dirname(self.db_path)
        try:
            os.makedirs(data_dir, exist_ok=True)
            os.chmod(data_dir, 0o755)
            print(f"✅ Dossier data créé/configuré: {data_dir}")
        except Exception as e:
            print(f"❌ Erreur configuration dossier data: {e}")
            raise

    def _init_db(self):
        """Initialise la base de données avec stockage BLOB"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Table des utilisateurs
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    mfa_secret TEXT NOT NULL,
                    is_mfa_enabled BOOLEAN DEFAULT FALSE,
                    is_active BOOLEAN DEFAULT TRUE,
                    failed_login_attempts INTEGER DEFAULT 0,
                    last_login TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Table des documents AVEC CHAMP FICHIER BLOB
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    file_size INTEGER,
                    file_content BLOB NOT NULL,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    description TEXT,
                    user_id INTEGER NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')
            
            # Table d'audit
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    action TEXT NOT NULL,
                    description TEXT,
                    ip_address TEXT,
                    user_agent TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')
            
            # Index pour les performances
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_file_hash ON documents(file_hash)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_username ON users(username)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_id ON documents(user_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp)')
            
            conn.commit()
            conn.close()
            print("✅ Base de données initialisée avec succès (avec stockage BLOB)")
            
        except Exception as e:
            print(f"❌ Erreur initialisation base de données: {e}")
            raise

    # ==================== GESTION DES UTILISATEURS ====================

    def create_user(self, username: str, email: str, password: str) -> tuple:
        """Crée un nouvel utilisateur avec hash du mot de passe"""
        try:
            # Vérifier si l'utilisateur existe déjà
            if self.get_user_by_username(username):
                return False, "Nom d'utilisateur déjà utilisé", None
            
            # Vérifier si l'email existe déjà
            if self.get_user_by_email(email):
                return False, "Email déjà utilisé", None
            
            # Hacher le mot de passe avec salt
            salt = secrets.token_bytes(32)
            password_hash = self._hash_password(password, salt)
            
            # Générer un secret MFA
            mfa_secret = pyotp.random_base32()
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO users (username, email, password_hash, salt, mfa_secret)
                VALUES (?, ?, ?, ?, ?)
            ''', (username, email, password_hash, salt.hex(), mfa_secret))
            
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            print(f"✅ Utilisateur créé en BD: {username} (ID: {user_id})")
            return True, "Utilisateur créé avec succès", mfa_secret
            
        except sqlite3.IntegrityError as e:
            return False, f"Erreur d'intégrité: {str(e)}", None
        except Exception as e:
            return False, f"Erreur création utilisateur: {str(e)}", None

    def _hash_password(self, password: str, salt: bytes) -> str:
        """Hash un mot de passe avec PBKDF2"""
        return hashlib.pbkdf2_hmac(
            'sha256', 
            password.encode('utf-8'), 
            salt, 
            100000
        ).hex()

    def verify_password(self, password: str, password_hash: str, salt_hex: str) -> bool:
        """Vérifie un mot de passe contre son hash"""
        try:
            salt = bytes.fromhex(salt_hex)
            test_hash = self._hash_password(password, salt)
            return secrets.compare_digest(test_hash, password_hash)
        except:
            return False

    def verify_user_credentials(self, username: str, password: str, ip_address: str = None) -> dict:
        """Vérifie les identifiants de l'utilisateur et retourne un dict avec le résultat"""
        user = self.get_user_by_username(username)
        
        if not user:
            print(f"❌ Authentification échouée: utilisateur {username} non trouvé")
            return {'success': False, 'message': 'Utilisateur non trouvé'}
        
        # Vérifier si le compte est actif
        if not user.get('is_active', True):
            print(f"❌ Authentification échouée: compte {username} désactivé")
            return {'success': False, 'message': 'Compte désactivé'}
        
        # Vérifier le mot de passe
        if self.verify_password(password, user['password_hash'], user['salt']):
            # Réinitialiser les tentatives échouées
            self._reset_failed_login_attempts(user['id'])
            
            # Mettre à jour la dernière connexion
            self._update_last_login(user['id'])
            
            # Ajouter un log d'audit
            self.add_audit_log(user['id'], 'LOGIN_SUCCESS', f'Connexion réussie depuis {ip_address}', ip_address)
            
            print(f"✅ Authentification réussie: {username}")
            return {
                'success': True, 
                'message': 'Authentification réussie',
                'user_id': user['id'],
                'username': user['username'],
                'mfa_enabled': user.get('is_mfa_enabled', False)
            }
        else:
            # Incrémenter les tentatives échouées
            self._increment_failed_login_attempts(user['id'])
            
            # Ajouter un log d'audit
            self.add_audit_log(user['id'], 'LOGIN_FAILED', f'Tentative de connexion échouée depuis {ip_address}', ip_address)
            
            # Désactiver le compte après 5 tentatives échouées
            failed_attempts = user.get('failed_login_attempts', 0) + 1
            if failed_attempts >= 5:
                self._deactivate_user(user['id'])
                print(f"🚫 Compte {username} désactivé après 5 tentatives échouées")
                return {'success': False, 'message': 'Compte désactivé après trop de tentatives'}
            
            print(f"❌ Authentification échouée: {username}")
            return {'success': False, 'message': 'Mot de passe incorrect'}

    def get_user_by_username(self, username: str) -> Optional[Dict]:
        """Récupère un utilisateur par son nom d'utilisateur"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, username, email, password_hash, salt, mfa_secret, is_mfa_enabled, 
                       is_active, failed_login_attempts, last_login, created_at
                FROM users WHERE username = ?
            ''', (username,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'username': row[1],
                    'email': row[2],
                    'password_hash': row[3],
                    'salt': row[4],
                    'mfa_secret': row[5],
                    'is_mfa_enabled': bool(row[6]),
                    'is_active': bool(row[7]),
                    'failed_login_attempts': row[8],
                    'last_login': row[9],
                    'created_at': row[10]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération utilisateur {username}: {e}")
            return None

    def get_user_by_email(self, email: str) -> Optional[Dict]:
        """Récupère un utilisateur par son email"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, username, email, password_hash, salt, mfa_secret, is_mfa_enabled, 
                       is_active, failed_login_attempts, last_login, created_at
                FROM users WHERE email = ?
            ''', (email,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'username': row[1],
                    'email': row[2],
                    'password_hash': row[3],
                    'salt': row[4],
                    'mfa_secret': row[5],
                    'is_mfa_enabled': bool(row[6]),
                    'is_active': bool(row[7]),
                    'failed_login_attempts': row[8],
                    'last_login': row[9],
                    'created_at': row[10]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération utilisateur par email {email}: {e}")
            return None

    def get_user_by_id(self, user_id: int) -> Optional[Dict]:
        """Récupère un utilisateur par son ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, username, email, password_hash, salt, mfa_secret, is_mfa_enabled, 
                       is_active, failed_login_attempts, last_login, created_at
                FROM users WHERE id = ?
            ''', (user_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'username': row[1],
                    'email': row[2],
                    'password_hash': row[3],
                    'salt': row[4],
                    'mfa_secret': row[5],
                    'is_mfa_enabled': bool(row[6]),
                    'is_active': bool(row[7]),
                    'failed_login_attempts': row[8],
                    'last_login': row[9],
                    'created_at': row[10]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération utilisateur ID {user_id}: {e}")
            return None

    def _reset_failed_login_attempts(self, user_id: int):
        """Réinitialise le compteur de tentatives échouées"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET failed_login_attempts = 0 WHERE id = ?', (user_id,))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"❌ Erreur réinitialisation tentatives échouées: {e}")

    def _increment_failed_login_attempts(self, user_id: int):
        """Incrémente le compteur de tentatives échouées"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET failed_login_attempts = failed_login_attempts + 1 WHERE id = ?', (user_id,))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"❌ Erreur incrémentation tentatives échouées: {e}")

    def _deactivate_user(self, user_id: int):
        """Désactive un utilisateur"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET is_active = FALSE WHERE id = ?', (user_id,))
            conn.commit()
            conn.close()
            print(f"🚫 Utilisateur {user_id} désactivé")
        except Exception as e:
            print(f"❌ Erreur désactivation utilisateur: {e}")

    def _update_last_login(self, user_id: int):
        """Met à jour la date de dernière connexion"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?', (user_id,))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"❌ Erreur mise à jour dernière connexion: {e}")

    def enable_user_mfa(self, username: str) -> bool:
        """Active le MFA pour un utilisateur"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('UPDATE users SET is_mfa_enabled = TRUE WHERE username = ?', (username,))
            
            conn.commit()
            conn.close()
            
            # Ajouter un log d'audit
            user = self.get_user_by_username(username)
            if user:
                self.add_audit_log(user['id'], 'MFA_ENABLED', 'Authentification à deux facteurs activée')
            
            print(f"✅ MFA activé pour: {username}")
            return True
            
        except Exception as e:
            print(f"❌ Erreur activation MFA pour {username}: {e}")
            return False

    def get_all_users(self) -> List[Dict]:
        """Récupère tous les utilisateurs (pour admin)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, username, email, is_mfa_enabled, is_active, created_at
                FROM users ORDER BY created_at DESC
            ''')
            
            rows = cursor.fetchall()
            conn.close()
            
            users = [{
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'is_mfa_enabled': bool(row[3]),
                'is_active': bool(row[4]),
                'created_at': row[5]
            } for row in rows]
            
            return users
            
        except Exception as e:
            print(f"❌ Erreur récupération utilisateurs: {e}")
            return []

    # ==================== GESTION DES DOCUMENTS ====================

    def add_document(self, filename: str, file_hash: str, file_size: int, file_content: bytes, description: str = "", user_id: int = None) -> int:
        """Ajoute un document à la base de données AVEC le contenu BLOB"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO documents (filename, file_hash, file_size, file_content, description, user_id)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (filename, file_hash, file_size, file_content, description, user_id))
            
            document_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            # Ajouter un log d'audit
            if user_id:
                self.add_audit_log(user_id, 'DOCUMENT_UPLOAD', f'Document uploadé: {filename}')
            
            print(f"✅ Document ajouté en BLOB: {filename} (ID: {document_id}, User: {user_id}, Taille: {file_size} octets)")
            return document_id
            
        except Exception as e:
            print(f"❌ Erreur ajout document BLOB: {e}")
            raise

    def get_document(self, document_id: int) -> Optional[Dict]:
        """Récupère un document par son ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, filename, file_hash, file_size, upload_date, description, user_id
                FROM documents WHERE id = ?
            ''', (document_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'filename': row[1],
                    'file_hash': row[2],
                    'file_size': row[3],
                    'upload_date': row[4],
                    'description': row[5],
                    'user_id': row[6]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération document {document_id}: {e}")
            return None

    def get_document_content(self, document_id: int) -> Optional[bytes]:
        """Récupère le contenu BLOB d'un document"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT file_content FROM documents WHERE id = ?', (document_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row and row[0]:
                print(f"✅ Contenu BLOB récupéré pour document {document_id}")
                return row[0]
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération contenu BLOB {document_id}: {e}")
            return None

    def get_document_by_hash(self, file_hash: str) -> Optional[Dict]:
        """Récupère un document par son hash"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, filename, file_hash, file_size, upload_date, description, user_id
                FROM documents WHERE file_hash = ?
            ''', (file_hash,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row[0],
                    'filename': row[1],
                    'file_hash': row[2],
                    'file_size': row[3],
                    'upload_date': row[4],
                    'description': row[5],
                    'user_id': row[6]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération par hash {file_hash[:16]}...: {e}")
            return None

    def get_all_documents(self, user_id: int = None) -> List[Dict]:
        """Récupère tous les documents (optionnellement filtrés par utilisateur)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if user_id:
                cursor.execute('''
                    SELECT id, filename, file_hash, file_size, upload_date, description, user_id
                    FROM documents WHERE user_id = ? ORDER BY upload_date DESC
                ''', (user_id,))
            else:
                cursor.execute('''
                    SELECT id, filename, file_hash, file_size, upload_date, description, user_id
                    FROM documents ORDER BY upload_date DESC
                ''')
            
            rows = cursor.fetchall()
            conn.close()
            
            documents = [{
                'id': row[0],
                'filename': row[1],
                'file_hash': row[2],
                'file_size': row[3],
                'upload_date': row[4],
                'description': row[5],
                'user_id': row[6]
            } for row in rows]
            
            print(f"✅ {len(documents)} documents récupérés de la base")
            return documents
            
        except Exception as e:
            print(f"❌ Erreur récupération documents: {e}")
            return []

    def document_exists(self, file_hash: str) -> bool:
        """Vérifie si un document existe déjà par son hash"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT id FROM documents WHERE file_hash = ?', (file_hash,))
            exists = cursor.fetchone() is not None
            conn.close()
            
            return exists
            
        except Exception as e:
            print(f"❌ Erreur vérification existence: {e}")
            return False

    def add_audit_log(self, user_id: int, action: str, description: str = "", ip_address: str = None):
        """Ajoute une entrée dans les logs d'audit"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO audit_log (user_id, action, description, ip_address)
                VALUES (?, ?, ?, ?)
            ''', (user_id, action, description, ip_address))
            
            conn.commit()
            conn.close()
            
            print(f"✅ Log audit ajouté: {action} pour user {user_id}")
            
        except Exception as e:
            print(f"❌ Erreur ajout log audit: {e}")

    def get_audit_logs(self, limit: int = 100) -> List[Dict]:
        """Récupère les logs d'audit"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT al.id, u.username, al.action, al.description, al.ip_address, al.timestamp
                FROM audit_log al
                LEFT JOIN users u ON al.user_id = u.id
                ORDER BY al.timestamp DESC
                LIMIT ?
            ''', (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            logs = [{
                'id': row[0],
                'username': row[1],
                'action': row[2],
                'description': row[3],
                'ip_address': row[4],
                'timestamp': row[5]
            } for row in rows]
            
            return logs
            
        except Exception as e:
            print(f"❌ Erreur récupération logs audit: {e}")
            return []

    def get_database_stats(self) -> Dict:
        """Retourne les statistiques de la base de données"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Compter les documents
            cursor.execute('SELECT COUNT(*) FROM documents')
            total_documents = cursor.fetchone()[0]
            
            # Compter les utilisateurs
            cursor.execute('SELECT COUNT(*) FROM users')
            total_users = cursor.fetchone()[0]
            
            # Taille totale des documents
            cursor.execute('SELECT SUM(file_size) FROM documents')
            total_size = cursor.fetchone()[0] or 0
            
            # Dernier document
            cursor.execute('SELECT MAX(upload_date) FROM documents')
            last_upload = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                'total_documents': total_documents,
                'total_users': total_users,
                'total_size_bytes': total_size,
                'last_upload': last_upload,
                'database_file': os.path.abspath(self.db_path),
                'database_size': os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            }
            
        except Exception as e:
            print(f"❌ Erreur statistiques base: {e}")
            return {}
