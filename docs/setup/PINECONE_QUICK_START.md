# Pinecone Quick Start Guide

## Setup

### 1. Install Dependencies
```bash
# Activate virtual environment
source .venv/Scripts/activate

# Install Pinecone and sentence-transformers
uv pip install pinecone sentence-transformers
```

### 2. Configure Environment
```bash
# .env file
PINECONE_API_KEY=your_api_key_here
PINECONE_ENVIRONMENT=us-west1-gcp
PINECONE_INDEX_NAME=policies
```

### 3. Create Pinecone Account
1. Go to https://www.pinecone.io
2. Sign up for free account
3. Create API key in dashboard
4. Create serverless index (free tier: 100K vectors)

## Basic Usage

### Initialize Pinecone
```python
from pinecone_client import init_pinecone

# Initialize on startup
if init_pinecone():
    print("Pinecone initialized successfully")
else:
    print("Pinecone initialization failed")
```

### Load Predefined Policies
```python
from policy_document_loader import load_all_policies

# Load OWASP Top 10, Secure Coding, Data Protection, API Security
successful, failed = load_all_policies()
print(f"Loaded {successful} policies, {failed} failed")
```

### Retrieve Policies for RAG
```python
from pinecone_client import get_pinecone_client

client = get_pinecone_client()

# Retrieve top 3 security policies for a feature
feature_description = "User authentication with OAuth 2.0"
policies = client.retrieve_policies(
    query=feature_description,
    k=3,
    category_filter="security"
)

# Use in LLM prompt
for policy_content, similarity, metadata in policies:
    print(f"Policy: {metadata['policy_name']}")
    print(f"Similarity: {similarity:.2f}")
    print(f"Content: {policy_content[:200]}...")
```

### Add Custom Policy
```python
from pinecone_client import get_pinecone_client

client = get_pinecone_client()

# Add custom policy
success = client.add_policy(
    policy_id="custom-auth-policy",
    policy_name="Custom Authentication Policy",
    policy_content="Your policy content here...",
    category="security",
    version="1.0"
)

if success:
    print("Policy added successfully")
```

### Batch Add Policies
```python
from pinecone_client import get_pinecone_client

client = get_pinecone_client()

policies = [
    {
        "policy_id": "policy-1",
        "policy_name": "Policy 1",
        "policy_content": "Content 1",
        "category": "security",
        "version": "1.0"
    },
    {
        "policy_id": "policy-2",
        "policy_name": "Policy 2",
        "policy_content": "Content 2",
        "category": "compliance",
        "version": "1.0"
    }
]

successful, failed = client.add_policies_batch(policies)
print(f"Added {successful} policies, {failed} failed")
```

### Get Index Statistics
```python
from pinecone_client import get_pinecone_client

client = get_pinecone_client()

stats = client.get_index_stats()
print(f"Total vectors: {stats['total_vector_count']}")
print(f"Embedding dimension: {stats['embedding_dimension']}")
print(f"Metric: {stats['metric']}")
```

### Load Policies from Directory
```python
from policy_document_loader import PolicyDocumentLoader

loader = PolicyDocumentLoader()

# Load from ./policies directory
successful, failed = loader.load_policies_from_directory()
print(f"Loaded {successful} policies from directory")
```

### Load Policies from URLs
```python
from policy_document_loader import PolicyDocumentLoader

loader = PolicyDocumentLoader()

urls = [
    "https://example.com/policy1.md",
    "https://example.com/policy2.md"
]

successful, failed = loader.load_policies_from_urls(urls)
print(f"Loaded {successful} policies from URLs")
```

## Integration with LLM Chain

