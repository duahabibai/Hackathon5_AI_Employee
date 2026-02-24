import json
import os
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum
import google.generativeai as genai
from dotenv import load_dotenv

from .knowledge_base import KnowledgeBase
from .customer_identifier import CustomerIdentifier
from .sentiment_analyzer import SentimentAnalyzer
from .channel_adapter import ChannelAdapter, ChannelType
from .escalation_decider import EscalationDecider, EscalationLevel

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ConversationMemory:
    """
    Maintains conversation history and state for each customer.
    Enhanced to track additional state information like sentiment trends,
    topics discussed, resolution status, etc.
    """

    def __init__(self):
        self.conversations = {}  # customer_id -> list of interactions
        self.customer_state = {}  # customer_id -> current state information

    def add_interaction(self, customer_id: str, interaction: Dict[str, Any]):
        """Add an interaction to a customer's conversation history."""
        if customer_id not in self.conversations:
            self.conversations[customer_id] = []

        self.conversations[customer_id].append(interaction)

        # Update customer state based on the new interaction
        self._update_customer_state(customer_id, interaction)

    def get_conversation_history(self, customer_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent conversation history for a customer."""
        if customer_id in self.conversations:
            return self.conversations[customer_id][-limit:]
        return []

    def get_full_conversation_history(self, customer_id: str) -> List[Dict[str, Any]]:
        """Get the complete conversation history for a customer."""
        return self.conversations.get(customer_id, [])

    def get_sentiment_history(self, customer_id: str) -> List[float]:
        """Get sentiment scores from recent interactions."""
        history = self.get_conversation_history(customer_id)
        return [interaction.get('sentiment', {}).get('negative', 0.0) for interaction in history]

    def get_average_sentiment(self, customer_id: str) -> float:
        """Calculate average sentiment for the customer."""
        sentiments = self.get_sentiment_history(customer_id)
        if not sentiments:
            return 0.5  # Neutral
        return sum(sentiments) / len(sentiments)

    def get_topics_discussed(self, customer_id: str) -> List[str]:
        """Get unique topics discussed with the customer."""
        history = self.get_full_conversation_history(customer_id)
        topics = set()
        for interaction in history:
            if 'knowledge_used' in interaction and interaction['knowledge_used']:
                topics.update(interaction['knowledge_used'])
        return list(topics)

    def get_channels_used(self, customer_id: str) -> List[str]:
        """Get all channels the customer has used."""
        history = self.get_full_conversation_history(customer_id)
        channels = set()
        for interaction in history:
            channels.add(interaction.get('channel', 'unknown'))
        return list(channels)

    def get_resolution_status(self, customer_id: str) -> str:
        """Get the overall resolution status for the customer's issues."""
        history = self.get_full_conversation_history(customer_id)
        if not history:
            return "no_interactions"

        # Check if there are any unresolved escalations
        unresolved_escalations = any(
            interaction.get('should_escalate', False) and
            not interaction.get('resolved', False)
            for interaction in history
        )

        if unresolved_escalations:
            return "escalated_unresolved"

        # Check if recent interactions show satisfaction
        recent_interactions = history[-3:]  # Look at last 3 interactions
        satisfied_count = sum(
            1 for interaction in recent_interactions
            if interaction.get('sentiment', {}).get('positive', 0) > 0.5
        )

        if satisfied_count >= 2:  # At least 2 out of last 3 are positive
            return "resolved_satisfied"
        elif any(
            interaction.get('sentiment', {}).get('negative', 0) > 0.7
            for interaction in recent_interactions
        ):
            return "unresolved_frustrated"
        else:
            return "ongoing"

    def _update_customer_state(self, customer_id: str, interaction: Dict[str, Any]):
        """Update the customer's state based on a new interaction."""
        if customer_id not in self.customer_state:
            self.customer_state[customer_id] = {
                'first_contact_date': interaction['timestamp'],
                'preferred_channel': interaction['channel'],
                'total_interactions': 0,
                'topics_discussed': set(),
                'channels_used': set(),
                'last_interaction_date': interaction['timestamp']
            }

        # Update state
        state = self.customer_state[customer_id]
        state['total_interactions'] += 1
        state['last_interaction_date'] = interaction['timestamp']

        # Update topics and channels
        if 'knowledge_used' in interaction and interaction['knowledge_used']:
            state['topics_discussed'].update(interaction['knowledge_used'])

        state['channels_used'].add(interaction['channel'])

    def get_customer_state(self, customer_id: str) -> Dict[str, Any]:
        """Get the current state information for a customer."""
        return self.customer_state.get(customer_id, {})


class CustomerSuccessAgent:
    """
    Core agent that handles customer inquiries across multiple channels,
    searches knowledge base, maintains conversation memory, and decides
    when to escalate to humans.
    """

    def __init__(self, model: Optional[Any] = None):
        self.knowledge_base = KnowledgeBase()
        self.customer_identifier = CustomerIdentifier()
        self.sentiment_analyzer = SentimentAnalyzer()
        self.channel_adapter = ChannelAdapter()
        self.escalation_decider = EscalationDecider()
        self.conversation_memory = ConversationMemory()

        # Initialize Gemini API
        if model:
            self.model = model
        else:
            gemini_api_key = os.getenv("Gemini_API_Key")
            if gemini_api_key:
                # Strip trailing semicolon if it exists (common issue from .env.example)
                gemini_api_key = gemini_api_key.strip(';')
                genai.configure(api_key=gemini_api_key)
                self.model = genai.GenerativeModel('gemini-2.0-flash')
            else:
                logger.warning("Gemini_API_Key not found in environment variables.")
                self.model = None

        # Load brand voice guidelines
        try:
            with open("context/brand-voice.md", 'r', encoding='utf-8') as f:
                self.brand_voice_guidelines = f.read()
        except FileNotFoundError:
            logger.warning("Brand voice guidelines file not found.")
            self.brand_voice_guidelines = ""

    def process_customer_message(self,
                               message: str,
                               channel: str,
                               customer_email: Optional[str] = None,
                               customer_phone: Optional[str] = None,
                               customer_external_id: Optional[str] = None,
                               customer_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Main agent loop that processes a customer message and returns a response.

        Args:
            message: The customer's message
            channel: The communication channel ('email', 'whatsapp', 'web_form')
            customer_email: Customer's email address
            customer_phone: Customer's phone number
            customer_external_id: Customer's external ID
            customer_name: Customer's name

        Returns:
            Dictionary containing response and metadata
        """
        # 1. Identify the customer
        customer_id = self.customer_identifier.create_unified_customer_id(
            email=customer_email,
            phone=customer_phone,
            external_id=customer_external_id
        )

        # 2. Analyze sentiment
        sentiment_scores = self.sentiment_analyzer.analyze_sentiment(message)
        sentiment_label = self.sentiment_analyzer.get_overall_sentiment_label(sentiment_scores)

        # 3. Search knowledge base for relevant information
        knowledge_results = self.knowledge_base.search(message, max_results=3)

        # 4. Generate initial response based on knowledge base
        initial_response = self._generate_response(message, knowledge_results)

        # 5. Get conversation history for context
        conversation_history = self.conversation_memory.get_conversation_history(customer_id)
        interaction_count = len(conversation_history)

        # 6. Determine if escalation is needed
        should_escalate, escalation_level, escalation_reason = self.escalation_decider.should_escalate(
            message=message,
            sentiment_scores=sentiment_scores,
            customer_context={
                'id': customer_id,
                'name': customer_name,
                'email': customer_email,
                'tier': self._get_customer_tier(customer_email)  # Simplified
            },
            interaction_count=interaction_count
        )

        # 7. Adapt response for the specific channel
        customer_context = {
            'name': customer_name,
            'sentiment': sentiment_scores,
            'relevant_docs': knowledge_results
        }

        # Map string channel names to ChannelType enums
        channel_map = {
            'email': ChannelType.EMAIL,
            'whatsapp': ChannelType.WHATSAPP,
            'web_form': ChannelType.WEB_FORM
        }
        channel_enum = channel_map.get(channel, ChannelType.EMAIL)
        final_response = self.channel_adapter.adapt_response(
            initial_response,
            channel_enum,
            customer_context
        )

        # 8. Create interaction record
        interaction_record = {
            'timestamp': datetime.now().isoformat(),
            'customer_id': customer_id,
            'channel': channel,
            'original_message': message,
            'response': final_response,
            'sentiment': sentiment_scores,
            'sentiment_label': sentiment_label,
            'knowledge_used': [result['title'] for result in knowledge_results],
            'should_escalate': should_escalate,
            'escalation_level': escalation_level.value if should_escalate else 0,
            'escalation_reason': escalation_reason if should_escalate else None
        }

        # 9. Store in conversation memory
        self.conversation_memory.add_interaction(customer_id, interaction_record)

        # 10. Prepare final response
        result = {
            'customer_id': customer_id,
            'response': final_response,
            'sentiment_analysis': sentiment_scores,
            'sentiment_label': sentiment_label,
            'knowledge_sources': knowledge_results,
            'should_escalate': should_escalate,
            'escalation_details': {
                'level': escalation_level.name if should_escalate else None,
                'reason': escalation_reason if should_escalate else None
            } if should_escalate else None,
            'conversation_token': f"{customer_id}:{len(conversation_history) + 1}"
        }

        return result

    def _generate_response(self, customer_query: str, knowledge_results: List[Dict[str, str]]) -> str:
        """
        Generate a response based on customer query and knowledge base results using Gemini LLM.
        """
        if not self.model:
            # Fallback if Gemini is not available
            if not knowledge_results:
                return ("I couldn't find specific information about your query in our documentation. "
                       "Let me connect you with a support specialist who can help you directly.")
            
            response_parts = ["Based on our documentation, here's what I found regarding your question:"]
            for i, result in enumerate(knowledge_results):
                response_parts.append(f"\n{i+1}. {result['title']}")
                response_parts.append(f"   {result['content'][:200]}...")
            return " ".join(response_parts)

        # Prepare context from knowledge base
        context = ""
        if knowledge_results:
            context = "RELEVANT KNOWLEDGE BASE SECTIONS:\n"
            for result in knowledge_results:
                context += f"--- {result['title']} ---\n{result['content']}\n\n"
        else:
            context = "No specific knowledge base sections found for this query."

        # Construct prompt
        prompt = f"""
You are a professional and helpful Customer Success AI Agent for SaaSFlow.
Your goal is to provide accurate, helpful, and concise answers based ONLY on the provided knowledge base context.

BRAND VOICE GUIDELINES:
{self.brand_voice_guidelines}

{context}

CUSTOMER QUERY:
{customer_query}

INSTRUCTIONS:
1. Use the knowledge base information to answer the query.
2. If the answer is not in the knowledge base, politely state that you don't have that information and offer to escalate.
3. Keep the tone professional, empathetic, and aligned with the brand voice.
4. If you are suggesting steps, use a clear, numbered list.
5. Do not make up information that is not in the knowledge base.

RESPONSE:
"""
        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error(f"Error generating response from Gemini: {e}")
            return "I apologize, but I encountered an error while processing your request. Let me connect you with a support specialist."

    def _get_customer_tier(self, email: Optional[str]) -> str:
        """
        Determine customer tier based on email or other identifiers.
        This is a simplified version - in reality, this would come from a CRM/database.
        """
        if not email:
            return "basic"

        # In a real system, this would look up customer details in a database
        # For demo purposes, we'll just return a default
        return "professional"


def main():
    """
    Example usage of the Customer Success Agent
    """
    agent = CustomerSuccessAgent()

    # Example customer inquiry
    test_cases = [
        {
            "message": "Hi, I'm trying to import my existing customer contacts from a CSV file but keep getting a format error. Can you help me with the correct format?",
            "channel": "email",
            "customer_email": "john.doe@example.com",
            "customer_name": "John Doe"
        },
        {
            "message": "Hey! My pipeline isn't showing any deals. Where did they all go? Panic mode 😰",
            "channel": "whatsapp",
            "customer_phone": "+1234567890",
            "customer_name": "Jane Smith"
        },
        {
            "message": "We're looking to integrate SaaSFlow with our accounting software Xero. Is this possible?",
            "channel": "web_form",
            "customer_email": "sarah.manager@business.io",
            "customer_name": "Sarah Manager"
        }
    ]

    for i, case in enumerate(test_cases):
        print(f"\n--- Test Case {i+1} ---")
        result = agent.process_customer_message(**case)

        print(f"Customer ID: {result['customer_id']}")
        print(f"Response: {result['response']}")
        print(f"Sentiment: {result['sentiment_label']}")
        print(f"Should Escalate: {result['should_escalate']}")
        if result['should_escalate']:
            print(f"Escalation: {result['escalation_details']}")
        print("-" * 50)


if __name__ == "__main__":
    main()