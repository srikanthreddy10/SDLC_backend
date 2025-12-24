-- Migration 002: Add Comments Table
-- Creates comments table for phase artifact discussions
-- Date: 2024-01-02

-- Comments table
CREATE TABLE IF NOT EXISTS comments (
    comment_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    CHECK (phase >= 1 AND phase <= 7)
);

CREATE INDEX IF NOT EXISTS idx_comment_feature_id ON comments(feature_id);
CREATE INDEX IF NOT EXISTS idx_comment_phase ON comments(phase);
CREATE INDEX IF NOT EXISTS idx_comment_user_id ON comments(user_id);
CREATE INDEX IF NOT EXISTS idx_comment_created_at ON comments(created_at);
CREATE INDEX IF NOT EXISTS idx_comment_feature_phase ON comments(feature_id, phase);
CREATE INDEX IF NOT EXISTS idx_comment_feature_created_at ON comments(feature_id, created_at);
CREATE INDEX IF NOT EXISTS idx_comment_user_created_at ON comments(user_id, created_at);
