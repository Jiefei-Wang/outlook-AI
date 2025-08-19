from flask import Flask, render_template, request, jsonify
import os
import sys
import datetime
import re
from datetime import datetime, timezone, timedelta

# Add the current directory to the Python path
sys.path.append(os.path.dirname(__file__))

from data.email_file_manager import EmailFileManager
from data.embedding_file_manager import EmbeddingFileManager
from ollama_integration import OllamaEmbeddingService
from config.config_manager import ConfigManager

app = Flask(__name__, template_folder='templates')

# Global variables for services
email_manager = None
embedding_manager = None
ollama_service = None
config_manager = None

# Special filter patterns
SPECIAL_FILTERS = {
    "has:attachment": re.compile(r'has:attachment'),
    "from": re.compile(r'from:([^\s]+)'),
    "to": re.compile(r'to:([^\s]+)')
}

def parse_special_filters(query_text):
    """
    Parse special filters from the query text and return a dictionary of filters and the cleaned query
    
    Args:
        query_text (str): The original query text
        
    Returns:
        tuple: (cleaned_query, filters_dict) where filters_dict contains extracted filters
    """
    filters = {}
    cleaned_query = query_text
    
    # Extract has:attachment
    if SPECIAL_FILTERS["has:attachment"].search(query_text):
        filters["has_attachment"] = True
        cleaned_query = re.sub(r'has:attachment', '', cleaned_query).strip()
    
    # Extract multiple from:X patterns
    from_matches = re.finditer(r'from:([^\s]+)', query_text)
    from_values = []
    for match in from_matches:
        from_values.append(match.group(1).lower())
    if from_values:
        filters["from"] = from_values
        # We'll keep the from: in the query text for semantic search relevance
    
    # Extract multiple to:X patterns
    to_matches = re.finditer(r'to:([^\s]+)', query_text)
    to_values = []
    for match in to_matches:
        to_values.append(match.group(1).lower())
    if to_values:
        filters["to"] = to_values
        # We'll keep the to: in the query text for semantic search relevance
    
    return cleaned_query, filters

def apply_special_filters(emails, filters):
    """
    Apply special filters to a list of emails with fuzzy matching for names
    
    Args:
        emails (list): List of email dictionaries
        filters (dict): Dictionary of filters extracted from query
        
    Returns:
        list: Filtered list of emails
    """
    if not filters:
        return emails
        
    filtered_emails = emails
    
    # Filter by has_attachment
    if filters.get("has_attachment"):
        filtered_emails = [email for email in filtered_emails if email.get("attachments") and len(email.get("attachments", [])) > 0]
    
    # Filter by sender (from) with fuzzy matching
    if "from" in filters:
        from_filters = filters["from"]
        filtered_by_from = []
        
        for email in filtered_emails:
            sender_email = email.get("sender_email", "").lower()
            sender_name = email.get("sender_name", "").lower()
            
            # Check if any of the from filters match
            for from_filter in from_filters:
                if (sender_email and from_filter in sender_email) or (sender_name and from_filter in sender_name):
                    filtered_by_from.append(email)
                    break
        
        filtered_emails = filtered_by_from
    
    # Filter by recipient (to) with fuzzy matching
    if "to" in filters:
        to_filters = filters["to"]
        filtered_by_to = []
        
        for email in filtered_emails:
            recipients = email.get("recipients", [])
            
            # Check each recipient against all to filters
            for to_filter in to_filters:
                found_match = False
                
                for recipient in recipients:
                    recipient_email = recipient.get("email", "").lower()
                    recipient_name = recipient.get("name", "").lower()
                    
                    if (recipient_email and to_filter in recipient_email) or (recipient_name and to_filter in recipient_name):
                        filtered_by_to.append(email)
                        found_match = True
                        break
                
                if found_match:
                    break
        
        filtered_emails = filtered_by_to
    
    return filtered_emails

def format_received_time(timestamp_str):
    """
    Format the received time as HH:MM if within 24 hours, or YY-MM-DD otherwise
    
    Args:
        timestamp_str (str): ISO-format timestamp string
        
    Returns:
        str: Formatted time string
    """
    try:
        # Parse the ISO format timestamp
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        
        # Get current time in UTC
        now = datetime.now(timezone.utc)
        
        # Calculate time difference in hours
        time_diff = (now - timestamp).total_seconds() / 3600
        
        # Check if the timestamp is within 24 hours
        if time_diff < 24:
            # Format as HH:MM
            return timestamp.strftime('%H:%M')
        else:
            # Format as YY-MM-DD
            return timestamp.strftime('%y-%m-%d')
    except (ValueError, TypeError, AttributeError):
        # Return the original string if parsing fails
        return timestamp_str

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

@app.route('/')
def index():
    """Main search page"""
    # Get user preferences
    user_prefs = config_manager.get_user_preferences()
    return render_template('index.html', user_prefs=user_prefs)

