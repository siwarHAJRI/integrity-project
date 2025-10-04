from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
import hashlib
import json
import secrets
import os
import pickle
from time import time
from typing import List, Dict, Optional
from datetime import datetime

class Block:
    def __init__(self, index: int, timestamp: float, data: Dict, previous_hash: str):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        block_string = json.dumps({
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash
        }, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def to_dict(self):
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash,
            "hash": self.hash
        }

class Blockchain:
    def __init__(self):
        self.data_file = 'blockchain.dat'
        self.chain: List[Block] = []
        
        # FORCER une nouvelle blockchain
        self.initialize_new_blockchain()

    def initialize_new_blockchain(self):
        """Initialise une NOUVELLE blockchain vierge"""
        print("🔄 Création d'une NOUVELLE blockchain...")
        self.chain = [self.create_genesis_block()]
        self.save_to_file()
        print("✅ Nouvelle blockchain créée avec Genesis block")

    def create_genesis_block(self) -> Block:
        genesis_data = {
            "document_id": 0,
            "action": "genesis",
            "data_hash": "0",
            "description": "Genesis Block - Integrity System Started"
        }
        return Block(0, time(), genesis_data, "0")

    def get_latest_block(self) -> Block:
        return self.chain[-1]

    def add_block(self, data: Dict) -> Block:
        previous_block = self.get_latest_block()
        new_block = Block(
            index=len(self.chain),
            timestamp=time(),
            data=data,
            previous_hash=previous_block.hash
        )
        self.chain.append(new_block)
        self.save_to_file()
        return new_block

    def is_chain_valid(self) -> bool:
        print("🔍 Vérification de l'intégrité de la blockchain...")
        
        if len(self.chain) == 0:
            print("❌ Blockchain vide")
            return False
            
        # Vérifier le genesis block
        genesis = self.chain[0]
        if genesis.index != 0:
            print("❌ Genesis block invalide")
            return False
            
        # Vérifier le hash du genesis block
        genesis_hash_valid = genesis.hash == genesis.calculate_hash()
        if not genesis_hash_valid:
            print("❌ Hash du Genesis block invalide")
            print(f"   Stocké: {genesis.hash}")
            print(f"   Calculé: {genesis.calculate_hash()}")
            return False

        # Vérifier les blocs suivants
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i-1]

            # Vérifier le hash actuel
            hash_valid = current_block.hash == current_block.calculate_hash()
            if not hash_valid:
                print(f"❌ Bloc {i} - Hash invalide")
                print(f"   Stocké: {current_block.hash}")
                print(f"   Calculé: {current_block.calculate_hash()}")
                return False

            # Vérifier la liaison
            link_valid = current_block.previous_hash == previous_block.hash
            if not link_valid:
                print(f"❌ Bloc {i} - Liaison invalide")
                print(f"   Previous_hash: {current_block.previous_hash}")
                print(f"   Hash précédent: {previous_block.hash}")
                return False

        print("✅ Blockchain VALIDE")
        return True

    def find_document(self, doc_id: int) -> Optional[Block]:
        for block in self.chain:
            if block.data.get('document_id') == doc_id:
                return block
        return None

    def verify_document_integrity(self, doc_id: int) -> bool:
        document_block = self.find_document(doc_id)
        if not document_block:
            return False
        return document_block.hash == document_block.calculate_hash()

    def get_all_documents(self) -> List[Dict]:
        documents = []
        for block in self.chain:
            if block.data.get('document_id', 0) > 0:
                documents.append({
                    'id': block.data.get('document_id'),
                    'hash': block.data.get('data_hash'),
                    'action': block.data.get('action'),
                    'description': block.data.get('description', ''),
                    'timestamp': block.timestamp
                })
        return documents

    def get_document_description(self, doc_id: int) -> str:
        document_block = self.find_document(doc_id)
        if document_block:
            return document_block.data.get('description', f'Document {doc_id}')
        return f'Document {doc_id}'

    def save_to_file(self):
        """Sauvegarde la blockchain dans un fichier"""
        try:
            with open(self.data_file, 'wb') as f:
                pickle.dump(self.chain, f)
            print(f"💾 Blockchain sauvegardée ({len(self.chain)} blocs)")
        except Exception as e:
            print(f"❌ Erreur sauvegarde: {e}")

    def reset_blockchain(self):
        """Réinitialise complètement la blockchain"""
        print("🔄 Réinitialisation de la blockchain...")
        self.chain = [self.create_genesis_block()]
        try:
            if os.path.exists(self.data_file):
                os.remove(self.data_file)
            self.save_to_file()
            print("✅ Blockchain réinitialisée")
            return True
        except Exception as e:
            print(f"❌ Erreur réinitialisation: {e}")
            return False

# Initialisation FORCÉE
app = Flask(__name__)

# REGÉNÉRER la clé secrète
SECRET_FILE = 'secret.key'
app.secret_key = secrets.token_hex(32)
with open(SECRET_FILE, 'w') as f:
    f.write(app.secret_key)
print("🔑 Nouvelle clé secrète générée")

# SUPPRIMER l'ancien fichier et créer une NOUVELLE blockchain
if os.path.exists('blockchain.dat'):
    print("🗑️  Suppression de l'ancien fichier blockchain...")
    os.remove('blockchain.dat')

blockchain = Blockchain()

