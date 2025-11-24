# app.py - MIS À JOUR POUR BASE DE DONNÉES
import sys
import os

# Ajouter le répertoire courant au path Python
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
import secrets
from data.database import Database
from data.blockchain import BlockchainRepository
from application.services import DocumentService
from presentation.routes import create_routes
from datetime import datetime

def create_app():
    """Factory pattern pour créer l'application Flask"""
    
    # Configuration des templates
    template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'presentation', 'templates')
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'presentation', 'static')
    
    app = Flask(__name__, 
                template_folder=template_dir,
                static_folder=static_dir)
    
    # Configuration
    DATA_DIR = 'data'
    
    # Clé secrète
    SECRET_FILE = 'secret.key'
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE, 'r') as f:
            app.secret_key = f.read().strip()
    else:
        app.secret_key = secrets.token_hex(32)
        with open(SECRET_FILE, 'w') as f:
            f.write(app.secret_key)
    
    # Initialisation des repositories (Tier 3)
    database = Database()  # Utilise la nouvelle classe Database unifiée
    blockchain_repo = BlockchainRepository(DATA_DIR)
    
    # Initialisation des services (Tier 2)
    document_service = DocumentService(database, blockchain_repo)
    
    # Enregistrement des routes (Tier 1)
    routes_bp = create_routes(document_service)
    app.register_blueprint(routes_bp)
    
    # Initialiser le gestionnaire de login
    routes_bp.init_login_manager(app)
    
    # Filtre template pour le formatage des dates
    @app.template_filter('datetime')
    def format_datetime(value):
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value).strftime('%Y-%m-%d %H:%M:%S')
        return value
    
    print("=" * 60)
    print("🏗️  ARCHITECTURE 3-TIERS - PRÊTE")
    print("=" * 60)
    print(f"📊 Tier Présentation: Routes Flask")
    print(f"⚙️  Tier Application: Services métier") 
    print(f"🗄️  Tier Données: SQLite + Blockchain")
    print(f"🔐 Authentification MFA: Activée")
    print(f"📁 Templates: {template_dir}")
    print(f"📁 Static: {static_dir}")
    print("=" * 60)
    
    # Vérifier que les templates existent
    if os.path.exists(template_dir):
        templates = os.listdir(template_dir)
        print(f"✅ Templates trouvés: {', '.join(templates)}")
    else:
        print(f"❌ Dossier templates non trouvé: {template_dir}")
    
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
