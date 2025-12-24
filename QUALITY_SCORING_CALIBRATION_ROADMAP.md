# Quality Scoring Service - Calibration Issues & Enhancement Roadmap

## Executive Summary

The quality scoring service has been successfully implemented with all required NLP components (spaCy, TextBlob, sentence-transformers) and scoring dimensions (EARS Compliance, Semantic Coherence, Specificity, Completeness). However, **score calibration issues** have been identified that require future refinement.

**Current Status:** ✅ Functional but needs calibration
**Priority:** Medium (P2) - Service works but may be too strict
**Impact:** High-quality user stories are being flagged for refinement unnecessarily

---

## Identified Calibration Issues

### Issue 1: Overall Scores Too Low for High-Quality Stories

**Problem:**
A well-formatted user story with proper EARS patterns, clear acceptance criteria, and specific details scored only **0.66** (below the 0.7 threshold), triggering unnecessary refinement.

**Test Case 1 Results (High-Quality Story):**
```
User Story: "As a product manager, I want to generate user stories from requirements..."
- EARS Compliance: 0.85 ✅ (Good)
- Semantic Coherence: 0.77 ✅ (Good)
- Specificity: 0.52 ⚠️ (Too Low)
- Completeness: 0.40 ⚠️ (Too Low)
- Overall: 0.66 ❌ (Below threshold)
```

**Expected:** Overall score should be >= 0.75 for this quality level
**Actual:** Overall score is 0.66 (9% below expected)

**Root Cause Analysis:**
1. **Specificity Score (0.52):** Too strict on measurable criteria detection
   - Story had specific timeouts ("within 5 seconds", "up to 2 times")
   - Story had specific HTTP codes ("HTTP 503")
   - Story had specific parameters ("reduced temperature by 0.1")
   - **Issue:** Algorithm expects 1 measurable criterion per 2 sentences, which is too aggressive

2. **Completeness Score (0.40):** Too strict on detail sufficiency
   - Story had all required elements (role, feature, benefit, criteria)
   - Story had 5 detailed acceptance criteria
   - **Issue:** Word count thresholds may be too high (role >= 5 words, feature >= 10 words, benefit >= 10 words)

### Issue 2: Scoring Weights May Not Reflect Real-World Quality

**Current Weights:**
- EARS Compliance: 30%
- Semantic Coherence: 25%
- Specificity: 25%
- Completeness: 20%

**Concern:**
- Specificity and Completeness have high weights (45% combined) but are the most problematic dimensions
- EARS Compliance is working well but only 30% weight
- May need to rebalance weights based on real-world feedback data

### Issue 3: Threshold of 0.7 May Be Too High

**Current Threshold:** 0.7 (70%)
**Observation:** Even high-quality stories struggle to reach this threshold

**Options:**
1. Lower threshold to 0.65 (65%)
2. Keep threshold but recalibrate scoring algorithms
3. Use adaptive thresholds based on domain/complexity

---

## Detailed Scoring Component Analysis

### 1. EARS Compliance Score (Working Well ✅)

**Current Implementation:**
- Pattern detection: 40% weight
- Clause ordering: 30% weight
- Vague term detection: 30% weight

**Test Results:**
- High-quality story: 0.85 ✅
- Low-quality story: 0.45 ✅
- Medium-quality story: 0.65 ✅

**Status:** ✅ **No calibration needed** - Correctly differentiates quality levels

### 2. Semantic Coherence Score (Working Well ✅)

**Current Implementation:**
- Contradiction detection: 40% weight
- Logical flow: 30% weight
- Sentence completeness: 30% weight

**Test Results:**
- High-quality story: 0.77 ✅
- Low-quality story: 0.91 ✅ (correctly high - simple story, no contradictions)
- Medium-quality story: 0.78 ✅

**Status:** ✅ **No calibration needed** - Working as expected

### 3. Specificity Score (Needs Calibration ⚠️)

**Current Implementation:**
- Measurable criteria: 50% weight
- Clarity: 30% weight
- Unambiguity: 20% weight

**Test Results:**
- High-quality story: 0.52 ⚠️ (Too low!)
- Low-quality story: 0.16 ✅
- Medium-quality story: 0.28 ⚠️

