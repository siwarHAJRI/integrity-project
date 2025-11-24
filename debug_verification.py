# /opt/integrity-project/debug_verification.py
#!/usr/bin/env python3

import sys
import os
import hashlib
import sqlite3

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def debug_verification():
    """Debug complet du processus de vérification"""
    print("🐛 DEBUG COMPLET - PROCESSUS DE VÉRIFICATION")
    print("=" * 70)
    
    # 1. Lister tous les documents en base
    db_path = 'data/documents.db'
    print("1. 📋 DOCUMENTS EN BASE DE DONNÉES:")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, filename, file_hash, file_size FROM documents")
    documents = cursor.fetchall()
    
    for doc in documents:
        print(f"   📄 ID {doc[0]}: {doc[1]}")
        print(f"      Hash: {doc[2]}")
        print(f"      Taille: {doc[3]} octets")
    
    # 2. Tester la vérification manuellement
    print("\n2. 🔍 TEST MANUEL DE VÉRIFICATION:")
    
    if documents:
        # Prendre le premier document
        doc_id, filename, stored_hash, file_size = documents[0]
        print(f"   Test avec le document: {filename} (ID: {doc_id})")
        print(f"   Hash stocké: {stored_hash}")
        
        # Essayer de trouver le fichier original
        possible_paths = [
            f"uploads/{filename}",
            f"data/{filename}",
            f"presentation/static/uploads/{filename}",
            filename
        ]
        
        file_found = False
        for path in possible_paths:
            if os.path.exists(path):
                print(f"   ✅ Fichier trouvé: {path}")
                with open(path, 'rb') as f:
                    content = f.read()
                    calculated_hash = hashlib.sha256(content).hexdigest()
                    print(f"   Hash calculé: {calculated_hash}")
                    print(f"   Correspondance: {'✅ OUI' if calculated_hash == stored_hash else '❌ NON'}")
                    file_found = True
                    break
        
        if not file_found:
            print("   ❌ Fichier original non trouvé")
            print("   ℹ️  Le système ne stocke pas les fichiers, seulement leurs hashs")
    
    conn.close()
    
    # 3. Vérifier le processus d'upload
    print("\n3. 📤 PROCESSUS D'UPLOAD:")
    print("   Lors de l'upload, le système:")
    print("   - Lit le fichier uploadé")
    print("   - Calcule son hash SHA-256")
    print("   - Stocke le hash en base")
    print("   - Ajoute le hash à la blockchain")
    print("   - NE sauvegarde PAS le fichier")
    
    # 4. Vérifier le processus de vérification
    print("\n4. 🔍 PROCESSUS DE VÉRIFICATION:")
    print("   Lors de la vérification, le système:")
    print("   - Lit le fichier fourni")
    print("   - Calcule son hash SHA-256")
    print("   - Cherche ce hash dans la base")
    print("   - Si trouvé: document intact")
    print("   - Si non trouvé: document modifié ou différent")
    
    print("=" * 70)

if __name__ == '__main__':
    debug_verification()
