"""
Gmail Channel Integration for the Customer Success AI Agent.
Uses Google Gmail API to poll for and respond to emails.
"""

import os
import base64
import time
from email.mime.text import MIMEText
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

from ..agent.core_agent import CustomerSuccessAgent

# Load environment variables
load_dotenv()

# If modifying these scopes, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/gmail.modify']

class GmailManager:
    """
    Manages Gmail API interactions for the AI Agent.
    """

    def __init__(self):
        self.creds = None
        # The file token.json stores the user's access and refresh tokens.
        # It's created automatically when the authorization flow completes.
        if os.path.exists('token.json'):
            self.creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        
        self.service = None
        self.agent = CustomerSuccessAgent()

    def authenticate(self):
        """Authenticate with Gmail API."""
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                self.creds.refresh(Request())
            else:
                # Prioritize environment variables
                client_id = os.getenv('GMAIL_CLIENT_ID', '').strip(';')
                client_secret = os.getenv('GMAIL_CLIENT_SECRET', '').strip(';')
                
                if client_id and client_secret and 'your_google_client_id_here' not in client_id:
                    print("Using Gmail credentials from environment variables...")
                    client_config = {
                        "installed": {
                            "client_id": client_id,
                            "client_secret": client_secret,
                            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                            "token_uri": "https://oauth2.googleapis.com/token",
                            "redirect_uris": ["http://localhost"]
                        }
                    }
                    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
                else:
                    print("Using credentials.json for Gmail...")
                    flow = InstalledAppFlow.from_client_secrets_file(
                        'credentials.json', SCOPES)
                
                # Note: This will attempt to open a browser window for authentication
                # In a non-interactive environment, this might fail or wait indefinitely
                try:
                    self.creds = flow.run_local_server(port=0, open_browser=False)
                except Exception as e:
                    print(f"\nGmail Authentication Error: {e}")
                    print("\nACTION REQUIRED: Please run the following command in your local terminal to authenticate:")
                    print("python -m src.channels.gmail_channel")
                    print("\nOnce you complete the authentication in your browser, a 'token.json' file will be created.")
                    raise
            
            # Save the credentials for the next run
            with open('token.json', 'w') as token:
                token.write(self.creds.to_json())

        self.service = build('gmail', 'v1', credentials=self.creds)

    def check_for_emails(self):
        """Poll for new unread emails."""
        if not self.service:
            self.authenticate()

        try:
            # Look for unread messages in the inbox
            results = self.service.users().messages().list(
                userId='me', q='is:unread label:INBOX').execute()
            messages = results.get('messages', [])

            if not messages:
                print("No new emails found.")
                return

            for message in messages:
                msg = self.service.users().messages().get(
                    userId='me', id=message['id']).execute()
                
                # Get sender and body
                headers = msg['payload']['headers']
                sender = ""
                subject = ""
                for h in headers:
                    if h['name'] == 'From':
                        sender = h['value']
                    if h['name'] == 'Subject':
                        subject = h['value']

                # Extract email body (simplified)
                body = ""
                if 'parts' in msg['payload']:
                    for part in msg['payload']['parts']:
                        if part['mimeType'] == 'text/plain':
                            body = base64.urlsafe_b64decode(
                                part['body']['data']).decode('utf-8')
                else:
                    body = base64.urlsafe_b64decode(
                        msg['payload']['body']['data']).decode('utf-8')

                print(f"Processing email from {sender}: {subject}")

                # Process message with AI Agent
                result = self.agent.process_customer_message(
                    message=body,
                    channel='email',
                    customer_email=sender,
                    customer_name=sender.split('<')[0].strip() if '<' in sender else sender
                )

                # Send response
                self.send_reply(message['id'], sender, subject, result['response'])

                # Mark as read
                self.service.users().messages().batchModify(
                    userId='me',
                    body={
                        'ids': [message['id']],
                        'removeLabelIds': ['UNREAD']
                    }
                ).execute()

        except HttpError as error:
            print(f"An error occurred: {error}")

    def send_reply(self, message_id, to, subject, body_text):
        """Send a reply to an email."""
        # Create MIME message
        message = MIMEText(body_text)
        message['to'] = to
        message['subject'] = f"Re: {subject}"
        message['In-Reply-To'] = message_id
        message['References'] = message_id

        # Encode the message
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        create_message = {'raw': encoded_message, 'threadId': message_id}

        try:
            self.service.users().messages().send(userId='me', body=create_message).execute()
            print(f"Reply sent to {to}")
        except HttpError as error:
            print(f"An error occurred while sending: {error}")

    def start_polling(self, interval=60):
        """Continuously poll for new emails."""
        print(f"Started polling Gmail every {interval} seconds...")
        while True:
            try:
                self.check_for_emails()
            except Exception as e:
                print(f"Error in polling loop: {e}")
            time.sleep(interval)

if __name__ == "__main__":
    gmail = GmailManager()
    gmail.start_polling()