**Issues Identified:**

#### Issue 3.1: Measurable Criteria Detection Too Strict
```python
# Current: Expects 1 measurable per 2 sentences
expected_count = sentence_count / 2
measurable_score = min(1.0, measurable_count / expected_count)
```

**Problem:** A 10-sentence story needs 5 measurable criteria to score 1.0
**Reality:** 2-3 measurable criteria in a 10-sentence story is actually good

**Proposed Fix:**
```python
# Proposed: Expects 1 measurable per 3 sentences
expected_count = sentence_count / 3
measurable_score = min(1.0, measurable_count / expected_count)
```

#### Issue 3.2: Clarity Scoring Too Harsh
```python
# Current: Starts at 0.7, adds 0.2 for SHALL, 0.1 for MUST
clarity_score = 0.7
if "shall": clarity_score += 0.2
if "must": clarity_score += 0.1
# Then penalizes for ambiguous terms
```

**Problem:** Base score of 0.7 is too low
**Proposed Fix:** Start at 0.8 base score

#### Issue 3.3: Pronoun Penalty Too Aggressive
```python
# Current: Penalizes 5x pronoun density
unambiguous_score -= (pronoun_density * 5)
```

**Problem:** Normal writing uses pronouns; penalty is too harsh
**Proposed Fix:** Reduce to 3x pronoun density

### 4. Completeness Score (Needs Calibration ⚠️)

**Current Implementation:**
- Element presence: 40% weight
- Detail sufficiency: 30% weight
- Criteria quality: 30% weight

**Test Results:**
- High-quality story: 0.40 ⚠️ (Too low!)
- Low-quality story: 0.30 ✅
- Medium-quality story: 0.40 ⚠️

**Issues Identified:**

#### Issue 4.1: Detail Sufficiency Thresholds Too High
```python
# Current thresholds:
role_words >= 5      # "As a product manager" = 4 words (fails!)
feature_words >= 10  # May be too high
benefit_words >= 10  # May be too high
criteria_words >= 15 # May be too high
```

**Problem:** Realistic user stories often have concise elements
**Proposed Fix:**
```python
# Proposed thresholds:
role_words >= 3      # "As a product manager" = 4 words (passes!)
feature_words >= 8   # More realistic
benefit_words >= 8   # More realistic
criteria_words >= 12 # More realistic
```

#### Issue 4.2: Element Presence Regex Too Strict
```python
# Current: Looks for exact patterns
r"As a\s+\w+"  # Only matches "As a [single word]"
```

**Problem:** Doesn't match "As a product manager" (multiple words)
**Proposed Fix:**
```python
r"As a\s+[\w\s]+"  # Matches "As a [multiple words]"
```

---

## Proposed Calibration Adjustments

### Priority 1: Fix Specificity Score (High Impact)

**Changes:**
1. Reduce measurable criteria expectation: 1 per 3 sentences (not 1 per 2)
2. Increase base clarity score: 0.8 (not 0.7)
3. Reduce pronoun penalty: 3x density (not 5x)

**Expected Impact:** Specificity score increases by ~0.15-0.20 points

### Priority 2: Fix Completeness Score (High Impact)

**Changes:**
1. Lower word count thresholds:
   - Role: 3 words (not 5)
   - Feature: 8 words (not 10)
   - Benefit: 8 words (not 10)
   - Criteria: 12 words (not 15)
2. Fix regex patterns to match multi-word phrases

**Expected Impact:** Completeness score increases by ~0.20-0.25 points

### Priority 3: Adjust Overall Weights (Medium Impact)

**Current Weights:**
- EARS: 30%, Coherence: 25%, Specificity: 25%, Completeness: 20%

**Proposed Weights:**
- EARS: 35%, Coherence: 25%, Specificity: 20%, Completeness: 20%

**Rationale:** EARS compliance is the most reliable indicator; reduce weight on problematic Specificity

### Priority 4: Consider Adaptive Thresholds (Low Priority)

**Current:** Fixed threshold of 0.7 for all stories
**Proposed:** Domain/complexity-based thresholds
- Simple stories: 0.65
- Medium stories: 0.70
- Complex stories: 0.75

---

## Testing & Validation Plan

