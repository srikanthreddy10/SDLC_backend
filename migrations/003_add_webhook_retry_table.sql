-- Migration 003: Add Webhook Retry Table
-- Creates webhook_retries table for tracking webhook retry attempts and dead-letter queue
-- Date: 2024-01-03

-- Webhook Retry table
CREATE TABLE IF NOT EXISTS webhook_retries (
    retry_id VARCHAR(36) PRIMARY KEY,
    webhook_id VARCHAR(255) NOT NULL,
    webhook_source VARCHAR(50) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    feature_id VARCHAR(36) NOT NULL,
    payload JSON NOT NULL DEFAULT '{}',
    attempt INTEGER NOT NULL DEFAULT 1,
    next_retry_at TIMESTAMP,
    error_message TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (feature_id) REFERENCES features(feature_id)
);

CREATE INDEX IF NOT EXISTS idx_webhook_retry_webhook_id ON webhook_retries(webhook_id);
CREATE INDEX IF NOT EXISTS idx_webhook_retry_feature_id ON webhook_retries(feature_id);
CREATE INDEX IF NOT EXISTS idx_webhook_retry_status ON webhook_retries(status);
CREATE INDEX IF NOT EXISTS idx_webhook_retry_next_retry_at ON webhook_retries(next_retry_at);
CREATE INDEX IF NOT EXISTS idx_webhook_retry_created_at ON webhook_retries(created_at);
CREATE INDEX IF NOT EXISTS idx_webhook_retry_source_status ON webhook_retries(webhook_source, status);
