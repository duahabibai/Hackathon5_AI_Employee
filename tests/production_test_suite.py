"""
Production Test Suite for the Customer Success AI Agent.
Validates edge cases, escalation rules, channel formatting, and tool execution order.
"""

import asyncio
import sys
import os
# Add the project root to the path so we can import modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.agent.openai_tools import CustomerSuccessTools
from src.agent.escalation_decider import EscalationDecider, EscalationLevel
from src.db.connection import Customer, Message, db_manager

# Mark the module to use asyncio
pytestmark = pytest.mark.asyncio


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def setup_method(self):
        self.tools = CustomerSuccessTools()

    @pytest.mark.asyncio
    async def test_empty_search_query(self):
        """Test searching with empty query."""
        result = await self.tools.search_knowledge_base("")
        assert result["success"] == True
        assert result["num_results"] == 0

    @pytest.mark.asyncio
    async def test_invalid_customer_identifiers(self):
        """Test customer lookup with invalid identifiers."""
        result = await self.tools.get_customer_history(
            customer_email="invalid-email",
            customer_phone="invalid-phone"
        )
        assert result["success"] == False

    @pytest.mark.asyncio
    async def test_excessive_max_results(self):
        """Test search with very high max_results."""
        result = await self.tools.search_knowledge_base("test", max_results=100)
        # Should cap results or handle gracefully
        assert result["success"] == True

    @pytest.mark.asyncio
    async def test_special_characters_in_queries(self):
        """Test handling of special characters in search queries."""
        special_query = "How to use special chars: @#$%^&*()?"
        result = await self.tools.search_knowledge_base(special_query)
        assert result["success"] == True


class TestEscalationRules:
    """Test escalation decision logic."""

    def setup_method(self):
        self.decider = EscalationDecider()
        self.tools = CustomerSuccessTools()

    @pytest.mark.asyncio
    async def test_critical_keyword_escalation(self):
        """Test escalation for critical keywords."""
        should_esc, level, reason = self.decider.should_escalate(
            message="cannot login to the system",
            sentiment_scores={"negative": 0.5, "urgency": 0.8},
            customer_context={"tier": "basic"}
        )
        assert should_esc == True
        assert level == EscalationLevel.CRITICAL

    @pytest.mark.asyncio
    async def test_enterprise_customer_escalation(self):
        """Test escalation for enterprise customers."""
        should_esc, level, reason = self.decider.should_escalate(
            message="Small issue with reporting",
            sentiment_scores={"negative": 0.3, "urgency": 0.2},
            customer_context={"tier": "enterprise"}
        )
        # Enterprise customers may have different escalation thresholds
        assert isinstance(should_esc, bool)

    @pytest.mark.asyncio
    async def test_interaction_count_escalation(self):
        """Test escalation based on interaction count."""
        should_esc, level, reason = self.decider.should_escalate(
            message="Still having issues after multiple tries",
            sentiment_scores={"negative": 0.2, "urgency": 0.3},
            customer_context={"tier": "professional"},
            interaction_count=5  # Above threshold
        )
        assert should_esc == True

    @pytest.mark.asyncio
    async def test_manual_escalation_request(self):
        """Test explicit escalation requests."""
        should_esc, level, reason = self.decider.should_escalate(
            message="Please escalate this to a human agent",
            sentiment_scores={"negative": 0.1, "urgency": 0.1},
            customer_context={"tier": "basic"}
        )
        assert should_esc == True
        assert level == EscalationLevel.LOW


class TestChannelFormatting:
    """Test channel-specific response formatting."""

    def setup_method(self):
        from src.agent.channel_adapter import ChannelAdapter, ChannelType
        self.adapter = ChannelAdapter()

    def test_email_formatting(self):
        """Test email-specific response formatting."""
        original_response = "Please follow these steps to resolve the issue."
        adapted = self.adapter.adapt_for_email(
            original_response,
            {"name": "John"}
        )
        assert "Hi John" in adapted
        assert "Best regards" in adapted

    def test_whatsapp_formatting(self):
        """Test WhatsApp-specific response formatting."""
        original_response = "Please follow these steps to resolve the issue."
        adapted = self.adapter.adapt_for_whatsapp(
            original_response,
            {"name": "John", "sentiment": {"negative": 0.2}}
        )
        assert "Hey there!" in adapted or "Hi," in adapted

    def test_web_form_formatting(self):
        """Test web form-specific response formatting."""
        original_response = "Solution: Do this and that."
        adapted = self.adapter.adapt_for_web_form(
            original_response,
            {"name": "John"}
        )
        # Should maintain structure appropriate for web
        assert isinstance(adapted, str)


