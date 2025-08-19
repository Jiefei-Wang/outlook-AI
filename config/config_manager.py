import json
import os
from typing import Dict, Any, Optional

class ConfigManager:
    def __init__(self, config_file="./config/settings.json"):
        self.config_file = config_file
        self.default_config = {
            "ollama": {
                "base_url": "http://localhost:11434",
                "model": "nomic-embed-text",
                "auto_pull_models": True,
                "timeout": 30
            },
            "storage": {
                "data_directory": "./data",
                "email_file": "./data/emails.json",
                "embedding_directory": "./data/embeddings",
                "attachment_directory": "./data/attachments",
                "index_directory": "./data/indexes"
            },
            "search": {
                "default_date_range": 30,
                "prefix_text": "",
                "suffix_text": ""
            },
            "ui": {
                "theme": "light",
                "results_per_page": 20
            },
            "user_preferences": {
                "last_search_query": "",
                "last_date_start": "",
                "last_date_end": "",
                "last_prefix": "",
                "last_suffix": "",
                "last_top_k": 10
            }
        }
        self.config = self.load_config()
        
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file or create default config"""
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                return json.load(f)
        else:
            # Create default config file
            self.save_config(self.default_config)
            return self.default_config
            
    def save_config(self, config: Optional[Dict[str, Any]] = None) -> None:
        """Save configuration to JSON file"""
        config_to_save = config if config is not None else self.config
        
        # Ensure config directory exists
        config_dir = os.path.dirname(self.config_file)
        if config_dir:
            os.makedirs(config_dir, exist_ok=True)
            
        with open(self.config_file, 'w') as f:
            json.dump(config_to_save, f, indent=2)
            
    def get(self, key_path: str, default=None) -> Any:
        """Get configuration value using dot notation (e.g., 'ollama.base_url')"""
        keys = key_path.split('.')
        value = self.config
        
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
            
    def set(self, key_path: str, value: Any) -> None:
        """Set configuration value using dot notation"""
        keys = key_path.split('.')
        config_ref = self.config
        
        # Navigate to the parent of the target key
        for key in keys[:-1]:
            if key not in config_ref:
                config_ref[key] = {}
            config_ref = config_ref[key]
            
        # Set the value
        config_ref[keys[-1]] = value
        
        # Save the updated configuration
        self.save_config()
        
    def get_storage_path(self, path_type: str) -> str:
        """Get appropriate file path based on configuration"""
        storage_config = self.config.get("storage", {})
        return storage_config.get(path_type, self.default_config["storage"].get(path_type))
        
    def validate_paths(self) -> Dict[str, bool]:
        """Validate that all required paths exist and are accessible"""
        storage_config = self.config.get("storage", {})
        results = {}
        
        # Check data directory
        data_dir = storage_config.get("data_directory", "./data")
        results["data_directory"] = os.path.exists(data_dir) and os.access(data_dir, os.W_OK)
        
        # Check email file directory
        email_file = storage_config.get("email_file", "./data/emails.json")
        email_dir = os.path.dirname(email_file)
        results["email_directory"] = os.path.exists(email_dir) and os.access(email_dir, os.W_OK)
        
        # Check embedding directory
        embedding_dir = storage_config.get("embedding_directory", "./data/embeddings")
        results["embedding_directory"] = os.path.exists(embedding_dir) and os.access(embedding_dir, os.W_OK)
        
        # Check attachment directory
        attachment_dir = storage_config.get("attachment_directory", "./data/attachments")
        results["attachment_directory"] = os.path.exists(attachment_dir) and os.access(attachment_dir, os.W_OK)
        
        return results
        
    def reset_to_default(self) -> None:
        """Reset configuration to default values"""
        self.config = self.default_config.copy()
        self.save_config()
        
    def update_ollama_settings(self, base_url: Optional[str] = None, model: Optional[str] = None, 
                              auto_pull: Optional[bool] = None, timeout: Optional[int] = None) -> None:
        """Update Ollama connection settings"""
        if base_url is not None:
            self.set("ollama.base_url", base_url)
        if model is not None:
            self.set("ollama.model", model)
        if auto_pull is not None:
            self.set("ollama.auto_pull_models", auto_pull)
        if timeout is not None:
            self.set("ollama.timeout", timeout)
            
    def update_search_settings(self, default_date_range: Optional[int] = None, 
                              prefix_text: Optional[str] = None, suffix_text: Optional[str] = None) -> None:
        """Update search behavior settings"""
        if default_date_range is not None:
            self.set("search.default_date_range", default_date_range)
        if prefix_text is not None:
            self.set("search.prefix_text", prefix_text)
        if suffix_text is not None:
            self.set("search.suffix_text", suffix_text)
            
    def update_user_preferences(self, **kwargs) -> None:
        """Update user preferences"""
        for key, value in kwargs.items():
            self.set(f"user_preferences.{key}", value)
            
    def get_user_preferences(self) -> Dict[str, Any]:
        """Get user preferences"""
        return self.config.get("user_preferences", {})