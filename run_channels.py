"""
Script to run all customer success AI agent channels:
- WhatsApp Webhook (FastAPI)
- Gmail Polling (Google API)
"""

import multiprocessing
import uvicorn
import os
from dotenv import load_dotenv
from src.channels.whatsapp_channel import app as whatsapp_app
from src.channels.gmail_channel import GmailManager

# Load environment variables from .env
load_dotenv()

def run_whatsapp_webhook():
    """Start the FastAPI server for WhatsApp webhooks."""
    print("Starting WhatsApp Webhook on http://0.0.0.0:8001/whatsapp/webhook")
    uvicorn.run(whatsapp_app, host="0.0.0.0", port=8001)

def run_gmail_polling():
    """Start the Gmail polling process."""
    print("Starting Gmail Polling...")
    try:
        gmail = GmailManager()
        # interval=60 means check every minute
        gmail.start_polling(interval=60)
    except Exception as e:
        print(f"Gmail Polling failed: {e}")
        print("Note: Make sure you have 'credentials.json' from Google Cloud Console.")

if __name__ == "__main__":
    # Create processes for both channels
    whatsapp_process = multiprocessing.Process(target=run_whatsapp_webhook)
    gmail_process = multiprocessing.Process(target=run_gmail_polling)

    try:
        # Start both processes
        whatsapp_process.start()
        gmail_process.start()

        # Keep the main process alive
        whatsapp_process.join()
        gmail_process.join()

    except KeyboardInterrupt:
        print("
Shutting down all channels...")
        whatsapp_process.terminate()
        gmail_process.terminate()
        print("Done.")
