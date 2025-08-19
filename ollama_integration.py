import requests
import json
from typing import List, Dict, Any, Optional
import time

class OllamaEmbeddingService:
    def __init__(self, base_url: str = "http://localhost:11434", 
                 model: str = "nomic-embed-text", 
                 timeout: int = 30):
        """
        Initialize Ollama embedding service.
        
        Args:
            base_url: Base URL for Ollama service
            model: Model name to use for embeddings
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.timeout = timeout
        self.session = requests.Session()
        
    def check_connection(self) -> bool:
        """Check if Ollama service is accessible"""
        try:
            response = self.session.get(f"{self.base_url}/api/tags", timeout=self.timeout)
            return response.status_code == 200
        except Exception as e:
            print(f"Connection check failed: {e}")
            return False
            
    def list_models(self) -> List[str]:
        """List available models"""
        try:
            response = self.session.get(f"{self.base_url}/api/tags", timeout=self.timeout)
            if response.status_code == 200:
                data = response.json()
                return [model["name"] for model in data.get("models", [])]
            return []
        except Exception as e:
            print(f"Error listing models: {e}")
            return []
            
    def pull_model(self, model_name: str) -> bool:
        """Pull a model if not available"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/pull",
                json={"name": model_name},
                timeout=self.timeout
            )
            return response.status_code == 200
        except Exception as e:
            print(f"Error pulling model {model_name}: {e}")
            return False
            
    def generate_embedding(self, text: str, prefix: str = "", suffix: str = "") -> Optional[List[float]]:
        """
        Generate embedding for text with optional prefix/suffix.
        
        Args:
            text: Text to generate embedding for
            prefix: Prefix to add to text (useful for some models)
            suffix: Suffix to add to text
            
        Returns:
            List of floats representing the embedding, or None if failed
        """
        try:
            # Apply prefix and suffix
            formatted_text = f"{prefix}{text}{suffix}"
            
            # Generate embedding
            response = self.session.post(
                f"{self.base_url}/api/embeddings",
                json={
                    "model": self.model,
                    "prompt": formatted_text
                },
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("embedding")
            else:
                print(f"Embedding generation failed with status {response.status_code}: {response.text}")
                return None
                
        except Exception as e:
            print(f"Error generating embedding: {e}")
            return None
            
    def generate_embeddings_batch(self, texts: List[str], 
                                 prefix: str = "", suffix: str = "") -> List[Optional[List[float]]]:
        """
        Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to generate embeddings for
            prefix: Prefix to add to all texts
            suffix: Suffix to add to all texts
            
        Returns:
            List of embeddings (None for failed generations)
        """
        embeddings = []
        for text in texts:
            embedding = self.generate_embedding(text, prefix, suffix)
            embeddings.append(embedding)
            # Add small delay to avoid overwhelming the service
            time.sleep(0.1)
        return embeddings
        
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current model"""
        try:
            response = self.session.post(
                f"{self.base_url}/api/show",
                json={"name": self.model},
                timeout=self.timeout
            )
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            print(f"Error getting model info: {e}")
            return {}
            
    def set_model(self, model_name: str) -> None:
        """Set the model to use for embeddings"""
        self.model = model_name
        
    def set_base_url(self, base_url: str) -> None:
        """Set the base URL for Ollama service"""
        self.base_url = base_url.rstrip('/')
        
    def format_text_for_model(self, text: str, prefix: str = "", suffix: str = "") -> str:
        """
        Format text according to model requirements.
        
        Args:
            text: Text to format
            prefix: Prefix to add
            suffix: Suffix to add
            
        Returns:
            Formatted text
        """
        return f"{prefix}{text}{suffix}"

# Example usage
if __name__ == "__main__":
    # Create Ollama service instance
    ollama = OllamaEmbeddingService()
    
    # Check connection
    if ollama.check_connection():
        print("Connected to Ollama service")
        
        # List available models
        models = ollama.list_models()
        print(f"Available models: {models}")
        
        # Generate a test embedding
        test_text = "This is a test email about project updates and meeting notes."
        embedding = ollama.generate_embedding(
            text=test_text,
            prefix="search_query: "
        )
        
        if embedding:
            print(f"Generated embedding with {len(embedding)} dimensions")
            print(f"First 5 values: {embedding[:5]}")
        else:
            print("Failed to generate embedding")
            
    else:
        print("Could not connect to Ollama service")
        print("Please make sure Ollama is running at http://localhost:11434")