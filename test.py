import pandas as pd
from modules import create_emails_dataframe, get_messages_by_date_range

# Example usage:
date_start = "2025-06-01"
date_end = "2025-10-31"

# Get filtered messages
inbox_msg = get_messages_by_date_range(date_start, date_end, folder_index=6)
inbox_df = create_emails_dataframe(inbox_msg)

# sent
sent_msg = get_messages_by_date_range(date_start, date_end, folder_index=5)
sent_df = create_emails_dataframe(sent_msg)

print(f"Found {len(inbox_df)} inbox emails between {date_start} and {date_end}")
print(f"Found {len(sent_df)} sent emails between {date_start} and {date_end}")
print("\nInbox DataFrame:")
print(inbox_df.head())
print("\nSent DataFrame:")
print(sent_df.head())