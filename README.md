# Email Embedding and Search System

This system extracts emails from Outlook, generates embeddings using Ollama, and provides a search interface for finding relevant emails. All data is stored in local files for easy portability.

## Features

- **Outlook Integration**: Extracts emails directly from Outlook
- **Embedding Generation**: Uses Ollama to generate embeddings for semantic search
- **Local File Storage**: All data stored in local files for portability
- **Configurable Search**: Supports date range filtering and text prefix/suffix
- **Model Flexibility**: Supports multiple Ollama embedding models

## Directory Structure

```
email_search_system/
├── data/
│   ├── emails.json              # Email metadata and content
│   ├── embeddings/              # Embedding storage
│   │   ├── embeddings.index     # Index mapping email IDs to embeddings
│   │   ├── cache/               # Cached embedding files
│   │   └── models/              # Model-specific embeddings
│   ├── attachments/             # Email attachments (future feature)
│   └── indexes/                 # Search indexes (future feature)
├── config/
│   └── settings.json            # Configuration settings
└── logs/                        # System activity logs (future feature)
```

## Installation

1. Install Ollama from https://ollama.ai/
2. Pull the nomic-embed-text model:
   ```
   ollama pull nomic-embed-text
   ```
3. Install required Python packages:
   ```
   pip install pywin32 pandas numpy requests
   ```

## Usage

### Extract Emails

Extract emails from Outlook and store them locally (omit --end-date to extract everything up to now):

```bash
# Up to a specific end date
python main.py --extract --start-date 2025-01-01 --end-date 2025-08-19

# Open-ended: up to the latest
python main.py --extract --start-date 2025-01-01

# Incremental (default): only new emails are added
python main.py --extract --start-date 2025-01-01

# Overwrite: replace existing stored emails with the newly extracted set
python main.py --extract --start-date 2025-01-01 --overwrite
```

### Generate Embeddings

Generate embeddings for stored emails:

```bash
python main.py --embed
```

### Search Emails

Search for relevant emails using semantic search:

```bash
python main.py --search "project meeting notes" --start-date 2025-08-01 --end-date 2025-08-19
```

### Configuration

The system can be configured via `config/settings.json`:

```json
{
  "ollama": {
    "base_url": "http://localhost:11434",
    "model": "nomic-embed-text",
    "auto_pull_models": true,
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
  }
}
```

## Components

### Email File Manager
Handles storage and retrieval of email metadata and content in JSON format.

### Embedding File Manager
Manages binary embedding storage using NumPy files for efficiency.

### Ollama Integration
Provides interface to Ollama service for embedding generation with support for text prefix/suffix.

### Configuration Manager
Manages system configuration and settings.

## Requirements

- Windows with Outlook installed
- Python 3.7+
- Ollama service running locally
- Required Python packages:
  - pywin32
  - pandas
  - numpy
  - requests

## Future Enhancements

- Web interface for email browsing and search
- Attachment processing and storage
- Advanced search filters
- Email threading and conversation grouping
- Performance optimizations for large datasets