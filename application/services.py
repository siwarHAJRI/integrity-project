# application/services.py - VERSION COMPLÈTE CORRIGÉE
import hashlib
import os
from typing import List, Dict, Optional
from data.database import Database
from data.blockchain import BlockchainRepository
from .auth_service import AuthService

class DocumentService:
    """Service métier pour la gestion des documents (TIER 2)"""
    
    def __init__(self, document_repo: Database = None, blockchain_repo: BlockchainRepository = None):
        self.document_repo = document_repo or Database()
        self.blockchain_repo = blockchain_repo or BlockchainRepository('data')
        self.auth_service = AuthService(self.document_repo)
        print("✅ DocumentService initialisé (avec stockage BLOB)")

    def _calculate_hash(self, file_content: bytes) -> str:
        """Calcule le hash SHA-256 d'un fichier"""
        try:
            sha256_hash = hashlib.sha256()
            sha256_hash.update(file_content)
            return sha256_hash.hexdigest().lower()
        except Exception as e:
            print(f"❌ Erreur calcul hash: {e}")
            raise

    def upload_document(self, filename: str, file_content: bytes, description: str = "", user_id: int = None) -> Dict:
        """Upload un document et l'ajoute à la blockchain AVEC stockage BLOB"""
        try:
            print(f"📤 UPLOAD BLOB: {filename}")
            print(f"   Taille: {len(file_content)} octets")
            print(f"   Utilisateur: {user_id}")

            # Vérifier que le fichier n'est pas vide
            if len(file_content) == 0:
                raise ValueError("Le fichier est vide")

            # Récupérer les infos utilisateur si user_id fourni
            username = "anonymous"
            if user_id:
                user_data = self.auth_service.get_user_by_id(user_id)
                if user_data:
                    username = user_data['username']
                    print(f"   Username: {username}")

            # Calculer le hash du fichier
            file_hash = self._calculate_hash(file_content)
            file_size = len(file_content)

            print(f"   Hash calculé: {file_hash}")

            # Vérifier si le document existe déjà POUR CET UTILISATEUR
            existing_docs = self.document_repo.get_all_documents(user_id)
            for doc in existing_docs:
                if doc['file_hash'] == file_hash:
                    raise ValueError(f"Ce fichier existe déjà dans vos documents: {file_hash[:16]}...")

            # AJOUTER DIRECTEMENT DANS LA BASE EN BLOB
            document_id = self.document_repo.add_document(
                filename=filename,
                file_hash=file_hash,
                file_size=file_size,
                file_content=file_content,  # CONTENU BLOB
                description=description,
                user_id=user_id
            )
            
            print(f"   ✅ Ajouté en base BLOB: ID {document_id}")

            # Ajouter à la blockchain
            blockchain_result = self.blockchain_repo.add_document_block(
                document_id=document_id,
                document_hash=file_hash,
                description=description or filename,
                user_id=user_id or 0,
                username=username
            )
            
            block_index = blockchain_result['block_index']
            
            print(f"   ✅ Ajouté à la blockchain: Bloc #{block_index}")

            return {
                'document_id': document_id,
                'filename': filename,
                'file_hash': file_hash,
                'file_size': file_size,
                'block_index': block_index,
                'user_id': user_id,
                'username': username,
                'message': 'Document enregistré avec succès dans la base de données'
            }
            
        except Exception as e:
            print(f"❌ Erreur upload document BLOB: {e}")
            raise

    def verify_document(self, file_content: bytes) -> Dict:
        """Vérifie l'intégrité d'un document à partir de son contenu"""
        try:
            # Calculer le hash du fichier fourni
            current_hash = self._calculate_hash(file_content)
            
            print(f"🔍 VÉRIFICATION PAR FICHIER:")
            print(f"   Hash calculé: {current_hash}")
            print(f"   Taille fichier: {len(file_content)} octets")

            # Chercher le document par son hash
            document = self.document_repo.get_document_by_hash(current_hash)
            
            if document:
                print(f"   ✅ Document trouvé: {document['filename']} (ID: {document['id']})")
                print(f"   Hash stocké: {document['file_hash']}")
            else:
                print(f"   ❌ Document NON trouvé pour ce hash")

            if not document:
                return {
                    'exists': False,
                    'integrity_verified': False,
                    'message': 'Document non trouvé. Le fichier fourni est différent du fichier original.',
                    'current_hash': current_hash,
                    'file_size': len(file_content),
                    'verification_type': 'by_file'
                }

            # Vérifier dans la blockchain
            blockchain_record = self._find_document_in_blockchain(document['id'])
            
            # Vérifier la correspondance des hashs
            hash_match = document['file_hash'] == current_hash
            
            print(f"   📊 Résultat final:")
            print(f"      - Document en base: ✅")
            print(f"      - Document en blockchain: {'✅' if blockchain_record else '❌'}")
            print(f"      - Hash identique: {'✅' if hash_match else '❌'}")

            return {
                'exists': True,
                'document': document,
                'blockchain_record': blockchain_record,
                'integrity_verified': blockchain_record is not None and hash_match,
                'hash_match': hash_match,
                'blockchain_found': blockchain_record is not None,
                'message': '✅ Document intact - Intégrité vérifiée' if hash_match else '⚠️ Document trouvé mais hash différent',
                'stored_hash': document['file_hash'],
                'current_hash': current_hash,
                'file_size': len(file_content),
                'verification_type': 'by_file',
                'document_id': document['id']
            }
            
        except Exception as e:
            print(f"❌ Erreur vérification document: {e}")
            return {
                'exists': False,
                'integrity_verified': False,
                'message': f'Erreur lors de la vérification: {str(e)}',
                'verification_type': 'by_file'
            }

    def _find_document_in_blockchain(self, document_id: int) -> Optional[Dict]:
        """Recherche un document dans la blockchain"""
        try:
            return self.blockchain_repo.find_document_block(document_id)
        except Exception as e:
            print(f"❌ Erreur recherche blockchain: {e}")
            return None

    def verify_document_by_id(self, document_id: int) -> Dict:
        """Vérifie un document par son ID - Vérifie seulement la présence dans la blockchain"""
        try:
            print(f"🔍 VÉRIFICATION PAR ID: Document {document_id}")
            
            # Récupérer le document
            document = self.document_repo.get_document(document_id)
            if not document:
                print(f"❌ Document {document_id} non trouvé en base")
                return {
                    'exists': False,
                    'integrity_verified': False,
                    'message': f'Document ID {document_id} non trouvé dans la base de données',
                    'document_id': document_id,
                    'verification_type': 'by_id'
                }

            print(f"✅ Document trouvé: {document['filename']}")

            # Vérifier dans la blockchain
            blockchain_record = self._find_document_in_blockchain(document_id)
            
            if blockchain_record:
                print(f"✅ Document trouvé dans la blockchain: Bloc #{blockchain_record['index']}")
                integrity_verified = True
                message = f'✅ Document vérifié - Présent dans la blockchain (Bloc #{blockchain_record["index"]})'
            else:
                print(f"❌ Document NON trouvé dans la blockchain")
                integrity_verified = False
                message = '⚠️ Document trouvé en base mais absent de la blockchain - Intégrité non garantie'

            return {
                'exists': True,
                'document': document,
                'blockchain_record': blockchain_record,
                'integrity_verified': integrity_verified,
                'hash_match': True,  # On ne peut pas vérifier sans le fichier
                'blockchain_found': blockchain_record is not None,
                'message': message,
                'stored_hash': document['file_hash'],
                'current_hash': document['file_hash'],
                'verification_type': 'by_id',
                'document_id': document_id
            }
            
        except Exception as e:
            print(f"❌ Erreur vérification par ID {document_id}: {e}")
            return {
                'exists': False,
                'integrity_verified': False,
                'message': f'Erreur lors de la vérification: {str(e)}',
                'document_id': document_id,
                'verification_type': 'by_id'
            }

    def get_document(self, document_id: int) -> Optional[Dict]:
        """Récupère un document par son ID"""
        try:
            return self.document_repo.get_document(document_id)
        except Exception as e:
            print(f"❌ Erreur récupération document {document_id}: {e}")
            return None

    def get_all_documents(self, user_id: int = None) -> List[Dict]:
        """Récupère tous les documents (optionnellement filtrés par utilisateur)"""
        try:
            documents = self.document_repo.get_all_documents(user_id)
            if user_id:
                print(f"✅ {len(documents)} documents récupérés pour user_id: {user_id}")
            else:
                print(f"✅ {len(documents)} documents récupérés (tous utilisateurs)")
            return documents
        except Exception as e:
            print(f"❌ Erreur récupération documents: {e}")
            return []

    def get_document_file(self, document_id: int) -> Optional[Dict]:
        """Récupère un document avec son contenu BLOB pour téléchargement"""
        try:
            # Récupérer les métadonnées
            document = self.document_repo.get_document(document_id)
            if not document:
                return None
            
            # Récupérer le contenu BLOB
            file_content = self.document_repo.get_document_content(document_id)
            
            if file_content:
                return {
                    'metadata': document,
                    'content': file_content,
                    'filename': document['filename'],
                    'size': len(file_content),
                    'mime_type': 'application/octet-stream'
                }
            return None
            
        except Exception as e:
            print(f"❌ Erreur récupération fichier BLOB {document_id}: {e}")
            return None

    def get_blockchain_stats(self) -> Dict:
        """Récupère les statistiques de la blockchain"""
        try:
            blockchain_stats = self.blockchain_repo.get_chain_stats()
            
            # Ajouter le nombre total de documents
            total_documents = len(self.get_all_documents())
            
            # Fusionner les stats blockchain avec les stats documents
            blockchain_stats['total_documents'] = total_documents
            
            return blockchain_stats
        except Exception as e:
            print(f"❌ Erreur récupération stats blockchain: {e}")
            return {
                'total_blocks': 0, 
                'is_valid': False, 
                'document_blocks': 0,
                'total_documents': 0,
                'total_users': 0
            }

    def get_all_blocks(self) -> List[Dict]:
        """Récupère tous les blocs de la blockchain"""
        try:
            return self.blockchain_repo.get_all_blocks()
        except Exception as e:
            print(f"❌ Erreur récupération blocs blockchain: {e}")
            return []

    def get_document_by_hash(self, file_hash: str) -> Optional[Dict]:
        """Récupère un document par son hash"""
        try:
            return self.document_repo.get_document_by_hash(file_hash)
        except Exception as e:
            print(f"❌ Erreur récupération document par hash: {e}")
            return None

    def get_audit_logs(self, limit: int = 50) -> List[Dict]:
        """Récupère les logs d'audit"""
        try:
            return self.document_repo.get_audit_logs(limit)
        except Exception as e:
            print(f"❌ Erreur récupération logs audit: {e}")
            return []

    def get_system_stats(self) -> Dict:
        """Récupère les statistiques complètes du système"""
        try:
            blockchain_stats = self.get_blockchain_stats()
            documents = self.get_all_documents()
            
            # Compter les documents avec enregistrement blockchain
            documents_with_blockchain = 0
            for doc in documents:
                if self._find_document_in_blockchain(doc['id']):
                    documents_with_blockchain += 1
            
            return {
                'total_documents': len(documents),
                'total_blocks': blockchain_stats.get('total_blocks', 0),
                'is_valid': blockchain_stats.get('is_valid', False),
                'document_blocks': blockchain_stats.get('document_blocks', 0),
                'total_users': blockchain_stats.get('total_users', 0),
                'documents_with_blockchain': documents_with_blockchain,
                'blockchain_health': '✅ SAINE' if blockchain_stats.get('is_valid', False) else '❌ PROBLÈME'
            }
        except Exception as e:
            print(f"❌ Erreur récupération stats système: {e}")
            return {
                'total_documents': 0,
                'total_blocks': 0,
                'is_valid': False,
                'document_blocks': 0,
                'total_users': 0,
                'documents_with_blockchain': 0,
                'blockchain_health': '❌ ERREUR'
            }

    def repair_document_blockchain(self, document_id: int) -> Dict:
        """Répare l'enregistrement blockchain d'un document manquant"""
        try:
            document = self.document_repo.get_document(document_id)
            if not document:
                return {'success': False, 'message': f'Document {document_id} non trouvé'}
            
            # Vérifier si déjà présent dans blockchain
            existing_record = self._find_document_in_blockchain(document_id)
            if existing_record:
                return {'success': True, 'message': f'Document {document_id} déjà dans blockchain', 'block_index': existing_record['index']}
            
            # Récupérer user_id du document
            user_id = document.get('user_id', 0)
            username = "system"
            if user_id:
                user_data = self.auth_service.get_user_by_id(user_id)
                if user_data:
                    username = user_data['username']
            
            # Utiliser add_document_block pour la réparation
            blockchain_result = self.blockchain_repo.add_document_block(
                document_id=document_id,
                document_hash=document['file_hash'],
                description=f"Repaired: {document['description'] or document['filename']}",
                user_id=user_id,
                username=username
            )
            
            return {
                'success': True,
                'message': f'Document {document_id} réparé - Bloc #{blockchain_result["block_index"]}',
                'block_index': blockchain_result['block_index']
            }
            
        except Exception as e:
            print(f"❌ Erreur réparation document {document_id}: {e}")
            return {'success': False, 'message': f'Erreur réparation: {str(e)}'}

    def calculate_file_hash(self, file_content: bytes) -> str:
        """Alias pour _calculate_hash (maintenu pour compatibilité)"""
        return self._calculate_hash(file_content)

    def get_real_users_count(self) -> int:
        """Retourne le nombre réel d'utilisateurs depuis la base de données"""
        try:
            users = self.auth_service.get_all_users()
            return len(users)
        except Exception as e:
            print(f"❌ Erreur comptage utilisateurs: {e}")
            return 0
