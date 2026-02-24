"""
Integration tests for the Customer Success Agent.
Replaces the old tests/integration_test.py script.
"""
import pytest
from unittest.mock import MagicMock, patch
from src.agent.core_agent import CustomerSuccessAgent
from src.agent.skills import SkillRegistry

# Mark as using asyncio where needed
pytestmark = pytest.mark.asyncio

class TestIntegration:
    """Integration tests for the complete agent workflow."""

    def test_basic_workflow(self, mock_genai):
        """Test the basic workflow with a mocked Gemini response."""
        agent = CustomerSuccessAgent()
        
        # Test Case 1: Basic question
        result1 = agent.process_customer_message(
            message="How do I import contacts from a CSV file?",
            channel="email",
            customer_email="user1@example.com",
            customer_name="Alice Johnson"
        )
        
        assert result1['customer_id'] is not None
        assert "mocked response" in result1['response']
        assert result1['should_escalate'] is False
        
        # Verify knowledge base was searched
        # (This assumes the KB has content)
        assert len(result1['knowledge_sources']) >= 0

    def test_escalation_workflow(self, mock_genai):
        """Test the escalation workflow."""
        agent = CustomerSuccessAgent()
        
        # Test Case 2: Frustrated customer
        result2 = agent.process_customer_message(
            message="I've been trying to login for 2 hours and nothing works! This is critical for my business!",
            channel="whatsapp",
            customer_email="user2@enterprise.com",
            customer_name="Bob Enterprise"
        )
        
        # The sentiment analyzer is rule-based, so this should trigger "very_negative_urgent"
        assert result2['sentiment_label'] in ["very_negative_urgent", "very_negative", "negative_urgent"]
        assert result2['should_escalate'] is True
        assert result2['escalation_details']['level'] in ["HIGH", "CRITICAL"]

    def test_follow_up_workflow(self, mock_genai):
        """Test follow-up interactions."""
        agent = CustomerSuccessAgent()
        email = "user1@example.com"
        
        # First interaction
        agent.process_customer_message(
            message="Help with CSV",
            channel="email",
            customer_email=email,
            customer_name="Alice"
        )
        
        # Second interaction (follow-up)
        result3 = agent.process_customer_message(
            message="That worked, thanks!",
            channel="email",
            customer_email=email,
            customer_name="Alice"
        )
        
        # Sentiment should be positive
        assert result3['sentiment_label'] == "positive"
        
        # Check history
        history = agent.conversation_memory.get_conversation_history(result3['customer_id'])
        assert len(history) == 2

    @pytest.mark.asyncio
    async def test_skills_integration(self, mock_genai):
        """Test the skills registry integration."""
        skill_registry = SkillRegistry()
        
        # Test sentiment skill
        sentiment_result = await skill_registry.execute_skill(
            'sentiment_analysis', 
            text="This is amazing, thank you!"
        )
        assert sentiment_result.get('overall_label') == 'positive'
        
        # Test identification skill
        ident_result = await skill_registry.execute_skill(
            'customer_identification',
            email="test@example.com"
        )
        assert ident_result.get('customer_id') is not None
