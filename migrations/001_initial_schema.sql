-- Migration 001: Initial Database Schema
-- Creates all core tables for AI Feature Generator
-- Date: 2024-01-01

-- Users table
CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(36) PRIMARY KEY,
    github_username VARCHAR(255) UNIQUE,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255),
    roles JSON NOT NULL DEFAULT '[]',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS idx_user_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_user_email_active ON users(email, is_active);
CREATE INDEX IF NOT EXISTS idx_user_github_username ON users(github_username);
CREATE INDEX IF NOT EXISTS idx_user_is_active ON users(is_active);
CREATE INDEX IF NOT EXISTS idx_user_created_at ON users(created_at);

-- Features table
CREATE TABLE IF NOT EXISTS features (
    feature_id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    current_phase INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(50) NOT NULL,
    owner_id VARCHAR(36) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date TIMESTAMP,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users(user_id),
    CHECK (current_phase >= 1 AND current_phase <= 7)
);

CREATE INDEX IF NOT EXISTS idx_feature_name ON features(name);
CREATE INDEX IF NOT EXISTS idx_feature_status ON features(status);
CREATE INDEX IF NOT EXISTS idx_feature_owner_id ON features(owner_id);
CREATE INDEX IF NOT EXISTS idx_feature_owner_status ON features(owner_id, status);
CREATE INDEX IF NOT EXISTS idx_feature_phase_status ON features(current_phase, status);
CREATE INDEX IF NOT EXISTS idx_feature_created_at ON features(created_at);
CREATE INDEX IF NOT EXISTS idx_feature_is_deleted ON features(is_deleted);

-- State Events table (audit trail)
CREATE TABLE IF NOT EXISTS state_events (
    event_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id VARCHAR(36),
    payload JSON NOT NULL DEFAULT '{}',
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    CHECK (phase >= 1 AND phase <= 7)
);

CREATE INDEX IF NOT EXISTS idx_state_event_feature_id ON state_events(feature_id);
CREATE INDEX IF NOT EXISTS idx_state_event_phase ON state_events(phase);
CREATE INDEX IF NOT EXISTS idx_state_event_type ON state_events(event_type);
CREATE INDEX IF NOT EXISTS idx_state_event_timestamp ON state_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_state_event_user_id ON state_events(user_id);
CREATE INDEX IF NOT EXISTS idx_state_event_feature_phase ON state_events(feature_id, phase);
CREATE INDEX IF NOT EXISTS idx_state_event_feature_timestamp ON state_events(feature_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_state_event_type_timestamp ON state_events(event_type, timestamp);

-- Artifact Versions table
CREATE TABLE IF NOT EXISTS artifact_versions (
    version_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    artifact_content TEXT NOT NULL,
    artifact_type VARCHAR(50) NOT NULL,
    version_number INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    regeneration_reason TEXT,
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    UNIQUE (feature_id, phase, version_number),
    CHECK (phase >= 1 AND phase <= 7),
    CHECK (version_number >= 1)
);

CREATE INDEX IF NOT EXISTS idx_artifact_feature_id ON artifact_versions(feature_id);
CREATE INDEX IF NOT EXISTS idx_artifact_phase ON artifact_versions(phase);
CREATE INDEX IF NOT EXISTS idx_artifact_feature_phase ON artifact_versions(feature_id, phase);
CREATE INDEX IF NOT EXISTS idx_artifact_feature_version ON artifact_versions(feature_id, version_number);
CREATE INDEX IF NOT EXISTS idx_artifact_created_at ON artifact_versions(created_at);

-- Idempotency Keys table
CREATE TABLE IF NOT EXISTS idempotency_keys (
    key VARCHAR(64) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    result JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ttl_expires_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_idempotency_status ON idempotency_keys(status);
CREATE INDEX IF NOT EXISTS idx_idempotency_expires_at ON idempotency_keys(ttl_expires_at);
CREATE INDEX IF NOT EXISTS idx_idempotency_status_expires ON idempotency_keys(status, ttl_expires_at);

-- Prompt Versions table
CREATE TABLE IF NOT EXISTS prompt_versions (
    prompt_id VARCHAR(36) PRIMARY KEY,
    phase INTEGER NOT NULL,
    template TEXT NOT NULL,
    parameters JSON NOT NULL DEFAULT '{}',
    version_number INTEGER NOT NULL,
    quality_score FLOAT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(36) NOT NULL,
    FOREIGN KEY (created_by) REFERENCES users(user_id),
    UNIQUE (phase, version_number),
    CHECK (phase >= 1 AND phase <= 7),
    CHECK (version_number >= 1),
    CHECK (quality_score IS NULL OR (quality_score >= 0.0 AND quality_score <= 1.0))
);

CREATE INDEX IF NOT EXISTS idx_prompt_phase ON prompt_versions(phase);
CREATE INDEX IF NOT EXISTS idx_prompt_phase_version ON prompt_versions(phase, version_number);
CREATE INDEX IF NOT EXISTS idx_prompt_created_by ON prompt_versions(created_by);
CREATE INDEX IF NOT EXISTS idx_prompt_created_at ON prompt_versions(created_at);

-- Policy Violations table
CREATE TABLE IF NOT EXISTS policy_violations (
    violation_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    policy_name VARCHAR(255) NOT NULL,
    violation_type VARCHAR(100) NOT NULL,
    artifact_section TEXT NOT NULL,
    severity VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    CHECK (phase >= 1 AND phase <= 7)
);

CREATE INDEX IF NOT EXISTS idx_policy_violation_feature_id ON policy_violations(feature_id);
CREATE INDEX IF NOT EXISTS idx_policy_violation_phase ON policy_violations(phase);
CREATE INDEX IF NOT EXISTS idx_policy_violation_policy_name ON policy_violations(policy_name);
CREATE INDEX IF NOT EXISTS idx_policy_violation_severity ON policy_violations(severity);
CREATE INDEX IF NOT EXISTS idx_policy_violation_created_at ON policy_violations(created_at);
