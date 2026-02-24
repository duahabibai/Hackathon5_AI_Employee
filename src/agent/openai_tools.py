"""
OpenAI-compatible tools for the Customer Success AI Agent.
Replaces MCP server tools with OpenAI Functions that can be used with the OpenAI API.
"""

import asyncio
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from functools import wraps

from ..db.connection import db_manager, Customer, Message
from .knowledge_base import KnowledgeBase
from .sentiment_analyzer import SentimentAnalyzer
from .customer_identifier import CustomerIdentifier
from .escalation_decider import EscalationDecider, EscalationLevel


# Pydantic models for tool inputs/outputs
class SearchKnowledgeBaseInput(BaseModel):
    query: str = Field(..., description="Search query for the knowledge base")
    max_results: int = Field(default=3, description="Maximum number of results to return")


class SearchKnowledgeBaseOutput(BaseModel):
    results: List[Dict[str, str]] = Field(..., description="Search results from the knowledge base")


class CreateTicketInput(BaseModel):
    customer_email: str = Field(..., description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    channel: str = Field(..., description="Communication channel (email, whatsapp, web_form)")
    subject: str = Field(..., description="Ticket subject")
    description: str = Field(..., description="Detailed ticket description")
    priority: str = Field(default="medium", description="Priority level (low, medium, high, critical)")


class CreateTicketOutput(BaseModel):
    ticket_id: str = Field(..., description="Unique identifier for the created ticket")
    status: str = Field(..., description="Status of the ticket creation")


class GetCustomerHistoryInput(BaseModel):
    customer_email: Optional[str] = Field(None, description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    customer_id: Optional[str] = Field(None, description="Internal customer identifier")


class GetCustomerHistoryOutput(BaseModel):
    customer_id: str = Field(..., description="Internal customer identifier")
    recent_messages: List[Dict[str, Any]] = Field(..., description="Recent messages in the conversation")
    total_interactions: int = Field(..., description="Total number of past interactions")
    average_sentiment: float = Field(..., description="Average sentiment score")


class SendResponseInput(BaseModel):
    customer_email: str = Field(..., description="Customer's email address")
    customer_phone: Optional[str] = Field(None, description="Customer's phone number")
    channel: str = Field(..., description="Communication channel")
    message: str = Field(..., description="Response message to send")


class SendResponseOutput(BaseModel):
    status: str = Field(..., description="Status of the response sending")
    message_id: str = Field(..., description="ID of the sent message")


class EscalateToHumanInput(BaseModel):
    customer_email: str = Field(..., description="Customer's email address")
    ticket_id: str = Field(..., description="Related ticket ID")
    reason: str = Field(..., description="Reason for escalation")
    level: str = Field(default="medium", description="Priority level for escalation")


class EscalateToHumanOutput(BaseModel):
    escalation_id: str = Field(..., description="Unique identifier for the escalation")
    status: str = Field(..., description="Status of the escalation")
    estimated_response_time: str = Field(..., description="Estimated time for human response")


class CustomerSuccessTools:
    """
    Container for all customer success agent tools compatible with OpenAI Functions.
    """

    def __init__(self):
        self.knowledge_base = KnowledgeBase()
        self.sentiment_analyzer = SentimentAnalyzer()
        self.customer_identifier = CustomerIdentifier()
        self.escalation_decider = EscalationDecider()

    def format_openai_tool(self, func):
        """
        Decorator to format a function as an OpenAI-compatible tool.
        """
        @wraps(func)
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)

        # Add metadata for OpenAI compatibility
        sig = func.__annotations__
        params = {}
        required = []

        for param_name, param_type in sig.items():
            if param_name != 'return':
                params[param_name] = {
                    'type': 'string' if param_type == str else
                            'integer' if param_type == int else
                            'number' if param_type == float else
                            'boolean' if param_type == bool else 'object',
                    'description': getattr(param_type, '__doc__', '')
                }
                if param_name != 'self':
                    required.append(param_name)

        wrapper.openai_spec = {
            'type': 'function',
            'function': {
                'name': func.__name__,
                'description': func.__doc__ or '',
                'parameters': {
                    'type': 'object',
                    'properties': params,
                    'required': required
                }
            }
        }

        return wrapper

    async def search_knowledge_base(self, query: str, max_results: int = 3) -> Dict[str, Any]:
        """
        Search the knowledge base for relevant information to answer customer questions.
        """
        try:
            results = self.knowledge_base.search(query, max_results)
            return {
                "success": True,
                "results": results,
                "query": query,
                "num_results": len(results)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "results": [],
                "query": query
            }

    async def create_ticket(self,
                           customer_email: str,
                           customer_phone: Optional[str],
                           channel: str,
                           subject: str,
                           description: str,
                           priority: str = "medium") -> Dict[str, Any]:
        """
        Create a support ticket in the system linked to the customer.
        """
        try:
            # Get or create customer
            customer_id = await db_manager.get_or_create_customer(
                email=customer_email,
                phone=customer_phone
            )

            # Create a conversation if needed
            conversation_id = await db_manager.create_conversation(
                customer_id=customer_id,
                channel=channel,
                topic=subject
            )

            # Create the ticket
            ticket_id = await db_manager.create_ticket(
                customer_id=customer_id,
                conversation_id=conversation_id,
                subject=subject,
                description=description,
                priority=priority
            )

            # Add the initial message to the conversation
            await db_manager.add_message(
                conversation_id=conversation_id,
                customer_id=customer_id,
                sender_type="customer",
                channel=channel,
                content=description
            )

            return {
                "success": True,
                "ticket_id": ticket_id,
                "status": "created",
                "customer_id": customer_id,
                "conversation_id": conversation_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "ticket_id": None,
                "status": "error"
            }

    async def get_customer_history(self,
                                  customer_email: Optional[str] = None,
                                  customer_phone: Optional[str] = None,
                                  customer_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Retrieve the conversation history for a specific customer.
        """
        try:
            # Identify customer
            if not customer_id:
                customer = await db_manager.get_customer_by_identifier(
                    email=customer_email,
                    phone=customer_phone
                )
                if customer:
                    customer_id = customer.customer_id
                else:
                    return {
                        "success": False,
                        "error": "Customer not found",
                        "customer_id": None,
                        "recent_messages": [],
                        "total_interactions": 0,
                        "average_sentiment": 0.5
                    }

            # Get conversation history
            recent_messages = await db_manager.get_conversation_history(customer_id, limit=10)

            # Calculate average sentiment
            total_sentiment = sum(msg.sentiment_negative for msg in recent_messages)
            average_sentiment = total_sentiment / len(recent_messages) if recent_messages else 0.5

            # Get total interaction count from the database
            # This would require a specific query in the DB manager
            # For now, we'll approximate from message count
            total_interactions = len(recent_messages)

            return {
                "success": True,
                "customer_id": customer_id,
                "recent_messages": [
                    {
                        "message_id": msg.message_id,
                        "content": msg.content[:100] + "..." if len(msg.content) > 100 else msg.content,
                        "channel": msg.channel,
                        "sentiment_negative": msg.sentiment_negative,
                        "created_at": msg.created_at.isoformat() if msg.created_at else None
                    }
                    for msg in recent_messages
                ],
                "total_interactions": total_interactions,
                "average_sentiment": round(average_sentiment, 2)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "customer_id": customer_id,
                "recent_messages": [],
                "total_interactions": 0,
                "average_sentiment": 0.5
            }

    async def send_response(self,
                           customer_email: str,
                           customer_phone: Optional[str],
                           channel: str,
                           message: str) -> Dict[str, Any]:
        """
        Record a response to the customer in the conversation history.
        """
        try:
            # Identify customer
            customer = await db_manager.get_customer_by_identifier(
                email=customer_email,
                phone=customer_phone
            )

            if not customer:
                return {
                    "success": False,
                    "error": "Customer not found",
                    "message_id": None,
                    "status": "error"
                }

            # Find the most recent conversation for this customer
            recent_messages = await db_manager.get_conversation_history(customer.customer_id, limit=1)

            if not recent_messages:
                # If no recent conversation exists, create one
                conversation_id = await db_manager.create_conversation(
                    customer_id=customer.customer_id,
                    channel=channel,
                    topic="General Inquiry"
                )
            else:
                # Use the conversation from the most recent message
                conversation_id = recent_messages[0].conversation_id

            # Add the agent's response to the conversation
            message_id = await db_manager.add_message(
                conversation_id=conversation_id,
                customer_id=customer.customer_id,
                sender_type="agent",
                channel=channel,
                content=message,
                sentiment_positive=0.0,  # Agent messages typically neutral
                sentiment_negative=0.0,
                sentiment_neutral=1.0,
                sentiment_urgency=0.0
            )

            # In a real implementation, this would also send the actual message
            # via the appropriate channel (email, WhatsApp, etc.)

            return {
                "success": True,
                "message_id": message_id,
                "status": "recorded",  # Would be "sent" in a real implementation
                "customer_id": customer.customer_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "message_id": None,
                "status": "error"
            }

    async def escalate_to_human(self,
                               customer_email: str,
                               ticket_id: str,
                               reason: str,
                               level: str = "medium") -> Dict[str, Any]:
        """
        Escalate a customer issue to a human agent.
        """
        try:
            # Get customer ID
            customer = await db_manager.get_customer_by_identifier(email=customer_email)

            if not customer:
                return {
                    "success": False,
                    "error": "Customer not found",
                    "escalation_id": None,
                    "status": "error"
                }

            # Create escalation record
            escalation_id = await db_manager.escalate_to_human(
                ticket_id=ticket_id,
                customer_id=customer.customer_id,
                reason=reason,
                level=level
            )

            # Update escalation status to indicate it's been initiated
            await db_manager.update_escalation_status(escalation_id, "in_progress")

            # Determine estimated response time based on level
            response_times = {
                "critical": "5-10 minutes",
                "high": "15-30 minutes",
                "medium": "30-60 minutes",
                "low": "2-4 hours"
            }
            estimated_time = response_times.get(level, "1-2 hours")

            return {
                "success": True,
                "escalation_id": escalation_id,
                "status": "initiated",
                "estimated_response_time": estimated_time,
                "customer_id": customer.customer_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "escalation_id": None,
                "status": "error",
                "estimated_response_time": "unknown"
            }

    def get_all_tools_specs(self) -> List[Dict[str, Any]]:
        """
        Return all tools in OpenAI function format.
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": "search_knowledge_base",
                    "description": "Search the knowledge base for relevant information to answer customer questions.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Search query for the knowledge base"
                            },
                            "max_results": {
                                "type": "integer",
                                "description": "Maximum number of results to return (default 3)",
                                "default": 3
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_ticket",
                    "description": "Create a support ticket in the system linked to the customer.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "customer_email": {
                                "type": "string",
                                "description": "Customer's email address"
                            },
                            "customer_phone": {
                                "type": "string",
                                "description": "Customer's phone number (optional)"
                            },
                            "channel": {
                                "type": "string",
                                "description": "Communication channel (email, whatsapp, web_form)"
                            },
                            "subject": {
                                "type": "string",
                                "description": "Ticket subject"
                            },
                            "description": {
                                "type": "string",
                                "description": "Detailed ticket description"
                            },
                            "priority": {
                                "type": "string",
                                "description": "Priority level (low, medium, high, critical)",
                                "enum": ["low", "medium", "high", "critical"],
                                "default": "medium"
                            }
                        },
                        "required": ["customer_email", "channel", "subject", "description"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_customer_history",
                    "description": "Retrieve the conversation history for a specific customer.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "customer_email": {
                                "type": "string",
                                "description": "Customer's email address (at least one identifier required)"
                            },
                            "customer_phone": {
                                "type": "string",
                                "description": "Customer's phone number (at least one identifier required)"
                            },
                            "customer_id": {
                                "type": "string",
                                "description": "Internal customer identifier (at least one identifier required)"
                            }
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "send_response",
                    "description": "Record a response to the customer in the conversation history.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "customer_email": {
                                "type": "string",
                                "description": "Customer's email address"
                            },
                            "customer_phone": {
                                "type": "string",
                                "description": "Customer's phone number (optional)"
                            },
                            "channel": {
                                "type": "string",
                                "description": "Communication channel"
                            },
                            "message": {
                                "type": "string",
                                "description": "Response message to send"
                            }
                        },
                        "required": ["customer_email", "channel", "message"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "escalate_to_human",
                    "description": "Escalate a customer issue to a human agent.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "customer_email": {
                                "type": "string",
                                "description": "Customer's email address"
                            },
                            "ticket_id": {
                                "type": "string",
                                "description": "Related ticket ID"
                            },
                            "reason": {
                                "type": "string",
                                "description": "Reason for escalation"
                            },
                            "level": {
                                "type": "string",
                                "description": "Priority level for escalation",
                                "enum": ["low", "medium", "high", "critical"],
                                "default": "medium"
                            }
                        },
                        "required": ["customer_email", "ticket_id", "reason"]
                    }
                }
            }
        ]


