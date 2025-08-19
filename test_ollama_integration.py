import sys
import os

# Add the current directory to the Python path
sys.path.append(os.path.dirname(__file__))

from ollama_integration import OllamaEmbeddingService
from config.config_manager import ConfigManager

def test_ollama_integration():
    """Test Ollama integration with prefix/suffix functionality"""
    print("Testing Ollama integration...")
    
    # Load configuration
    config_manager = ConfigManager()
    ollama_config = config_manager.get("ollama", {})
    
    # Create Ollama service instance
    ollama = OllamaEmbeddingService(
        base_url=ollama_config.get("base_url", "http://localhost:11434"),
        model=ollama_config.get("model", "nomic-embed-text"),
        timeout=ollama_config.get("timeout", 30)
    )
    
    # Check connection
    print("Checking Ollama connection...")
    if ollama.check_connection():
        print("SUCCESS: Connected to Ollama service")
        
        # List available models
        print("Listing available models...")
        models = ollama.list_models()
        print(f"Available models: {models}")
        
        # Test text formatting with prefix/suffix
        test_text = "Meeting notes from project planning session"
        prefix = config_manager.get("search.prefix_text", "search_query: ")
        suffix = config_manager.get("search.suffix_text", "")
        
        formatted_text = ollama.format_text_for_model(test_text, prefix, suffix)
        print(f"Original text: {test_text}")
        print(f"Formatted text: {formatted_text}")
        
        # Test embedding generation
        print("Generating embedding...")
        embedding = ollama.generate_embedding(test_text, prefix, suffix)
        
        if embedding:
            print(f"SUCCESS: Generated embedding with {len(embedding)} dimensions")
            print(f"First 5 values: {[round(val, 4) for val in embedding[:5]]}")
        else:
            print("FAILED: Failed to generate embedding")
            
        # Test batch embedding generation
        print("Testing batch embedding generation...")
        test_texts = [
            "Project status update meeting notes",
            "Budget approval request for Q4",
            "Client feedback on deliverables"
        ]
        
        batch_embeddings = ollama.generate_embeddings_batch(test_texts, prefix, suffix)
        successful_embeddings = [e for e in batch_embeddings if e is not None]
        print(f"Generated {len(successful_embeddings)} embeddings out of {len(test_texts)}")
        
        # Test model info
        print("Getting model information...")
        model_info = ollama.get_model_info()
        if model_info:
            print("SUCCESS: Retrieved model information")
        else:
            print("Could not retrieve model information")
            
    else:
        print("FAILED: Could not connect to Ollama service")
        print("Please make sure Ollama is running at http://localhost:11434")
        print("You can download Ollama from https://ollama.ai/")
        
    print("Ollama integration test completed!\n")

def test_model_pull():
    """Test model pulling functionality"""
    print("Testing model pulling...")
    
    # Load configuration
    config_manager = ConfigManager()
    ollama_config = config_manager.get("ollama", {})
    
    # Create Ollama service instance
    ollama = OllamaEmbeddingService(
        base_url=ollama_config.get("base_url", "http://localhost:11434"),
        model=ollama_config.get("model", "nomic-embed-text")
    )
    
    # Try to pull a model
    model_name = "nomic-embed-text"
    print(f"Attempting to pull model: {model_name}")
    
    if ollama.check_connection():
        success = ollama.pull_model(model_name)
        if success:
            print(f"SUCCESS: Successfully pulled model: {model_name}")
        else:
            print(f"FAILED: Failed to pull model: {model_name}")
    else:
        print("Cannot test model pulling without Ollama connection")

def main():
    """Run Ollama integration tests"""
    print("Running Ollama integration tests...\n")
    
    try:
        test_ollama_integration()
        test_model_pull()
        print("All Ollama integration tests completed!")
    except Exception as e:
        print(f"Tests failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()