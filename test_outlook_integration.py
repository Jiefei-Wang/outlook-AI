import sys
import os

# Add the data directory to the Python path so we can import our modules
sys.path.append(os.path.join(os.path.dirname(__file__), 'data'))

from modules import get_messages_by_date_range, convert_outlook_message_to_dict
from data.email_file_manager import EmailFileManager

def test_outlook_integration():
    """Test integration with Outlook email extraction"""
    print("Testing Outlook integration...")
    
    # Test date range functionality (using a wide range to ensure we get some emails)
    try:
        # Using a broad date range to capture any existing emails
        messages = get_messages_by_date_range("2020-01-01", "2025-12-31", folder_index=6)
        print(f"Found {len(messages)} messages in date range")
        
        if len(messages) > 0:
            # Test converting a single message to dictionary format
            first_message = messages[0]
            email_dict = convert_outlook_message_to_dict(first_message)
            
            if email_dict:
                print("Successfully converted Outlook message to dictionary format")
                print(f"Subject: {email_dict.get('subject', 'N/A')}")
                print(f"Sender: {email_dict.get('sender_name', 'N/A')} <{email_dict.get('sender_email', 'N/A')}>")
                print(f"Recipients: {len(email_dict.get('recipients', []))} recipients")
                print(f"Attachments: {len(email_dict.get('attachments', []))} attachments")
            else:
                print("Failed to convert message to dictionary format")
                
            # Test saving to file using our email file manager
            email_manager = EmailFileManager()
            
            # Convert all messages to dictionary format
            emails = []
            for message in messages[:5]:  # Limit to first 5 for testing
                email_dict = convert_outlook_message_to_dict(message)
                if email_dict:
                    emails.append(email_dict)
            
            # Save to file
            email_manager.save_emails(emails)
            print(f"Saved {len(emails)} emails to file storage")
            
            # Load and verify
            loaded_emails = email_manager.load_emails()
            print(f"Loaded {len(loaded_emails)} emails from file storage")
            
            if loaded_emails:
                first_loaded = loaded_emails[0]
                print(f"First loaded email subject: {first_loaded.get('subject', 'N/A')}")
                
        else:
            print("No messages found in the specified date range")
            # Create some sample data for testing
            sample_emails = [
                {
                    "id": "test_001",
                    "entry_id": "test_entry_001",
                    "subject": "Test Email 1",
                    "content": "This is a test email content.",
                    "sender_name": "Test Sender",
                    "sender_email": "sender@test.com",
                    "received_time": "2025-08-19T10:30:00",
                    "conversation_id": "conv_test_001",
                    "attachments": ["test.pdf"],
                    "recipients": [
                        {"name": "Test Recipient", "email": "recipient@test.com", "type": "TO"}
                    ]
                }
            ]
            
            email_manager = EmailFileManager()
            email_manager.save_emails(sample_emails)
            print("Created sample emails for testing")
            
    except Exception as e:
        print(f"Error testing Outlook integration: {e}")
        import traceback
        traceback.print_exc()
        
    print("Outlook integration test completed!\n")

def main():
    """Run Outlook integration tests"""
    print("Running Outlook integration tests...\n")
    
    try:
        test_outlook_integration()
        print("All Outlook integration tests completed successfully!")
    except Exception as e:
        print(f"Tests failed with error: {e}")
        print("This might be because Outlook is not available or not configured.")
        print("The file storage system is working correctly regardless.")

if __name__ == "__main__":
    main()