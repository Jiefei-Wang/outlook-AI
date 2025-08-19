#!/usr/bin/env python3
"""
REST API server for the email embedding and search system.
This server provides a REST API for searching emails using embeddings.
"""

import sys
import os
from flask import Flask, request, jsonify
from datetime import datetime
import argparse

# Add the current directory to the Python path
sys.path.append(os.path.dirname(__file__))

from data.email_file_manager import EmailFileManager
from data.embedding_file_manager import EmbeddingFileManager
from ollama_integration import OllamaEmbeddingService
from config.config_manager import ConfigManager

app = Flask(__name__)

# Global variables for services
email_manager = None
embedding_manager = None
ollama_service = None
config_manager = None

def initialize_services():
    """Initialize all services"""
    global email_manager, embedding_manager, ollama_service, config_manager
    
    # Initialize managers
    email_manager = EmailFileManager()
    embedding_manager = EmbeddingFileManager()
    config_manager = ConfigManager()
    
    # Initialize Ollama service
    ollama_config = config_manager.get("ollama", {})
    ollama_service = OllamaEmbeddingService(
        base_url=ollama_config.get("base_url", "http://localhost:11434"),
        model=ollama_config.get("model", "nomic-embed-text"),
        timeout=ollama_config.get("timeout", 30)
    )

def cosine_similarity(a, b):
    """Calculate cosine similarity between two vectors"""
    import math
    
    # Calculate dot product
    dot_product = sum(x * y for x, y in zip(a, b))
    
    # Calculate magnitudes
    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(x * x for x in b))
    
    # Calculate cosine similarity
    if magnitude_a == 0 or magnitude_b == 0:
        return 0
        
    return dot_product / (magnitude_a * magnitude_b)

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

@app.route('/emails', methods=['GET'])
def list_emails():
    """List all emails"""
    try:
        # Get pagination parameters
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        
        # Load emails
        emails = email_manager.load_emails()
        
        # Paginate results
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_emails = emails[start_idx:end_idx]
        
        # Format emails for display
        formatted_emails = []
        for email in paginated_emails:
            formatted_emails.append({
                "id": email.get("id", ""),
                "subject": email.get("subject", "No Subject"),
                "sender": f"{email.get('sender_name', 'Unknown')} <{email.get('sender_email', 'Unknown')}>",
                "received_time": email.get("received_time", "Unknown"),
                "content_preview": email.get("content", "")[:100] + "..." if len(email.get("content", "")) > 100 else email.get("content", ""),
                "attachments": len(email.get("attachments", []))
            })
            
        return jsonify({
            'emails': formatted_emails,
            'total': len(emails),
            'page': page,
            'per_page': per_page
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/email/<email_id>', methods=['GET'])
def get_email(email_id):
    """Get details for a specific email"""
    try:
        email = email_manager.get_email_by_id(email_id)
        if not email:
            return jsonify({'error': 'Email not found'}), 404
            
        return jsonify({'email': email})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/search', methods=['POST'])
def search():
    """Search for emails based on query"""
    try:
        # Get search parameters
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
            
        query = data.get('query', '')
        date_start = data.get('date_start', '')
        date_end = data.get('date_end', '')
        prefix = data.get('prefix', '')
        suffix = data.get('suffix', '')
        top_k = int(data.get('top_k', 10))
        model_name = data.get('model', None)
        
        if not query:
            return jsonify({'error': 'Query is required'}), 400
            
        # Use model from config if not provided
        if not model_name:
            ollama_config = config_manager.get("ollama", {})
            model_name = ollama_config.get("model", "nomic-embed-text")
            
        # Generate embedding for query
        query_embedding = ollama_service.generate_embedding(query, prefix, suffix)
        if not query_embedding:
            return jsonify({'error': 'Failed to generate embedding for query'}), 500
            
        # Load emails with date filtering
        emails = email_manager.load_emails(date_start if date_start else None, 
                                          date_end if date_end else None)
        
        # Calculate similarity scores
        results = []
        for email in emails:
            email_id = email.get("id")
            if not email_id:
                continue
                
            # Load embedding for email
            email_embedding = embedding_manager.load_embedding(email_id, model_name)
            if not email_embedding:
                continue
                
            # Calculate cosine similarity
            similarity = cosine_similarity(query_embedding, email_embedding)
            results.append({
                "email": email,
                "similarity": similarity
            })
            
        # Sort by similarity and return top_k results
        results.sort(key=lambda x: x["similarity"], reverse=True)
        top_results = results[:top_k]
        
        # Format results for display
        formatted_results = []
        for result in top_results:
            email = result["email"]
            formatted_results.append({
                "id": email.get("id", ""),
                "subject": email.get("subject", "No Subject"),
                "sender": f"{email.get('sender_name', 'Unknown')} <{email.get('sender_email', 'Unknown')}>",
                "received_time": email.get("received_time", "Unknown"),
                "content_preview": email.get("content", "")[:200] + "..." if len(email.get("content", "")) > 200 else email.get("content", ""),
                "similarity": round(result["similarity"], 4),
                "attachments": email.get("attachments", [])
            })
            
        return jsonify({'results': formatted_results})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/quit', methods=['POST'])
def quit_server():
    """Quit the server"""
    import os
    import signal
    
    # Try to gracefully shutdown the server
    try:
        # For Windows
        if os.name == 'nt':
            os.kill(os.getpid(), signal.SIGTERM)
        else:
            # For Unix-like systems
            os.kill(os.getpid(), signal.SIGINT)
    except Exception as e:
        pass
    
    return jsonify({'message': 'Server shutting down...'})

def main():
    """Main function to run the REST API server"""
    parser = argparse.ArgumentParser(description="REST API Server for Email Embedding and Search System")
    parser.add_argument("--host", type=str, default="127.0.0.1", 
                       help="Host to run the server on (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, 
                       help="Port to run the server on (default: 5000)")
    parser.add_argument("--debug", action="store_true", 
                       help="Run server in debug mode")
    
    args = parser.parse_args()
    
    # Initialize services
    initialize_services()
    
    # Run the Flask app
    app.run(debug=args.debug, host=args.host, port=args.port)

if __name__ == '__main__':
    main()