import re
from typing import Dict, List

class SentimentAnalyzer:
    """
    Simple sentiment analyzer to detect customer mood and urgency
    from their messages and determine if escalation is needed.
    """

    def __init__(self):
        # Positive sentiment keywords (expanded with variations)
        self.positive_keywords = [
            'thank', 'thanks', 'great', 'good', 'excellent', 'awesome',
            'perfect', 'love', 'happy', 'pleased', 'satisfied', 'nice',
            'brilliant', 'fantastic', 'wonderful', 'amazing', 'outstanding',
            'resolved', 'fixed', 'working', 'helped', 'appreciate'
        ]

        # Negative sentiment keywords (expanded with variations)
        self.negative_keywords = [
            'hate', 'terrible', 'awful', 'horrible', 'worst', 'disappointed',
            'frustrated', 'frustrating', 'angry', 'mad', 'upset', 'broken',
            'error', 'errors', 'problem', 'problems', 'issue', 'issues', 'bug', 'bugs',
            'crash', 'crashed', 'fail', 'failed', 'failing', 'stop', 'stopped',
            'panic', 'emergency', 'urgent', 'critical', 'cannot', 'can\'t',
            'not working', 'missing', 'wrong', 'bad', 'hard', 'difficult',
            'slow', 'stuck', 'confused', 'annoyed'
        ]

        # Urgency indicators
        self.urgency_indicators = [
            'urgent', 'asap', 'immediately', 'right now', 'critical', 'emergency',
            'cannot work', 'affecting business', 'stop', 'halt', 'paused',
            'down', 'offline', 'outage', 'crash', 'failed', 'broken',
            'blocked', 'deadline'
        ]

        # Calming words (may indicate anxiety being addressed)
        self.calming_words = [
            'please', 'help', 'need', 'want', 'could you', 'would you',
            'if possible', 'when convenient'
        ]

    def analyze_sentiment(self, text: str) -> Dict[str, float]:
        """
        Analyze sentiment of a text message and return scores.

        Returns:
            Dictionary with sentiment scores:
            - positive: 0.0 to 1.0
            - negative: 0.0 to 1.0
            - neutral: 0.0 to 1.0
            - urgency: 0.0 to 1.0
        """
        if not text:
            return {'positive': 0.3, 'negative': 0.3, 'neutral': 0.4, 'urgency': 0.0}

        text_lower = text.lower()
        words = re.findall(r'\b\w+\b', text_lower)
        total_words = len(words)
        
        if total_words == 0:
             return {'positive': 0.0, 'negative': 0.0, 'neutral': 1.0, 'urgency': 0.0}

        # Helper to count matches
        def count_matches(keywords, text, words_list):
            count = 0
            for keyword in keywords:
                # Handle phrases (containing space)
                if " " in keyword:
                    if keyword in text:
                        count += 1
                # Handle single words - check if the keyword is a substring of any word
                # This is a simple form of "stemming" support
                else:
                    # Specific check for very short words to avoid false positives
                    if len(keyword) <= 3:
                        count += words_list.count(keyword)
                    else:
                        # Match if keyword appears in text as a word or part of a word
                        # e.g. "error" matches "errors"
                        # We use regex to ensure it's at the start of a word for better accuracy
                        # e.g. "work" matches "working" but not "homework" (maybe homework is ok?)
                        # Let's stick to simple word boundary + prefix
                        matches = re.findall(r'\b' + re.escape(keyword), text)
                        count += len(matches)
            return count

        positive_count = count_matches(self.positive_keywords, text_lower, words)
        negative_count = count_matches(self.negative_keywords, text_lower, words)
                
        # Urgency
        urgency_matches = re.findall('|'.join([re.escape(k) for k in self.urgency_indicators]), text_lower)
        urgency_count = len(urgency_matches)

        # Calculate density (matches per word)
        # Using a multiplier because sentiment words are sparse
        multiplier = 4.0 
        
        positive_score = min(1.0, (positive_count / total_words) * multiplier)
        negative_score = min(1.0, (negative_count / total_words) * multiplier)
        
        # Urgency score
        urgency_score = min(1.0, (urgency_count / max(1, total_words * 0.5)) * 2.0)
        if urgency_count > 0:
            urgency_score = max(0.5, urgency_score)

        # Calculate neutral
        sentiment_sum = positive_score + negative_score
        # If sentiment is very high, neutral should be low
        neutral_score = max(0.0, 1.0 - sentiment_sum)
        
        # Normalize to sum to 1
        total_sentiment = positive_score + negative_score + neutral_score
        if total_sentiment > 0:
            scaling = 1.0 / total_sentiment
            positive_score = round(positive_score * scaling, 2)
            negative_score = round(negative_score * scaling, 2)
            neutral_score = round(neutral_score * scaling, 2)
        else:
            neutral_score = 1.0

        return {
            'positive': positive_score,
            'negative': negative_score,
            'neutral': neutral_score,
            'urgency': round(urgency_score, 2)
        }

    def get_overall_sentiment_label(self, sentiment_scores: Dict[str, float]) -> str:
        """Convert numerical sentiment scores to a human-readable label."""
        positive = sentiment_scores['positive']
        negative = sentiment_scores['negative']
        urgency = sentiment_scores['urgency']

        if negative > 0.5:
            if urgency > 0.5:
                return "very_negative_urgent"
            return "very_negative"
        elif negative > 0.2: # Lowered threshold slightly to be more sensitive
            if urgency > 0.3:
                return "negative_urgent"
            return "negative"
        elif positive > 0.5:
            return "positive"
        elif urgency > 0.5:
            return "neutral_urgent"
        else:
            return "neutral"


if __name__ == "__main__":
    analyzer = SentimentAnalyzer()

    test_messages = [
        "Hey! My pipeline isn't showing any deals. Where did they all go? Panic mode 😰",
        "Hi team, I'm trying to import my existing customer contacts from a CSV file but keep getting a format error. Can you help me with the correct format?",
        "This is an urgent issue - our entire team cannot login to the system. This is affecting our business operations.",
        "Thank you for your help with the integration. It's working perfectly now!",
        "How do I create custom fields for my contacts? Need to track industry and company size. Thanks!",
        "I tried your suggestion but still getting errors. This is frustrating!"
    ]

    for msg in test_messages:
        scores = analyzer.analyze_sentiment(msg)
        label = analyzer.get_overall_sentiment_label(scores)
        print(f"Message: {msg[:50]}...")
        print(f"Scores: {scores}")
        print(f"Label: {label}")
        print("-" * 50)