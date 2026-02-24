"""
Reusable Agent Skills for the Customer Success AI Agent.

These skills encapsulate specific capabilities that can be reused across
different parts of the agent or even in different agents.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import asyncio

from .knowledge_base import KnowledgeBase
from .sentiment_analyzer import SentimentAnalyzer
from .escalation_decider import EscalationDecider, EscalationLevel
from .channel_adapter import ChannelAdapter, ChannelType
from .customer_identifier import CustomerIdentifier


class AgentSkill(ABC):
    """
    Abstract base class for all agent skills.
    """

    @abstractmethod
    async def execute(self, *args, **kwargs) -> Dict[str, Any]:
        """
        Execute the skill with the provided arguments.

        Args:
            *args: Positional arguments for the skill
            **kwargs: Keyword arguments for the skill

        Returns:
            Dictionary containing the result of the skill execution
        """
        pass


class KnowledgeRetrievalSkill(AgentSkill):
    """
    Skill for retrieving relevant information from the knowledge base.
    """

    def __init__(self, knowledge_base: KnowledgeBase):
        self.knowledge_base = knowledge_base

    async def execute(self, query: str, max_results: int = 3) -> Dict[str, Any]:
        """
        Execute knowledge retrieval.

        Args:
            query: Search query for the knowledge base
            max_results: Maximum number of results to return

        Returns:
            Dictionary with search results and metadata
        """
        try:
            results = self.knowledge_base.search(query, max_results)
            return {
                "success": True,
                "results": results,
                "query": query,
                "num_results": len(results),
                "max_results_requested": max_results
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "results": [],
                "query": query
            }


class SentimentAnalysisSkill(AgentSkill):
    """
    Skill for analyzing the sentiment of customer messages.
    """

    def __init__(self, analyzer: SentimentAnalyzer):
        self.analyzer = analyzer

    async def execute(self, text: str) -> Dict[str, Any]:
        """
        Execute sentiment analysis.

        Args:
            text: Text to analyze for sentiment

        Returns:
            Dictionary with sentiment scores and labels
        """
        try:
            scores = self.analyzer.analyze_sentiment(text)
            label = self.analyzer.get_overall_sentiment_label(scores)

            return {
                "success": True,
                "sentiment_scores": scores,
                "overall_label": label,
                "text_preview": text[:100] + "..." if len(text) > 100 else text
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "sentiment_scores": {},
                "overall_label": "error"
            }


class EscalationDecisionSkill(AgentSkill):
    """
    Skill for determining whether an interaction should be escalated to a human.
    """

    def __init__(self, decider: EscalationDecider):
        self.decider = decider

    async def execute(self,
                     message: str,
                     sentiment_scores: Dict[str, float],
                     customer_context: Optional[Dict[str, Any]] = None,
                     interaction_count: int = 0) -> Dict[str, Any]:
        """
        Execute escalation decision.

        Args:
            message: The customer message
            sentiment_scores: Sentiment analysis results
            customer_context: Information about the customer
            interaction_count: Number of interactions in this thread

        Returns:
            Dictionary with escalation decision and details
        """
        try:
            should_escalate, level, reason = self.decider.should_escalate(
                message=message,
                sentiment_scores=sentiment_scores,
                customer_context=customer_context,
                interaction_count=interaction_count
            )

            return {
                "success": True,
                "should_escalate": should_escalate,
                "escalation_level": level.name if should_escalate else None,
                "escalation_reason": reason if should_escalate else None,
                "escalation_value": level.value if should_escalate else 0
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "should_escalate": False,
                "escalation_level": None,
                "escalation_reason": "Error occurred during escalation decision"
            }


class ChannelAdaptationSkill(AgentSkill):
    """
    Skill for adapting responses to be appropriate for different communication channels.
    """

    def __init__(self, adapter: ChannelAdapter):
        self.adapter = adapter

    async def execute(self,
                     original_response: str,
                     channel: str,
                     customer_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Execute channel adaptation.

        Args:
            original_response: The base response to adapt
            channel: The communication channel (email, whatsapp, web_form)
            customer_context: Additional context about the customer

        Returns:
            Dictionary with adapted response and metadata
        """
        try:
            # Map string channel to ChannelType enum
            channel_map = {
                'email': ChannelType.EMAIL,
                'whatsapp': ChannelType.WHATSAPP,
                'web_form': ChannelType.WEB_FORM
            }
            channel_enum = channel_map.get(channel, ChannelType.EMAIL)

            adapted_response = self.adapter.adapt_response(
                original_response,
                channel_enum,
                customer_context
            )

            return {
                "success": True,
                "original_response": original_response,
                "adapted_response": adapted_response,
                "channel": channel,
                "customer_context_used": customer_context is not None
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "original_response": original_response,
                "adapted_response": original_response,  # Return original if adaptation fails
                "channel": channel
            }


