# Task 31: Pinecone Setup for Policy Embeddings - Implementation Summary

## Overview

This task implements Pinecone integration for policy embeddings and Retrieval-Augmented Generation (RAG). The system loads organizational policies (OWASP Top-10, security guidelines, compliance requirements) into Pinecone, enabling semantic search and policy-aware artifact generation.

## Requirement Coverage

**Requirement 20.1:** "WHEN the system starts, THE orchestrator SHALL load a corpus of policy documents (OWASP Top-10, company security guidelines, regulatory requirements) into a vector database (Pinecone or Milvus) using embeddings."

## Implementation Details

### 1. Pinecone Client (`pinecone_client.py`)

**Purpose:** Provides LangChain VectorStore integration with Pinecone for policy embeddings.

**Key Components:**

- **PineconeClientWrapper Class**
  - Manages Pinecone connection and index lifecycle
  - Integrates with LangChain VectorStore for semantic search
  - Uses sentence-transformers (all-MiniLM-L6-v2) for embeddings
  - Provides 384-dimensional embeddings with cosine similarity

**Core Methods:**

1. **`initialize()`**
   - Initializes embeddings model (HuggingFaceEmbeddings)
   - Creates Pinecone client with API key
   - Ensures index exists (creates if necessary)
   - Returns True/False for initialization status

2. **`add_policy()`**
   - Adds single policy document to Pinecone
   - Stores metadata: policy_id, policy_name, category, version
   - Returns success/failure status

3. **`add_policies_batch()`**
   - Ingests multiple policies in batch
   - Returns tuple of (successful_count, failed_count)
   - Useful for bulk loading predefined policies

4. **`retrieve_policies()`**
   - Performs semantic similarity search
   - Supports optional category filtering
   - Returns list of (content, similarity_score, metadata) tuples
   - Used for RAG context injection

5. **`get_policy_by_id()`**
   - Retrieves specific policy by ID
   - Returns (content, metadata) tuple or None

6. **`delete_policy()`**
   - Removes policy from Pinecone
   - Used for policy updates/removals

7. **`get_index_stats()`**
   - Returns index statistics (vector count, embedding dimension, metric)
   - Useful for monitoring

8. **`clear_index()`**
   - Clears all policies from index
   - WARNING: Destructive operation for dev/testing only

**Global Functions:**

- `get_pinecone_client()` - Singleton pattern for client instance
- `init_pinecone()` - Initialization wrapper with error handling

### 2. Policy Document Loader (`policy_document_loader.py`)

**Purpose:** Loads policy documents from various sources and ingests into Pinecone.

**Key Components:**

- **PolicyDocumentLoader Class**
  - Loads policies from local files, URLs, or predefined templates
  - Parses policy metadata from filenames
  - Manages batch ingestion

**Core Methods:**

1. **`load_policies_from_directory()`**
   - Loads all .md files from directory
   - Extracts metadata from filename format: `policy-name_category_version.md`
   - Example: `owasp-top-10_security_1.0.md`
   - Returns (successful_count, failed_count)

2. **`load_predefined_policies()`**
   - Loads 4 built-in policy templates:
     - OWASP Top 10 (security)
     - Secure Coding Guidelines (security)
     - Data Protection Policy (compliance)
     - API Security Guidelines (security)
   - Returns (successful_count, failed_count)

3. **`load_policies_from_urls()`**
   - Loads policies from external URLs
   - Supports HTTP/HTTPS
   - Extracts policy name from URL
   - Returns (successful_count, failed_count)

**Predefined Policies:**

1. **OWASP Top 10**
   - Covers 10 critical security vulnerabilities
   - Includes: Access Control, Cryptography, Injection, Design, Misconfiguration, etc.
   - Category: security

2. **Secure Coding Guidelines**
   - Input validation, output encoding, error handling
   - Authentication, authorization, cryptography
   - Dependency management, code review, testing
   - Category: security