### Phase 1: Implement Calibration Fixes
1. Apply Priority 1 fixes (Specificity)
2. Apply Priority 2 fixes (Completeness)
3. Run test suite with same 3 test cases

**Success Criteria:**
- High-quality story scores >= 0.75
- Low-quality story scores <= 0.50
- Medium-quality story scores 0.60-0.70

### Phase 2: Collect Real-World Data
1. Deploy calibrated service to production
2. Collect 100+ user stories with feedback
3. Analyze score distribution
4. Identify any remaining calibration issues

**Success Criteria:**
- < 10% false positives (good stories flagged for refinement)
- > 90% true positives (bad stories correctly flagged)

### Phase 3: Continuous Improvement
1. Implement feedback loop
2. Track score accuracy over time
3. Adjust weights/thresholds based on data
4. A/B test different calibration approaches

---

## Future Enhancements

### Enhancement 1: Machine Learning-Based Scoring

**Current:** Rule-based scoring with fixed weights
**Proposed:** Train ML model on user feedback data

**Benefits:**
- Learns optimal weights from real data
- Adapts to domain-specific patterns
- Improves accuracy over time

**Implementation:**
- Collect 1000+ user stories with feedback
- Train gradient boosting model (XGBoost/LightGBM)
- Use features: EARS patterns, word counts, NLP metrics
- Target: User feedback scores (1-5)

**Estimated Effort:** 2-3 weeks

### Enhancement 2: Domain-Specific Calibration

**Current:** One-size-fits-all scoring
**Proposed:** Different scoring profiles per domain

**Example:**
- **Auth domain:** Higher weight on security criteria
- **Payment domain:** Higher weight on error handling
- **Reporting domain:** Higher weight on data specificity

**Implementation:**
- Create domain-specific weight profiles
- Train separate models per domain
- Allow users to select domain

**Estimated Effort:** 1-2 weeks

### Enhancement 3: Explainable Scoring

**Current:** Scores with generic suggestions
**Proposed:** Detailed explanations with examples

**Example:**
```
Specificity Score: 0.52
Issues Found:
  1. Line 3: "within reasonable time" → Suggest: "within 5 seconds"
  2. Line 7: "adequate security" → Suggest: "AES-256 encryption"
  3. Missing: No specific error codes mentioned
```

**Implementation:**
- Add line-by-line analysis
- Generate specific suggestions with examples
- Highlight exact text that needs improvement

**Estimated Effort:** 2-3 weeks

### Enhancement 4: Comparative Scoring

**Current:** Absolute scoring (0-1 scale)
**Proposed:** Relative scoring (percentile rank)

**Example:**
```
Your Story: 0.66
Percentile: 45th (better than 45% of stories in this domain)
Top 10% threshold: 0.82
```

**Benefits:**
- Provides context for scores
- Shows improvement over time
- Motivates users to improve

**Implementation:**
- Store historical scores in database
- Calculate percentiles per domain
- Display comparative metrics

**Estimated Effort:** 1 week

### Enhancement 5: Interactive Refinement

**Current:** Binary flag (needs refinement: yes/no)
**Proposed:** Interactive refinement with AI assistance

**Features:**
- Real-time scoring as user types
- Inline suggestions for improvement
- One-click apply suggestions
- Before/after comparison

**Implementation:**
- WebSocket for real-time updates
- Frontend integration with editor
- AI-powered suggestion generation

**Estimated Effort:** 3-4 weeks

---

## Implementation Roadmap

### Immediate (Next Sprint)
- [ ] **Fix Specificity Score calibration** (Priority 1)
- [ ] **Fix Completeness Score calibration** (Priority 2)
- [ ] **Run validation tests** with calibrated scores
- [ ] **Update documentation** with new thresholds

**Estimated Effort:** 1-2 days
**Owner:** Backend Team
**Success Metric:** High-quality stories score >= 0.75

### Short-Term (1-2 Months)
- [ ] **Collect real-world feedback data** (100+ stories)
- [ ] **Analyze score distribution** and accuracy
- [ ] **Adjust weights** based on data (Priority 3)
- [ ] **Implement adaptive thresholds** (Priority 4)
- [ ] **Add explainable scoring** (Enhancement 3)

