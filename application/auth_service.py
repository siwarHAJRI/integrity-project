# application/auth_service.py - VERSION AMÉLIORÉE
import pyotp
import qrcode
import base64
from io import BytesIO
from flask_login import UserMixin
import time

class AuthService:
    def __init__(self, db_repository=None):
        from data.database import Database
        self.db = db_repository or Database()
        print("✅ AuthService initialisé (avec base de données)")
    
    def create_user(self, username, email, password):
        """Crée un nouvel utilisateur dans la base de données"""
        success, message, mfa_secret = self.db.create_user(username, email, password)
        if success:
            print(f"✅ Utilisateur créé en BD: {username}")
            return success, message, mfa_secret
        else:
            print(f"❌ Erreur création utilisateur: {message}")
            return success, message, None
    
    def verify_user(self, username, password, ip_address=None):
        """Vérifie les identifiants de l'utilisateur dans la BD"""
        return self.db.verify_user_credentials(username, password, ip_address)
    
    def verify_mfa(self, username, token):
        """Vérifie le code MFA avec tolérance de temps"""
        user = self.db.get_user_by_username(username)
        if not user:
            print(f"❌ MFA: Utilisateur {username} non trouvé")
            return False
            
        mfa_secret = user.get('mfa_secret')
        if not mfa_secret:
            print(f"❌ MFA: Aucun secret MFA trouvé pour {username}")
            return False
        
        # Vérifier que le token n'est pas vide
        if not token or len(token) != 6 or not token.isdigit():
            print(f"❌ MFA: Token invalide (doit avoir 6 chiffres): '{token}'")
            return False
            
        totp = pyotp.TOTP(mfa_secret)
        
        # Vérifier le code avec une fenêtre de tolérance
        current_time = int(time.time())
        result = totp.verify(token, valid_window=1)  # Accepte le code précédent et suivant
        
        print(f"🔐 Vérification MFA {username}:")
        print(f"   Token fourni: {token}")
        print(f"   Secret MFA: {mfa_secret}")
        print(f"   Code actuel: {totp.now()}")
        print(f"   Temps restant: {30 - (current_time % 30)}s")
        print(f"   Résultat: {'✅ SUCCÈS' if result else '❌ ÉCHEC'}")
        
        return result
    
    def enable_mfa(self, username):
        """Active le MFA pour un utilisateur dans la BD"""
        return self.db.enable_user_mfa(username)
    
    def get_user_by_username(self, username):
        """Récupère un utilisateur par son nom depuis la BD"""
        return self.db.get_user_by_username(username)
    
    def get_user_by_id(self, user_id):
        """Récupère un utilisateur par son ID depuis la BD"""
        return self.db.get_user_by_id(user_id)
    
    def get_user_by_email(self, email):
        """Récupère un utilisateur par son email depuis la BD"""
        return self.db.get_user_by_email(email)
    
    def generate_qr_code(self, username, issuer_name="Document Integrity System"):
        """Génère un QR code pour l'authentification MFA"""
        user = self.get_user_by_username(username)
        if not user:
            print(f"❌ Génération QR: Utilisateur {username} non trouvé")
            return None
            
        mfa_secret = user.get('mfa_secret')
        if not mfa_secret:
            print(f"❌ Génération QR: Aucun secret MFA pour {username}")
            return None
            
        totp = pyotp.TOTP(mfa_secret)
        provisioning_uri = totp.provisioning_uri(
            name=username,
            issuer_name=issuer_name
        )
        
        print(f"🔐 URI MFA pour {username}: {provisioning_uri}")
        
        # Générer le QR code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(provisioning_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        
        print(f"✅ QR code généré pour: {username}")
        return f"data:image/png;base64,{img_str}"
    
    def get_current_mfa_code(self, username):
        """Récupère le code MFA actuel (pour debug)"""
        user = self.get_user_by_username(username)
        if not user:
            return None
            
        mfa_secret = user.get('mfa_secret')
        if not mfa_secret:
            return None
            
        totp = pyotp.TOTP(mfa_secret)
        return totp.now()
    
    def verify_mfa_for_login(self, username, token):
        """Vérifie le code MFA pour la connexion (utilisateur avec MFA activé)"""
        user = self.get_user_by_username(username)
        if not user:
            return False
            
        if not user.get('is_mfa_enabled'):
            print(f"❌ MFA login: MFA non activé pour {username}")
            return False
            
        return self.verify_mfa(username, token)
    
    def get_all_users(self):
        """Récupère tous les utilisateurs (pour admin)"""
        return self.db.get_all_users()

    def is_mfa_enabled(self, username):
        """Vérifie si le MFA est activé pour un utilisateur"""
        user = self.get_user_by_username(username)
        return user and user.get('is_mfa_enabled', False)
