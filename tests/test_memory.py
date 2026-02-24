"""
Tests for the enhanced conversation memory system.
Replaces tests/test_conversation_memory.py.
"""
import pytest
from src.agent.core_agent import CustomerSuccessAgent, ConversationMemory

class TestMemory:
    """Tests for conversation memory and context tracking."""

    def test_multi_interaction_flow(self, mock_genai):
        """Test multiple interactions with the same customer."""
        agent = CustomerSuccessAgent()
        
        email = "john.doe@example.com"
        
        # Interaction 1
        result1 = agent.process_customer_message(
            message="Hi, I'm having trouble importing contacts from a CSV file.",
            channel="email",
            customer_email=email,
            customer_name="John Doe"
        )
        
        customer_id = result1['customer_id']
        assert customer_id is not None
        
        # Interaction 2
        result2 = agent.process_customer_message(
            message="I tried your suggestion but still getting errors. This is frustrating!",
            channel="whatsapp",
            customer_email=email,
            customer_name="John Doe"
        )
        
        # Should be same customer ID
        assert result2['customer_id'] == customer_id
        
        # Check sentiment tracking
        assert result2['sentiment_label'] in ["negative", "very_negative"]
        
        # Interaction 3
        result3 = agent.process_customer_message(
            message="Thanks! The CSV import is now working correctly.",
            channel="email",
            customer_email=email,
            customer_name="John Doe"
        )
        
        # Check history
        history = agent.conversation_memory.get_conversation_history(customer_id)
        assert len(history) == 3
        
        # Check topics discussed
        topics = agent.conversation_memory.get_topics_discussed(customer_id)
        assert isinstance(topics, list)
        
        # Check channels used
        channels = agent.conversation_memory.get_channels_used(customer_id)
        assert set(channels) == {'email', 'whatsapp'}

    def test_cross_channel_consistency(self, mock_genai):
        """Test customer identification works consistently across channels."""
        agent = CustomerSuccessAgent()
        
        email = "jane.smith@example.com"
        
        # Contact via email
        result1 = agent.process_customer_message(
            message="I need help with custom fields",
            channel="email",
            customer_email=email,
            customer_name="Jane Smith"
        )
        
        # Later contact via WhatsApp with same email
        result2 = agent.process_customer_message(
            message="Any updates on the custom fields?",
            channel="whatsapp",
            customer_email=email,
            customer_phone="+9876543210",
            customer_name="Jane Smith"
        )
        
        # Verify same customer ID
        assert result1['customer_id'] == result2['customer_id']
        
        # Verify history includes both interactions
        history = agent.conversation_memory.get_conversation_history(result1['customer_id'])
        assert len(history) == 2
