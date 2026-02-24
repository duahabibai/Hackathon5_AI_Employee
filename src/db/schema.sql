-- PostgreSQL Schema for Customer Success AI Agent
-- Designed to support all required functionality with proper indexing and relationships

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Table: customers
-- Stores customer information and metadata
CREATE TABLE customers (
    customer_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE,
    phone VARCHAR(50),
    external_id VARCHAR(255),
    name VARCHAR(255),
    tier VARCHAR(20) CHECK (tier IN ('basic', 'professional', 'enterprise')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for performance
    INDEX idx_customers_email (email),
    INDEX idx_customers_phone (phone),
    INDEX idx_customers_external_id (external_id)
);

-- Update trigger for updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_customers_updated_at
    BEFORE UPDATE ON customers
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Table: conversations
-- Tracks conversation threads with customers
CREATE TABLE conversations (
    conversation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id UUID NOT NULL REFERENCES customers(customer_id),
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'resolved', 'escalated')),
    topic TEXT,
    channel VARCHAR(20) CHECK (channel IN ('email', 'whatsapp', 'web_form')),

    -- Indexes for performance
    INDEX idx_conversations_customer (customer_id),
    INDEX idx_conversations_started_at (started_at),
    INDEX idx_conversations_status (status)
);

CREATE TRIGGER update_conversations_updated_at
    BEFORE UPDATE ON conversations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Table: messages
-- Stores individual messages in conversations
CREATE TABLE messages (
    message_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    conversation_id UUID NOT NULL REFERENCES conversations(conversation_id),
    customer_id UUID NOT NULL REFERENCES customers(customer_id),
    sender_type VARCHAR(20) NOT NULL CHECK (sender_type IN ('customer', 'agent', 'system')),
    channel VARCHAR(20) NOT NULL CHECK (channel IN ('email', 'whatsapp', 'web_form')),
    content TEXT NOT NULL,
    sentiment_positive FLOAT DEFAULT 0.0,
    sentiment_negative FLOAT DEFAULT 0.0,
    sentiment_neutral FLOAT DEFAULT 0.0,
    sentiment_urgency FLOAT DEFAULT 0.0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for performance
    INDEX idx_messages_conversation (conversation_id),
    INDEX idx_messages_customer (customer_id),
    INDEX idx_messages_created_at (created_at),
    INDEX idx_messages_sender_type (sender_type),
    INDEX idx_messages_channel (channel)
);

-- Table: tickets
-- Tracks support tickets created from customer interactions
CREATE TABLE tickets (
    ticket_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id UUID NOT NULL REFERENCES customers(customer_id),
    conversation_id UUID REFERENCES conversations(conversation_id),
    subject TEXT,
    description TEXT NOT NULL,
    priority VARCHAR(20) DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    status VARCHAR(20) DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
    assigned_to UUID REFERENCES customers(customer_id), -- Could be an agent
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for performance
    INDEX idx_tickets_customer (customer_id),
    INDEX idx_tickets_conversation (conversation_id),
    INDEX idx_tickets_priority (priority),
    INDEX idx_tickets_status (status),
    INDEX idx_tickets_assigned_to (assigned_to)
);

