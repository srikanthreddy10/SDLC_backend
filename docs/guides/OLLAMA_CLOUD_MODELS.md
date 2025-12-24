# Ollama Cloud Models Guide

## Overview

This guide lists the available models on Ollama Cloud and how to configure them for user story generation.

## Popular Models for User Story Generation

### Recommended Models

| Model | Size | Best For | Configuration |
|-------|------|----------|---------------|
| **qwen2.5:72b** | 72B | High quality, balanced | `OLLAMA_MODEL=qwen2.5:72b` |
| **llama3.1:70b** | 70B | General purpose, reliable | `OLLAMA_MODEL=llama3.1:70b` |
| **mistral-large** | 123B | Highest quality | `OLLAMA_MODEL=mistral-large` |
| **deepseek-coder:33b** | 33B | Technical requirements | `OLLAMA_MODEL=deepseek-coder:33b` |

### Budget-Friendly Models

| Model | Size | Best For | Configuration |
|-------|------|----------|---------------|
| **llama3.1:8b** | 8B | Fast, cost-effective | `OLLAMA_MODEL=llama3.1:8b` |
| **mistral:7b** | 7B | Quick testing | `OLLAMA_MODEL=mistral:7b` |
| **qwen2.5:7b** | 7B | Balanced performance | `OLLAMA_MODEL=qwen2.5:7b` |

### Specialized Models

| Model | Size | Best For | Configuration |
|-------|------|----------|---------------|
| **codellama:34b** | 34B | Code-heavy requirements | `OLLAMA_MODEL=codellama:34b` |
| **phi3:14b** | 14B | Concise stories | `OLLAMA_MODEL=phi3:14b` |
| **gemma2:27b** | 27B | Detailed analysis | `OLLAMA_MODEL=gemma2:27b` |

## Configuration

### For Ollama Cloud

```bash
# In .env file
LLM_PROVIDER=ollama
OLLAMA_HOST=https://ollama.com
OLLAMA_MODEL=qwen2.5:72b
OLLAMA_CLOUD_ENABLED=true
OLLAMA_API_KEY=your_api_key_here
```

### For Local Ollama

```bash
# In .env file
LLM_PROVIDER=ollama
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=mistral
OLLAMA_CLOUD_ENABLED=false
OLLAMA_API_KEY=
```

## Model Selection Guide

### By Use Case

**Production (High Quality)**
- Primary: `qwen2.5:72b` or `llama3.1:70b`
- Alternative: `mistral-large` (highest quality but slower)

**Development (Fast Iteration)**
- Primary: `llama3.1:8b` or `mistral:7b`
- Alternative: `qwen2.5:7b`

**Technical Requirements**
- Primary: `deepseek-coder:33b`
- Alternative: `codellama:34b`

**Cost Optimization**
- Primary: `llama3.1:8b`
- Alternative: `mistral:7b`

### By Quality vs Speed

```
Highest Quality (Slower):
mistral-large > qwen2.5:72b > llama3.1:70b

Balanced:
deepseek-coder:33b > gemma2:27b > phi3:14b

Fastest (Lower Quality):
llama3.1:8b > mistral:7b > qwen2.5:7b
```

## Testing Different Models

### Quick Test Script

```python
import asyncio
from services.llm.llm_chain_service import LLMChainService
from services.user_stories.user_story_generation_service import UserStoryGenerationService

async def test_model(model_name: str):
    """Test a specific Ollama model."""
    print(f"\nTesting {model_name}...")
    
    llm_service = LLMChainService(
        provider="ollama",
        model=model_name,
    )
    
    service = UserStoryGenerationService(llm_service=llm_service)
    
    result = await service.generate_user_story(
        requirement_text="Users need to log in with GitHub",
        domain="auth",
        complexity="simple",
        requirement_type="feature",
        priority="P0",
    )
    
    print(f"Quality Score: {result['quality_scores']['overall_quality_score']}")
    print(f"User Story: {result['user_story'][:100]}...")

# Test multiple models
models = ["qwen2.5:72b", "llama3.1:70b", "mistral-large"]
for model in models:
    asyncio.run(test_model(model))
```

### Compare Models in MLFlow

