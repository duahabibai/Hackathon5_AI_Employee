"""
MCP (Model Context Protocol) Server for the Customer Success AI Agent.

Exposes agent capabilities as tools that can be called by AI models.
"""

import asyncio
import json
import os
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from aiohttp import web
import logging

from .core_agent import CustomerSuccessAgent
from .knowledge_base import KnowledgeBase
from .customer_identifier import CustomerIdentifier
from .channel_adapter import ChannelType
from ..db.connection import db_manager


# Pydantic models for request/response validation
class SearchKnowledgeBaseRequest(BaseModel):
    query: str = Field(..., description="Search query for the knowledge base")
    max_results: int = Field(default=3, description="Maximum number of results to return")


class SearchKnowledgeBaseResponse(BaseModel):
    results: List[Dict[str, str]] = Field(..., description="Search results from the knowledge base")


class CreateTicketRequest(BaseModel):
    customer_email: str = Field(..., description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    channel: str = Field(..., description="Communication channel (email, whatsapp, web_form)")
    subject: str = Field(..., description="Ticket subject")
    message: str = Field(..., description="Detailed ticket message")
    priority: str = Field(default="medium", description="Priority level (low, medium, high, critical)")


class CreateTicketResponse(BaseModel):
    ticket_id: str = Field(..., description="Unique identifier for the created ticket")
    status: str = Field(..., description="Status of the ticket creation")


class GetCustomerHistoryRequest(BaseModel):
    customer_email: Optional[str] = Field(None, description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    customer_id: Optional[str] = Field(None, description="Internal customer identifier")


class GetCustomerHistoryResponse(BaseModel):
    customer_id: str = Field(..., description="Internal customer identifier")
    interactions: List[Dict[str, Any]] = Field(..., description="List of past interactions")
    sentiment_history: List[float] = Field(..., description="Historical sentiment scores")


class SendResponseRequest(BaseModel):
    customer_email: str = Field(..., description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    channel: str = Field(..., description="Communication channel")
    message: str = Field(..., description="Response message to send")
    conversation_token: str = Field(..., description="Conversation token for tracking")


class SendResponseResponse(BaseModel):
    status: str = Field(..., description="Status of the response sending")
    sent_via: str = Field(..., description="Actual channel used to send the response")


class EscalateToHumanRequest(BaseModel):
    customer_email: str = Field(..., description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    ticket_id: str = Field(..., description="Related ticket ID")
    reason: str = Field(..., description="Reason for escalation")
    priority: str = Field(default="medium", description="Priority level for escalation")


class EscalateToHumanResponse(BaseModel):
    escalation_id: str = Field(..., description="Unique identifier for the escalation")
    status: str = Field(..., description="Status of the escalation")
    estimated_wait_time: str = Field(..., description="Estimated wait time for human response")


class CustomerSuccessMCPServer:
    """
    MCP Server implementation for the Customer Success Agent.
    Exposes tools that can be used by AI models to interact with the customer success system.
    """

    def __init__(self):
        self.agent = CustomerSuccessAgent()
        self.knowledge_base = KnowledgeBase()
        self.customer_identifier = CustomerIdentifier()

        # In a real implementation, this would connect to a CRM/database
        self.tickets_db = {}
        self.escalations_db = {}
        self.ticket_counter = 1
        self.escalation_counter = 1

    async def search_knowledge_base(self, request: SearchKnowledgeBaseRequest) -> SearchKnowledgeBaseResponse:
        """
        Search the knowledge base for relevant information to answer customer questions.
        """
        try:
            results = self.knowledge_base.search(request.query, request.max_results)
            return SearchKnowledgeBaseResponse(results=results)
        except Exception as e:
            logging.error(f"Error in search_knowledge_base: {str(e)}")
            return SearchKnowledgeBaseResponse(results=[])

    async def create_ticket(self, request: CreateTicketRequest) -> CreateTicketResponse:
        """
        Create a support ticket in the system using PostgreSQL.
        """
        try:
            # 1. Get or create customer
            customer_id = await db_manager.get_or_create_customer(
                email=request.customer_email,
                phone=request.customer_phone
            )

            # 2. Create a conversation
            conversation_id = await db_manager.create_conversation(
                customer_id=customer_id,
                channel=request.channel,
                topic=request.subject
            )

            # 3. Create the ticket
            ticket_id = await db_manager.create_ticket(
                customer_id=customer_id,
                conversation_id=conversation_id,
                subject=request.subject,
                description=request.message,
                priority=request.priority
            )

            # 4. Add the initial message to the conversation
            await db_manager.add_message(
                conversation_id=conversation_id,
                customer_id=customer_id,
                sender_type="customer",
                channel=request.channel,
                content=request.message
            )

            return CreateTicketResponse(ticket_id=str(ticket_id), status="created")
        except Exception as e:
            logging.error(f"Error in create_ticket: {str(e)}")
            return CreateTicketResponse(ticket_id="", status="error")

    async def get_customer_history(self, request: GetCustomerHistoryRequest) -> GetCustomerHistoryResponse:
        """
        Retrieve the conversation history for a specific customer.
        """
        try:
            # Identify customer
            customer_id = self.customer_identifier.create_unified_customer_id(
                email=request.customer_email,
                phone=request.customer_phone,
                external_id=request.customer_id
            )

            # Get conversation history from agent's memory
            interactions = self.agent.conversation_memory.get_conversation_history(customer_id)

            # Extract sentiment history
            sentiment_history = self.agent.conversation_memory.get_sentiment_history(customer_id)

            return GetCustomerHistoryResponse(
                customer_id=customer_id,
                interactions=interactions,
                sentiment_history=sentiment_history
            )
        except Exception as e:
            logging.error(f"Error in get_customer_history: {str(e)}")
            return GetCustomerHistoryResponse(
                customer_id="",
                interactions=[],
                sentiment_history=[]
            )

    async def send_response(self, request: SendResponseRequest) -> SendResponseResponse:
        """
        Send a response to the customer via their preferred channel.
        """
        try:
            # In a real implementation, this would actually send the message
            # via the appropriate channel (email, WhatsApp, etc.)

            # Determine actual channel used
            if request.channel == "whatsapp" and request.customer_phone:
                sent_via = "whatsapp"
            elif request.channel == "email" and request.customer_email:
                sent_via = "email"
            else:
                sent_via = "web_form"  # fallback

            # Simulate sending (in real implementation, this would send via actual channels)
            print(f"Sending response via {sent_via}: {request.message[:50]}...")

            return SendResponseResponse(status="sent", sent_via=sent_via)
        except Exception as e:
            logging.error(f"Error in send_response: {str(e)}")
            return SendResponseResponse(status="error", sent_via="unknown")

    async def escalate_to_human(self, request: EscalateToHumanRequest) -> EscalateToHumanResponse:
        """
        Escalate a customer issue to a human agent.
        """
        try:
            # Generate escalation ID
            escalation_id = f"ESC-{self.escalation_counter:05d}"
            self.escalation_counter += 1

            # Create escalation record
            escalation = {
                "escalation_id": escalation_id,
                "customer_email": request.customer_email,
                "customer_phone": request.customer_phone,
                "ticket_id": request.ticket_id,
                "reason": request.reason,
                "priority": request.priority,
                "created_at": asyncio.get_event_loop().time(),
                "status": "pending_assignment"
            }

            # Store in "database"
            self.escalations_db[escalation_id] = escalation

            # Determine estimated wait time based on priority
            wait_times = {
                "critical": "5-10 minutes",
                "high": "15-30 minutes",
                "medium": "30-60 minutes",
                "low": "2-4 hours"
            }
            estimated_wait = wait_times.get(request.priority, "1-2 hours")

            return EscalateToHumanResponse(
                escalation_id=escalation_id,
                status="initiated",
                estimated_wait_time=estimated_wait
            )
        except Exception as e:
            logging.error(f"Error in escalate_to_human: {str(e)}")
            return EscalateToHumanResponse(
                escalation_id="",
                status="error",
                estimated_wait_time="unknown"
            )

    def create_app(self) -> web.Application:
        """
        Create the aiohttp web application with all routes.
        """
        app = web.Application()

        # Add routes for each tool
        app.router.add_post('/search_knowledge_base', self.handle_search_knowledge_base)
        app.router.add_post('/create_ticket', self.handle_create_ticket)
        app.router.add_post('/get_customer_history', self.handle_get_customer_history)
        app.router.add_post('/send_response', self.handle_send_response)
        app.router.add_post('/escalate_to_human', self.handle_escalate_to_human)

        # Setup static file serving for Web Support Form
        current_dir = os.path.dirname(__file__)
        # src/agent/ -> src/web-form/
        static_path = os.path.abspath(os.path.join(current_dir, '..', 'web-form'))

        async def index(request):
            return web.FileResponse(os.path.join(static_path, 'index.html'))

        # Serve index at root
        app.router.add_get('/', index)

        # Serve other static files (css, js) from the root path
        # Note: This is added last to avoid shadowing API routes
        if os.path.exists(static_path):
            app.router.add_static('/', static_path)
        else:
            logging.warning(f"Static path not found: {static_path}")

        return app

    async def handle_search_knowledge_base(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            req = SearchKnowledgeBaseRequest(**data)
            response = await self.search_knowledge_base(req)
            return web.json_response(response.dict())
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def handle_create_ticket(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            req = CreateTicketRequest(**data)
            response = await self.create_ticket(req)
            return web.json_response(response.dict())
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def handle_get_customer_history(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            req = GetCustomerHistoryRequest(**data)
            response = await self.get_customer_history(req)
            return web.json_response(response.dict())
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def handle_send_response(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            req = SendResponseRequest(**data)
            response = await self.send_response(req)
            return web.json_response(response.dict())
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def handle_escalate_to_human(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
            req = EscalateToHumanRequest(**data)
            response = await self.escalate_to_human(req)
            return web.json_response(response.dict())
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def run_server(self, host: str = "localhost", port: int = 8000):
        """
        Run the MCP server with PostgreSQL initialization.
        """
        # Initialize database
        await db_manager.initialize()
        
        app = self.create_app()
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host, port)
        await site.start()

        print(f"MCP Server running on http://{host}:{port}")
        # ... (rest of print statements)

        # Keep the server running
        try:
            await asyncio.Future()  # Run forever
        except KeyboardInterrupt:
            print("Shutting down server...")
        finally:
            await runner.cleanup()
            await db_manager.close()


async def main():
    """
    Example usage of the MCP Server
    """
    server = CustomerSuccessMCPServer()

    # Example usage of the tools directly
    print("Testing MCP Server tools...")

    # Test search_knowledge_base
    search_req = SearchKnowledgeBaseRequest(query="import contacts CSV", max_results=2)
    search_result = await server.search_knowledge_base(search_req)
    print(f"Search results: {len(search_result.results)} found")

    # Test create_ticket
    ticket_req = CreateTicketRequest(
        customer_email="test@example.com",
        channel="email",
        subject="CSV Import Issue",
        message="Having trouble importing contacts from CSV file."
    )
    ticket_result = await server.create_ticket(ticket_req)
    print(f"Ticket created: {ticket_result.ticket_id}")

    # Test get_customer_history
    history_req = GetCustomerHistoryRequest(customer_email="test@example.com")
    history_result = await server.get_customer_history(history_req)
    print(f"Customer history: {len(history_result.interactions)} interactions")

    # Uncomment the following to run the actual server
    # await server.run_server()


if __name__ == "__main__":
    asyncio.run(main())