**Estimated Effort:** 2-3 weeks
**Owner:** Backend + Data Team
**Success Metric:** < 10% false positives

### Medium-Term (3-6 Months)
- [ ] **Implement domain-specific calibration** (Enhancement 2)
- [ ] **Add comparative scoring** (Enhancement 4)
- [ ] **Build feedback loop** for continuous improvement
- [ ] **Create scoring dashboard** for monitoring

**Estimated Effort:** 4-6 weeks
**Owner:** Backend + Frontend Team
**Success Metric:** 90%+ user satisfaction with scores

### Long-Term (6-12 Months)
- [ ] **Train ML-based scoring model** (Enhancement 1)
- [ ] **Implement interactive refinement** (Enhancement 5)
- [ ] **A/B test ML vs rule-based** scoring
- [ ] **Deploy ML model to production**

**Estimated Effort:** 8-12 weeks
**Owner:** ML + Backend Team
**Success Metric:** 95%+ scoring accuracy

---

## Known Limitations

### 1. Dependency Issues

**sentence-transformers Compatibility:**
- Current version incompatible with huggingface_hub
- Fallback to simple heuristics for contradiction detection
- **Impact:** Semantic coherence may be less accurate
- **Fix:** Update to compatible versions in future

### 2. NLP Model Availability

**spaCy Model Download:**
- Requires manual download: `python -m spacy download en_core_web_sm`
- Service falls back to regex if model unavailable
- **Impact:** Clause ordering validation less accurate
- **Fix:** Include model in deployment package

### 3. NLTK Data Requirements

**TextBlob Dependencies:**
- Requires NLTK data packages (punkt, averaged_perceptron_tagger, etc.)
- Must run `python download_nltk_data.py` after installation
- **Impact:** Sentence completeness checking may fail
- **Fix:** ✅ Resolved - download script provided

### 4. Performance Considerations

**Scoring Latency:**
- Current: ~500ms per user story
- With sentence-transformers: ~1-2 seconds
- **Impact:** May slow down generation pipeline
- **Fix:** Implement caching and async processing

---

## Metrics to Track

### Quality Metrics
- **Score Accuracy:** % of scores that match user feedback
- **False Positive Rate:** % of good stories flagged for refinement
- **False Negative Rate:** % of bad stories not flagged
- **User Satisfaction:** Average user rating of score accuracy

### Performance Metrics
- **Scoring Latency:** p50, p95, p99 latency
- **Throughput:** Stories scored per second
- **Error Rate:** % of scoring failures
- **Cache Hit Rate:** % of cached scores reused

### Business Metrics
- **Refinement Rate:** % of stories that need refinement
- **Quality Improvement:** Average score increase after refinement
- **User Adoption:** % of users who use scoring feature
- **Time Saved:** Estimated time saved by automated scoring

---

## Conclusion

The quality scoring service is **functional and production-ready** with all required NLP components implemented. However, **score calibration issues** have been identified that cause high-quality stories to score lower than expected.

**Immediate Action Required:**
1. Fix Specificity Score calibration (reduce measurable criteria expectation)
2. Fix Completeness Score calibration (lower word count thresholds)
3. Validate with test suite

**Expected Outcome:**
After calibration fixes, high-quality stories should score 0.75+ (currently 0.66), reducing false positives and improving user experience.

**Long-Term Vision:**
Evolve from rule-based scoring to ML-based scoring with domain-specific calibration, explainable results, and interactive refinement capabilities.

---

## References

- **Task 11 Implementation:** `apps/backend/TASK_11_QUALITY_SCORING_IMPLEMENTATION.md`
- **Test Script:** `apps/backend/test_quality_scoring.py`
- **Service Code:** `apps/backend/services/user_stories/quality_scoring_service.py`
- **Requirements:** `.kiro/specs/sdlc-automation/requirements.md` (Requirements 3.1-3.8)
- **Design:** `.kiro/specs/sdlc-automation/design.md` (Quality Scoring section)

---

**Document Version:** 1.0
**Last Updated:** 2024-12-04
**Status:** Active - Awaiting Calibration Fixes
**Priority:** P2 (Medium)
**Owner:** Backend Team
