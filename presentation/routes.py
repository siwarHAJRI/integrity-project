# presentation/routes.py
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from application.services import DocumentService

def create_routes(document_service: DocumentService):
    bp = Blueprint('main', __name__)

    @bp.route('/')
    def index():
        """Page d'accueil avec statistiques"""
        try:
            # Récupérer les statistiques de la blockchain
            blockchain_stats = document_service.get_blockchain_stats()
            
            # Récupérer les documents
            documents = document_service.get_all_documents()
            
            stats = {
                'total_documents': len(documents),
                'total_blocks': blockchain_stats.get('total_blocks', 0),
                'is_valid': blockchain_stats.get('is_valid', False),
                'document_blocks': blockchain_stats.get('document_blocks', 0)
            }
            
            return render_template('index.html', stats=stats, documents=documents)
        except Exception as e:
            flash(f"Erreur lors du chargement: {str(e)}", "error")
            return render_template('index.html', stats={}, documents=[])

    @bp.route('/upload', methods=['GET', 'POST'])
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
                        file.filename, file_content, description
                    )
                    
                    flash(f'Document uploadé avec succès! ID: {result["document_id"]}', 'success')
                    return redirect(url_for('main.documents'))
                    
            except Exception as e:
                flash(f'Erreur lors de l\'upload: {str(e)}', 'error')
        
        return render_template('upload.html')

    @bp.route('/documents')
    def documents():
        """Liste des documents"""
        try:
            documents = document_service.get_all_documents()
            return render_template('documents.html', documents=documents)
        except Exception as e:
            flash(f"Erreur lors du chargement des documents: {str(e)}", "error")
            return render_template('documents.html', documents=[])

    @bp.route('/verify', methods=['GET', 'POST'])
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
    def verify_document_by_id(document_id):
        """Vérification d'un document par son ID"""
        try:
            # Utiliser la méthode spécifique pour la vérification par ID
            result = document_service.verify_document_by_id(document_id)
            
            return render_template('verify.html', 
                                result=result, 
                                document_id=document_id)
                
        except Exception as e:
            flash(f'Erreur lors de la vérification: {str(e)}', 'error')
            return render_template('verify.html', result=None, document_id=document_id)

    @bp.route('/audit')
    def audit():
        """Audit de la blockchain"""
        try:
            blocks = document_service.get_all_blocks()
            stats = document_service.get_blockchain_stats()
            return render_template('audit.html', blocks=blocks, stats=stats)
        except Exception as e:
            flash(f"Erreur lors du chargement de l'audit: {str(e)}", "error")
            return render_template('audit.html', blocks=[], stats={})

    @bp.route('/api/documents')
    def api_documents():
        """API pour les documents"""
        try:
            documents = document_service.get_all_documents()
            return jsonify(documents)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @bp.route('/api/blockchain')
    def api_blockchain():
        """API pour la blockchain"""
        try:
            blocks = document_service.get_all_blocks()
            return jsonify(blocks)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @bp.route('/api/stats')
    def api_stats():
        """API pour les statistiques"""
        try:
            stats = document_service.get_blockchain_stats()
            documents = document_service.get_all_documents()
            stats['total_documents'] = len(documents)
            return jsonify(stats)
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    return bp