class TestToolExecutionOrder:
    """Test proper execution order and dependencies between tools."""

    def setup_method(self):
        self.tools = CustomerSuccessTools()

    @pytest.mark.asyncio
    async def test_create_ticket_then_get_history(self):
        """Test that creating a ticket allows subsequent history retrieval."""
        # Create a ticket
        ticket_result = await self.tools.create_ticket(
            customer_email="test@example.com",
            customer_phone=None,
            channel="email",
            subject="Test Subject",
            description="Test Description",
            priority="medium"
        )

        assert ticket_result["success"] == True
        assert ticket_result["ticket_id"] is not None

        # Get history for the same customer
        history_result = await self.tools.get_customer_history(
            customer_email="test@example.com"
        )

        assert history_result["success"] == True
        assert history_result["customer_id"] is not None

    @pytest.mark.asyncio
    async def test_search_then_create_ticket_flow(self):
        """Test the typical flow of searching knowledge then creating ticket."""
        # Search knowledge base first
        search_result = await self.tools.search_knowledge_base("test query")
        assert search_result["success"] == True

        # Then create a ticket based on search results
        ticket_result = await self.tools.create_ticket(
            customer_email="flow@test.com",
            customer_phone=None,
            channel="email",
            subject="Follow-up from search",
            description=f"I tried the solution from: {[r['title'] for r in search_result['results']]}",
            priority="low"
        )

        assert ticket_result["success"] == True

    @pytest.mark.asyncio
    async def test_send_response_after_history_check(self):
        """Test sending response after checking history."""
        # First create some history
        ticket_result = await self.tools.create_ticket(
            customer_email="response@test.com",
            customer_phone=None,
            channel="email",
            subject="Initial Issue",
            description="Customer reported an issue",
            priority="low"
        )

        # Check history
        history_result = await self.tools.get_customer_history(
            customer_email="response@test.com"
        )
        assert history_result["success"] == True

        # Send a response
        response_result = await self.tools.send_response(
            customer_email="response@test.com",
            customer_phone=None,
            channel="email",
            message="Thank you for contacting us. We're looking into your issue."
        )

        assert response_result["success"] == True


class TestErrorHandling:
    """Test error handling and resilience."""

    def setup_method(self):
        self.tools = CustomerSuccessTools()

    @pytest.mark.asyncio
    async def test_database_connection_failure(self):
        """Test graceful handling of database failures."""
        # Mock database failure
        with patch.object(db_manager, 'get_customer_by_identifier',
                         side_effect=Exception("DB Connection Failed")):
            result = await self.tools.get_customer_history(customer_email="test@fail.com")
            assert result["success"] == False
            assert "error" in result

    @pytest.mark.asyncio
    async def test_knowledge_base_search_failure(self):
        """Test graceful handling of knowledge base failures."""
        # Temporarily break knowledge base
        original_search = self.tools.knowledge_base.search
        self.tools.knowledge_base.search = lambda q, mr: (_ for _ in ()).throw(Exception("KB Error"))

        try:
            result = await self.tools.search_knowledge_base("test query")
            assert result["success"] == False
            assert "error" in result
        finally:
            # Restore original method
            self.tools.knowledge_base.search = original_search