### Inject Policies into Prompt
```python
from pinecone_client import get_pinecone_client
from llm_chain_service import get_llm_chain

client = get_pinecone_client()
llm_chain = get_llm_chain()

# Get feature description
feature_description = "User authentication system"

# Retrieve relevant policies
policies = client.retrieve_policies(
    query=feature_description,
    k=3,
    category_filter="security"
)

# Build policy context
policy_context = "\n\n".join([
    f"Policy: {metadata['policy_name']}\n{content}"
    for content, _, metadata in policies
])

# Inject into prompt
prompt = f"""
Generate a secure authentication design.

Consider these policies:
{policy_context}

Feature: {feature_description}
"""

# Call LLM
result = llm_chain.invoke({"prompt": prompt})
```

## Testing

### Run Tests
```bash
# Activate virtual environment
source .venv/Scripts/activate

# Run all Pinecone tests
pytest apps/backend/test_pinecone_client.py -v

# Run specific test class
pytest apps/backend/test_pinecone_client.py::TestPolicyRetrieval -v

# Run with coverage
pytest apps/backend/test_pinecone_client.py --cov=apps/backend/pinecone_client
```

## Troubleshooting

### Issue: "Pinecone API key not configured"
**Solution:** Set PINECONE_API_KEY in .env file

### Issue: "Could not import sentence_transformers"
**Solution:** Install sentence-transformers
```bash
uv pip install sentence-transformers
```

### Issue: "Index not found"
**Solution:** Pinecone client will create index automatically on first use

### Issue: "Connection timeout"
**Solution:** Check Pinecone API key and environment settings

## Predefined Policies

### 1. OWASP Top 10
- Broken Access Control
- Cryptographic Failures
- Injection
- Insecure Design
- Security Misconfiguration
- Vulnerable and Outdated Components
- Authentication Failures
- Software and Data Integrity Failures
- Logging and Monitoring Failures
- Server-Side Request Forgery (SSRF)

### 2. Secure Coding Guidelines
- Input Validation
- Output Encoding
- Error Handling
- Authentication & Authorization
- Cryptography
- Dependency Management
- Code Review
- Testing

### 3. Data Protection Policy
- Personal Data Handling
- Data Storage
- Data Transmission
- Data Retention
- Data Breach Response
- Third-Party Data Handling
- Compliance

### 4. API Security Guidelines
- Authentication
- Authorization
- Rate Limiting
- Input Validation
- Output Security
- Logging & Monitoring
- API Versioning
- Documentation

## Performance Tips

1. **Batch Operations:** Use `add_policies_batch()` for multiple policies
2. **Caching:** Cache policy retrieval results for frequently used queries
3. **Filtering:** Use category_filter to reduce search space
4. **Similarity Threshold:** Filter results by similarity score (e.g., > 0.7)

## Best Practices

1. **Version Policies:** Include version in policy metadata
2. **Categorize Policies:** Use consistent categories (security, compliance, etc.)
3. **Update Regularly:** Keep policies current with latest standards
4. **Monitor Usage:** Track policy retrieval patterns
5. **Test Retrieval:** Verify policies are retrieved correctly for different queries

## API Reference

### PineconeClientWrapper

```python
class PineconeClientWrapper:
    def initialize() -> bool
    def add_policy(policy_id, policy_name, policy_content, category, version) -> bool
    def add_policies_batch(policies: List[Dict]) -> Tuple[int, int]
    def retrieve_policies(query, k=3, category_filter=None) -> List[Tuple]
    def get_policy_by_id(policy_id) -> Optional[Tuple]
    def delete_policy(policy_id) -> bool
    def get_index_stats() -> Dict
    def clear_index() -> bool
```

### PolicyDocumentLoader

```python
class PolicyDocumentLoader:
    def load_policies_from_directory(directory=None) -> Tuple[int, int]
    def load_predefined_policies() -> Tuple[int, int]
    def load_policies_from_urls(urls: List[str]) -> Tuple[int, int]
```

## Next Steps

1. Implement Task 32: Policy document embedding and storage
2. Implement Task 33: LangChain RetrievalQA chain
3. Implement Task 34: Policy compliance validation
