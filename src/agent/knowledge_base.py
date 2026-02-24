import json
import re
from typing import List, Dict, Optional
from pathlib import Path

class KnowledgeBase:
    """
    Simple knowledge base that searches through product documentation
    to find relevant answers to customer questions.
    """

    def __init__(self, docs_path: str = "context/product-docs.md"):
        self.docs_path = Path(docs_path)
        self.documentation = self._load_documentation()
        self.processed_docs = self._process_documentation()

    def _load_documentation(self) -> str:
        """Load the product documentation from file."""
        try:
            with open(self.docs_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            print(f"Warning: Documentation file {self.docs_path} not found.")
            return ""

    def _process_documentation(self) -> List[Dict[str, str]]:
        """Process documentation into searchable chunks."""
        if not self.documentation:
            return []

        # Split documentation into sections based on headers (## Header)
        # Using a lookahead to keep the delimiter or capturing group
        parts = re.split(r'(^|\n)## ', self.documentation)
        
        processed = []
        
        # The first part might be introduction text before any ## header
        if parts[0].strip():
             processed.append({
                'title': 'Introduction',
                'content': parts[0].strip(),
                'section': 'Introduction'
            })

        # Iterate through the rest of the parts
        # re.split with capturing group returns [text, delimiter, text, delimiter...]
        # But here we just split by '## ', so we get [intro, section1_content, section2_content...]
        # actually re.split(r'(^|\n)## ', ...) will return the delimiter too.
        
        # Let's use a simpler approach: find all headers and their positions
        headers = list(re.finditer(r'(^|\n)## (.+)', self.documentation))
        
        if not headers:
             # No headers found, treat whole doc as one section
             return [{
                 'title': 'General',
                 'content': self.documentation.strip(),
                 'section': 'General'
             }]

        # Add intro if exists
        if headers[0].start() > 0:
            processed.append({
                'title': 'Introduction',
                'content': self.documentation[:headers[0].start()].strip(),
                'section': 'Introduction'
            })
            
        for i, match in enumerate(headers):
            title = match.group(2).strip()
            start = match.end()
            end = headers[i+1].start() if i + 1 < len(headers) else len(self.documentation)
            content = self.documentation[start:end].strip()
            
            processed.append({
                'title': title,
                'content': content,
                'section': title
            })

        return processed

    def search(self, query: str, max_results: int = 3) -> List[Dict[str, str]]:
        """Search the knowledge base for relevant information."""
        if not query.strip():
            return []

        # Simple keyword matching algorithm
        query_words = [w.lower() for w in query.split() if len(w) > 3] # Ignore short words
        if not query_words:
            query_words = [w.lower() for w in query.split()] # Fallback

        results = []

        for doc in self.processed_docs:
            # Calculate relevance score based on keyword matches
            content_lower = doc['content'].lower()
            title_lower = doc['title'].lower()

            score = 0

            # Boost score if keywords appear in title
            for word in query_words:
                if word in title_lower:
                    score += 5
                # Count occurrences in content
                count = content_lower.count(word)
                if count > 0:
                    score += count

            if score > 0:
                results.append({
                    'title': doc['title'],
                    'content': doc['content'],
                    'relevance_score': score
                })

        # Sort by relevance score and return top results
        results.sort(key=lambda x: x['relevance_score'], reverse=True)
        return results[:max_results]


if __name__ == "__main__":
    kb = KnowledgeBase()
    results = kb.search("import contacts CSV")
    for result in results:
        print(f"Title: {result['title']}")
        print(f"Score: {result['relevance_score']}")
        print(f"Content preview: {result['content'][:200]}...")
        print("-" * 50)