@app.route('/search', methods=['POST'])
def search():
    """Search for emails based on query"""
    try:
        # Get search parameters
        original_query = request.form.get('query', '')
        date_start = request.form.get('date_start', '')
        date_end = request.form.get('date_end', '')
        prefix = request.form.get('prefix', '')
        suffix = request.form.get('suffix', '')
        top_k = int(request.form.get('top_k', 10))
        
        # Parse special filters and clean query for embedding search
        cleaned_query, special_filters = parse_special_filters(original_query)
        
        # Save user preferences (including the last search query)
        config_manager.update_user_preferences(
            last_search_query=original_query,
            last_date_start=date_start,
            last_date_end=date_end,
            last_prefix=prefix,
            last_suffix=suffix,
            last_top_k=top_k
        )
        
        if not original_query:
            return jsonify({'error': 'Query is required'}), 400
            
        # Load emails with date filtering
        emails = email_manager.load_emails(date_start if date_start else None, 
                                          date_end if date_end else None)
        
        # Apply special filters first to reduce computation needs
        filtered_emails = apply_special_filters(emails, special_filters)
        
        # If we have no query text after removing filters, return the filtered results directly
        if not cleaned_query.strip() and special_filters:
            # No semantic search needed, return filtered results sorted by date
            filtered_emails.sort(key=lambda x: x.get("received_time", ""), reverse=True)
            results = [{"email": email, "similarity": 1.0} for email in filtered_emails[:top_k]]
        else:
            # Generate embedding for cleaned query for semantic search
            query_embedding = ollama_service.generate_embedding(cleaned_query, prefix, suffix)
            if not query_embedding:
                return jsonify({'error': 'Failed to generate embedding for query'}), 500
                
            # Calculate similarity scores on filtered emails
            results = []
            for email in filtered_emails:
                email_id = email.get("id")
                if not email_id:
                    continue
                    
                # Load embedding for email
                email_embedding = embedding_manager.load_embedding(email_id)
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
                "received_time": format_received_time(email.get("received_time", "Unknown")),
                "raw_received_time": email.get("received_time", "Unknown"),  # Keep original for sorting
                "content_preview": email.get("content", "")[:200] + "..." if len(email.get("content", "")) > 200 else email.get("content", ""),
                "similarity": round(result["similarity"], 4),
                "attachments": email.get("attachments", [])
            })
            
        return jsonify({'results': formatted_results})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/emails')
def list_emails():
    """List all emails"""
    try:
        # Get pagination parameters
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        
        # Load emails
        emails = email_manager.load_emails()
        # Sort by received_time descending (assuming ISO format or sortable string)
        emails.sort(key=lambda e: e.get('received_time', ''), reverse=True)
        # No pagination for default list (show all)
        formatted_emails = []
        for email in emails:
            formatted_emails.append({
                "id": email.get("id", ""),
                "subject": email.get("subject", "No Subject"),
                "sender": f"{email.get('sender_name', 'Unknown')} <{email.get('sender_email', 'Unknown')}>",
                "sender_name": email.get('sender_name', 'Unknown'),
                "sender_email": email.get('sender_email', 'Unknown'),
                "received_time": format_received_time(email.get("received_time", "Unknown")),
                "raw_received_time": email.get("received_time", "Unknown"),  # Keep original for sorting
                "content_preview": email.get("content", "")[:100] + "..." if len(email.get("content", "")) > 100 else email.get("content", ""),
                "content": email.get("content", ""),
                "attachments": email.get("attachments", [])
            })
        return jsonify({
            'emails': formatted_emails,
            'total': len(emails)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/email/<email_id>')
def get_email(email_id):
    """Get details for a specific email"""
    try:
        email = email_manager.get_email_by_id(email_id)
        if not email:
            return jsonify({'error': 'Email not found'}), 404
        
        # Add formatted received time to the email object
        if "received_time" in email:
            email["formatted_received_time"] = format_received_time(email["received_time"])
            
        return jsonify({'email': email})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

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

@app.route('/quit', methods=['POST'])
def quit_server():
    """Quit the server"""
    import os
    import sys
    
    # Try to gracefully shutdown the server
    try:
        # Use sys.exit() to terminate the process
        func = request.environ.get('werkzeug.server.shutdown')
        if func is None:
            # If running in a development server, we can use this approach
            import threading
            import time
            
            def shutdown_server():
                time.sleep(1)  # Give time for response to be sent
                os._exit(0)
            
            threading.Thread(target=shutdown_server).start()
            return jsonify({'message': 'Server shutting down...'})
        else:
            func()
            return jsonify({'message': 'Server shutting down...'})
    except Exception as e:
        # Fallback: use os._exit() to force terminate
        import threading
        import time
        
        def force_shutdown():
            time.sleep(1)  # Give time for response to be sent
            os._exit(0)
        
        threading.Thread(target=force_shutdown).start()
        return jsonify({'message': 'Server shutting down...'})


# Ensure services are initialized before first request
@app.before_first_request
def ensure_services_initialized():
    global email_manager, embedding_manager, ollama_service, config_manager
    if any(x is None for x in [email_manager, embedding_manager, ollama_service, config_manager]):
        initialize_services()

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)