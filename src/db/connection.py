"""
Database connection and ORM layer for the Customer Success AI Agent.
Handles all PostgreSQL interactions for the CRM system.
"""

import os
import asyncio
import asyncpg
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
import json


@dataclass
class Customer:
    customer_id: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    external_id: Optional[str] = None
    name: Optional[str] = None
    tier: str = 'basic'
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class Conversation:
    conversation_id: Optional[str] = None
    customer_id: str = ''
    started_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    status: str = 'active'
    topic: Optional[str] = None
    channel: Optional[str] = None


@dataclass
class Message:
    message_id: Optional[str] = None
    conversation_id: str = ''
    customer_id: str = ''
    sender_type: str = 'customer'
    channel: str = 'email'
    content: str = ''
    sentiment_positive: float = 0.0
    sentiment_negative: float = 0.0
    sentiment_neutral: float = 0.0
    sentiment_urgency: float = 0.0
    created_at: Optional[datetime] = None


@dataclass
class Ticket:
    ticket_id: Optional[str] = None
    customer_id: str = ''
    conversation_id: Optional[str] = None
    subject: Optional[str] = None
    description: str = ''
    priority: str = 'medium'
    status: str = 'open'
    assigned_to: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class Escalation:
    escalation_id: Optional[str] = None
    ticket_id: str = ''
    customer_id: str = ''
    reason: Optional[str] = None
    level: str = 'medium'
    status: str = 'pending_assignment'
    created_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None