CREATE TRIGGER update_tickets_updated_at
    BEFORE UPDATE ON tickets
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Table: escalations
-- Tracks when conversations are escalated to human agents
CREATE TABLE escalations (
    escalation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ticket_id UUID NOT NULL REFERENCES tickets(ticket_id),
    customer_id UUID NOT NULL REFERENCES customers(customer_id),
    reason TEXT,
    level VARCHAR(20) NOT NULL CHECK (level IN ('low', 'medium', 'high', 'critical')),
    status VARCHAR(20) DEFAULT 'pending_assignment' CHECK (status IN ('pending_assignment', 'in_progress', 'resolved')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP WITH TIME ZONE,

    -- Indexes for performance
    INDEX idx_escalations_ticket (ticket_id),
    INDEX idx_escalations_customer (customer_id),
    INDEX idx_escalations_level (level),
    INDEX idx_escalations_status (status)
);

-- Table: knowledge_base_embeddings
-- Stores vector embeddings for semantic search in knowledge base
CREATE TABLE knowledge_base_embeddings (
    embedding_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    section TEXT,
    embedding vector(1536), -- Assuming OpenAI ada-002 embeddings
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for performance
    INDEX idx_kbe_title (title),
    INDEX idx_kbe_section (section),
    -- Vector similarity index (requires pgvector extension)
    -- CREATE INDEX ON knowledge_base_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
);

CREATE TRIGGER update_kbe_updated_at
    BEFORE UPDATE ON knowledge_base_embeddings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Table: agent_skills_log
-- Logs skill usage for analytics and improvement
CREATE TABLE agent_skills_log (
    log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    skill_name VARCHAR(100) NOT NULL,
    customer_id UUID REFERENCES customers(customer_id),
    conversation_id UUID REFERENCES conversations(conversation_id),
    input_params JSONB,
    output_result JSONB,
    execution_time_ms INTEGER,
    success BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for performance
    INDEX idx_asl_skill_name (skill_name),
    INDEX idx_asl_customer (customer_id),
    INDEX idx_asl_conversation (conversation_id),
    INDEX idx_asl_created_at (created_at)
);

-- Views for common queries

-- View: customer_summary
-- Provides a summary of customer interactions
CREATE VIEW customer_summary AS
SELECT
    c.customer_id,
    c.email,
    c.name,
    c.tier,
    COUNT(DISTINCT conv.conversation_id) as total_conversations,
    COUNT(m.message_id) as total_messages,
    AVG(m.sentiment_negative) as avg_negative_sentiment,
    MAX(conv.updated_at) as last_interaction
FROM customers c
LEFT JOIN conversations conv ON c.customer_id = conv.customer_id
LEFT JOIN messages m ON conv.conversation_id = m.conversation_id
GROUP BY c.customer_id, c.email, c.name, c.tier;

-- View: unresolved_tickets
-- Shows tickets that need attention
CREATE VIEW unresolved_tickets AS
SELECT
    t.ticket_id,
    t.subject,
    c.name as customer_name,
    c.email as customer_email,
    t.priority,
    t.status,
    t.created_at
FROM tickets t
JOIN customers c ON t.customer_id = c.customer_id
WHERE t.status IN ('open', 'in_progress')
ORDER BY
    CASE t.priority
        WHEN 'critical' THEN 1
        WHEN 'high' THEN 2
        WHEN 'medium' THEN 3
        ELSE 4
    END,
    t.created_at ASC;

-- Insert sample data for testing
INSERT INTO customers (email, name, tier) VALUES
('john.doe@example.com', 'John Doe', 'professional'),
('sarah.enterprise@company.com', 'Sarah Enterprise', 'enterprise'),
('mike.basic@user.com', 'Mike Basic', 'basic');

-- Function to create a new conversation
CREATE OR REPLACE FUNCTION create_conversation(
    p_customer_id UUID,
    p_channel VARCHAR(20),
    p_topic TEXT DEFAULT NULL
) RETURNS UUID AS $$
DECLARE
    v_conversation_id UUID;
BEGIN
    INSERT INTO conversations (customer_id, channel, topic)
    VALUES (p_customer_id, p_channel, p_topic)
    RETURNING conversation_id INTO v_conversation_id;

    RETURN v_conversation_id;
END;
$$ LANGUAGE plpgsql;

-- Function to add a message to a conversation
CREATE OR REPLACE FUNCTION add_message_to_conversation(
    p_conversation_id UUID,
    p_customer_id UUID,
    p_sender_type VARCHAR(20),
    p_channel VARCHAR(20),
    p_content TEXT,
    p_sentiment_positive FLOAT DEFAULT 0.0,
    p_sentiment_negative FLOAT DEFAULT 0.0,
    p_sentiment_neutral FLOAT DEFAULT 0.0,
    p_sentiment_urgency FLOAT DEFAULT 0.0
) RETURNS UUID AS $$
DECLARE
    v_message_id UUID;
BEGIN
    INSERT INTO messages (
        conversation_id,
        customer_id,
        sender_type,
        channel,
        content,
        sentiment_positive,
        sentiment_negative,
        sentiment_neutral,
        sentiment_urgency
    )
    VALUES (
        p_conversation_id,
        p_customer_id,
        p_sender_type,
        p_channel,
        p_content,
        p_sentiment_positive,
        p_sentiment_negative,
        p_sentiment_neutral,
        p_sentiment_urgency
    )
    RETURNING message_id INTO v_message_id;

    -- Update conversation timestamp
    UPDATE conversations
    SET updated_at = CURRENT_TIMESTAMP
    WHERE conversation_id = p_conversation_id;

    RETURN v_message_id;
END;
$$ LANGUAGE plpgsql;