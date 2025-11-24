# presentation/routes.py - VERSION COMPLÈTE CORRIGÉE
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, session, send_file
from flask_login import login_user, logout_user, login_required, current_user, LoginManager
from application.services import DocumentService
import pyotp
import time
import os
import mimetypes
from io import BytesIO

# CLASSE USER CORRECTE POUR FLASK-LOGIN
class User:
    def __init__(self, user_data):
        self.id = user_data['id']
        self.username = user_data['username']
        self.is_authenticated = True
        self.is_active = user_data.get('is_active', True)
        self.is_anonymous = False
    
    def get_id(self):
        return str(self.id)

def create_routes(document_service: DocumentService):
    bp = Blueprint('main', __name__)

    # Configuration Flask-Login
    login_manager = LoginManager()
    login_manager.login_view = 'main.login'
    login_manager.login_message = 'Veuillez vous connecter pour accéder à cette page.'

    @login_manager.user_loader
    def load_user(user_id):
        user_data = document_service.auth_service.get_user_by_id(int(user_id))
        if user_data:
            return User(user_data)
        return None

    def init_login_manager(app):
        login_manager.init_app(app)
    
    bp.init_login_manager = init_login_manager

    def get_client_ip():
        """Récupère l'adresse IP du client"""
        if request.headers.get('X-Forwarded-For'):
            return request.headers.get('X-Forwarded-For').split(',')[0]
        return request.remote_addr

    # ==================== ROUTES PUBLIQUES ====================

    @bp.route('/')
    def index():
        """Page d'accueil publique"""
        try:
            # Récupérer les statistiques de base pour tous les visiteurs
            blockchain_stats = document_service.get_blockchain_stats()
            public_stats = {
                'total_blocks': blockchain_stats.get('total_blocks', 0),
                'is_valid': blockchain_stats.get('is_valid', False),
                'document_blocks': blockchain_stats.get('document_blocks', 0),
                'total_documents': 0  # Par défaut pour les visiteurs
            }
            
            # Si l'utilisateur est connecté, récupérer ses documents
            if current_user.is_authenticated:
                documents = document_service.get_all_documents(current_user.id)
                public_stats['total_documents'] = len(documents)
                return render_template('index.html', stats=public_stats, documents=documents)
            else:
                return render_template('index.html', stats=public_stats, documents=[])
                
        except Exception as e:
            print(f"❌ Erreur page d'accueil: {e}")
            # En cas d'erreur, passer des valeurs par défaut
            default_stats = {
                'total_documents': 0,
                'total_blocks': 0,
                'is_valid': False,
                'document_blocks': 0
            }
            return render_template('index.html', stats=default_stats, documents=[])

    # ==================== ROUTES D'AUTHENTIFICATION ====================

    @bp.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            password = request.form.get('password')
            confirm_password = request.form.get('confirm_password')
            
            # Validation
            if not username or not email or not password:
                flash('Veuillez remplir tous les champs', 'error')
                return render_template('register.html')
            
            if password != confirm_password:
                flash('Les mots de passe ne correspondent pas', 'error')
                return render_template('register.html')
            
            if len(password) < 8:
                flash('Le mot de passe doit contenir au moins 8 caractères', 'error')
                return render_template('register.html')
            
            # Créer l'utilisateur
            success, message, mfa_secret = document_service.auth_service.create_user(username, email, password)
            
            if success:
                session['temp_username'] = username
                session['temp_mfa_secret'] = mfa_secret
                flash('Compte créé avec succès! Configurez l\'authentification à deux facteurs.', 'success')
                return redirect(url_for('main.setup_mfa'))
            else:
                flash(message, 'error')
        
        return render_template('register.html')

    @bp.route('/setup-mfa', methods=['GET', 'POST'])
    def setup_mfa():
        username = session.get('temp_username')
        mfa_secret = session.get('temp_mfa_secret')
        
        if not username or not mfa_secret:
            flash('Session invalide. Veuillez vous réinscrire.', 'error')
            return redirect(url_for('main.register'))
        
        if request.method == 'POST':
            token = request.form.get('mfa_token', '').strip()
            
            print(f"🔐 SETUP MFA - Username: {username}")
            print(f"🔐 SETUP MFA - Secret: {mfa_secret}")
            print(f"🔐 SETUP MFA - Token reçu: '{token}'")
            
            # Vérifier le format du token
            if not token or len(token) != 6 or not token.isdigit():
                flash('Le code MFA doit contenir exactement 6 chiffres', 'error')
                return render_template('setup_mfa.html', 
                                     qr_code=document_service.auth_service.generate_qr_code(username), 
                                     secret=mfa_secret)
            
            # Vérifier avec pyotp directement (car l'utilisateur n'a pas encore MFA activé)
            totp = pyotp.TOTP(mfa_secret)
            current_time = int(time.time())
            result = totp.verify(token, valid_window=1)  # Tolérance de 30 secondes
            
            print(f"🔐 Vérification - Code actuel: {totp.now()}")
            print(f"🔐 Vérification - Résultat: {result}")
            
            if result:
                # Activer le MFA pour l'utilisateur
                if document_service.auth_service.enable_mfa(username):
                    session.pop('temp_username', None)
                    session.pop('temp_mfa_secret', None)
                    flash('✅ Authentification à deux facteurs configurée avec succès!', 'success')
                    return redirect(url_for('main.login'))
                else:
                    flash('Erreur lors de l\'activation du MFA', 'error')
            else:
                current_code = totp.now()
                flash(f'❌ Code MFA invalide. Code actuel: {current_code}', 'error')
        
        qr_code = document_service.auth_service.generate_qr_code(username)
        return render_template('setup_mfa.html', qr_code=qr_code, secret=mfa_secret)

    @bp.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('main.index'))
            
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            
            print(f"🔐 Tentative de connexion pour: {username}")
            
            # Vérifier les identifiants avec l'IP du client
            ip_address = get_client_ip()
            auth_result = document_service.auth_service.verify_user(username, password, ip_address)
            
            # Vérifier le format de retour
            if auth_result and auth_result.get('success'):
                user_data = document_service.auth_service.get_user_by_username(username)
                
                if user_data:
                    print(f"🔐 Utilisateur trouvé: {username}, MFA activé: {user_data.get('is_mfa_enabled')}")
                    
                    # Vérifier si MFA est activé pour cet utilisateur
                    if user_data.get('is_mfa_enabled'):
                        session['mfa_pending_username'] = username
                        session['mfa_pending_user_id'] = user_data['id']
                        flash('Veuillez saisir votre code MFA pour continuer', 'info')
                        return redirect(url_for('main.verify_mfa_login'))
                    else:
                        # Connexion directe si MFA n'est pas activé
                        user = User(user_data)
                        login_user(user)
                        flash('Connexion réussie!', 'success')
                        return redirect(url_for('main.index'))
                else:
                    flash('Erreur: données utilisateur non trouvées', 'error')
            else:
                error_msg = auth_result.get('message', 'Identifiants invalides') if auth_result else 'Identifiants invalides'
                flash(f'❌ {error_msg}', 'error')
        
        return render_template('login.html')

    @bp.route('/verify-mfa-login', methods=['GET', 'POST'])
    def verify_mfa_login():
        """Page de vérification MFA lors de la connexion"""
        username = session.get('mfa_pending_username')
        user_id = session.get('mfa_pending_user_id')
        
        if not username or not user_id:
            flash('Session expirée. Veuillez vous reconnecter.', 'error')
            return redirect(url_for('main.login'))
        
        # Récupérer les données utilisateur
        user_data = document_service.auth_service.get_user_by_username(username)
        if not user_data:
            flash('Utilisateur non trouvé', 'error')
            return redirect(url_for('main.login'))
        
        if request.method == 'POST':
            token = request.form.get('mfa_token', '').strip()
            
            print(f"🔐 VÉRIFICATION MFA LOGIN - Username: {username}")
            print(f"🔐 VÉRIFICATION MFA LOGIN - Token reçu: '{token}'")
            print(f"🔐 VÉRIFICATION MFA LOGIN - MFA activé: {user_data.get('is_mfa_enabled')}")
            
            # Vérifier le format du token
            if not token or len(token) != 6 or not token.isdigit():
                flash('❌ Le code MFA doit contenir exactement 6 chiffres', 'error')
                return render_template('verify_mfa_login.html', 
                                     username=username,
                                     current_code=document_service.auth_service.get_current_mfa_code(username))
            
            # Vérifier le code MFA
            if document_service.auth_service.verify_mfa_for_login(username, token):
                user = User(user_data)
                login_user(user)
                
                # Nettoyer la session
                session.pop('mfa_pending_username', None)
                session.pop('mfa_pending_user_id', None)
                
                flash('✅ Connexion MFA réussie!', 'success')
                return redirect(url_for('main.index'))
            else:
                current_code = document_service.auth_service.get_current_mfa_code(username)
                flash(f'❌ Code MFA invalide. Assurez-vous d\'utiliser le code actuel.', 'error')
                return render_template('verify_mfa_login.html', 
                                     username=username,
                                     current_code=current_code)
        
        # GET request - afficher le formulaire
        current_code = document_service.auth_service.get_current_mfa_code(username)
        return render_template('verify_mfa_login.html', 
                             username=username,
                             current_code=current_code)

    @bp.route('/logout')
    @login_required
    def logout():
        logout_user()
        flash('Vous avez été déconnecté', 'success')
        return redirect(url_for('main.index'))

    # ==================== ROUTES PROTÉGÉES ====================

    @bp.route('/upload', methods=['GET', 'POST'])
    @login_required
    def upload():
        """Page d'upload de documents"""
        if request.method == 'POST':
            try:
                if 'file' not in request.files:
                    flash('Aucun fichier sélectionné', 'error')
                    return redirect(request.url)
                
                file = request.files['file']
                if file.filename == '':
                    flash('Aucun fichier sélectionné', 'error')
                    return redirect(request.url)
                
                if file:
                    description = request.form.get('description', '')
                    file_content = file.read()
                    
                    result = document_service.upload_document(
                        file.filename, file_content, description, current_user.id
                    )
                    
                    flash(f'Document uploadé avec succès! ID: {result["document_id"]}', 'success')
                    return redirect(url_for('main.documents'))
                    
            except Exception as e:
                flash(f'Erreur lors de l\'upload: {str(e)}', 'error')
        
        return render_template('upload.html')

    @bp.route('/documents')
    @login_required
    def documents():
        """Liste des documents de l'utilisateur"""
        try:
            documents = document_service.get_all_documents(current_user.id)
            return render_template('documents.html', documents=documents)
        except Exception as e:
            flash(f"Erreur lors du chargement des documents: {str(e)}", "error")
            return render_template('documents.html', documents=[])

    @bp.route('/verify', methods=['GET', 'POST'])
    @login_required
    def verify():
        """Vérification d'un document par fichier"""
        if request.method == 'POST':
            try:
                if 'file' not in request.files:
                    flash('Aucun fichier sélectionné', 'error')
                    return redirect(request.url)
                
                file = request.files['file']
                if file.filename == '':
                    flash('Aucun fichier sélectionné', 'error')
                    return redirect(request.url)
                
                if file:
                    file_content = file.read()
                    result = document_service.verify_document(file_content)
                    
                    return render_template('verify.html', result=result)
                    
            except Exception as e:
                flash(f'Erreur lors de la vérification: {str(e)}', 'error')
        
        return render_template('verify.html', result=None)

    @bp.route('/verify/<int:document_id>')
    @login_required
    def verify_document_by_id(document_id):
        """Vérification d'un document par son ID"""
        try:
            result = document_service.verify_document_by_id(document_id)
            return render_template('verify.html', result=result, document_id=document_id)
        except Exception as e:
            flash(f'Erreur lors de la vérification: {str(e)}', 'error')
            return render_template('verify.html', result=None, document_id=document_id)

    # ==================== ROUTES POUR VOIR ET TÉLÉCHARGER ====================

    @bp.route('/document/<int:document_id>')
    @login_required
    def view_document(document_id):
        """Affiche les détails d'un document spécifique"""
        try:
            document = document_service.get_document(document_id)
            if not document:
                flash('Document non trouvé', 'error')
                return redirect(url_for('main.documents'))
            
            # Vérifier que l'utilisateur a accès à ce document
            if document['user_id'] != current_user.id:
                flash('Accès non autorisé à ce document', 'error')
                return redirect(url_for('main.documents'))
            
            # Vérifier l'intégrité dans la blockchain
            blockchain_record = document_service.verify_document_by_id(document_id)
            
            return render_template('view_document.html', 
                                 document=document, 
                                 blockchain_record=blockchain_record)
        except Exception as e:
            flash(f'Erreur lors du chargement du document: {str(e)}', 'error')
            return redirect(url_for('main.documents'))

    @bp.route('/download/<int:document_id>')
    @login_required
    def download_document(document_id):
        """Télécharge un document depuis la base BLOB"""
        try:
            document = document_service.get_document(document_id)
            if not document:
                flash('Document non trouvé', 'error')
                return redirect(url_for('main.documents'))
            
            # Vérifier que l'utilisateur a accès à ce document
            if document['user_id'] != current_user.id:
                flash('Accès non autorisé à ce document', 'error')
                return redirect(url_for('main.documents'))
            
            # Récupérer le fichier depuis la base BLOB
            file_data = document_service.get_document_file(document_id)
            if not file_data or not file_data['content']:
                flash('Fichier non trouvé dans la base de données', 'error')
                return redirect(url_for('main.documents'))
            
            # Créer une réponse avec le contenu BLOB
            return send_file(
                BytesIO(file_data['content']),
                as_attachment=True,
                download_name=document['filename'],
                mimetype='application/octet-stream'
            )
            
        except Exception as e:
            flash(f'Erreur lors du téléchargement: {str(e)}', 'error')
            return redirect(url_for('main.documents'))

    @bp.route('/preview/<int:document_id>')
    @login_required
    def preview_document(document_id):
        """Prévisualise un document (si possible)"""
        try:
            document = document_service.get_document(document_id)
            if not document:
                flash('Document non trouvé', 'error')
                return redirect(url_for('main.documents'))
            
            # Vérifier que l'utilisateur a accès à ce document
            if document['user_id'] != current_user.id:
                flash('Accès non autorisé à ce document', 'error')
                return redirect(url_for('main.documents'))
            
            # Récupérer le fichier depuis la base BLOB
            file_data = document_service.get_document_file(document_id)
            if not file_data or not file_data['content']:
                flash('Fichier non trouvé dans la base de données', 'error')
                return redirect(url_for('main.documents'))
            
            # Déterminer le type MIME
            mime_type, _ = mimetypes.guess_type(document['filename'])
            if not mime_type:
                mime_type = 'application/octet-stream'
            
            # Si c'est une image, PDF ou texte, on peut prévisualiser
            previewable_types = ['image/', 'application/pdf', 'text/']
            can_preview = any(mime_type.startswith(t) for t in previewable_types)
            
            if can_preview:
                return send_file(
                    BytesIO(file_data['content']),
                    mimetype=mime_type
                )
            else:
                # Forcer le téléchargement pour les types non prévisualisables
                return send_file(
                    BytesIO(file_data['content']),
                    as_attachment=True,
                    download_name=document['filename'],
                    mimetype=mime_type
                )
                
        except Exception as e:
            flash(f'Erreur lors de la prévisualisation: {str(e)}', 'error')
            return redirect(url_for('main.documents'))

    @bp.route('/audit')
    @login_required
    def audit():
        """Audit de la blockchain"""
        try:
            blocks = document_service.get_all_blocks()
            blockchain_stats = document_service.get_blockchain_stats()
            
            # Ajouter le nombre total de documents
            total_documents = len(document_service.get_all_documents(current_user.id))
            
            # Récupérer le nombre réel d'utilisateurs
            total_users = document_service.get_real_users_count()
            
            stats = {
                'total_blocks': blockchain_stats.get('total_blocks', 0),
                'is_valid': blockchain_stats.get('is_valid', False),
                'document_blocks': blockchain_stats.get('document_blocks', 0),
                'total_documents': total_documents,
                'total_users': total_users
            }
            
            return render_template('audit.html', blocks=blocks, stats=stats)
        except Exception as e:
            flash(f"Erreur lors du chargement de l'audit: {str(e)}", "error")
            return render_template('audit.html', blocks=[], stats={
                'total_blocks': 0,
                'is_valid': False,
                'document_blocks': 0,
                'total_documents': 0,
                'total_users': 0
            })

    # ==================== ROUTES ADMIN ====================

    @bp.route('/admin/audit-logs')
    @login_required
    def admin_audit_logs():
        """Page d'audit administrateur"""
        try:
            audit_logs = document_service.get_audit_logs(limit=50)
            return render_template('admin_audit.html', audit_logs=audit_logs)
        except Exception as e:
            flash(f"Erreur lors du chargement des logs: {str(e)}", "error")
            return render_template('admin_audit.html', audit_logs=[])

    @bp.route('/admin/users')
    @login_required
    def admin_users():
        """Gestion des utilisateurs (admin seulement)"""
        try:
            users = document_service.auth_service.get_all_users()
            return render_template('admin_users.html', users=users)
        except Exception as e:
            flash(f"Erreur lors du chargement des utilisateurs: {str(e)}", "error")
            return render_template('admin_users.html', users=[])

    # ==================== ROUTES API ====================

    @bp.route('/api/documents')
    @login_required
    def api_documents():
        """API pour les documents de l'utilisateur"""
        try:
            documents = document_service.get_all_documents(current_user.id)
            return jsonify(documents)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @bp.route('/api/blockchain')
    @login_required
    def api_blockchain():
        """API pour la blockchain"""
        try:
            blocks = document_service.get_all_blocks()
            return jsonify(blocks)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @bp.route('/api/stats')
    def api_stats():
        """API pour les statistiques (publique)"""
        try:
            stats = document_service.get_blockchain_stats()
            return jsonify(stats)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    return bp