class DatabaseManager:
    """
    Manages all database connections and operations for the Customer Success AI Agent.
    """

    def __init__(self):
        self.pool = None
        self.connection_string = os.getenv(
            'DATABASE_URL',
            'postgresql://username:password@localhost:5432/customer_success_db'
        )
        # In-memory storage fallback for limited mode
        self._memory_customers = {} # customer_id -> Customer
        self._memory_conversations = {} # conversation_id -> Conversation
        self._memory_messages = [] # List of Message
        self._memory_tickets = {} # ticket_id -> Ticket
        self._memory_escalations = {} # escalation_id -> Escalation

    async def initialize(self):
        """Initialize the database connection pool."""
        try:
            self.pool = await asyncpg.create_pool(
                dsn=self.connection_string,
                min_size=1,
                max_size=10,
                command_timeout=60,
            )
            print("Database connection pool initialized successfully")
        except Exception as e:
            print(f"Warning: Failed to initialize database connection: {e}")
            print("Running in limited mode with in-memory persistence.")
            self.pool = None

    async def close(self):
        """Close the database connection pool."""
        if self.pool:
            await self.pool.close()

    async def get_customer_by_identifier(self, email: Optional[str] = None,
                                       phone: Optional[str] = None,
                                       external_id: Optional[str] = None) -> Optional[Customer]:
        """Retrieve a customer by any of their identifiers."""
        if not self.pool:
            # Check in-memory fallback
            for customer in self._memory_customers.values():
                if (email and customer.email == email) or \
                   (phone and customer.phone == phone) or \
                   (external_id and customer.external_id == external_id):
                    return customer
            return None

        if not any([email, phone, external_id]):
            return None

        query = """
        SELECT customer_id, email, phone, external_id, name, tier, created_at, updated_at
        FROM customers
        WHERE ($1 IS NOT NULL AND email = $1)
           OR ($2 IS NOT NULL AND phone = $2)
           OR ($3 IS NOT NULL AND external_id = $3)
        LIMIT 1
        """

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, email, phone, external_id)
            if row:
                return Customer(
                    customer_id=row['customer_id'],
                    email=row['email'],
                    phone=row['phone'],
                    external_id=row['external_id'],
                    name=row['name'],
                    tier=row['tier'],
                    created_at=row['created_at'],
                    updated_at=row['updated_at']
                )
            return None

    async def create_customer(self, email: Optional[str] = None,
                             phone: Optional[str] = None,
                             external_id: Optional[str] = None,
                             name: Optional[str] = None,
                             tier: str = 'basic') -> str:
        """Create a new customer record."""
        if not self.pool:
            import uuid
            customer_id = str(uuid.uuid4())
            customer = Customer(
                customer_id=customer_id,
                email=email,
                phone=phone,
                external_id=external_id,
                name=name,
                tier=tier,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            self._memory_customers[customer_id] = customer
            return customer_id

        query = """
        INSERT INTO customers (email, phone, external_id, name, tier)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING customer_id
        """

        async with self.pool.acquire() as conn:
            customer_id = await conn.fetchval(query, email, phone, external_id, name, tier)
            return customer_id

    async def get_or_create_customer(self, email: Optional[str] = None,
                                   phone: Optional[str] = None,
                                   external_id: Optional[str] = None,
                                   name: Optional[str] = None,
                                   tier: str = 'basic') -> str:
        """Get existing customer or create new one."""
        customer = await self.get_customer_by_identifier(email, phone, external_id)
        if customer:
            return customer.customer_id

        return await self.create_customer(email, phone, external_id, name, tier)

    async def create_conversation(self, customer_id: str, channel: str, topic: Optional[str] = None) -> str:
        """Create a new conversation record."""
        if not self.pool:
            import uuid
            conversation_id = str(uuid.uuid4())
            conversation = Conversation(
                conversation_id=conversation_id,
                customer_id=customer_id,
                channel=channel,
                topic=topic,
                started_at=datetime.now(),
                updated_at=datetime.now()
            )
            self._memory_conversations[conversation_id] = conversation
            return conversation_id

        query = """
        INSERT INTO conversations (customer_id, channel, topic)
        VALUES ($1, $2, $3)
        RETURNING conversation_id
        """

        async with self.pool.acquire() as conn:
            conversation_id = await conn.fetchval(query, customer_id, channel, topic)
            return conversation_id

    async def add_message(self, conversation_id: str, customer_id: str, sender_type: str,
                        channel: str, content: str, sentiment_positive: float = 0.0,
                        sentiment_negative: float = 0.0, sentiment_neutral: float = 0.0,
                        sentiment_urgency: float = 0.0) -> str:
        """Add a message to a conversation."""
        if not self.pool:
            import uuid
            message_id = str(uuid.uuid4())
            message = Message(
                message_id=message_id,
                conversation_id=conversation_id,
                customer_id=customer_id,
                sender_type=sender_type,
                channel=channel,
                content=content,
                sentiment_positive=sentiment_positive,
                sentiment_negative=sentiment_negative,
                sentiment_neutral=sentiment_neutral,
                sentiment_urgency=sentiment_urgency,
                created_at=datetime.now()
            )
            self._memory_messages.append(message)
            if conversation_id in self._memory_conversations:
                self._memory_conversations[conversation_id].updated_at = datetime.now()
            return message_id

        query = """
        INSERT INTO messages (
            conversation_id, customer_id, sender_type, channel, content,
            sentiment_positive, sentiment_negative, sentiment_neutral, sentiment_urgency
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        RETURNING message_id
        """

        async with self.pool.acquire() as conn:
            message_id = await conn.fetchval(
                query, conversation_id, customer_id, sender_type, channel,
                content, sentiment_positive, sentiment_negative, sentiment_neutral, sentiment_urgency
            )

            # Update conversation timestamp
            update_conv_query = """
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = $1
            """
            await conn.execute(update_conv_query, conversation_id)

            return message_id

    async def get_conversation_history(self, customer_id: str, limit: int = 10) -> List[Message]:
        """Get recent conversation history for a customer."""
        if not self.pool:
            # Check in-memory messages for this customer
            history = [m for m in self._memory_messages if m.customer_id == customer_id]
            # Sort by date (already roughly sorted as we append)
            history.sort(key=lambda m: m.created_at, reverse=True)
            return history[:limit]

        query = """
        SELECT m.message_id, m.conversation_id, m.customer_id, m.sender_type, m.channel,
               m.content, m.sentiment_positive, m.sentiment_negative, m.sentiment_neutral,
               m.sentiment_urgency, m.created_at
        FROM messages m
        JOIN conversations c ON m.conversation_id = c.conversation_id
        WHERE c.customer_id = $1
        ORDER BY m.created_at DESC
        LIMIT $2
        """

        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, customer_id, limit)
            return [
                Message(
                    message_id=row['message_id'],
                    conversation_id=row['conversation_id'],
                    customer_id=row['customer_id'],
                    sender_type=row['sender_type'],
                    channel=row['channel'],
                    content=row['content'],
                    sentiment_positive=row['sentiment_positive'],
                    sentiment_negative=row['sentiment_negative'],
                    sentiment_neutral=row['sentiment_neutral'],
                    sentiment_urgency=row['sentiment_urgency'],
                    created_at=row['created_at']
                )
                for row in rows
            ]

    async def create_ticket(self, customer_id: str, conversation_id: Optional[str],
                           subject: Optional[str], description: str,
                           priority: str = 'medium') -> str:
        """Create a new support ticket."""
        if not self.pool:
            import uuid
            ticket_id = str(uuid.uuid4())
            ticket = Ticket(
                ticket_id=ticket_id,
                customer_id=customer_id,
                conversation_id=conversation_id,
                subject=subject,
                description=description,
                priority=priority,
                status='open',
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            self._memory_tickets[ticket_id] = ticket
            return ticket_id

        query = """
        INSERT INTO tickets (customer_id, conversation_id, subject, description, priority)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING ticket_id
        """

        async with self.pool.acquire() as conn:
            ticket_id = await conn.fetchval(query, customer_id, conversation_id, subject, description, priority)
            return ticket_id

    async def escalate_to_human(self, ticket_id: str, customer_id: str,
                               reason: str, level: str = 'medium') -> str:
        """Create an escalation record."""
        if not self.pool:
            import uuid
            escalation_id = str(uuid.uuid4())
            escalation = Escalation(
                escalation_id=escalation_id,
                ticket_id=ticket_id,
                customer_id=customer_id,
                reason=reason,
                level=level,
                status='pending_assignment',
                created_at=datetime.now()
            )
            self._memory_escalations[escalation_id] = escalation
            return escalation_id

        query = """
        INSERT INTO escalations (ticket_id, customer_id, reason, level)
        VALUES ($1, $2, $3, $4)
        RETURNING escalation_id
        """

        async with self.pool.acquire() as conn:
            escalation_id = await conn.fetchval(query, ticket_id, customer_id, reason, level)
            return escalation_id

    async def update_escalation_status(self, escalation_id: str, status: str):
        """Update the status of an escalation."""
        if not self.pool:
            if escalation_id in self._memory_escalations:
                esc = self._memory_escalations[escalation_id]
                esc.status = status
                if status == 'resolved':
                    esc.resolved_at = datetime.now()
            return

        query = """
        UPDATE escalations
        SET status = $1, resolved_at = CASE WHEN $1 = 'resolved' THEN CURRENT_TIMESTAMP ELSE resolved_at END
        WHERE escalation_id = $2
        """

        async with self.pool.acquire() as conn:
            await conn.execute(query, status, escalation_id)

    async def search_knowledge_base(self, query_text: str, max_results: int = 3) -> List[Dict[str, str]]:
        """
        Search the knowledge base using semantic search.
        Note: This is a placeholder - actual implementation would use vector similarity.
        """
        # Placeholder implementation - in production, this would use pgvector or similar
        # for semantic search based on embeddings

        # For now, return mock results based on simple text matching
        # In a real implementation, this would connect to a vector database
        return [
            {
                'title': 'Importing Contacts from CSV',
                'content': 'To import contacts from a CSV file, navigate to Contacts > Import. Ensure your CSV has columns for Name, Email, and Phone. The system supports up to 10,000 contacts per import.',
                'relevance_score': 0.9
            },
            {
                'title': 'Troubleshooting Login Issues',
                'content': 'If experiencing login issues, first try clearing your browser cache and cookies. If that fails, reset your password using the "Forgot Password" link.',
                'relevance_score': 0.8
            },
            {
                'title': 'Setting Up Custom Fields',
                'content': 'Custom fields allow you to track additional information about your contacts. Go to Settings > Custom Fields to create new fields for your organization.',
                'relevance_score': 0.7
            }
        ][:max_results]


# Global database manager instance
db_manager = DatabaseManager()


async def init_db():
    """Initialize the database connection."""
    await db_manager.initialize()


# Example usage
async def example_usage():
    """Example of how to use the database manager."""
    await init_db()

    # Create or get a customer
    customer_id = await db_manager.get_or_create_customer(
        email="john.doe@example.com",
        name="John Doe",
        tier="professional"
    )
    print(f"Customer ID: {customer_id}")

    # Create a conversation
    conversation_id = await db_manager.create_conversation(
        customer_id=customer_id,
        channel="email",
        topic="CSV Import Issue"
    )
    print(f"Conversation ID: {conversation_id}")

    # Add a message
    message_id = await db_manager.add_message(
        conversation_id=conversation_id,
        customer_id=customer_id,
        sender_type="customer",
        channel="email",
        content="I'm having trouble importing contacts from a CSV file.",
        sentiment_negative=0.3,
        sentiment_urgency=0.5
    )
    print(f"Message ID: {message_id}")

    # Create a ticket
    ticket_id = await db_manager.create_ticket(
        customer_id=customer_id,
        conversation_id=conversation_id,
        subject="CSV Import Issue",
        description="Customer is having trouble importing contacts from a CSV file.",
        priority="medium"
    )
    print(f"Ticket ID: {ticket_id}")

    # Search knowledge base
    results = await db_manager.search_knowledge_base("import contacts CSV")
    print(f"Knowledge base search results: {len(results)} found")

    await db_manager.close()


if __name__ == "__main__":
    asyncio.run(example_usage())