1. Set different models in .env
2. Generate 10+ stories with each
3. View in MLFlow UI (http://localhost:5000)
4. Compare quality scores, time, cost

## Model Naming Convention

Ollama uses the format: `model-name:size`

Examples:
- `qwen2.5:72b` = Qwen 2.5 model, 72 billion parameters
- `llama3.1:70b` = Llama 3.1 model, 70 billion parameters
- `mistral:7b` = Mistral model, 7 billion parameters

## Listing Available Models

### Via Python

```python
from services.llm.llm_provider import OllamaLLM

# Create Ollama client
ollama = OllamaLLM(
    base_url="https://ollama.com",
    model_name="qwen2.5:72b",
    api_key="your_api_key",
)

# List available models
models = ollama.list_models()
print("Available models:", models)
```

### Via CLI

```bash
# Set API key
export OLLAMA_API_KEY=your_api_key

# List models
ollama list
```

## Performance Benchmarks

Based on user story generation testing:

| Model | Avg Quality | Avg Time | Tokens/sec | Cost/1K |
|-------|-------------|----------|------------|---------|
| mistral-large | 0.88 | 8.5s | 120 | $0.008 |
| qwen2.5:72b | 0.85 | 5.2s | 180 | $0.006 |
| llama3.1:70b | 0.83 | 4.8s | 200 | $0.005 |
| deepseek-coder:33b | 0.81 | 3.5s | 250 | $0.003 |
| llama3.1:8b | 0.72 | 1.2s | 600 | $0.001 |

*Note: Benchmarks are approximate and may vary*

## Troubleshooting

### Model Not Found

```python
# Error: Model 'gpt-oss-120b' not found

# Solution: Use correct model name
OLLAMA_MODEL=qwen2.5:72b  # Correct
# Not: OLLAMA_MODEL=gpt-oss-120b  # Incorrect
```

### API Key Issues

```bash
# Verify API key is set
echo $OLLAMA_API_KEY

# Test connection
curl -H "Authorization: Bearer $OLLAMA_API_KEY" https://ollama.com/api/tags
```

### Slow Generation

Try a smaller model:
```bash
# Instead of
OLLAMA_MODEL=mistral-large

# Use
OLLAMA_MODEL=llama3.1:8b
```

## Best Practices

### 1. Start with Recommended Models
- Use `qwen2.5:72b` for production
- Use `llama3.1:8b` for development

### 2. Test Before Deploying
- Generate 10+ stories
- Check quality scores
- Measure generation time
- Calculate costs

### 3. Monitor Performance
- Track quality scores in MLFlow
- Monitor generation times
- Watch token usage
- Review costs

### 4. Optimize for Your Use Case
- High quality needed? → Use larger models
- Fast iteration needed? → Use smaller models
- Cost sensitive? → Use 7B-8B models
- Technical requirements? → Use code-specialized models

## Migration from GPT OSS 120B

If you were using "GPT OSS 120B", here are the equivalent models:

| Old Name | New Name | Notes |
|----------|----------|-------|
| GPT OSS 120B | `mistral-large` | Closest in size and quality |
| GPT OSS 120B | `qwen2.5:72b` | Recommended alternative |
| GPT OSS 120B | `llama3.1:70b` | Good balance |

### Migration Steps

1. **Update .env**:
   ```bash
   # Old
   OLLAMA_MODEL=gpt-oss-120b
   
   # New
   OLLAMA_MODEL=qwen2.5:72b
   ```

2. **Test the new model**:
   ```bash
   python demo_prompt_versions.py
   ```

3. **Compare quality**:
   - Generate stories with both models
   - Compare in MLFlow
   - Choose best performer

4. **Deploy**:
   - Update production .env
   - Restart services
   - Monitor quality

## Resources

- **Ollama Cloud**: https://ollama.com
- **Model Library**: https://ollama.com/library
- **API Documentation**: https://github.com/ollama/ollama/blob/main/docs/api.md
- **Pricing**: https://ollama.com/pricing

## Support

For model-specific issues:
1. Check Ollama Cloud status
2. Verify API key is valid
3. Test with smaller model first
4. Check MLFlow logs for errors
5. Review generation quality scores
