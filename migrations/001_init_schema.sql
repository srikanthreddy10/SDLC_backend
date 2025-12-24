-- Create User table
CREATE TABLE IF NOT EXISTS "user" (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    github_username VARCHAR(255) UNIQUE,
    email VARCHAR(255) UNIQUE NOT NULL,
    roles TEXT[] DEFAULT ARRAY['user'],
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create UserStoryFeedback table
CREATE TABLE IF NOT EXISTS user_story_feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requirement_text TEXT NOT NULL,
    generated_user_story TEXT NOT NULL,
    clarity_score NUMERIC(3, 2) CHECK (clarity_score >= 1 AND clarity_score <= 5),
    completeness_score NUMERIC(3, 2) CHECK (completeness_score >= 1 AND completeness_score <= 5),
    accuracy_score NUMERIC(3, 2) CHECK (accuracy_score >= 1 AND accuracy_score <= 5),
    actionability_score NUMERIC(3, 2) CHECK (actionability_score >= 1 AND actionability_score <= 5),
    scope_score NUMERIC(3, 2) CHECK (scope_score >= 1 AND scope_score <= 5),
    missing_tags TEXT[],
    wrong_tags TEXT[],
    feedback_notes TEXT,
    user_id UUID NOT NULL REFERENCES "user"(user_id) ON DELETE CASCADE,
    model_version VARCHAR(255),
    prompt_version VARCHAR(255),
    requirement_domain VARCHAR(100),
    requirement_complexity VARCHAR(50),
    requirement_type VARCHAR(50),
    user_role VARCHAR(50),
    user_experience_level VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create QualityScore table
CREATE TABLE IF NOT EXISTS quality_score (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_story_id UUID NOT NULL REFERENCES user_story_feedback(id) ON DELETE CASCADE,
    ears_compliance_score NUMERIC(3, 2) CHECK (ears_compliance_score >= 0 AND ears_compliance_score <= 1),
    semantic_coherence_score NUMERIC(3, 2) CHECK (semantic_coherence_score >= 0 AND semantic_coherence_score <= 1),
    specificity_score NUMERIC(3, 2) CHECK (specificity_score >= 0 AND specificity_score <= 1),
    completeness_score NUMERIC(3, 2) CHECK (completeness_score >= 0 AND completeness_score <= 1),
    overall_quality_score NUMERIC(3, 2) CHECK (overall_quality_score >= 0 AND overall_quality_score <= 1),
    confidence_score NUMERIC(3, 2) CHECK (confidence_score >= 0 AND confidence_score <= 1),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create Pattern table
CREATE TABLE IF NOT EXISTS pattern (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pattern_type VARCHAR(100) NOT NULL,
    dimension VARCHAR(100),
    group_by VARCHAR(100),
    description TEXT,
    affected_count INTEGER,
    total_count INTEGER,
    confidence_score NUMERIC(3, 2) CHECK (confidence_score >= 0 AND confidence_score <= 1),
    recommendation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create PromptVersion table
CREATE TABLE IF NOT EXISTS prompt_version (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version VARCHAR(50) NOT NULL UNIQUE,
    template TEXT NOT NULL,
    temperature NUMERIC(3, 2),
    max_tokens INTEGER,
    top_p NUMERIC(3, 2),
    quality_score NUMERIC(3, 2),
    is_active BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create Log table
CREATE TABLE IF NOT EXISTS log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    level VARCHAR(20),
    component VARCHAR(100),
    message TEXT,
    context JSONB,
    user_id UUID REFERENCES "user"(user_id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for frequently queried columns
CREATE INDEX idx_user_story_feedback_user_id ON user_story_feedback(user_id);
CREATE INDEX idx_user_story_feedback_model_version ON user_story_feedback(model_version);
CREATE INDEX idx_user_story_feedback_prompt_version ON user_story_feedback(prompt_version);
CREATE INDEX idx_user_story_feedback_requirement_domain ON user_story_feedback(requirement_domain);
CREATE INDEX idx_user_story_feedback_created_at ON user_story_feedback(created_at);
CREATE INDEX idx_user_story_feedback_requirement_complexity ON user_story_feedback(requirement_complexity);
CREATE INDEX idx_user_story_feedback_requirement_type ON user_story_feedback(requirement_type);
CREATE INDEX idx_user_story_feedback_user_role ON user_story_feedback(user_role);

CREATE INDEX idx_quality_score_user_story_id ON quality_score(user_story_id);
CREATE INDEX idx_quality_score_created_at ON quality_score(created_at);

CREATE INDEX idx_pattern_pattern_type ON pattern(pattern_type);
CREATE INDEX idx_pattern_dimension ON pattern(dimension);
CREATE INDEX idx_pattern_group_by ON pattern(group_by);

CREATE INDEX idx_log_timestamp ON log(timestamp);
CREATE INDEX idx_log_level ON log(level);
CREATE INDEX idx_log_component ON log(component);
CREATE INDEX idx_log_user_id ON log(user_id);

-- Create updated_at trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply updated_at trigger to all tables
CREATE TRIGGER update_user_updated_at BEFORE UPDATE ON "user"
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_story_feedback_updated_at BEFORE UPDATE ON user_story_feedback
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_quality_score_updated_at BEFORE UPDATE ON quality_score
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_pattern_updated_at BEFORE UPDATE ON pattern
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_prompt_version_updated_at BEFORE UPDATE ON prompt_version
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
