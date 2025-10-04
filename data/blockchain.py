# data/blockchain.py
import hashlib
import json
import pickle
import os
from time import time
from typing import List, Dict, Optional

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

class BlockchainRepository:
    """Repository pour la gestion de la blockchain (TIER 3)"""
    
    def __init__(self, data_dir: str = 'data'):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        self.data_file = os.path.join(self.data_dir, 'blockchain.dat')
        self.chain: List[Block] = []
        self._load_or_initialize()

    def _load_or_initialize(self):
        """Charge ou initialise la blockchain"""
        if os.path.exists(self.data_file):
            if self._load_from_file():
                print(f"✅ Blockchain chargée ({len(self.chain)} blocs)")
                return
        
        print("🔄 Création nouvelle blockchain...")
        self.chain = [self._create_genesis_block()]
        self._save_to_file()

    def _create_genesis_block(self) -> Block:
        return Block(0, time(), {
            "document_id": 0,
            "action": "genesis",
            "data_hash": "0",
            "description": "Genesis Block - Integrity System Started"
        }, "0")

    def add_document_block(self, document_id: int, document_hash: str, description: str) -> Dict:
        """Ajoute un document à la blockchain"""
        previous_block = self.chain[-1]
        new_block = Block(
            index=len(self.chain),
            timestamp=time(),
            data={
                "document_id": document_id,
                "action": "created",
                "data_hash": document_hash,
                "description": description
            },
            previous_hash=previous_block.hash
        )
        self.chain.append(new_block)
        self._save_to_file()
        
        return {
            'block_index': new_block.index,
            'block_hash': new_block.hash,
            'timestamp': new_block.timestamp
        }

    def find_document_block(self, document_id: int) -> Optional[Dict]:
        """Trouve un bloc par ID de document"""
        for block in self.chain:
            if block.data.get('document_id') == document_id:
                return block.to_dict()
        return None

    def is_chain_valid(self) -> bool:
        """Vérifie l'intégrité de la blockchain"""
        if len(self.chain) == 0:
            return False
            
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i-1]

            if current_block.hash != current_block.calculate_hash():
                return False

            if current_block.previous_hash != previous_block.hash:
                return False

        return True

    def get_all_blocks(self) -> List[Dict]:
        """Retourne tous les blocs"""
        return [block.to_dict() for block in self.chain]

    def get_chain_stats(self) -> Dict:
        """Retourne les statistiques de la blockchain"""
        return {
            'total_blocks': len(self.chain),
            'is_valid': self.is_chain_valid(),
            'document_blocks': len([b for b in self.chain if b.data.get('document_id', 0) > 0])
        }

    def _save_to_file(self):
        """Sauvegarde la blockchain dans un fichier"""
        try:
            print(f"💾 Sauvegarde blockchain: {self.data_file}")
            with open(self.data_file, 'wb') as f:
                pickle.dump(self.chain, f)
            print(f"✅ Blockchain sauvegardée ({len(self.chain)} blocs)")
        except Exception as e:
            print(f"❌ Erreur sauvegarde blockchain: {e}")

    def _load_from_file(self):
        """Charge la blockchain depuis un fichier"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'rb') as f:
                    self.chain = pickle.load(f)
                print(f"✅ Fichier blockchain chargé: {self.data_file}")
                return True
            except Exception as e:
                print(f"❌ Erreur chargement blockchain: {e}")
        else:
            print(f"📂 Fichier blockchain non trouvé: {self.data_file}")
        return False
