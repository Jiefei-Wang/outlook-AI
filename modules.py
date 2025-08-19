import win32com.client
import pandas as pd
from datetime import datetime
import json
import os
from typing import List, Dict, Any, Tuple
import re

# --- Sender normalization helpers ---
EXCHANGE_ADDR_PATTERN = re.compile(r"^/o=.+/ou=.+/cn=Recipients/cn=.+", re.IGNORECASE)

def extract_smtp_from_exchange_address(address: str) -> str:
    """Attempt to derive an SMTP-like address from an Exchange DN.
    If not possible, return empty string.
    """
    if not address:
        return ""
    # Some Outlook objects expose Sender.GetExchangeUser().PrimarySmtpAddress, but not here.
    # Without COM calls, we can't resolve; return empty and rely on display name.
    if EXCHANGE_ADDR_PATTERN.match(address):
        return ""
    # If it's already an SMTP address, just return it
    if "@" in address:
        return address
    return ""

def clean_display_name(name: str) -> str:
    if not name:
        return ""
    # Remove Exchange org suffix if accidentally appended
    name = re.sub(r"\s*</o=.*$", "", name, flags=re.IGNORECASE)
    return name.strip()

def normalize_sender(display_name: str | None, address: str | None) -> tuple[str, str]:
    """Normalize sender display name and email.
    - If address looks like Exchange DN, keep name as-is (cleaned) and leave email blank.
    - If address looks like SMTP, keep it.
    - If display name includes an email in angle brackets, split it.
    """
    name = clean_display_name(display_name or "")
    addr = address or ""

    # If name has 'Name <email@domain>' pattern
    m = re.match(r"^(.+?)\s*<([^>]+)>$", name)
    if m:
        name = m.group(1).strip()
        if not addr:
            candidate = m.group(2).strip()
            addr = candidate if "@" in candidate else addr

    # If address is already SMTP
    if "@" in addr and not EXCHANGE_ADDR_PATTERN.match(addr):
        return name, addr

    # Try to derive SMTP from exchange address if possible (best-effort)
    derived = extract_smtp_from_exchange_address(addr)
    if derived:
        return name, derived

    # As a last resort, put exchange DN into sender_email if we truly have nothing else
    # But prefer leaving it empty to avoid polluting UI; the UI shows sender (name + email)
    return name, ""

def create_emails_dataframe(messages_list):
    """
    Create a pandas DataFrame from a list of Outlook messages.
    
    Args:
        messages_list: List of Outlook message objects
        
    Returns:
        pandas.DataFrame: DataFrame with email information
    """
    # Create lists to store data for DataFrame
    email_ids = []
    email_subjects = []
    email_contents = []
    attachment_names = []
    received_times = []
    conversation_ids = []
    sender_names = []
    sender_emails = []
    recipient_lists = []
    
    # Process each message
    for message in messages_list:
        try:
            # Get email ID (EntryID)
            email_id = message.EntryID
            email_ids.append(email_id)
            
            # Get email subject
            subject = message.Subject if hasattr(message, 'Subject') else ""
            email_subjects.append(subject)
            
            # Get email content (body)
            content = message.Body if hasattr(message, 'Body') else ""
            email_contents.append(content)
            
            # Get attachment names
            attachments = []
            if message.Attachments.Count > 0:
                for attachment in message.Attachments:
                    attachments.append(attachment.FileName)
            attachment_list = ", ".join(attachments) if attachments else ""
            attachment_names.append(attachment_list)
            
            # Get received time
            received_time = None
            if hasattr(message, 'ReceivedTime'):
                try:
                    # Convert pywintypes.datetime to regular datetime to avoid timezone issues
                    raw_time = message.ReceivedTime
                    if raw_time is not None:
                        # Extract basic datetime components without timezone
                        received_time = datetime(
                            raw_time.year,
                            raw_time.month, 
                            raw_time.day,
                            raw_time.hour,
                            raw_time.minute,
                            raw_time.second
                        )
                except:
                    received_time = None
            received_times.append(received_time)
            
            # Get conversation ID
            conversation_id = message.ConversationID if hasattr(message, 'ConversationID') else ""
            conversation_ids.append(conversation_id)
            
            # Get sender information
            sender_name = ""
            sender_email = ""
            if hasattr(message, 'Sender'):
                sender = message.Sender
                if hasattr(sender, 'Name'):
                    sender_name = sender.Name
                if hasattr(sender, 'Address'):
                    sender_email = sender.Address
                elif hasattr(message, 'SenderEmailAddress'):
                    sender_email = message.SenderEmailAddress
            elif hasattr(message, 'SenderName'):
                sender_name = message.SenderName
                if hasattr(message, 'SenderEmailAddress'):
                    sender_email = message.SenderEmailAddress
                    
            sender_names.append(sender_name)
            sender_emails.append(sender_email)
            
            # Get recipient information
            recipients = []
            if hasattr(message, 'Recipients'):
                for recipient in message.Recipients:
                    try:
                        recipient_info = {
                            "name": recipient.Name if hasattr(recipient, 'Name') else "",
                            "email": recipient.Address if hasattr(recipient, 'Address') else "",
                            "type": "TO"  # Default to TO
                        }
                        recipients.append(recipient_info)
                    except:
                        continue
                        
            # Also check for To, CC, BCC recipients
            if hasattr(message, 'To'):
                to_recipients = extract_recipients_from_field(message.To, "TO")
                recipients.extend(to_recipients)
                
            if hasattr(message, 'CC'):
                cc_recipients = extract_recipients_from_field(message.CC, "CC")
                recipients.extend(cc_recipients)
                
            recipient_lists.append(recipients)
            
        except Exception as e:
            print(f"Error processing message: {e}")
            continue
    
    # Create pandas DataFrame
    df = pd.DataFrame({
        'ID': email_ids,
        'Subject': email_subjects,
        'Content': email_contents,
        'Attachments': attachment_names,
        'ReceivedTime': received_times,
        'ConversationID': conversation_ids,
        'SenderName': sender_names,
        'SenderEmail': sender_emails,
        'Recipients': recipient_lists
    })
    
    return df

