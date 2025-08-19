import numpy as np
from data.email_file_manager import EmailFileManager
from data.embedding_file_manager import EmbeddingFileManager
from config.config_manager import ConfigManager

def test_email_storage():
    """Test email file storage functionality"""
    print("Testing email storage...")
    
    # Create email file manager
    email_manager = EmailFileManager()
    
    # Create sample emails
    sample_emails = [
        {
            "id": "email_001",
            "entry_id": "outlook_entry_001",
            "subject": "Meeting Notes",
            "content": "Discussed project timeline and deliverables.",
            "sender_name": "John Doe",
            "sender_email": "john.doe@example.com",
            "received_time": "2025-08-19T10:30:00",
            "conversation_id": "conv_001",
            "attachments": ["notes.pdf"],
            "recipients": [
                {"name": "Jane Smith", "email": "jane.smith@example.com", "type": "TO"}
            ]
        },
        {
            "id": "email_002",
            "entry_id": "outlook_entry_002",
            "subject": "Project Update",
            "content": "Weekly project status update with progress report.",
            "sender_name": "Jane Smith",
            "sender_email": "jane.smith@example.com",
            "received_time": "2025-08-18T14:15:00",
            "conversation_id": "conv_002",
            "attachments": [],
            "recipients": [
                {"name": "John Doe", "email": "john.doe@example.com", "type": "TO"},
                {"name": "Bob Johnson", "email": "bob.johnson@example.com", "type": "CC"}
            ]
        }
    ]
    
    # Save emails
    email_manager.save_emails(sample_emails)
    print(f"Saved {len(sample_emails)} emails")
    
    # Load emails
    loaded_emails = email_manager.load_emails()
    print(f"Loaded {len(loaded_emails)} emails")
    
    # Test email retrieval by ID
    email = email_manager.get_email_by_id("email_001")
    if email:
        print(f"Retrieved email: {email['subject']}")
    else:
        print("Email not found")
        
    # Test email filtering by date
    filtered_emails = email_manager.load_emails(
        date_start="2025-08-18", 
        date_end="2025-08-19"
    )
    print(f"Filtered emails by date: {len(filtered_emails)}")
    
    print("Email storage test completed successfully!\n")

def test_embedding_storage():
    """Test embedding file storage functionality"""
    print("Testing embedding storage...")
    
    # Create embedding file manager
    embedding_manager = EmbeddingFileManager()
    
    # Create sample embeddings
    email_ids = ["email_001", "email_002"]
    embeddings = [
        [0.1, 0.2, 0.3, 0.4, 0.5],
        [0.5, 0.4, 0.3, 0.2, 0.1]
    ]
    
    # Save embeddings
    for email_id, embedding in zip(email_ids, embeddings):
        embedding_manager.save_embedding(email_id, embedding, "nomic-embed-text")
    print(f"Saved {len(email_ids)} embeddings")
    
    # Load embeddings
    loaded_embedding = embedding_manager.load_embedding("email_001", "nomic-embed-text")
    if loaded_embedding:
        print(f"Loaded embedding for email_001: {len(loaded_embedding)} dimensions")
    else:
        print("Embedding not found")
        
    # Test batch operations
    batch_embeddings = embedding_manager.batch_load_embeddings(email_ids, "nomic-embed-text")
    print(f"Batch loaded {len([e for e in batch_embeddings if e is not None])} embeddings")
    
    # List all embeddings
    all_embeddings = embedding_manager.list_embeddings()
    print(f"Total embeddings in system: {len(all_embeddings)}")
    
    print("Embedding storage test completed successfully!\n")

def test_config_manager():
    """Test configuration manager functionality"""
    print("Testing configuration manager...")
    
    # Create config manager
    config_manager = ConfigManager()
    
    # Test getting configuration
    base_url = config_manager.get("ollama.base_url")
    print(f"Ollama base URL: {base_url}")
    
    model = config_manager.get("ollama.model")
    print(f"Default model: {model}")
    
    # Test setting configuration
    config_manager.set("ollama.model", "llama2")
    updated_model = config_manager.get("ollama.model")
    print(f"Updated model: {updated_model}")
    
    # Test search settings
    prefix = config_manager.get("search.prefix_text", "search_query: ")
    print(f"Search prefix: {prefix}")
    
    # Reset to default
    config_manager.reset_to_default()
    reset_model = config_manager.get("ollama.model")
    print(f"Reset model: {reset_model}")
    
    print("Configuration manager test completed successfully!\n")

def main():
    """Run all tests"""
    print("Running file storage system tests...\n")
    
    try:
        test_config_manager()
        test_email_storage()
        test_embedding_storage()
        
        print("All tests completed successfully!")
    except Exception as e:
        print(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()