3. **Data Protection Policy**
   - Personal data handling, storage, transmission
   - Data retention, breach response
   - Third-party handling, compliance
   - Category: compliance

4. **API Security Guidelines**
   - Authentication (API keys, OAuth 2.0, mTLS)
   - Authorization (RBAC, scopes)
   - Rate limiting, input validation
   - Logging, monitoring, versioning
   - Category: security

**Global Functions:**

- `load_all_policies()` - Loads predefined + directory policies

### 3. Configuration (`config.py`)

**PineconeSettings Class:**
```python
class PineconeSettings(BaseSettings):
    api_key: str = Field(default="", alias="PINECONE_API_KEY")
    environment: str = Field(default="us-west1-gcp", alias="PINECONE_ENVIRONMENT")
    index_name: str = Field(default="policies", alias="PINECONE_INDEX_NAME")
```

**Environment Variables:**
- `PINECONE_API_KEY` - Pinecone API key (required)
- `PINECONE_ENVIRONMENT` - Pinecone environment (default: us-west1-gcp)
- `PINECONE_INDEX_NAME` - Index name (default: policies)

### 4. Testing (`test_pinecone_client.py`)

**Test Coverage:**

1. **Initialization Tests**
   - Successful initialization
   - Missing API key handling
   - Exception handling

2. **Policy Ingestion Tests**
   - Single policy addition
   - Batch policy ingestion
   - Error handling

3. **Policy Retrieval Tests**
   - Semantic similarity search
   - Category filtering
   - Not initialized handling
   - Specific policy retrieval by ID

4. **Index Management Tests**
   - Index creation (new and existing)
   - Index statistics
   - Index clearing

5. **Policy Document Loader Tests**
   - Predefined policy loading
   - Policy content validation
   - OWASP Top 10 content
   - Secure Coding Guidelines content
   - Data Protection Policy content
   - API Security Guidelines content

6. **Global Function Tests**
   - Singleton pattern verification
   - Initialization success/failure

7. **Error Handling Tests**
   - Exception handling in add_policy
   - Exception handling in retrieve_policies
   - Exception handling in delete_policy

## Architecture

### Data Flow

```
Policy Documents
    ↓
PolicyDocumentLoader
    ↓
HuggingFaceEmbeddings (sentence-transformers)
    ↓
Pinecone VectorStore
    ↓
LangChain Integration
    ↓
RAG Context Injection
```

### Integration Points

1. **With LLM Chain Service**
   - Retrieve relevant policies before LLM call
   - Inject policies into prompt as constraints

2. **With Artifact Generation**
   - Filter policies by phase
   - Ensure compliance during generation

3. **With Policy Compliance Checker**
   - Validate artifacts against retrieved policies
   - Flag violations

## Usage Examples

### Initialize Pinecone

```python
from pinecone_client import init_pinecone

# Initialize on startup
if init_pinecone():
    print("Pinecone initialized successfully")
else:
    print("Pinecone initialization failed")
```

### Load Policies

```python
from policy_document_loader import load_all_policies

# Load all policies (predefined + from directory)
successful, failed = load_all_policies()
print(f"Loaded {successful} policies, {failed} failed")
```

### Retrieve Policies for RAG

```python
from pinecone_client import get_pinecone_client

client = get_pinecone_client()

# Retrieve policies for a feature
feature_description = "User authentication system with OAuth 2.0"
policies = client.retrieve_policies(
    query=feature_description,
    k=3,
    category_filter="security"
)

# Use policies in LLM prompt
for policy_content, similarity, metadata in policies:
    print(f"Policy: {metadata['policy_name']} (similarity: {similarity:.2f})")
    print(f"Content: {policy_content[:100]}...")
```

### Add Custom Policy

```python
from pinecone_client import get_pinecone_client

client = get_pinecone_client()

# Add custom policy
success = client.add_policy(
    policy_id="custom-policy-1",
    policy_name="Custom Security Policy",
    policy_content="Your policy content here...",
    category="security",
    version="1.0"
)
```

