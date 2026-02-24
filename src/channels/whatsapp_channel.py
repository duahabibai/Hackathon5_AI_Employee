"""
WhatsApp Channel Integration for the Customer Success AI Agent.
Uses Twilio API to receive and send messages.
"""

import os
from fastapi import FastAPI, Request, Form, Response
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse
from ..agent.core_agent import CustomerSuccessAgent
from ..agent.channel_adapter import ChannelType
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID', 'your_sid_here').strip(';')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN', 'your_token_here').strip(';')
TWILIO_WHATSAPP_NUMBER = os.getenv('TWILIO_WHATSAPP_NUMBER', 'whatsapp:+14155238886').split('#')[0].strip().strip(';') # Sandbox number

# Initialize Twilio Client
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

# Initialize Agent
agent = CustomerSuccessAgent()

# Create FastAPI app for the webhook
app = FastAPI()

@app.post("/whatsapp/webhook")
async def whatsapp_webhook(From: str = Form(...), Body: str = Form(...), ProfileName: str = Form(None)):
    """
    Webhook endpoint for Twilio WhatsApp messages.
    """
    print(f"Received WhatsApp message from {From}: {Body}")

    # 1. Process message with AI Agent
    # Strip 'whatsapp:' prefix for identification
    phone_number = From.replace('whatsapp:', '')
    
    result = agent.process_customer_message(
        message=Body,
        channel='whatsapp',
        customer_phone=phone_number,
        customer_name=ProfileName or "WhatsApp User"
    )

    # 2. Respond via Twilio
    resp = MessagingResponse()
    resp.message(result['response'])
    
    return Response(content=str(resp), media_type="application/xml")

def send_whatsapp_message(to_phone: str, message_body: str):
    """
    Function to send proactive WhatsApp messages.
    """
    try:
        message = twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_NUMBER,
            body=message_body,
            to=f'whatsapp:{to_phone}'
        )
        return message.sid
    except Exception as e:
        print(f"Error sending WhatsApp message: {e}")
        return None

if __name__ == "__main__":
    import uvicorn
    # In production, run with a real web server like uvicorn
    # uvicorn src.channels.whatsapp_channel:app --host 0.0.0.0 --port 8000
    uvicorn.run(app, host="0.0.0.0", port=8001)
