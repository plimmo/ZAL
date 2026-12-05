CREATE TABLE IF NOT EXISTS support_attachments (
    id SERIAL PRIMARY KEY,
    message_id INT NOT NULL
        REFERENCES support_messages(id) ON DELETE CASCADE,
    original_name VARCHAR(255) NOT NULL,
    stored_name VARCHAR(255) NOT NULL UNIQUE,
    content_type VARCHAR(100) NOT NULL,
    size INT NOT NULL CHECK (size > 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_support_attachments_message
    ON support_attachments(message_id);
