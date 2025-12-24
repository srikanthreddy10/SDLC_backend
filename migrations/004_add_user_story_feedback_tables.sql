-- Migration 004: Add User Story Feedback and Quality Scoring Tables
-- Creates tables for user story generation, feedback, quality scoring, and pattern mining
-- Date: 2024-12-04
-- Requirements: 4.1-4.5, 6.1-6.2

-- User Story Feedback table
-- Stores all feedback data with rich context (Requirements 4.1-4.5, 6.1)
CREATE TABLE IF NOT EXISTS user_story_feedback (
    id VARCHAR(36) PRIMARY KEY,
    requirement_text TEXT NOT NULL,
    generated_user_story TEXT NOT NULL,
    
    -- Feedback dimensions (Requirement 2.1-2.6)
    clarity_score INTEGER CHECK (clarity_score >= 1 AND clarity_score <= 5),
    completeness_score INTEGER CHECK (completeness_score >= 1 AND completeness_score <= 5),
    accuracy_score INTEGER CHECK (accuracy_score >= 1 AND accuracy_score <= 5),
    actionability_score INTEGER CHECK (actionability_score >= 1 AND actionability_score <= 5),
    scope_score INTEGER CHECK (scope_score >= 1 AND scope_score <= 5),
    
    -- Feedback tags and notes (Requirement 2.3-2.4)
    missing_tags TEXT,  -- JSON array stored as text
    wrong_tags TEXT,    -- JSON array stored as text
    feedback_notes TEXT,
    
    -- User context (Requirement 4.3)
    user_id VARCHAR(36) NOT NULL,
    user_role VARCHAR(50),  -- PM/BA/Dev/QA
    user_experience_level VARCHAR(50),  -- junior/mid/senior
    
    -- Requirement metadata (Requirement 4.1)
    requirement_domain VARCHAR(100),  -- auth, payment, reporting, etc.
    requirement_complexity VARCHAR(50),  -- simple/medium/complex
    requirement_type VARCHAR(50),  -- feature/bug/improvement
    requirement_priority VARCHAR(10),  -- P0/P1/P2
    
    -- Generation context (Requirement 4.2)
    model_version VARCHAR(255),
    prompt_version VARCHAR(255),
    
    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Indexes for fast retrieval (Requirement 4.5, 6.2)
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_user_id ON user_story_feedback(user_id);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_model_version ON user_story_feedback(model_version);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_prompt_version ON user_story_feedback(prompt_version);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_domain ON user_story_feedback(requirement_domain);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_created_at ON user_story_feedback(created_at);

-- Composite indexes for common query patterns (Requirement 6.3)
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_domain_complexity ON user_story_feedback(requirement_domain, requirement_complexity);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_model_prompt ON user_story_feedback(model_version, prompt_version);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_user_created ON user_story_feedback(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_user_story_feedback_domain_created ON user_story_feedback(requirement_domain, created_at);

-- Quality Score table
-- Stores automated quality scores for generated user stories (Requirement 3.1-3.8)
CREATE TABLE IF NOT EXISTS quality_score (
    id VARCHAR(36) PRIMARY KEY,
    user_story_id VARCHAR(36) NOT NULL,
    
    -- Quality dimensions (Requirement 3.1-3.5)
    ears_compliance_score FLOAT CHECK (ears_compliance_score >= 0.0 AND ears_compliance_score <= 1.0),
    semantic_coherence_score FLOAT CHECK (semantic_coherence_score >= 0.0 AND semantic_coherence_score <= 1.0),
    specificity_score FLOAT CHECK (specificity_score >= 0.0 AND specificity_score <= 1.0),
    completeness_score FLOAT CHECK (completeness_score >= 0.0 AND completeness_score <= 1.0),
    
    -- Overall scores (Requirement 3.6-3.7)
    overall_quality_score FLOAT CHECK (overall_quality_score >= 0.0 AND overall_quality_score <= 1.0),
    confidence_score FLOAT CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
    
    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_story_id) REFERENCES user_story_feedback(id)
);

-- Indexes for quality score queries
CREATE INDEX IF NOT EXISTS idx_quality_score_user_story_id ON quality_score(user_story_id);
CREATE INDEX IF NOT EXISTS idx_quality_score_overall ON quality_score(overall_quality_score);
CREATE INDEX IF NOT EXISTS idx_quality_score_created_at ON quality_score(created_at);

-- Pattern table
-- Stores identified patterns from feedback analysis (Requirement 5.1-5.7)
CREATE TABLE IF NOT EXISTS pattern (
    id VARCHAR(36) PRIMARY KEY,
    
    -- Pattern identification (Requirement 5.3-5.4)
    pattern_type VARCHAR(100) NOT NULL,  -- dimension_anomaly, tag_frequency, trend, comparison
    dimension VARCHAR(100),  -- clarity, completeness, accuracy, actionability, scope
    group_by VARCHAR(100),  -- domain, complexity, user_role, model_version
    group_value VARCHAR(100),  -- auth, simple, PM, gpt-4-turbo
    
    -- Pattern details (Requirement 5.5)
    description TEXT,
    affected_count INTEGER,
    affected_percentage FLOAT,
    confidence_score FLOAT CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
    metric_value FLOAT,
    metric_baseline FLOAT,
    
    -- Recommendations (Requirement 5.5)
    recommendation TEXT,
    action TEXT,
    
    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for pattern queries (Requirement 5.6-5.7)
CREATE INDEX IF NOT EXISTS idx_pattern_type ON pattern(pattern_type);
CREATE INDEX IF NOT EXISTS idx_pattern_dimension ON pattern(dimension);
CREATE INDEX IF NOT EXISTS idx_pattern_group_by ON pattern(group_by);
CREATE INDEX IF NOT EXISTS idx_pattern_confidence ON pattern(confidence_score DESC);
CREATE INDEX IF NOT EXISTS idx_pattern_affected_pct ON pattern(affected_percentage DESC);
CREATE INDEX IF NOT EXISTS idx_pattern_created_at ON pattern(created_at);

-- Composite indexes for pattern analysis
CREATE INDEX IF NOT EXISTS idx_pattern_type_dimension ON pattern(pattern_type, dimension);
CREATE INDEX IF NOT EXISTS idx_pattern_group_confidence ON pattern(group_by, confidence_score DESC);

-- Prompt Version table (for prompt optimization - Requirement 11.1)
CREATE TABLE IF NOT EXISTS prompt_version (
    id VARCHAR(36) PRIMARY KEY,
    version VARCHAR(50) UNIQUE NOT NULL,
    template TEXT NOT NULL,
    
    -- LLM parameters (Requirement 11.1)
    temperature FLOAT,
    max_tokens INTEGER,
    top_p FLOAT,
    
    -- Performance metrics (Requirement 11.3-11.4)
    quality_score FLOAT CHECK (quality_score IS NULL OR (quality_score >= 0.0 AND quality_score <= 1.0)),
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    
    -- Timestamps
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for prompt version queries
CREATE INDEX IF NOT EXISTS idx_prompt_version_version ON prompt_version(version);
CREATE INDEX IF NOT EXISTS idx_prompt_version_is_active ON prompt_version(is_active);
CREATE INDEX IF NOT EXISTS idx_prompt_version_quality ON prompt_version(quality_score DESC);
CREATE INDEX IF NOT EXISTS idx_prompt_version_created_at ON prompt_version(created_at);

-- Log table (for structured logging - Requirement 10.1-10.6)
CREATE TABLE IF NOT EXISTS log (
    id VARCHAR(36) PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    level VARCHAR(20) NOT NULL,  -- DEBUG, INFO, WARNING, ERROR
    component VARCHAR(100) NOT NULL,
    message TEXT NOT NULL,
    context TEXT,  -- JSON stored as text
    user_id VARCHAR(36),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- Indexes for log queries
CREATE INDEX IF NOT EXISTS idx_log_timestamp ON log(timestamp);
CREATE INDEX IF NOT EXISTS idx_log_level ON log(level);
CREATE INDEX IF NOT EXISTS idx_log_component ON log(component);
CREATE INDEX IF NOT EXISTS idx_log_user_id ON log(user_id);
CREATE INDEX IF NOT EXISTS idx_log_level_timestamp ON log(level, timestamp);
CREATE INDEX IF NOT EXISTS idx_log_component_timestamp ON log(component, timestamp);