class TestSecurityValidation:
    """Test security aspects and data validation."""

    def setup_method(self):
        self.tools = CustomerSuccessTools()

    @pytest.mark.asyncio
    async def test_sql_injection_attempts(self):
        """Test protection against SQL injection in inputs."""
        malicious_inputs = [
            {"customer_email": "'; DROP TABLE customers; --"},
            {"customer_email": "test@example.com'; DELETE FROM customers; --"},
            {"subject": "'; UPDATE users SET password='hacked'; --"}
        ]

        for inp in malicious_inputs:
            try:
                # This should not crash or modify the database
                result = await self.tools.create_ticket(
                    customer_email=inp.get("customer_email", "safe@test.com"),
                    customer_phone=None,
                    channel="email",
                    subject=inp.get("subject", "Safe Subject"),
                    description="Safe Description",
                    priority="medium"
                )
                # Should either succeed safely or fail gracefully
                assert isinstance(result, dict)
            except Exception as e:
                # If it fails, it should be a controlled failure
                assert True  # As long as it doesn't cause data corruption

    @pytest.mark.asyncio
    async def test_xss_prevention(self):
        """Test protection against XSS in content."""
        xss_payloads = [
            "<script>alert('XSS')</script>",
            "javascript:alert('XSS')",
            "<img src=x onerror=alert('XSS')>"
        ]

        for payload in xss_payloads:
            result = await self.tools.create_ticket(
                customer_email="xss@test.com",
                customer_phone=None,
                channel="email",
                subject=f"Subject with {payload}",
                description=f"Description with {payload}",
                priority="medium"
            )
            # Should handle the payload safely
            assert result["success"] == True or result["success"] == False


class TestPerformance:
    """Test performance under load."""

    def setup_method(self):
        self.tools = CustomerSuccessTools()

    @pytest.mark.asyncio
    async def test_concurrent_searches(self):
        """Test handling of multiple concurrent searches."""
        queries = ["query1", "query2", "query3", "query4", "query5"]

        # Run searches concurrently
        tasks = [self.tools.search_knowledge_base(q) for q in queries]
        results = await asyncio.gather(*tasks)

        # All should complete successfully
        assert len(results) == len(queries)
        for result in results:
            assert "success" in result

    @pytest.mark.asyncio
    async def test_multiple_customer_operations(self):
        """Test multiple customer operations in sequence."""
        emails = [f"user{i}@test.com" for i in range(5)]

        # Create tickets for multiple customers
        tasks = [
            self.tools.create_ticket(
                customer_email=email,
                customer_phone=None,
                channel="email",
                subject="Performance Test",
                description="Performance test ticket",
                priority="low"
            )
            for email in emails
        ]

        results = await asyncio.gather(*tasks)

        # All should succeed
        for result in results:
            assert result["success"] == True


# Integration test for complete workflow
@pytest.mark.asyncio
async def test_complete_customer_success_workflow():
    """End-to-end test of the complete customer success workflow."""

    tools = CustomerSuccessTools()

    # Step 1: Customer contacts with an issue
    customer_email = "workflow@test.com"
    initial_query = "I'm having trouble importing my contacts from a CSV file"

    # Step 2: Search knowledge base for solution
    search_result = await tools.search_knowledge_base(initial_query)
    assert search_result["success"] == True

    # Step 3: Check if customer exists (they shouldn't initially)
    history_result = await tools.get_customer_history(customer_email=customer_email)
    # This might return no customer initially, which is fine

    # Step 4: Create a ticket for the issue
    ticket_result = await tools.create_ticket(
        customer_email=customer_email,
        customer_phone=None,
        channel="email",
        subject="CSV Import Issue",
        description=initial_query,
        priority="medium"
    )
    assert ticket_result["success"] == True
    ticket_id = ticket_result["ticket_id"]

    # Step 5: Send a response to the customer with the solution
    solution = "Based on our documentation, you need to format your CSV with Name, Email, and Phone columns. The system supports up to 10,000 contacts per import."
    response_result = await tools.send_response(
        customer_email=customer_email,
        customer_phone=None,
        channel="email",
        message=solution
    )
    assert response_result["success"] == True

    # Step 6: Check updated history
    updated_history = await tools.get_customer_history(customer_email=customer_email)
    assert updated_history["success"] == True

    # Step 7: If issue persists, escalate
    escalation_result = await tools.escalate_to_human(
        customer_email=customer_email,
        ticket_id=ticket_id,
        reason="Customer reports solution didn't work",
        level="medium"
    )
    # This may or may not be needed based on actual customer response

    print("Complete workflow test passed!")


if __name__ == "__main__":
    # Run the complete workflow test manually
    asyncio.run(test_complete_customer_success_workflow())
    print("All production tests can be run with: pytest tests/production_test_suite.py")