def extract_recipients_from_field(field_value, recipient_type):
    """Extract recipients from a field like To, CC, or BCC"""
    recipients = []
    if field_value:
        # Simple parsing - in a real implementation, you might want more sophisticated parsing
        emails = field_value.split(';')
        for email in emails:
            email = email.strip()
            if email:
                recipients.append({
                    "name": email.split('@')[0] if '@' in email else email,
                    "email": email,
                    "type": recipient_type
                })
    return recipients

def get_message_ids_by_date_range(date_start, date_end=None, folder_index=6):
    """
    Get message IDs (EntryIDs) from Outlook within a specified date range.
    This is more efficient than retrieving full messages when just checking what's new.
    
    Args:
        date_start: Start date string in format "YYYY-MM-DD"
        date_end: End date string in format "YYYY-MM-DD" (None for open-ended)
        folder_index: Outlook folder index (6 for inbox)
        
    Returns:
        list: List of message EntryIDs in the date range
    """
    # Convert date strings to datetime objects
    start_date = datetime.strptime(date_start, "%Y-%m-%d")
    end_date = datetime.strptime(date_end, "%Y-%m-%d") if date_end else None
    
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    
    # Get folder
    folder = outlook.GetDefaultFolder(folder_index)
    messages = folder.Items
    
    # Sort messages by received time (newest first)
    messages.Sort("[ReceivedTime]", True)
    
    # Filter messages by date range, extracting only IDs
    message_ids = []
    for message in messages:
        try:
            # Get the received time and convert to datetime
            raw_received_time = message.ReceivedTime
            if raw_received_time is not None:
                # Convert to regular datetime without timezone to avoid issues
                received_datetime = datetime(
                    raw_received_time.year,
                    raw_received_time.month,
                    raw_received_time.day,
                    raw_received_time.hour,
                    raw_received_time.minute,
                    raw_received_time.second
                )
                received_date = received_datetime.date()
                received_date_datetime = datetime.combine(received_date, datetime.min.time())
                
                # Check if message is within date range
                if end_date is None:
                    if received_date_datetime >= start_date:
                        if hasattr(message, 'EntryID'):
                            message_ids.append(message.EntryID)
                else:
                    if start_date <= received_date_datetime <= end_date:
                        if hasattr(message, 'EntryID'):
                            message_ids.append(message.EntryID)
        except:
            # Skip messages that don't have proper received time
            continue
    
    return message_ids

def get_messages_by_ids(entry_ids, folder_index=6):
    """
    Get specific Outlook messages by their EntryIDs.
    
    Args:
        entry_ids: List of EntryID strings 
        folder_index: Outlook folder index (6 for inbox)
        
    Returns:
        list: List of Outlook message objects
    """
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    messages = []
    
    for entry_id in entry_ids:
        try:
            message = outlook.GetItemFromID(entry_id)
            if message is not None:
                messages.append(message)
        except Exception as e:
            # Skip if item can't be retrieved
            print(f"Error retrieving message {entry_id}: {e}")
            continue
            
    return messages

def get_messages_by_date_range(date_start, date_end=None, folder_index=6):
    """
    Get messages from Outlook within a specified date range.
    
    Args:
        date_start: Start date string in format "YYYY-MM-DD"
        date_end: End date string in format "YYYY-MM-DD" (None for open-ended)
        folder_index: Outlook folder index (6 for inbox)
        
    Returns:
        list: List of filtered message objects
    """
    # Convert date strings to datetime objects
    start_date = datetime.strptime(date_start, "%Y-%m-%d")
    end_date = datetime.strptime(date_end, "%Y-%m-%d") if date_end else None
    
    outlook = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    
    # Get folder
    folder = outlook.GetDefaultFolder(folder_index)
    messages = folder.Items
    
    # Sort messages by received time (newest first)
    messages.Sort("[ReceivedTime]", True)
    
    # Filter messages by date range
    filtered_messages = []
    for message in messages:
        try:
            # Get the received time and convert to datetime
            raw_received_time = message.ReceivedTime
            if raw_received_time is not None:
                # Convert to regular datetime without timezone to avoid issues
                received_datetime = datetime(
                    raw_received_time.year,
                    raw_received_time.month,
                    raw_received_time.day,
                    raw_received_time.hour,
                    raw_received_time.minute,
                    raw_received_time.second
                )
                received_date = received_datetime.date()
                received_date_datetime = datetime.combine(received_date, datetime.min.time())
                
                # Check if message is within date range
                if end_date is None:
                    if received_date_datetime >= start_date:
                        filtered_messages.append(message)
                else:
                    if start_date <= received_date_datetime <= end_date:
                        filtered_messages.append(message)
        except:
            # Skip messages that don't have proper received time
            continue
    
    return filtered_messages

