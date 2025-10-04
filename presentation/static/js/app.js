// /opt/integrity-project/static/js/app.js

// Fonctions utilitaires
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <span>${message}</span>
        <button onclick="this.parentElement.remove()">&times;</button>
    `;
    
    // Styles pour la notification
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 1rem;
        background: ${type === 'success' ? '#d4edda' : type === 'error' ? '#f8d7da' : '#d1ecf1'};
        color: ${type === 'success' ? '#155724' : type === 'error' ? '#721c24' : '#0c5460'};
        border: 1px solid ${type === 'success' ? '#c3e6cb' : type === 'error' ? '#f5c6cb' : '#bee5eb'};
        border-radius: 4px;
        z-index: 1000;
        max-width: 300px;
    `;
    
    document.body.appendChild(notification);
    setTimeout(() => notification.remove(), 5000);
}

// Gestion des formulaires
document.addEventListener('DOMContentLoaded', function() {
    // Validation des formulaires
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const requiredFields = this.querySelectorAll('[required]');
            let valid = true;
            
            requiredFields.forEach(field => {
                if (!field.value.trim()) {
                    valid = false;
                    field.style.borderColor = '#e74c3c';
                } else {
                    field.style.borderColor = '';
                }
            });
            
            if (!valid) {
                e.preventDefault();
                showNotification('Veuillez remplir tous les champs obligatoires', 'error');
            }
        });
    });
    
    // Animation des blocs blockchain
    const blocks = document.querySelectorAll('.block');
    blocks.forEach((block, index) => {
        setTimeout(() => {
            block.style.opacity = '1';
            block.style.transform = 'translateY(0)';
        }, index * 200);
    });
});

// Fonctions API
async function apiCall(endpoint, options = {}) {
    try {
        const response = await fetch(endpoint, {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API call failed:', error);
        showNotification('Erreur de connexion au serveur', 'error');
        throw error;
    }
}

// Gestion de la vérification en temps réel
function setupRealTimeVerification() {
    const verifyButtons = document.querySelectorAll('.btn-verify');
    
    verifyButtons.forEach(button => {
        button.addEventListener('click', async function() {
            const docId = this.dataset.docId;
            try {
                this.disabled = true;
                this.textContent = 'Vérification...';
                
                const result = await apiCall(`/api/documents/${docId}/verify`);
                
                if (result.status === 'valid') {
                    showNotification('✅ Document intact', 'success');
                } else {
                    showNotification('🚨 Document modifié détecté!', 'error');
                }
                
            } catch (error) {
                showNotification('Erreur lors de la vérification', 'error');
            } finally {
                this.disabled = false;
                this.textContent = 'Vérifier';
            }
        });
    });
}

// Initialisation
document.addEventListener('DOMContentLoaded', function() {
    setupRealTimeVerification();
    
    // Ajouter des styles pour les animations
    const style = document.createElement('style');
    style.textContent = `
        .block {
            opacity: 0;
            transform: translateY(20px);
            transition: all 0.5s ease;
        }
        
        .notification {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .notification button {
            background: none;
            border: none;
            font-size: 1.2rem;
            cursor: pointer;
            margin-left: 1rem;
        }
    `;
    document.head.appendChild(style);
});
