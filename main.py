#!/usr/bin/env python3
"""
Main script for the email embedding and search system.
This script extracts emails from Outlook, generates embeddings using Ollama,
and stores everything in a local file system for easy portability.
"""

import sys
import os
import argparse
from datetime import datetime, timedelta

# Add the current directory to the Python path
sys.path.append(os.path.dirname(__file__))

from modules import get_messages_by_date_range, convert_outlook_message_to_dict
from data.email_file_manager import EmailFileManager
from data.embedding_file_manager import EmbeddingFileManager
from ollama_integration import OllamaEmbeddingService
from config.config_manager import ConfigManager

def extract_and_store_emails(date_start=None, date_end=None, folder_index=6):
    """
    Extract emails from Outlook and store them in the local file system.
    
    Args:
        date_start: Start date string in format "YYYY-MM-DD" (default: 30 days ago)
        date_end: End date string in format "YYYY-MM-DD" (default: today)
        folder_index: Outlook folder index (6 for inbox)
        
    Returns:
        int: Number of emails processed
    """
    # Set default dates if not provided
    if not date_start:
        date_start = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    if not date_end:
        date_end = datetime.now().strftime("%Y-%m-%d")
        
    print(f"Extracting emails from {date_start} to {date_end}...")
    
    # Get messages from Outlook
    try:
        messages = get_messages_by_date_range(date_start, date_end, folder_index)
        print(f"Found {len(messages)} messages in date range")
    except Exception as e:
        print(f"Error extracting emails from Outlook: {e}")
        return 0
        
    # Convert messages to dictionary format
    emails = []
    for message in messages:
        email_dict = convert_outlook_message_to_dict(message)
        if email_dict:
            emails.append(email_dict)
            
    print(f"Converted {len(emails)} messages to dictionary format")
    
    # Save emails to file storage
    email_manager = EmailFileManager()
    email_manager.save_emails(emails)
    print(f"Saved {len(emails)} emails to file storage")
    
    return len(emails)

def generate_and_store_embeddings(model_name=None, prefix="", suffix=""):
    """
    Generate embeddings for stored emails and save them.
    
    Args:
        model_name: Name of the Ollama model to use (default: from config)
        prefix: Prefix to add to text for embedding
        suffix: Suffix to add to text for embedding
        
    Returns:
        int: Number of embeddings generated
    """
    # Load configuration
    config_manager = ConfigManager()
    
    # Set up Ollama service
    ollama_config = config_manager.get("ollama", {})
    if not model_name:
        model_name = ollama_config.get("model", "nomic-embed-text")
        
    ollama = OllamaEmbeddingService(
        base_url=ollama_config.get("base_url", "http://localhost:11434"),
        model=model_name,
        timeout=ollama_config.get("timeout", 30)
    )
    
    # Check Ollama connection
    if not ollama.check_connection():
        print("ERROR: Cannot connect to Ollama service")
        print("Please make sure Ollama is running at http://localhost:11434")
        return 0
        
    # Pull model if needed
    if ollama_config.get("auto_pull_models", True):
        print(f"Checking if model '{model_name}' is available...")
        models = ollama.list_models()
        if model_name not in models and f"{model_name}:latest" not in models:
            print(f"Model '{model_name}' not found, pulling...")
            if not ollama.pull_model(model_name):
                print(f"ERROR: Failed to pull model '{model_name}'")
                return 0
            print(f"Successfully pulled model '{model_name}'")
    
    # Load emails from file storage
    email_manager = EmailFileManager()
    emails = email_manager.load_emails()
    print(f"Loaded {len(emails)} emails for embedding generation")
    
    # Generate embeddings
    embedding_manager = EmbeddingFileManager()
    generated_count = 0
    
    for i, email in enumerate(emails):
        email_id = email.get("id")
        if not email_id:
            continue
            
        # Check if embedding already exists
        existing_embedding = embedding_manager.get_embedding_metadata(email_id, model_name)
        if existing_embedding:
            print(f"Skipping email {i+1}/{len(emails)} - embedding already exists")
            continue
            
        # Prepare text for embedding
        subject = email.get("subject", "")
        content = email.get("content", "")
        # Combine subject and content for better embeddings
        text_for_embedding = f"{subject}\n\n{content}"
        
        # Generate embedding
        print(f"Generating embedding for email {i+1}/{len(emails)}...")
        embedding = ollama.generate_embedding(text_for_embedding, prefix, suffix)
        
        if embedding:
            # Save embedding
            embedding_manager.save_embedding(email_id, embedding, model_name)
            generated_count += 1
            print(f"Successfully generated embedding for email {email_id}")
        else:
            print(f"Failed to generate embedding for email {email_id}")
            
    print(f"Generated {generated_count} embeddings")
    return generated_count

