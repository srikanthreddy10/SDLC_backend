# MLFlow Prompt Version Verification Guide

## Quick Verification

Run the test script to verify everything is working:

```bash
cd apps/backend
source .venv/Scripts/activate
python test_mlflow_prompt_tracking.py
```

Expected output:
```
✓ Current prompt version: v1.1
✓ MLFlow tracking: Enabled
✓ Test generation tracked successfully!
```

## Visual Verification in MLFlow UI

### Step 1: Open MLFlow UI

1. Ensure MLFlow server is running:
   ```bash
   mlflow server --host 0.0.0.0 --port 5000
   ```

2. Open in browser:
   ```
   http://localhost:5000
   ```

### Step 2: Find Your Experiment

Look for experiments named by prompt version:
- `prompt-v1.0` - Baseline prompt
- `prompt-v1.1` - Enhanced quality prompt ⭐
- `prompt-v1.2` - Compressed prompt
- `prompt-v2.0` - Few-shot learning prompt

**Current default**: `prompt-v1.1`

### Step 3: Check Run Details

Click on any run in the `prompt-v1.1` experiment:

#### Parameters Tab
Should show:
```
prompt_version: v1.1
requirement_domain: auth (or your domain)
requirement_complexity: simple (or your complexity)
llm_model: qwen2.5:72b (or your model)
temperature: 0.7
max_tokens: 2000
```

✅ **Key Check**: `prompt_version` should be `v1.1`

#### Metrics Tab
Should show:
```
ears_compliance_score: 0.85
specificity_score: 0.75
completeness_score: 0.90
semantic_coherence_score: 0.80
overall_quality_score: 0.82
generation_time_ms: 1500
token_count: 500
cost_usd: 0.01
refinement_iterations: 0
```

#### Artifacts Tab
Should contain 3 files:
1. **generated_story.txt** - The generated user story
2. **scores.json** - Complete quality scores breakdown
3. **prompt_template.txt** - Full prompt template for v1.1

Click on `prompt_template.txt` to verify it contains the v1.1 template with:
- "CRITICAL QUALITY REQUIREMENTS"
- "Use STRICT EARS format"
- "Include SPECIFIC numeric values"

### Step 4: Compare Experiments

To compare different prompt versions:

1. Click "Experiments" in left sidebar
2. Select multiple experiments (e.g., `prompt-v1.0` and `prompt-v1.1`)
3. Click "Compare" button
4. View side-by-side metrics:
   - Average quality scores
   - Generation times
   - Token counts
   - Costs

## What to Look For

### ✅ Correct Configuration

- Experiment name matches prompt version: `prompt-v1.1`
- Parameter `prompt_version` is `v1.1`
- Artifacts contain v1.1 template text
- Quality scores are higher than v1.0 (typically 85%+ vs 68%)

### ❌ Incorrect Configuration

- Experiment name is `prompt-v1.0` but you set `PROMPT_VERSION=v1.1`
- Parameter `prompt_version` doesn't match .env setting
- Artifacts contain wrong template version
- Quality scores don't match expected range

## Troubleshooting

### Issue: Still Seeing v1.0 in MLFlow

**Cause**: Application not restarted after changing .env

**Solution**:
```bash
# Stop your application
# Update .env
PROMPT_VERSION=v1.1

# Restart application
# Generate a new user story
# Check MLFlow - should now see prompt-v1.1
```

### Issue: No Experiment for v1.1

**Cause**: No generations have been made with v1.1 yet

**Solution**:
```bash
# Run test to create a generation
python test_mlflow_prompt_tracking.py

# Or generate a user story through your application
```

### Issue: Multiple Versions in Same Experiment

**Cause**: Services created with different versions

**Solution**: Ensure consistent version across all services:
```python
# Good: All use same version
llm_service = LLMChainService(prompt_version="v1.1")
service1 = UserStoryGenerationService(llm_service=llm_service)
service2 = AnotherService(llm_service=llm_service)

# Bad: Mixed versions
service1 = UserStoryGenerationService()  # Uses default
service2 = AnotherService(llm_service=LLMChainService(prompt_version="v1.0"))
```

## Expected Quality Improvements

When switching from v1.0 to v1.1, you should see:

| Metric | v1.0 (Baseline) | v1.1 (Enhanced) | Improvement |
|--------|-----------------|-----------------|-------------|
| EARS Compliance | 60-65% | 85-88% | +25-28% |
| Specificity | 37-40% | 75-80% | +38-40% |
| Completeness | 84-87% | 90-93% | +6-8% |
| Overall Quality | 66-70% | 82-86% | +16-20% |

## Verification Checklist

Use this checklist to verify everything is working:

- [ ] Run `python test_mlflow_prompt_tracking.py`
- [ ] See "✓ Current prompt version: v1.1"
- [ ] See "✓ MLFlow tracking: Enabled"
- [ ] See "✓ Test generation tracked successfully!"
- [ ] Open MLFlow UI at http://localhost:5000
- [ ] Find experiment named `prompt-v1.1`
- [ ] Click on a run
- [ ] Verify parameter `prompt_version` = `v1.1`
- [ ] Check artifacts contain 3 files
- [ ] Open `prompt_template.txt` artifact
- [ ] Verify it contains v1.1 template text
- [ ] Check quality scores are in expected range (82-86%)

## Quick Commands

### Test Prompt Version
```bash
python test_prompt_version.py
```

### Test MLFlow Tracking
```bash
python test_mlflow_prompt_tracking.py
```

### Start MLFlow Server
```bash
mlflow server --host 0.0.0.0 --port 5000
```

### Check Current Version
```bash
grep PROMPT_VERSION .env
```

### Change Version
```bash
# Edit .env
PROMPT_VERSION=v1.2

# Restart application
```

## Summary

✅ **Verification Complete** if you see:
1. Test script shows v1.1
2. MLFlow experiment is `prompt-v1.1`
3. Run parameters show `prompt_version: v1.1`
4. Artifacts contain v1.1 template
5. Quality scores are 82-86%

❌ **Need to Fix** if you see:
1. Test script shows v1.0
2. MLFlow experiment is `prompt-v1.0`
3. Run parameters show `prompt_version: v1.0`
4. Quality scores are 66-70%

**Fix**: Restart application after updating .env
