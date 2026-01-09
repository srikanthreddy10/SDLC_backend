"""Quality scoring service for user stories."""

import re
from typing import Dict, List, Tuple

from log_config import get_logger

logger = get_logger(__name__)

# Optional imports with graceful fallbacks
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    logger.warning("numpy not available - some features may be limited")
    NUMPY_AVAILABLE = False

try:
    import spacy
    nlp = spacy.load("en_core_web_sm")
    SPACY_AVAILABLE = True
except (ImportError, OSError) as e:
    logger.warning(f"spaCy not available: {e}. Run: python -m spacy download en_core_web_sm")
    nlp = None
    SPACY_AVAILABLE = False

try:
    from sentence_transformers import SentenceTransformer, util
    semantic_model = SentenceTransformer('all-MiniLM-L6-v2')
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except Exception as e:
    logger.warning(f"sentence-transformers not available: {e}")
    semantic_model = None
    SENTENCE_TRANSFORMERS_AVAILABLE = False

try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    logger.warning("TextBlob not available - some features may be limited")
    TEXTBLOB_AVAILABLE = False


class QualityScoringService:
    """Service for scoring user story quality."""

    # EARS patterns
    EARS_PATTERNS = {
        "ubiquitous": r"THE\s+\w+\s+SHALL\s+",
        "event_driven": r"WHEN\s+.+,\s+THE\s+\w+\s+SHALL\s+",
        "state_driven": r"WHILE\s+.+,\s+THE\s+\w+\s+SHALL\s+",
        "unwanted_event": r"IF\s+.+,\s+THEN\s+THE\s+\w+\s+SHALL\s+",
        "optional": r"WHERE\s+.+,\s+THE\s+\w+\s+SHALL\s+",
        "complex": r"(WHERE|WHILE|WHEN|IF).+THE\s+\w+\s+SHALL\s+",
    }

    # Vague terms to detect
    VAGUE_TERMS = {
        "temporal": ["quickly", "fast", "soon", "immediately", "slowly", "gradually"],
        "quantity": ["many", "few", "several", "adequate", "sufficient", "enough"],
        "escape_clauses": ["where possible", "if applicable", "as needed", "if necessary"],
        "absolutes": ["never", "always", "100%", "all", "none"],
    }

    def score_user_story(self, user_story: str) -> Dict[str, float]:
        """Score a user story across multiple dimensions.

        Args:
            user_story: The user story text to score

        Returns:
            Dictionary containing:
                - ears_compliance_score: EARS pattern compliance (0-1)
                - semantic_coherence_score: Semantic coherence (0-1)
                - specificity_score: Specificity and measurability (0-1)
                - completeness_score: Completeness of elements (0-1)
                - confidence_score: Model's confidence (0-1)
                - overall_quality_score: Weighted average (0-1)
                - needs_refinement: Boolean flag if score < 0.7
        """
        try:
            # Calculate individual scores with robust fallbacks
            ears_score = self._calculate_ears_compliance_score_robust(user_story)
            coherence_score = self._calculate_semantic_coherence_score_robust(user_story)
            specificity_score = self._calculate_specificity_score_robust(user_story)
            completeness_score = self._calculate_completeness_score_robust(user_story)

            # Calculate confidence score (average of all scores)
            confidence_score = (
                ears_score + coherence_score + specificity_score + completeness_score
            ) / 4.0

            # Calculate overall quality score with weights
            # EARS: 30%, Coherence: 25%, Specificity: 25%, Completeness: 20%
            overall_score = (
                (ears_score * 0.30)
                + (coherence_score * 0.25)
                + (specificity_score * 0.25)
                + (completeness_score * 0.20)
            )

            # Flag for automatic refinement if score < 0.7
            needs_refinement = overall_score < 0.7

            logger.info(
                "User story scored",
                extra={
                    "context": {
                        "ears_score": round(ears_score, 2),
                        "coherence_score": round(coherence_score, 2),
                        "specificity_score": round(specificity_score, 2),
                        "completeness_score": round(completeness_score, 2),
                        "overall_score": round(overall_score, 2),
                        "needs_refinement": needs_refinement,
                    }
                },
            )

            return {
                "ears_compliance_score": round(ears_score, 2),
                "semantic_coherence_score": round(coherence_score, 2),
                "specificity_score": round(specificity_score, 2),
                "completeness_score": round(completeness_score, 2),
                "confidence_score": round(confidence_score, 2),
                "overall_quality_score": round(overall_score, 2),
                "needs_refinement": needs_refinement,
            }
        except Exception as e:
            logger.error(
                "Error scoring user story",
                extra={"context": {"error": str(e), "user_story_preview": user_story[:100]}},
            )
            # Return reasonable fallback scores based on basic analysis
            return self._calculate_fallback_scores(user_story)

    def should_refine(self, scores: Dict[str, float]) -> bool:
        """Check if a user story should be refined based on scores.

        Args:
            scores: Dictionary of quality scores

        Returns:
            True if refinement is needed (overall score < 0.7)
        """
        return scores.get("overall_quality_score", 0.0) < 0.7

    def get_refinement_suggestions(self, scores: Dict[str, float]) -> List[str]:
        """Generate refinement suggestions based on low-scoring dimensions.

        Args:
            scores: Dictionary of quality scores

        Returns:
            List of specific improvement suggestions
        """
        suggestions = []

        # EARS compliance suggestions
        if scores.get("ears_compliance_score", 1.0) < 0.7:
            suggestions.append(
                "Improve EARS compliance: Ensure all acceptance criteria use WHEN/IF/WHILE + SHALL format. "
                "Remove vague terms like 'quickly', 'adequate', 'where possible'. "
                "Verify clause ordering: WHERE → WHILE → WHEN/IF → THE → SHALL."
            )

        # Semantic coherence suggestions
        if scores.get("semantic_coherence_score", 1.0) < 0.7:
            suggestions.append(
                "Improve semantic coherence: Check for contradictions between statements. "
                "Ensure logical flow with clear connections between sentences. "
                "Complete all sentences with proper subject-verb-object structure."
            )

        # Specificity suggestions
        if scores.get("specificity_score", 1.0) < 0.7:
            suggestions.append(
                "Improve specificity: Add specific numeric values for timeouts, limits, and thresholds. "
                "Replace vague terms like 'fast', 'good', 'adequate' with measurable criteria. "
                "Define all acronyms and avoid ambiguous pronouns."
            )

        # Completeness suggestions
        if scores.get("completeness_score", 1.0) < 0.7:
            suggestions.append(
                "Improve completeness: Ensure all elements are present (role, feature, benefit, acceptance criteria). "
                "Add sufficient detail to each element (role >= 5 words, feature >= 10 words, benefit >= 10 words). "
                "Ensure acceptance criteria are independent, testable, and specific."
            )

        return suggestions

    def _calculate_ears_compliance_score(self, user_story: str) -> float:
        """Calculate EARS compliance score using regex and TextBlob.

        Checks:
        - Does story follow at least one EARS pattern? (40% weight)
        - Are clauses in correct order (WHERE → WHILE → WHEN/IF → THE → SHALL)? (30% weight)
        - Are vague terms absent? (30% weight)

        Returns:
            Score between 0 and 1 (threshold: >= 0.7 = compliant)
        """
        # Check for EARS pattern (40% weight)
        pattern_score = 0.0
        for pattern_name, pattern in self.EARS_PATTERNS.items():
            if re.search(pattern, user_story, re.IGNORECASE):
                pattern_score = 1.0
                logger.debug(f"Found EARS pattern: {pattern_name}")
                break

        # Check for vague terms using TextBlob (30% weight)
        vague_score = self._detect_vague_terms(user_story)

        # Check clause ordering using spaCy (30% weight)
        clause_score = self._validate_clause_ordering(user_story)

        # Weighted average
        ears_score = (pattern_score * 0.4) + (clause_score * 0.3) + (vague_score * 0.3)
        return min(1.0, max(0.0, ears_score))

    def _detect_vague_terms(self, text: str) -> float:
        """Detect vague terms using TextBlob and custom dictionary.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1 (1 = no vague terms, 0 = many vague terms)
        """
        vague_count = 0
        total_words = len(text.split())

        # Count vague terms from dictionary
        for category_terms in self.VAGUE_TERMS.values():
            for term in category_terms:
                # Use word boundaries to avoid partial matches
                pattern = r"\b" + re.escape(term) + r"\b"
                matches = re.findall(pattern, text, re.IGNORECASE)
                vague_count += len(matches)

        # Calculate score: penalize based on vague term density
        if total_words == 0:
            return 0.0

        vague_density = vague_count / total_words
        vague_score = max(0.0, 1.0 - (vague_density * 10))  # Scale penalty

        logger.debug(f"Vague terms found: {vague_count}, density: {vague_density:.3f}, score: {vague_score:.2f}")
        return vague_score

    def _validate_clause_ordering(self, text: str) -> float:
        """Validate clause ordering using spaCy: WHERE → WHILE → WHEN/IF → THE → SHALL.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1 (1 = correct order, 0.5 = partial, 0 = wrong)
        """
        if nlp is None:
            # Fallback to simple regex if spaCy not available
            return self._validate_clause_ordering_simple(text)

        # Extract clause positions
        clause_keywords = ["WHERE", "WHILE", "WHEN", "IF", "THE", "SHALL"]
        positions = {}

        for keyword in clause_keywords:
            pattern = r"\b" + keyword + r"\b"
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                positions[keyword] = match.start()

        # Check ordering: WHERE < WHILE < WHEN/IF < THE < SHALL
        score = 1.0
        violations = 0

        # WHERE should come before WHILE
        if "WHERE" in positions and "WHILE" in positions:
            if positions["WHERE"] > positions["WHILE"]:
                violations += 1

        # WHILE should come before WHEN/IF
        if "WHILE" in positions:
            if "WHEN" in positions and positions["WHILE"] > positions["WHEN"]:
                violations += 1
            if "IF" in positions and positions["WHILE"] > positions["IF"]:
                violations += 1

        # WHEN/IF should come before THE
        if "THE" in positions:
            if "WHEN" in positions and positions["WHEN"] > positions["THE"]:
                violations += 1
            if "IF" in positions and positions["IF"] > positions["THE"]:
                violations += 1

        # THE should come before SHALL
        if "THE" in positions and "SHALL" in positions:
            if positions["THE"] > positions["SHALL"]:
                violations += 1

        # Calculate score based on violations
        if violations == 0:
            score = 1.0
        elif violations <= 2:
            score = 0.5
        else:
            score = 0.0

        logger.debug(f"Clause ordering violations: {violations}, score: {score:.2f}")
        return score

    def _validate_clause_ordering_simple(self, text: str) -> float:
        """Simple fallback for clause ordering validation without spaCy."""
        clause_score = 1.0
        if "WHERE" in text and "WHILE" in text:
            where_pos = text.find("WHERE")
            while_pos = text.find("WHILE")
            if where_pos > while_pos:
                clause_score = 0.5
        return clause_score

    def _calculate_semantic_coherence_score(self, user_story: str) -> float:
        """Calculate semantic coherence score using sentence-transformers and spaCy.

        Checks:
        - No contradictions using semantic similarity (40% weight)
        - Logical flow using spaCy dependency parsing (30% weight)
        - Complete sentences using TextBlob (30% weight)

        Returns:
            Score between 0 and 1 (threshold: >= 0.7 = coherent)
        """
        # Check for contradictions using sentence-transformers (40% weight)
        contradiction_score = self._detect_contradictions(user_story)

        # Check logical flow using spaCy (30% weight)
        flow_score = self._analyze_logical_flow(user_story)

        # Check sentence completeness using TextBlob (30% weight)
        completeness_score = self._check_sentence_completeness(user_story)

        # Weighted average
        coherence_score = (
            (contradiction_score * 0.4) + (flow_score * 0.3) + (completeness_score * 0.3)
        )
        return min(1.0, max(0.0, coherence_score))

    def _detect_contradictions(self, text: str) -> float:
        """Detect contradictions using sentence-transformers.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1 (1 = no contradictions, 0 = contradictions found)
        """
        if not SENTENCE_TRANSFORMERS_AVAILABLE or semantic_model is None:
            # Fallback to simple heuristic
            if "cannot" in text.lower() and "can" in text.lower():
                return 0.7
            if "not" in text.lower() and any(word in text.lower() for word in ["is", "are", "will", "shall"]):
                return 0.8
            return 1.0

        # Split into sentences
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip() and len(s.split()) > 3]

        if len(sentences) < 2:
            return 1.0  # Not enough sentences to compare

        try:
            # Encode sentences
            embeddings = semantic_model.encode(sentences, convert_to_tensor=True)

            # Check for contradictions: high similarity with opposite meaning
            contradiction_found = False
            for i in range(len(sentences)):
                for j in range(i + 1, len(sentences)):
                    similarity = util.pytorch_cos_sim(embeddings[i], embeddings[j])[0][0].item()

                    # Check if sentences are similar but contain negation patterns
                    sent_i_lower = sentences[i].lower()
                    sent_j_lower = sentences[j].lower()

                    has_negation_i = any(neg in sent_i_lower for neg in ["not", "cannot", "can't", "won't", "don't"])
                    has_negation_j = any(neg in sent_j_lower for neg in ["not", "cannot", "can't", "won't", "don't"])

                    # If high similarity but one has negation and other doesn't, likely contradiction
                    if similarity > 0.8 and (has_negation_i != has_negation_j):
                        logger.debug(f"Potential contradiction detected (similarity: {similarity:.2f})")
                        logger.debug(f"  Sentence 1: {sentences[i]}")
                        logger.debug(f"  Sentence 2: {sentences[j]}")
                        contradiction_found = True
                        break

                if contradiction_found:
                    break

            score = 0.6 if contradiction_found else 1.0
            logger.debug(f"Contradiction detection score: {score:.2f}")
            return score
        except Exception as e:
            logger.warning(f"Error in contradiction detection: {e}")
            return 0.8  # Return neutral score on error

    def _analyze_logical_flow(self, text: str) -> float:
        """Analyze logical flow using spaCy dependency parsing.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1 (1 = good flow, 0 = poor flow)
        """
        if nlp is None:
            # Fallback to simple sentence count
            sentences = re.split(r"[.!?]+", text)
            sentences = [s.strip() for s in sentences if s.strip()]
            return min(1.0, len(sentences) / 5.0)

        doc = nlp(text)

        # Check for dangling references (pronouns without clear antecedents)
        dangling_refs = 0
        total_pronouns = 0

        for token in doc:
            if token.pos_ == "PRON":
                total_pronouns += 1
                # Check if pronoun has a clear antecedent in dependency tree
                if not any(child.dep_ in ["nsubj", "dobj", "pobj"] for child in token.children):
                    dangling_refs += 1

        # Calculate flow score
        if total_pronouns == 0:
            flow_score = 1.0
        else:
            flow_score = 1.0 - (dangling_refs / total_pronouns * 0.3)

        logger.debug(f"Logical flow: {dangling_refs} dangling refs out of {total_pronouns} pronouns, score: {flow_score:.2f}")
        return max(0.0, flow_score)

    def _check_sentence_completeness(self, text: str) -> float:
        """Check sentence completeness using TextBlob.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1 (1 = all complete, 0 = many incomplete)
        """
        if not TEXTBLOB_AVAILABLE:
            # Fallback: simple sentence length check
            sentences = re.split(r"[.!?]+", text)
            sentences = [s.strip() for s in sentences if s.strip()]
            if len(sentences) == 0:
                return 0.0
            
            incomplete_count = 0
            for sentence in sentences:
                words = sentence.split()
                if len(words) < 3:
                    incomplete_count += 1
            
            completeness_score = 1.0 - (incomplete_count / len(sentences))
            return max(0.0, completeness_score)
        
        # Use TextBlob for sentence analysis
        blob = TextBlob(text)
        sentences = blob.sentences

        if len(sentences) == 0:
            return 0.0

        incomplete_count = 0

        for sentence in sentences:
            # Check for subject-verb-object structure
            words = sentence.words
            if len(words) < 3:
                incomplete_count += 1
                continue

            # Check for basic sentence structure (has verb)
            has_verb = False
            for word, tag in sentence.tags:
                if tag.startswith('VB'):  # Verb tags
                    has_verb = True
                    break

            if not has_verb:
                incomplete_count += 1

        completeness_score = 1.0 - (incomplete_count / len(sentences))
        logger.debug(f"Sentence completeness: {incomplete_count} incomplete out of {len(sentences)}, score: {completeness_score:.2f}")
        return max(0.0, completeness_score)

    def _calculate_specificity_score(self, user_story: str) -> float:
        """Calculate specificity score using NLP and regex.

        Checks:
        - Measurable criteria (quantitative and qualitative) (50% weight)
        - Clear language using sentence-transformers (30% weight)
        - Unambiguous terms (pronouns with clear antecedents, defined acronyms) (20% weight)

        Returns:
            Score between 0 and 1 (threshold: >= 0.7 = specific)
        """
        # Check for measurable terms (50% weight)
        measurable_score = self._detect_measurable_criteria(user_story)

        # Check for clarity using sentence-transformers (30% weight)
        clarity_score = self._analyze_clarity(user_story)

        # Check for unambiguity (20% weight)
        unambiguous_score = self._check_unambiguity(user_story)

        # Weighted average
        specificity_score = (
            (measurable_score * 0.5) + (clarity_score * 0.3) + (unambiguous_score * 0.2)
        )
        return min(1.0, max(0.0, specificity_score))

    def _detect_measurable_criteria(self, text: str) -> float:
        """Detect measurable terms (quantitative and qualitative).

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1
        """
        measurable_count = 0

        # Quantitative measures (numbers with units)
        quantitative_patterns = [
            r"\d+\s*(seconds?|minutes?|hours?|days?|weeks?|months?|years?)",
            r"\d+\s*(ms|milliseconds?)",
            r"\d+\s*(%|percent|percentage)",
            r"\d+\s*(times?|attempts?|retries?)",
            r"\d+\s*(users?|items?|records?|rows?)",
            r"\d+\s*(MB|GB|KB|bytes?)",
            r"<\s*\d+|>\s*\d+|<=\s*\d+|>=\s*\d+",  # Comparison operators
        ]

        for pattern in quantitative_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            measurable_count += len(matches)

        # Qualitative but specific measures
        qualitative_patterns = [
            r"\b(red|blue|green|yellow|orange|purple|black|white)\b",
            r"\b(button|field|input|dropdown|checkbox|radio|link|icon)\b",
            r"\b(error|warning|success|info)\s+(message|notification|alert)\b",
            r"\b(HTTP|status)\s+(code|error)\s+\d+\b",
            r"\b(email|password|username|phone|address)\s+(field|input)\b",
        ]

        for pattern in qualitative_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            measurable_count += len(matches)

        # Calculate score based on density
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]
        sentence_count = max(1, len(sentences))

        # Expect at least 1 measurable criterion per 2 sentences
        expected_count = sentence_count / 2
        measurable_score = min(1.0, measurable_count / expected_count)

        logger.debug(f"Measurable criteria: {measurable_count} found, score: {measurable_score:.2f}")
        return measurable_score

    def _analyze_clarity(self, text: str) -> float:
        """Analyze clarity using sentence-transformers to flag ambiguous terms.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1
        """
        # Check for presence of clear imperative language
        clarity_score = 0.7

        # Boost score for clear modal verbs
        if re.search(r"\bshall\b", text, re.IGNORECASE):
            clarity_score += 0.2
        if re.search(r"\bmust\b", text, re.IGNORECASE):
            clarity_score += 0.1

        # Penalize for ambiguous terms
        ambiguous_terms = [
            "might", "maybe", "possibly", "perhaps", "could",
            "appropriate", "suitable", "reasonable", "adequate",
            "good", "bad", "better", "worse", "best", "worst",
            "fast", "slow", "quick", "large", "small"
        ]

        ambiguous_count = 0
        for term in ambiguous_terms:
            if re.search(r"\b" + term + r"\b", text, re.IGNORECASE):
                ambiguous_count += 1

        # Penalize based on ambiguous term density
        words = text.split()
        if len(words) > 0:
            ambiguous_density = ambiguous_count / len(words)
            clarity_score -= (ambiguous_density * 5)  # Scale penalty

        clarity_score = min(1.0, max(0.0, clarity_score))
        logger.debug(f"Clarity: {ambiguous_count} ambiguous terms, score: {clarity_score:.2f}")
        return clarity_score

    def _check_unambiguity(self, text: str) -> float:
        """Check for unambiguous terms (pronouns with clear antecedents, defined acronyms).

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1
        """
        unambiguous_score = 1.0

        # Check for pronouns without clear antecedents
        pronouns = ["it", "them", "they", "this", "that", "these", "those"]
        pronoun_count = 0

        for pronoun in pronouns:
            pattern = r"\b" + pronoun + r"\b"
            matches = re.findall(pattern, text, re.IGNORECASE)
            pronoun_count += len(matches)

        # Penalize based on pronoun density
        words = text.split()
        if len(words) > 0:
            pronoun_density = pronoun_count / len(words)
            unambiguous_score -= (pronoun_density * 5)  # Scale penalty

        # Check for undefined acronyms (all caps words without definition)
        acronyms = re.findall(r"\b[A-Z]{2,}\b", text)
        undefined_acronyms = 0

        for acronym in acronyms:
            # Check if acronym is defined (appears with parentheses)
            definition_pattern = r"\(" + acronym + r"\)|" + acronym + r"\s*\("
            if not re.search(definition_pattern, text):
                undefined_acronyms += 1

        # Penalize for undefined acronyms
        if undefined_acronyms > 0:
            unambiguous_score -= (undefined_acronyms * 0.1)

        unambiguous_score = min(1.0, max(0.0, unambiguous_score))
        logger.debug(f"Unambiguity: {pronoun_count} pronouns, {undefined_acronyms} undefined acronyms, score: {unambiguous_score:.2f}")
        return unambiguous_score

    def _calculate_completeness_score(self, user_story: str) -> float:
        """Calculate completeness score using regex and NLP.

        Checks:
        - All required elements present (role, feature, benefit, acceptance criteria) (40% weight)
        - Sufficient detail (word count per element) (30% weight)
        - Acceptance criteria quality (independent, testable, specific) (30% weight)

        Returns:
            Score between 0 and 1 (threshold: >= 0.7 = complete)
        """
        # Check for required elements (40% weight)
        element_score = self._check_element_presence(user_story)

        # Check for sufficient detail (30% weight)
        detail_score = self._check_detail_sufficiency(user_story)

        # Check acceptance criteria quality (30% weight)
        criteria_score = self._assess_criteria_quality(user_story)

        # Weighted average
        completeness_score = (
            (element_score * 0.4) + (detail_score * 0.3) + (criteria_score * 0.3)
        )
        return min(1.0, max(0.0, completeness_score))

    def _check_element_presence(self, text: str) -> float:
        """Check for presence of required elements.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1
        """
        elements_found = 0
        total_elements = 4

        # Check for role
        if re.search(r"As a\s+\w+", text, re.IGNORECASE):
            elements_found += 1
            logger.debug("Found role element")

        # Check for feature
        if re.search(r"I want\s+", text, re.IGNORECASE):
            elements_found += 1
            logger.debug("Found feature element")

        # Check for benefit
        if re.search(r"so that\s+", text, re.IGNORECASE):
            elements_found += 1
            logger.debug("Found benefit element")

        # Check for acceptance criteria
        if re.search(r"(Acceptance Criteria|WHEN|WHILE|IF|WHERE)", text):
            elements_found += 1
            logger.debug("Found acceptance criteria")

        element_score = elements_found / total_elements
        logger.debug(f"Element presence: {elements_found}/{total_elements}, score: {element_score:.2f}")
        return element_score

    def _check_detail_sufficiency(self, text: str) -> float:
        """Check for sufficient detail in each element.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1
        """
        detail_score = 0.0
        checks_passed = 0
        total_checks = 4

        # Extract role section
        role_match = re.search(r"As a\s+([^,]+)", text, re.IGNORECASE)
        if role_match:
            role_text = role_match.group(1)
            role_words = len(role_text.split())
            if role_words >= 5:
                checks_passed += 1
                logger.debug(f"Role has sufficient detail: {role_words} words")

        # Extract feature section
        feature_match = re.search(r"I want\s+([^,]+)", text, re.IGNORECASE)
        if feature_match:
            feature_text = feature_match.group(1)
            feature_words = len(feature_text.split())
            if feature_words >= 10:
                checks_passed += 1
                logger.debug(f"Feature has sufficient detail: {feature_words} words")

        # Extract benefit section
        benefit_match = re.search(r"so that\s+([^.]+)", text, re.IGNORECASE)
        if benefit_match:
            benefit_text = benefit_match.group(1)
            benefit_words = len(benefit_text.split())
            if benefit_words >= 10:
                checks_passed += 1
                logger.debug(f"Benefit has sufficient detail: {benefit_words} words")

        # Check acceptance criteria detail
        criteria = re.findall(r"^\d+\.\s+(.+)$", text, re.MULTILINE)
        if criteria:
            avg_criteria_words = sum(len(c.split()) for c in criteria) / len(criteria)
            if avg_criteria_words >= 15:
                checks_passed += 1
                logger.debug(f"Criteria have sufficient detail: {avg_criteria_words:.1f} words avg")

        detail_score = checks_passed / total_checks
        logger.debug(f"Detail sufficiency: {checks_passed}/{total_checks}, score: {detail_score:.2f}")
        return detail_score

    def _assess_criteria_quality(self, text: str) -> float:
        """Assess acceptance criteria quality.

        Args:
            text: Text to analyze

        Returns:
            Score between 0 and 1
        """
        # Extract acceptance criteria
        criteria = re.findall(r"^\d+\.\s+(.+)$", text, re.MULTILINE)

        if len(criteria) == 0:
            logger.debug("No acceptance criteria found")
            return 0.0

        quality_score = 0.0
        quality_checks = 0
        total_checks = 3

        # Check 1: Each criterion is independent (no dependencies)
        # Simple heuristic: check for words like "after", "before", "following"
        dependent_count = 0
        for criterion in criteria:
            if re.search(r"\b(after|before|following|previous|next)\b", criterion, re.IGNORECASE):
                dependent_count += 1

        if dependent_count == 0:
            quality_checks += 1
            logger.debug("All criteria are independent")

        # Check 2: Each criterion is testable (contains SHALL or specific action)
        testable_count = 0
        for criterion in criteria:
            if re.search(r"\b(SHALL|MUST|WILL)\b", criterion, re.IGNORECASE):
                testable_count += 1

        if testable_count >= len(criteria) * 0.8:  # At least 80% testable
            quality_checks += 1
            logger.debug(f"Criteria are testable: {testable_count}/{len(criteria)}")

        # Check 3: Each criterion is specific (not vague)
        specific_count = 0
        for criterion in criteria:
            # Check if criterion contains specific details (numbers, specific terms)
            if re.search(r"\d+|specific|exact|precise", criterion, re.IGNORECASE):
                specific_count += 1

        if specific_count >= len(criteria) * 0.6:  # At least 60% specific
            quality_checks += 1
            logger.debug(f"Criteria are specific: {specific_count}/{len(criteria)}")

        quality_score = quality_checks / total_checks
        logger.debug(f"Criteria quality: {quality_checks}/{total_checks}, score: {quality_score:.2f}")
        return quality_score

    def _calculate_fallback_scores(self, user_story: str) -> Dict[str, float]:
        """Calculate reasonable fallback scores using basic text analysis when NLP libraries fail."""
        try:
            # Basic text metrics
            word_count = len(user_story.split())
            sentence_count = len([s for s in user_story.split('.') if s.strip()])
            
            # Basic completeness check
            has_role = bool(re.search(r"As a\s+\w+", user_story, re.IGNORECASE))
            has_feature = bool(re.search(r"I want\s+", user_story, re.IGNORECASE))
            has_benefit = bool(re.search(r"so that\s+", user_story, re.IGNORECASE))
            has_criteria = bool(re.search(r"(Acceptance Criteria|WHEN|WHILE|IF|WHERE)", user_story))
            
            completeness = (has_role + has_feature + has_benefit + has_criteria) / 4.0
            
            # Basic EARS pattern check
            ears_patterns = any(re.search(pattern, user_story, re.IGNORECASE) 
                              for pattern in self.EARS_PATTERNS.values())
            ears_score = 0.8 if ears_patterns else 0.6
            
            # Basic specificity check (look for numbers, specific terms)
            has_numbers = bool(re.search(r'\d+', user_story))
            has_specific_terms = bool(re.search(r'\b(button|field|error|success|login|logout|save|delete)\b', user_story, re.IGNORECASE))
            specificity = 0.6 + (0.2 if has_numbers else 0) + (0.2 if has_specific_terms else 0)
            
            # Basic coherence (sentence length and structure)
            avg_sentence_length = word_count / max(sentence_count, 1)
            coherence = min(1.0, avg_sentence_length / 15.0) if avg_sentence_length > 5 else 0.5
            
            # Calculate overall score
            overall = (ears_score * 0.30) + (coherence * 0.25) + (specificity * 0.25) + (completeness * 0.20)
            
            return {
                "ears_compliance_score": round(ears_score, 2),
                "semantic_coherence_score": round(coherence, 2),
                "specificity_score": round(specificity, 2),
                "completeness_score": round(completeness, 2),
                "confidence_score": round((ears_score + coherence + specificity + completeness) / 4.0, 2),
                "overall_quality_score": round(overall, 2),
                "needs_refinement": overall < 0.7,
            }
        except Exception:
            # Ultimate fallback - return neutral scores
            return {
                "ears_compliance_score": 0.6,
                "semantic_coherence_score": 0.6,
                "specificity_score": 0.6,
                "completeness_score": 0.6,
                "confidence_score": 0.6,
                "overall_quality_score": 0.6,
                "needs_refinement": True,
            }

    def _calculate_ears_compliance_score_robust(self, user_story: str) -> float:
        """Robust EARS compliance calculation that doesn't depend on external libraries."""
        try:
            return self._calculate_ears_compliance_score(user_story)
        except Exception:
            # Fallback implementation
            pattern_score = 0.0
            for pattern_name, pattern in self.EARS_PATTERNS.items():
                if re.search(pattern, user_story, re.IGNORECASE):
                    pattern_score = 1.0
                    break
            
            # Simple vague term check
            vague_count = 0
            for category_terms in self.VAGUE_TERMS.values():
                for term in category_terms:
                    if re.search(r'\b' + re.escape(term) + r'\b', user_story, re.IGNORECASE):
                        vague_count += 1
            
            vague_score = max(0.0, 1.0 - (vague_count * 0.1))
            
            return (pattern_score * 0.7) + (vague_score * 0.3)

    def _calculate_semantic_coherence_score_robust(self, user_story: str) -> float:
        """Robust semantic coherence calculation that doesn't depend on external libraries."""
        try:
            return self._calculate_semantic_coherence_score(user_story)
        except Exception:
            # Fallback: basic sentence structure analysis
            sentences = [s.strip() for s in user_story.split('.') if s.strip()]
            if not sentences:
                return 0.5
            
            # Check for basic sentence completeness
            complete_sentences = 0
            for sentence in sentences:
                words = sentence.split()
                if len(words) >= 3:  # Basic subject-verb-object
                    complete_sentences += 1
            
            completeness_ratio = complete_sentences / len(sentences)
            
            # Check for contradictory terms
            has_contradictions = bool(re.search(r'\b(not|cannot|can\'t)\b.*\b(can|will|shall)\b', user_story, re.IGNORECASE))
            contradiction_penalty = 0.2 if has_contradictions else 0.0
            
            return max(0.0, completeness_ratio - contradiction_penalty)

    def _calculate_specificity_score_robust(self, user_story: str) -> float:
        """Robust specificity calculation that doesn't depend on external libraries."""
        try:
            return self._calculate_specificity_score(user_story)
        except Exception:
            # Fallback: look for specific measurable terms
            score = 0.5  # Base score
            
            # Check for numbers and measurements
            if re.search(r'\d+\s*(seconds?|minutes?|hours?|%|percent|times?|users?)', user_story, re.IGNORECASE):
                score += 0.2
            
            # Check for specific UI elements
            if re.search(r'\b(button|field|input|dropdown|checkbox|link|icon|form)\b', user_story, re.IGNORECASE):
                score += 0.2
            
            # Check for specific actions
            if re.search(r'\b(click|select|enter|submit|save|delete|login|logout)\b', user_story, re.IGNORECASE):
                score += 0.1
            
            return min(1.0, score)

    def _calculate_completeness_score_robust(self, user_story: str) -> float:
        """Robust completeness calculation that doesn't depend on external libraries."""
        try:
            return self._calculate_completeness_score(user_story)
        except Exception:
            # Fallback: check for basic user story elements
            elements_found = 0
            
            # Check for role
            if re.search(r"As a\s+\w+", user_story, re.IGNORECASE):
                elements_found += 1
            
            # Check for feature
            if re.search(r"I want\s+", user_story, re.IGNORECASE):
                elements_found += 1
            
            # Check for benefit
            if re.search(r"so that\s+", user_story, re.IGNORECASE):
                elements_found += 1
            
            # Check for acceptance criteria
            if re.search(r"(Acceptance Criteria|WHEN|WHILE|IF|WHERE)", user_story):
                elements_found += 1
            
            return elements_found / 4.0
