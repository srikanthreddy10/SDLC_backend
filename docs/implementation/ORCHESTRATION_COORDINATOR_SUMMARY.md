# Orchestration Workflow Coordinator Implementation

## Overview

The Orchestration Workflow Coordinator is a critical service that coordinates the entire feature generation workflow. It orchestrates LLM calls, GitHub operations, state updates, and error handling across all seven phases of feature generation.

## Requirements Addressed

- **Requirement 3.1-3.5**: Artifact Regeneration with Feedback
  - Collects all feedback comments from a phase
  - Reformulates LLM prompt with feedback
  - Generates new artifact incorporating feedback
  - Updates GitHub PR with new commit
  - Records regeneration event

- **Requirement 4.1**: Multi-Phase Orchestration & State Machine
  - Automatically triggers next phase's LLM prompt and PR creation
  - Inserts event records into state machine table
  - Maintains complete audit trail
  - Prevents phase transitions until current phase is approved

## Key Components

### OrchestrationCoordinator Class

Main service that coordinates the entire workflow with two primary methods:

#### 1. `orchestrate_phase_generation()`
Orchestrates the complete workflow for a phase:
1. Retrieves previous artifacts and feedback
2. Retrieves similar artifacts for context (semantic search)
3. Retrieves relevant policies (policy RAG)
4. Calls LLM to generate artifact
5. Validates artifact format and policies
6. Stores artifact version
7. Commits to GitHub and creates PR
8. Updates feature state
9. Sends notifications

#### 2. `orchestrate_feedback_regeneration()`
Orchestrates artifact regeneration with feedback:
1. Collects all feedback comments for the phase
2. Reformulates LLM prompt with feedback
3. Generates new artifact
4. Validates artifact
5. Stores new artifact version
6. Updates GitHub PR with new commit
7. Records regeneration event
8. Sends notifications

### Helper Methods

- `_get_previous_artifacts()`: Retrieves all previous phase artifacts for context
- `_get_similar_artifacts()`: Retrieves similar artifacts from other features
- `_get_relevant_policies()`: Retrieves applicable policies for the feature
- `_generate_artifact_with_llm()`: Calls LLM with full context
- `_validate_artifact()`: Validates artifact format and semantic coherence
- `_check_policy_compliance()`: Checks artifact against policies
- `_commit_and_create_pr()`: Commits artifact to GitHub and creates PR
- `_update_pr_with_new_artifact()`: Updates PR with new artifact commit
- `_collect_phase_feedback()`: Collects all feedback for a phase
- `_send_phase_generation_notification()`: Sends email notification
- `_send_regeneration_notification()`: Sends regeneration notification

## Architecture

### Dependencies

The coordinator depends on:
- **LLMChainService**: For LLM artifact generation
- **ArtifactCommitService**: For GitHub operations
- **ArtifactVersioningService**: For artifact versioning
- **SemanticSimilaritySearchService**: For semantic search
- **PolicyRAGService**: For policy retrieval
- **PolicyComplianceChecker**: For policy validation
- **EmailNotificationService**: For email notifications
- **N8nClient**: For n8n orchestration

### Phase Artifact Types

- Phase 1 (Requirements): Markdown
- Phase 2 (Architecture): Markdown
- Phase 3 (Implementation): Code
- Phase 4 (Test Generation): Code
- Phase 5 (CI/CD Pipelines): YAML
- Phase 6 (Deployment): YAML
- Phase 7 (Monitoring & Ops): YAML

### Error Handling

- Validates all inputs before processing
- Catches and logs all exceptions
- Rolls back database transactions on failure
- Sends error notifications
- Returns appropriate error codes

### Retry Logic

- Exponential backoff for LLM calls (2s-8s)
- Retry up to 3 times on failure
- Jitter added to prevent thundering herd

## Testing

Comprehensive test suite includes:

### Phase Generation Tests
- Successful phase generation
- Invalid phase handling
- Artifact validation failures
- Previous artifacts context
- Similar artifacts retrieval
- Policy compliance checking

### Feedback Regeneration Tests
- Successful feedback regeneration
- Empty feedback validation
- Invalid phase handling
- Feedback collection from previous rejections

### Helper Method Tests
- Previous artifacts retrieval
- Similar artifacts retrieval
- Policy retrieval
- Artifact validation (success/failure cases)
- Policy compliance checking
- Feedback collection

## Integration Points

### With State Machine
- Records phase transition events
- Records LLM generation events
- Records PR creation events
- Records regeneration events
- Records approval events

### With GitHub
- Creates feature branches
- Commits artifacts
- Creates pull requests
- Updates PRs with new commits
- Assigns reviewers

### With Email Service
- Sends phase generation notifications
- Sends regeneration notifications
- Includes PR links and review instructions

### With n8n
- Triggers phase approval webhooks
- Receives phase completion events
- Orchestrates phase transitions

## Usage Example

```python
from orchestration_coordinator import get_orchestration_coordinator

# Initialize coordinator with dependencies
coordinator = get_orchestration_coordinator(
    llm_chain_service=llm_service,
    artifact_commit_service=commit_service,
    artifact_versioning_service=versioning_service,
    semantic_search=search_service,
    policy_rag_service=policy_service,
    policy_compliance_checker=compliance_checker,
)

# Orchestrate phase generation
success = await coordinator.orchestrate_phase_generation(
    db=db_session,
    feature=feature,
    phase=1,
    user_id="user-123",
)

# Orchestrate feedback regeneration
success = await coordinator.orchestrate_feedback_regeneration(
    db=db_session,
    feature=feature,
    phase=1,
    feedback="Please add more details",
    user_id="user-123",
)
```

## Performance Considerations

- Async/await for non-blocking operations
- Efficient database queries with proper indexing
- Caching of similar artifacts
- Batch policy retrieval
- Optimized GitHub API calls

## Security Considerations

- Input validation on all parameters
- Database transaction isolation (SERIALIZABLE)
- Distributed locks for phase transitions
- Idempotency key checking
- Error redaction in logs

## Future Enhancements

- Parallel artifact generation for multiple phases
- Caching of policy documents
- Advanced artifact validation
- Machine learning-based quality scoring
- Automated rollback on policy violations
- Advanced feedback analysis