print("=" * 60)
print("🔒 SYSTÈME D'INTÉGRITÉ - RÉINITIALISATION COMPLÈTE")
print("=" * 60)
print(f"📁 Fichier blockchain: {blockchain.data_file}")
print(f"⛓️  Longueur blockchain: {len(blockchain.chain)} blocs")

# Vérifier IMMÉDIATEMENT la validité
is_valid = blockchain.is_chain_valid()
print(f"✅ Blockchain valide: {is_valid}")

print(f"📄 Documents: {len(blockchain.get_all_documents())}")
print("=" * 60)

# Filtre pour les timestamps
@app.template_filter('datetime')
def format_datetime(timestamp):
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')

# Routes principales
@app.route('/')
def index():
    return render_template('index.html', blockchain=blockchain)

@app.route('/documents')
def documents():
    docs = blockchain.get_all_documents()
    return render_template('documents.html', documents=docs, blockchain=blockchain)

@app.route('/upload', methods=['GET', 'POST'])
def upload_document():
    if request.method == 'POST':
        if 'document' not in request.files:
            return render_template('upload.html', error="Aucun fichier sélectionné")
        
        file = request.files['document']
        if file.filename == '':
            return render_template('upload.html', error="Aucun fichier sélectionné")
        
        document_content = file.read()
        document_hash = hashlib.sha256(document_content).hexdigest()
        
        existing_docs = blockchain.get_all_documents()
        new_doc_id = max([doc['id'] for doc in existing_docs]) + 1 if existing_docs else 1
        
        blockchain.add_block({
            "document_id": new_doc_id,
            "action": "created",
            "data_hash": document_hash,
            "description": f"Document {new_doc_id} - {file.filename}"
        })
        
        flash(f"✅ Document {new_doc_id} enregistré!")
        return redirect(url_for('verify_document', doc_id=new_doc_id))
    
    return render_template('upload.html')

@app.route('/verify/')
def verify_no_id():
    """Redirige si verification sans ID"""
    flash("⚠️ Veuillez spécifier un ID de document")
    return redirect(url_for('documents'))

@app.route('/verify/<int:doc_id>')
def verify_document(doc_id):
    blockchain_valid = blockchain.is_chain_valid()
    document_block = blockchain.find_document(doc_id)
    
    if not document_block:
        return render_template('verify.html', 
                             document_id=doc_id,
                             status="NON TROUVÉ",
                             message="Document non trouvé dans la blockchain",
                             current_hash=None,
                             found=False,
                             blockchain_valid=blockchain_valid,
                             document_description=blockchain.get_document_description(doc_id))
    
    document_valid = blockchain.verify_document_integrity(doc_id)
    
    if not blockchain_valid:
        status = "INVALIDE"
        message = "✗ Blockchain altérée - Document compromis"
    elif document_valid:
        status = "VALIDE"
        message = "✓ Intégrité du document vérifiée"
    else:
        status = "INVALIDE"
        message = "✗ Document altéré"
    
    return render_template('verify.html',
                         document_id=doc_id,
                         status=status,
                         message=message,
                         current_hash=document_block.data.get('data_hash'),
                         found=True,
                         document_valid=document_valid,
                         blockchain_valid=blockchain_valid,
                         document_description=document_block.data.get('description', f'Document {doc_id}'))

@app.route('/audit')
def audit():
    chain_data = []
    for block in blockchain.chain:
        chain_data.append(block.to_dict())
    
    is_valid = blockchain.is_chain_valid()
    print(f"📊 Audit - Blockchain valide: {is_valid}")
    
    return render_template('audit.html', 
                         blockchain=blockchain,
                         chain_data=chain_data,
                         is_valid=is_valid)

@app.route('/debug/audit-check')
def debug_audit_check():
    """Debug spécifique pour l'audit"""
    chain_data = []
    validation_details = []
    
    for i, block in enumerate(blockchain.chain):
        calculated_hash = block.calculate_hash()
        hash_valid = block.hash == calculated_hash
        
        link_valid = True
        if i > 0:
            link_valid = block.previous_hash == blockchain.chain[i-1].hash
        
        chain_data.append(block.to_dict())
        validation_details.append({
            'block_index': block.index,
            'hash_valid': hash_valid,
            'link_valid': link_valid,
            'stored_hash': block.hash,
            'calculated_hash': calculated_hash,
            'previous_hash': block.previous_hash
        })
    
    return jsonify({
        'chain_length': len(blockchain.chain),
        'is_chain_valid': blockchain.is_chain_valid(),
        'validation_details': validation_details,
        'chain_data': chain_data
    })

# Routes d'administration
@app.route('/admin/reset')
def admin_reset():
    """Réinitialise complètement la blockchain"""
    success = blockchain.reset_blockchain()
    if success:
        flash("🔄 Blockchain réinitialisée avec succès!")
    else:
        flash("❌ Erreur lors de la réinitialisation")
    return redirect(url_for('index'))

@app.route('/admin/add-test-docs')
def admin_add_test_docs():
    """Ajoute des documents de test"""
    blockchain.add_block({
        "document_id": 1,
        "action": "created",
        "data_hash": "a1b2c3d4e5f67890123456789012345678901234567890123456789012345678",
        "description": "Contrat Client Important"
    })
    
    blockchain.add_block({
        "document_id": 2, 
        "action": "created",
        "data_hash": "b3d204755eddcd9f15a35e5e4c1e36a8e7f8c9d42e6c3a8b5d4e9f1a2b3c4d5e",
        "description": "Document Test 2"
    })
    
    flash("📄 Documents de test ajoutés!")
    return redirect(url_for('documents'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