## Dependencies

**Already in requirements.txt:**
- `pinecone-client>=3.0.0` - Pinecone SDK
- `langchain-community>=0.0.10` - LangChain VectorStore integration
- `sentence-transformers` (via langchain) - Embedding model

**No additional dependencies needed.**

## Configuration

### Environment Setup

```bash
# .env file
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_ENVIRONMENT=us-west1-gcp
PINECONE_INDEX_NAME=policies
```

### Pinecone Account Setup

1. Create Pinecone account at https://www.pinecone.io
2. Create API key in dashboard
3. Create serverless index (free tier available)
4. Set environment and API key in .env

## Testing

### Run Tests

```bash
# Activate virtual environment
source .venv/Scripts/activate

# Run Pinecone tests
pytest apps/backend/test_pinecone_client.py -v

# Run with coverage
pytest apps/backend/test_pinecone_client.py --cov=apps/backend/pinecone_client --cov=apps/backend/policy_document_loader
```

### Test Coverage

- 30+ test cases covering all major functionality
- Mocking of Pinecone client for isolated testing
- Error handling and edge case coverage
- Singleton pattern verification

## Integration with Task 32

This task sets up the foundation for Task 32 (Implement policy document embedding and storage), which will:
- Trigger policy ingestion on system startup
- Manage policy versioning
- Handle policy updates and rollbacks

## Integration with Task 33

Task 33 (Implement LangChain RetrievalQA chain) will:
- Use `retrieve_policies()` to get relevant policies
- Inject policies into LLM prompts
- Implement policy-aware artifact generation

## Integration with Task 34

Task 34 (Implement policy compliance validation) will:
- Use retrieved policies to validate artifacts
- Detect policy violations
- Log violations in PostgreSQL

## Files Created

1. **`pinecone_client.py`** (380 lines)
   - PineconeClientWrapper class
   - LangChain VectorStore integration
   - Policy ingestion and retrieval

2. **`policy_document_loader.py`** (380 lines)
   - PolicyDocumentLoader class
   - Predefined policy templates
   - File and URL loading

3. **`test_pinecone_client.py`** (450 lines)
   - Comprehensive test suite
   - 30+ test cases
   - Mock-based testing

## Key Features

✅ **Pinecone Integration**
- Full LangChain VectorStore support
- Serverless index management
- Cosine similarity search

✅ **Policy Management**
- 4 predefined policy templates
- File-based policy loading
- URL-based policy loading
- Batch ingestion

✅ **Semantic Search**
- 384-dimensional embeddings
- Category filtering
- Similarity scoring

✅ **Error Handling**
- Graceful degradation
- Comprehensive logging
- Exception handling

✅ **Testing**
- 30+ test cases
- Mock-based testing
- Error scenario coverage

## Next Steps

1. **Task 32:** Implement policy document embedding and storage
   - Trigger policy ingestion on startup
   - Manage policy versioning

2. **Task 33:** Implement LangChain RetrievalQA chain
   - Retrieve policies for RAG
   - Inject into LLM prompts

3. **Task 34:** Implement policy compliance validation
   - Validate artifacts against policies
   - Flag violations

## Verification Checklist

- ✅ Pinecone client initialization
- ✅ Policy ingestion (single and batch)
- ✅ Policy retrieval with semantic search
- ✅ Category filtering
- ✅ Index management
- ✅ Error handling
- ✅ Comprehensive testing
- ✅ Configuration management
- ✅ Predefined policy templates
- ✅ File and URL loading support

## Notes

- Pinecone free tier supports up to 100K vectors
- Sentence-transformers model is lightweight (~80MB)
- Cosine similarity is ideal for policy matching
- All policies are stored with metadata for filtering
- System gracefully handles missing Pinecone configuration