async def example_usage():
    """
    Example of how to use the OpenAI-compatible tools.
    """
    # Initialize the tools
    tools = CustomerSuccessTools()

    # Example: Search knowledge base
    search_result = await tools.search_knowledge_base("import contacts CSV", max_results=2)
    print(f"Knowledge search result: {search_result['num_results']} results found")

    # Example: Create a ticket
    ticket_result = await tools.create_ticket(
        customer_email="example@customer.com",
        customer_phone=None,
        channel="email",
        subject="CSV Import Issue",
        description="Having trouble importing contacts from CSV file",
        priority="medium"
    )
    print(f"Ticket created: {ticket_result['ticket_id']}")

    # Example: Get customer history
    history_result = await tools.get_customer_history(customer_email="example@customer.com")
    print(f"Customer history: {history_result['total_interactions']} interactions")

    # Example: Send a response
    response_result = await tools.send_response(
        customer_email="example@customer.com",
        customer_phone=None,
        channel="email",
        message="Based on our documentation, you need to format your CSV with Name, Email, and Phone columns."
    )
    print(f"Response recorded: {response_result['status']}")

    # Example: Escalate to human
    escalation_result = await tools.escalate_to_human(
        customer_email="example@customer.com",
        ticket_id=ticket_result['ticket_id'],
        reason="Customer is frustrated and issue is complex",
        level="high"
    )
    print(f"Escalation created: {escalation_result['escalation_id']}")


if __name__ == "__main__":
    asyncio.run(example_usage())