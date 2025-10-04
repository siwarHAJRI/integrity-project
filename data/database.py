# data/database.py - CODE COMPLÈTEMENT CORRIGÉ
import sqlite3
import os
from typing import List, Dict, Optional

class DocumentRepository:
    """Repository pour la gestion des documents (TIER 3)"""
    
    def __init__(self, db_path: str = 'data/documents.db'):
        self.db_path = db_path
        # S'assurer que le dossier data existe
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        print(f"📁 Chemin base de données: {os.path.abspath(self.db_path)}")
        self._init_db()

    def _init_db(self):
        """Initialise la base de données de manière robuste"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Créer la table si elle n'existe pas
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    file_size INTEGER,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    description TEXT
                )
            ''')
            
            # Créer un index sur file_hash pour les performances
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_file_hash 
                ON documents(file_hash)
            ''')
            
            conn.commit()
            conn.close()
            print("✅ Base de données initialisée avec succès")
            
        except Exception as e:
            print(f"❌ Erreur initialisation base de données: {e}")
            raise

    def add_document(self, filename: str, file_hash: str, file_size: int, description: str = "") -> int:
        """Ajoute un document à la base de données"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO documents (filename, file_hash, file_size, description)
                VALUES (?, ?, ?, ?)
            ''', (filename, file_hash, file_size, description))
            
            document_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            print(f"✅ Document ajouté: {filename} (ID: {document_id}, Hash: {file_hash[:16]}...)")
            return document_id
            
        except Exception as e:
            print(f"❌ Erreur ajout document: {e}")
            raise

    def get_document(self, document_id: int) -> Optional[Dict]:
        """Récupère un document par son ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, filename, file_hash, file_size, upload_date, description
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
                    'description': row[5]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération document {document_id}: {e}")
            return None

    def get_document_by_hash(self, file_hash: str) -> Optional[Dict]:
        """Récupère un document par son hash"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, filename, file_hash, file_size, upload_date, description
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
                    'description': row[5]
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération par hash {file_hash[:16]}...: {e}")
            return None

    def get_all_documents(self) -> List[Dict]:
        """Récupère tous les documents"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, filename, file_hash, file_size, upload_date, description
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
                'description': row[5]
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

    def get_database_stats(self) -> Dict:
        """Retourne les statistiques de la base de données"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Compter les documents
            cursor.execute('SELECT COUNT(*) FROM documents')
            total_documents = cursor.fetchone()[0]
            
            # Taille totale
            cursor.execute('SELECT SUM(file_size) FROM documents')
            total_size = cursor.fetchone()[0] or 0
            
            # Dernier document
            cursor.execute('SELECT MAX(upload_date) FROM documents')
            last_upload = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                'total_documents': total_documents,
                'total_size_bytes': total_size,
                'last_upload': last_upload,
                'database_file': os.path.abspath(self.db_path),
                'database_size': os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            }
            
        except Exception as e:
            print(f"❌ Erreur statistiques base: {e}")
            return {}