def convert_outlook_message_to_dict(message):
    """
    Convert an Outlook message object to a dictionary format for storage.
    
    Args:
        message: Outlook message object
        
    Returns:
        dict: Dictionary representation of the email
    """
    try:
        # Get email ID (EntryID)
        email_id = message.EntryID if hasattr(message, 'EntryID') else ""
        
        # Get email subject
        subject = message.Subject if hasattr(message, 'Subject') else ""
        
        # Get email content (body)
        content = message.Body if hasattr(message, 'Body') else ""
        
        # Get attachment names
        attachments = []
        if hasattr(message, 'Attachments') and message.Attachments.Count > 0:
            for attachment in message.Attachments:
                attachments.append(attachment.FileName)
        
        # Get received time
        received_time = None
        if hasattr(message, 'ReceivedTime'):
            try:
                # Convert pywintypes.datetime to ISO format string
                raw_time = message.ReceivedTime
                if raw_time is not None:
                    received_time = raw_time.isoformat()
            except:
                received_time = None
        
        # Get conversation ID
        conversation_id = message.ConversationID if hasattr(message, 'ConversationID') else ""
        
        # Get sender information (normalize Exchange-style addresses)
        sender_name = ""
        sender_email = ""
        raw_sender_name = None
        raw_sender_addr = None
        if hasattr(message, 'Sender'):
            sender = message.Sender
            if hasattr(sender, 'Name'):
                raw_sender_name = sender.Name
            if hasattr(sender, 'Address'):
                raw_sender_addr = sender.Address
        if not raw_sender_addr and hasattr(message, 'SenderEmailAddress'):
            raw_sender_addr = message.SenderEmailAddress
        if not raw_sender_name and hasattr(message, 'SenderName'):
            raw_sender_name = message.SenderName

        # If the address is Exchange DN, try to resolve to SMTP via AddressEntry
        try:
            if hasattr(message, 'Sender') and hasattr(message.Sender, 'AddressEntry'):
                addr_entry = message.Sender.AddressEntry
                if addr_entry is not None:
                    addr_type = getattr(addr_entry, 'Type', None)
                    if addr_type == 'EX':
                        exch_user = addr_entry.GetExchangeUser()
                        if exch_user is not None:
                            smtp = getattr(exch_user, 'PrimarySmtpAddress', None)
                            if smtp:
                                raw_sender_addr = smtp
                    elif addr_type == 'SMTP':
                        # For SMTP-type entries, Address holds SMTP address
                        raw_sender_addr = getattr(addr_entry, 'Address', raw_sender_addr)
        except Exception:
            # Best-effort resolution; ignore errors
            pass

        sender_name, sender_email = normalize_sender(raw_sender_name, raw_sender_addr)
        
        # Get recipient information
        recipients = []
        if hasattr(message, 'Recipients'):
            for recipient in message.Recipients:
                try:
                    recipient_info = {
                        "name": recipient.Name if hasattr(recipient, 'Name') else "",
                        "email": recipient.Address if hasattr(recipient, 'Address') else "",
                        "type": "TO"  # Default to TO
                    }
                    recipients.append(recipient_info)
                except:
                    continue
        
        # Also check for To, CC, BCC recipients
        if hasattr(message, 'To'):
            to_recipients = extract_recipients_from_field(message.To, "TO")
            recipients.extend(to_recipients)
            
        if hasattr(message, 'CC'):
            cc_recipients = extract_recipients_from_field(message.CC, "CC")
            recipients.extend(cc_recipients)
        
        # Create dictionary representation
        email_dict = {
            "id": email_id,
            "entry_id": email_id,  # Keep for compatibility
            "subject": subject,
            "content": content,
            "sender_name": sender_name,
            "sender_email": sender_email,
            "received_time": received_time,
            "conversation_id": conversation_id,
            "attachments": attachments,
            "recipients": recipients
        }
        
        return email_dict
        
    except Exception as e:
        print(f"Error converting message to dict: {e}")
        return None

def save_emails_to_file(messages_list, file_path="./data/emails.json"):
    """
    Save Outlook messages to a JSON file.
    
    Args:
        messages_list: List of Outlook message objects
        file_path: Path to save the JSON file
    """
    emails = []
    for message in messages_list:
        email_dict = convert_outlook_message_to_dict(message)
        if email_dict:
            emails.append(email_dict)
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    
    # Save to file
    data = {
        "emails": emails,
        "last_updated": datetime.now().isoformat(),
        "count": len(emails)
    }
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"Saved {len(emails)} emails to {file_path}")
    return len(emails)
