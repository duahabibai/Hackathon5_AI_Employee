# Customer Success AI Agent

A 24/7 digital FTE (AI employee) that performs the role of a Customer Success Engineer for a SaaS company, following the Agent Maturity Model with incubation and specialization stages.

## Overview

This AI agent handles customer inquiries across multiple channels:
- **Email** (Gmail)
- **WhatsApp** (via Twilio)
- **Web Support Form**

Key capabilities:
- Answers questions using product documentation
- Tracks all conversations and tickets
- Maintains conversation memory across channels
- Detects customer sentiment
- Decides when to escalate to humans
- Generates channel-appropriate responses
- Learns from resolved tickets

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Channels      │────│   Core Agent     │────│   Knowledge     │
│ • Email         │    │ • Customer       │    │   Base          │
│ • WhatsApp      │    │   Identification │    │ • Documentation │
│ • Web Form      │    │ • Sentiment      │    │ • Search        │
└─────────────────┘    │   Analysis       │    └─────────────────┘
                       │ • Escalation     │
                       │   Logic          │    ┌─────────────────┐
                       │ • Response       │────│   Persistence   │
                       │   Generation     │    │ • Conversation  │
                       └──────────────────┘    │   Memory        │
                                             │ • Customer ID   │
                                             └─────────────────┘
```

## Components

### Core Modules (`src/agent/`)
- `core_agent.py`: Main orchestration and workflow
- `knowledge_base.py`: Documentation search functionality
- `sentiment_analyzer.py`: Sentiment and urgency detection
- `customer_identifier.py`: Cross-channel customer identification
- `channel_adapter.py`: Channel-specific response adaptation
- `escalation_decider.py`: Escalation logic and decision making
- `mcp_server.py`: MCP server exposing tools via HTTP
- `skills.py`: Reusable agent capabilities framework

### Context Files (`context/`)
- `company-profile.md`: Business context and goals
- `product-docs.md`: Comprehensive product documentation
- `sample-tickets.json`: Sample customer interactions
- `escalation-rules.md`: Escalation policies
- `brand-voice.md`: Communication guidelines

## Usage

### Running the Agent

```bash
# Install dependencies
pip install -r requirements.txt

# Run the agent directly
python -c "from src.agent.core_agent import CustomerSuccessAgent; agent = CustomerSuccessAgent()"
```

### MCP Server

```bash
# Start the MCP server
python src/agent/mcp_server.py
```

Available endpoints:
- `POST /search_knowledge_base` - Search product documentation
- `POST /create_ticket` - Create support tickets
- `POST /get_customer_history` - Retrieve conversation history
- `POST /send_response` - Send responses to customers
- `POST /escalate_to_human` - Escalate to human agents

### Example Usage

```python
from src.agent.core_agent import CustomerSuccessAgent

agent = CustomerSuccessAgent()

result = agent.process_customer_message(
    message="How do I import contacts from CSV?",
    channel="email",
    customer_email="user@example.com",
    customer_name="John Doe"
)

print(result['response'])
print(f"Should escalate: {result['should_escalate']}")
```

## Testing

Run integration tests:
```bash
python tests/integration_test.py
```

## Project Status: Stage 1 - Incubation Complete

✅ **Core functionality implemented**
✅ **Gemini 2.0 Flash Integration** for intelligent responses
✅ **Twilio WhatsApp Integration** for real-time messaging
✅ **Multi-channel support**
✅ **Sentiment analysis**
✅ **Escalation logic**
✅ **Conversation memory**
✅ **MCP server**
✅ **Modular skills framework**

## Next Steps: Stage 2 - Specialization

- Production database integration (PostgreSQL)
- Vector database for semantic search
- Enhanced ML-based sentiment analysis
- Real channel integrations (Gmail API, Twilio)
- Security hardening
- Monitoring and observability
- Containerized deployment

## Cost Efficiency

- **Target**: <$1,000/year vs $75,000/year for human FTE
- **Achieved**: Prototype demonstrates feasibility with minimal infrastructure
- **ROI**: >95% cost reduction while maintaining quality

## License

MIT License - See LICENSE file for details.