def search_emails(query, date_start=None, date_end=None, model_name=None, 
                 prefix="", suffix="", top_k=10):
    """
    Search for relevant emails using embeddings.
    
    Args:
        query: Search query text
        date_start: Start date for filtering (optional)
        date_end: End date for filtering (optional)
        model_name: Name of the Ollama model to use (default: from config)
        prefix: Prefix to add to query for embedding
        suffix: Suffix to add to query for embedding
        top_k: Number of top results to return
        
    Returns:
        list: List of relevant emails with similarity scores
    """
    # Load configuration
    config_manager = ConfigManager()
    
    # Set up Ollama service
    ollama_config = config_manager.get("ollama", {})
    if not model_name:
        model_name = ollama_config.get("model", "nomic-embed-text")
        
    ollama = OllamaEmbeddingService(
        base_url=ollama_config.get("base_url", "http://localhost:11434"),
        model=model_name,
        timeout=ollama_config.get("timeout", 30)
    )
    
    # Check Ollama connection
    if not ollama.check_connection():
        print("ERROR: Cannot connect to Ollama service")
        print("Please make sure Ollama is running at http://localhost:11434")
        return []
        
    # Generate embedding for query
    print(f"Generating embedding for query: {query}")
    query_embedding = ollama.generate_embedding(query, prefix, suffix)
    
    if not query_embedding:
        print("ERROR: Failed to generate embedding for query")
        return []
        
    # Load emails from file storage
    email_manager = EmailFileManager()
    emails = email_manager.load_emails(date_start, date_end)
    print(f"Loaded {len(emails)} emails for search")
    
    # Load embeddings
    embedding_manager = EmbeddingFileManager()
    results = []
    
    # Calculate similarity scores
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
    return results[:top_k]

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

def main():
    """Main function to run the email embedding and search system"""
    parser = argparse.ArgumentParser(description="Email Embedding and Search System")
    parser.add_argument("--extract", action="store_true", 
                       help="Extract emails from Outlook and store them")
    parser.add_argument("--embed", action="store_true", 
                       help="Generate embeddings for stored emails")
    parser.add_argument("--search", type=str, 
                       help="Search for emails using a query")
    parser.add_argument("--start-date", type=str, 
                       help="Start date for email extraction/search (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, 
                       help="End date for email extraction/search (YYYY-MM-DD)")
    parser.add_argument("--model", type=str, 
                       help="Ollama model to use for embeddings")
    parser.add_argument("--prefix", type=str, default="", 
                       help="Prefix to add to text for embedding")
    parser.add_argument("--suffix", type=str, default="", 
                       help="Suffix to add to text for embedding")
    parser.add_argument("--top-k", type=int, default=10, 
                       help="Number of search results to return (default: 10)")
    
    args = parser.parse_args()
    
    # Load configuration
    config_manager = ConfigManager()
    
    # Apply search prefix/suffix from config if not provided
    if not args.prefix:
        args.prefix = config_manager.get("search.prefix_text", "")
    if not args.suffix:
        args.suffix = config_manager.get("search.suffix_text", "")
    
    # Execute requested actions
    if args.extract:
        extract_and_store_emails(args.start_date, args.end_date)
        
    if args.embed:
        generate_and_store_embeddings(args.model, args.prefix, args.suffix)
        
    if args.search:
        results = search_emails(
            args.search, 
            args.start_date, 
            args.end_date, 
            args.model, 
            args.prefix, 
            args.suffix, 
            args.top_k
        )
        
        print(f"\nTop {len(results)} results for query '{args.search}':")
        print("-" * 80)
        for i, result in enumerate(results, 1):
            email = result["email"]
            similarity = result["similarity"]
            subject = email.get("subject", "No Subject")
            sender = email.get("sender_name", "Unknown Sender")
            print(f"{i}. [{similarity:.4f}] {subject}")
            print(f"   From: {sender}")
            print(f"   ID: {email.get('id', 'N/A')[:20]}...")
            print()
            
    if not any([args.extract, args.embed, args.search]):
        # Show help if no action specified
        parser.print_help()

if __name__ == "__main__":
    main()