class CustomerIdentificationSkill(AgentSkill):
    """
    Skill for identifying and normalizing customer identity across different channels.
    """

    def __init__(self, identifier: CustomerIdentifier):
        self.identifier = identifier

    async def execute(self,
                     email: Optional[str] = None,
                     phone: Optional[str] = None,
                     external_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Execute customer identification.

        Args:
            email: Customer's email address
            phone: Customer's phone number
            external_id: Customer's external ID

        Returns:
            Dictionary with customer ID and identification details
        """
        try:
            customer_id = self.identifier.create_unified_customer_id(
                email=email,
                phone=phone,
                external_id=external_id
            )

            return {
                "success": True,
                "customer_id": customer_id,
                "email_used": email is not None,
                "phone_used": phone is not None,
                "external_id_used": external_id is not None,
                "identifiers_provided": {
                    "email": email,
                    "phone": phone,
                    "external_id": external_id
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "customer_id": None,
                "email_used": email is not None,
                "phone_used": phone is not None,
                "external_id_used": external_id is not None
            }


class SkillRegistry:
    """
    Registry to manage and access all agent skills.
    """

    def __init__(self):
        self.knowledge_base = KnowledgeBase()
        self.sentiment_analyzer = SentimentAnalyzer()
        self.escalation_decider = EscalationDecider()
        self.channel_adapter = ChannelAdapter()
        self.customer_identifier = CustomerIdentifier()

        # Initialize all skills
        self.skills = {
            'knowledge_retrieval': KnowledgeRetrievalSkill(self.knowledge_base),
            'sentiment_analysis': SentimentAnalysisSkill(self.sentiment_analyzer),
            'escalation_decision': EscalationDecisionSkill(self.escalation_decider),
            'channel_adaptation': ChannelAdaptationSkill(self.channel_adapter),
            'customer_identification': CustomerIdentificationSkill(self.customer_identifier)
        }

    def get_skill(self, skill_name: str) -> Optional[AgentSkill]:
        """
        Get a skill by name.

        Args:
            skill_name: Name of the skill to retrieve

        Returns:
            The requested skill or None if not found
        """
        return self.skills.get(skill_name)

    def get_all_skills(self) -> Dict[str, AgentSkill]:
        """
        Get all registered skills.

        Returns:
            Dictionary of all skills mapped by name
        """
        return self.skills.copy()

    async def execute_skill(self, skill_name: str, *args, **kwargs) -> Dict[str, Any]:
        """
        Execute a skill by name.

        Args:
            skill_name: Name of the skill to execute
            *args: Positional arguments for the skill
            **kwargs: Keyword arguments for the skill

        Returns:
            Result of the skill execution
        """
        skill = self.get_skill(skill_name)
        if not skill:
            return {
                "success": False,
                "error": f"Skill '{skill_name}' not found",
                "result": None
            }

        return await skill.execute(*args, **kwargs)


async def example_usage():
    """
    Example of how to use the skills registry.
    """
    registry = SkillRegistry()

    # Example: Use knowledge retrieval skill
    knowledge_result = await registry.execute_skill(
        'knowledge_retrieval',
        query="import contacts CSV",
        max_results=2
    )
    print("Knowledge retrieval result:", knowledge_result)

    # Example: Use sentiment analysis skill
    sentiment_result = await registry.execute_skill(
        'sentiment_analysis',
        text="I'm having trouble importing my contacts and it's really frustrating!"
    )
    print("Sentiment analysis result:", sentiment_result)

    # Example: Use customer identification skill
    identification_result = await registry.execute_skill(
        'customer_identification',
        email="customer@example.com",
        phone="+1234567890"
    )
    print("Customer identification result:", identification_result)

    # Example: Use channel adaptation skill
    adaptation_result = await registry.execute_skill(
        'channel_adaptation',
        original_response="Please check the documentation for importing contacts.",
        channel="whatsapp",
        customer_context={"name": "John", "sentiment": sentiment_result.get("sentiment_scores", {})}
    )
    print("Channel adaptation result:", adaptation_result)


if __name__ == "__main__":
    asyncio.run(example_usage())