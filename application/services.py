# application/services.py
import hashlib
from typing import List, Dict, Optional
from data.database import DocumentRepository
from data.blockchain import BlockchainRepository

class DocumentService:
    """Service métier pour la gestion des documents (TIER 2)"""
    
    def __init__(self, document_repo: DocumentRepository, blockchain_repo: BlockchainRepository):
        self.document_repo = document_repo
        self.blockchain_repo = blockchain_repo

    def calculate_file_hash(self, file_content: bytes) -> str:
        """Calcule le hash SHA-256 d'un fichier de manière robuste"""
        try:
            sha256_hash = hashlib.sha256()
            sha256_hash.update(file_content)
            return sha256_hash.hexdigest().lower()
        except Exception as e:
            print(f"❌ Erreur calcul hash: {e}")
            raise

    def upload_document(self, filename: str, file_content: bytes, description: str = "") -> Dict:
        """Upload un document et l'ajoute à la blockchain"""
        try:
            # Calculer le hash du fichier
            file_hash = self.calculate_file_hash(file_content)
            file_size = len(file_content)

            print(f"📤 UPLOAD: {filename}")
            print(f"   Hash calculé: {file_hash}")
            print(f"   Taille: {file_size} octets")

            # Vérifier si le document existe déjà
            if self.document_repo.document_exists(file_hash):
                raise ValueError(f"Un document avec le même hash existe déjà: {file_hash[:16]}...")

            # Ajouter à la base de données
            document_id = self.document_repo.add_document(filename, file_hash, file_size, description)
            print(f"   ✅ Ajouté en base: ID {document_id}")

            # Ajouter à la blockchain
            blockchain_data = self.blockchain_repo.add_document_block(
                document_id, file_hash, description
            )
            print(f"   ✅ Ajouté à la blockchain: Bloc #{blockchain_data.get('block_index')}")

            return {
                'document_id': document_id,
                'filename': filename,
                'file_hash': file_hash,
                'file_size': file_size,
                'blockchain_data': blockchain_data,
                'message': 'Document enregistré avec succès'
            }
            
        except Exception as e:
            print(f"❌ Erreur upload document: {e}")
            raise

    def verify_document(self, file_content: bytes) -> Dict:
        """Vérifie l'intégrité d'un document à partir de son contenu"""
        try:
            # Calculer le hash du fichier fourni
            current_hash = self.calculate_file_hash(file_content)
            
            print(f"🔍 VÉRIFICATION PAR FICHIER:")
            print(f"   Hash calculé: {current_hash}")
            print(f"   Taille fichier: {len(file_content)} octets")

            # Chercher le document par son hash
            document = self.document_repo.get_document_by_hash(current_hash)
            
            if document:
                print(f"   ✅ Document trouvé: {document['filename']} (ID: {document['id']})")
                print(f"   Hash stocké: {document['file_hash']}")
                print(f"   Correspondance: {'✅ PARFAITE' if document['file_hash'] == current_hash else '❌ DIFFÉRENTE'}")
            else:
                print(f"   ❌ Document NON trouvé pour ce hash")

            if not document:
                return {
                    'exists': False,
                    'integrity_verified': False,
                    'message': 'Document non trouvé. Le fichier fourni est différent du fichier original.',
                    'current_hash': current_hash,
                    'file_size': len(file_content),
                    'verification_type': 'by_file',
                    'suggestion': 'Assurez-vous de fournir le fichier exact qui a été uploadé.'
                }

            # Vérifier dans la blockchain
            blockchain_record = self.blockchain_repo.find_document_block(document['id'])
            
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
                'hashes_identical': hash_match,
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
            blockchain_record = self.blockchain_repo.find_document_block(document_id)
            
            if blockchain_record:
                print(f"✅ Document trouvé dans la blockchain: Bloc #{blockchain_record['index']}")
                # Le document est dans la blockchain = preuve d'intégrité temporelle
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
                'current_hash': document['file_hash'],  # Même hash puisque pas de fichier fourni
                'hashes_identical': True,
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

    def get_all_documents(self) -> List[Dict]:
        """Récupère tous les documents"""
        try:
            return self.document_repo.get_all_documents()
        except Exception as e:
            print(f"❌ Erreur récupération documents: {e}")
            return []

    def get_blockchain_stats(self) -> Dict:
        """Récupère les statistiques de la blockchain"""
        try:
            return self.blockchain_repo.get_chain_stats()
        except Exception as e:
            print(f"❌ Erreur récupération stats blockchain: {e}")
            return {'total_blocks': 0, 'is_valid': False, 'document_blocks': 0}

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

    def get_system_stats(self) -> Dict:
        """Récupère les statistiques complètes du système"""
        try:
            blockchain_stats = self.get_blockchain_stats()
            documents = self.get_all_documents()
            
            # Compter les documents avec enregistrement blockchain
            documents_with_blockchain = 0
            for doc in documents:
                if self.blockchain_repo.find_document_block(doc['id']):
                    documents_with_blockchain += 1
            
            return {
                'total_documents': len(documents),
                'total_blocks': blockchain_stats.get('total_blocks', 0),
                'is_valid': blockchain_stats.get('is_valid', False),
                'document_blocks': blockchain_stats.get('document_blocks', 0),
                'documents_with_blockchain': documents_with_blockchain,
                'genesis_blocks': blockchain_stats.get('total_blocks', 0) - blockchain_stats.get('document_blocks', 0),
                'blockchain_health': '✅ SAINE' if blockchain_stats.get('is_valid', False) else '❌ PROBLÈME'
            }
        except Exception as e:
            print(f"❌ Erreur récupération stats système: {e}")
            return {
                'total_documents': 0,
                'total_blocks': 0,
                'is_valid': False,
                'document_blocks': 0,
                'documents_with_blockchain': 0,
                'genesis_blocks': 0,
                'blockchain_health': '❌ ERREUR'
            }

    def repair_document_blockchain(self, document_id: int) -> Dict:
        """Répare l'enregistrement blockchain d'un document manquant"""
        try:
            document = self.document_repo.get_document(document_id)
            if not document:
                return {'success': False, 'message': f'Document {document_id} non trouvé'}
            
            # Vérifier si déjà présent dans blockchain
            existing_record = self.blockchain_repo.find_document_block(document_id)
            if existing_record:
                return {'success': True, 'message': f'Document {document_id} déjà dans blockchain', 'block_index': existing_record['index']}
            
            # Ajouter à la blockchain
            blockchain_data = self.blockchain_repo.add_document_block(
                document_id, document['file_hash'], f"Repaired: {document['filename']}"
            )
            
            return {
                'success': True,
                'message': f'Document {document_id} réparé - Bloc #{blockchain_data.get("block_index")}',
                'blockchain_data': blockchain_data
            }
            
        except Exception as e:
            print(f"❌ Erreur réparation document {document_id}: {e}")
            return {'success': False, 'message': f'Erreur réparation: {str(e)}'}

    def repair_all_missing_blockchain(self) -> Dict:
        """Répare tous les documents manquants dans la blockchain"""
        try:
            documents = self.get_all_documents()
            repaired_count = 0
            errors = []
            
            for doc in documents:
                try:
                    # Vérifier si présent dans blockchain
                    if not self.blockchain_repo.find_document_block(doc['id']):
                        result = self.repair_document_blockchain(doc['id'])
                        if result['success']:
                            repaired_count += 1
                            print(f"✅ Document {doc['id']} réparé")
                        else:
                            errors.append(f"Document {doc['id']}: {result['message']}")
                except Exception as e:
                    errors.append(f"Document {doc['id']}: {str(e)}")
            
            return {
                'success': True,
                'repaired_count': repaired_count,
                'total_documents': len(documents),
                'errors': errors,
                'message': f'{repaired_count} document(s) réparé(s) sur {len(documents)}'
            }
            
        except Exception as e:
            print(f"❌ Erreur réparation globale: {e}")
            return {'success': False, 'message': f'Erreur réparation globale: {str(e)}'}
