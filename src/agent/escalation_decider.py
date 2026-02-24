from typing import Dict, Any, Tuple
from enum import Enum

class EscalationLevel(Enum):
    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

class EscalationDecider:
    """
    Determines when customer interactions should be escalated to human agents
    based on various factors like sentiment, issue type, customer value, etc.
    """

    def __init__(self, escalation_rules_path: str = "context/escalation-rules.md"):
        self.escalation_rules_path = escalation_rules_path
        self.rules = self._load_escalation_rules()

    def _load_escalation_rules(self) -> Dict[str, Any]:
        """Load escalation rules from the documentation."""
        # In a real implementation, we would parse the rules file
        # For now, we'll define the rules programmatically
        return {
            'critical_keywords': ['cannot login', 'data loss', 'security', 'payment failure', 'system outage'],
            'high_priority_keywords': ['enterprise', 'urgent', 'business affected', 'team cannot', 'stopped working'],
            'sentiment_threshold': 0.7,  # If negative sentiment > 0.7, escalate
            'interaction_threshold': 3,  # If more than 3 interactions without resolution, escalate
            'customer_value_tiers': {
                'enterprise': ['enterprise', 'premium', 'platinum'],
                'high_value': ['professional', 'gold', 'silver']
            }
        }

    def should_escalate(self,
                       message: str,
                       sentiment_scores: Dict[str, float],
                       customer_context: Dict[str, Any] = None,
                       interaction_count: int = 0) -> Tuple[bool, EscalationLevel, str]:
        """
        Determine if the current interaction should be escalated.

        Args:
            message: The customer message
            sentiment_scores: Sentiment analysis results
            customer_context: Information about the customer
            interaction_count: Number of interactions in this thread

        Returns:
            Tuple of (should_escalate: bool, escalation_level: EscalationLevel, reason: str)
        """
        message_lower = message.lower()
        negative_sentiment = sentiment_scores.get('negative', 0)
        urgency_score = sentiment_scores.get('urgency', 0)

        # Check for critical issues
        for keyword in self.rules['critical_keywords']:
            if keyword in message_lower:
                return True, EscalationLevel.CRITICAL, f"Critical keyword detected: {keyword}"

        # Check for high priority issues
        for keyword in self.rules['high_priority_keywords']:
            if keyword in message_lower:
                return True, EscalationLevel.HIGH, f"High priority keyword detected: {keyword}"

        # Check sentiment threshold
        if negative_sentiment > self.rules['sentiment_threshold']:
            return True, EscalationLevel.HIGH, f"Negative sentiment ({negative_sentiment}) exceeds threshold ({self.rules['sentiment_threshold']})"

        # Check for urgency combined with negative sentiment
        if urgency_score > 0.5 and negative_sentiment > 0.3:
            return True, EscalationLevel.MEDIUM, "High urgency combined with negative sentiment"

        # Check interaction count
        if interaction_count >= self.rules['interaction_threshold']:
            return True, EscalationLevel.MEDIUM, f"Interaction count ({interaction_count}) exceeds threshold ({self.rules['interaction_threshold']})"

        # Check customer value tier
        if customer_context:
            customer_tier = customer_context.get('tier', '').lower()
            if customer_tier in self.rules['customer_value_tiers']['enterprise']:
                # Enterprise customers get higher priority
                if negative_sentiment > 0.4 or urgency_score > 0.4:
                    return True, EscalationLevel.MEDIUM, f"High-value customer with negative sentiment ({negative_sentiment}) or urgency ({urgency_score})"

        # Check for escalation requests
        escalation_requests = ['speak to human', 'talk to manager', 'escalate', 'human agent', 'real person']
        for request in escalation_requests:
            if request in message_lower:
                return True, EscalationLevel.LOW, f"Explicit escalation request: {request}"

        # If none of the above conditions are met, no escalation needed
        return False, EscalationLevel.NONE, "No escalation conditions met"

    def get_escalation_reasons(self, message: str, sentiment_scores: Dict[str, float],
                              customer_context: Dict[str, Any] = None) -> list:
        """Get all potential reasons for escalation without making a final decision."""
        reasons = []
        message_lower = message.lower()

        # Check each condition individually
        for keyword in self.rules['critical_keywords']:
            if keyword in message_lower:
                reasons.append(f"Critical keyword: {keyword}")

        for keyword in self.rules['high_priority_keywords']:
            if keyword in message_lower:
                reasons.append(f"High priority keyword: {keyword}")

        if sentiment_scores.get('negative', 0) > self.rules['sentiment_threshold']:
            reasons.append(f"High negative sentiment: {sentiment_scores['negative']}")

        if sentiment_scores.get('urgency', 0) > 0.5:
            reasons.append(f"High urgency: {sentiment_scores['urgency']}")

        if customer_context:
            tier = customer_context.get('tier', '').lower()
            if tier in self.rules['customer_value_tiers']['enterprise']:
                reasons.append(f"Enterprise customer: {tier}")

        return reasons


if __name__ == "__main__":
    decider = EscalationDecider()

    test_cases = [
        {
            "message": "Our entire team cannot login to the system. This is affecting our business operations.",
            "sentiment": {"negative": 0.8, "urgency": 0.9},
            "customer_context": {"tier": "enterprise"},
            "interaction_count": 1
        },
        {
            "message": "Hi, I have a question about importing contacts.",
            "sentiment": {"negative": 0.1, "urgency": 0.1},
            "customer_context": {"tier": "basic"},
            "interaction_count": 1
        },
        {
            "message": "I've tried your suggestions 3 times and nothing is working. Please escalate to a human.",
            "sentiment": {"negative": 0.6, "urgency": 0.4},
            "customer_context": {"tier": "professional"},
            "interaction_count": 4
        }
    ]

    for i, case in enumerate(test_cases):
        should_esc, level, reason = decider.should_escalate(
            case['message'],
            case['sentiment'],
            case['customer_context'],
            case['interaction_count']
        )
        print(f"Test Case {i+1}:")
        print(f"  Message: {case['message'][:50]}...")
        print(f"  Should Escalate: {should_esc}")
        print(f"  Level: {level}")
        print(f"  Reason: {reason}")
        print()