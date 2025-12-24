"""
LangChain OutputParser for artifact validation.

This module implements:
- OutputParser for Markdown artifacts (syntax validation)
- OutputParser for PlantUML artifacts (diagram validity)
- OutputParser for code artifacts (syntax validation)
- Semantic coherence validation (no incomplete sentences, truncated blocks)
"""

import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.output_parsers import BaseOutputParser
from langchain_core.exceptions import OutputParserException

logger = logging.getLogger(__name__)


class ArtifactValidationError(OutputParserException):
    """Exception raised when artifact validation fails."""

    def __init__(
        self,
        message: str,
        artifact_type: str,
        validation_errors: List[str],
        details: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize artifact validation error.

        Args:
            message: Error message
            artifact_type: Type of artifact (markdown, plantuml, code)
            validation_errors: List of validation error messages
            details: Additional error details
        """
        self.artifact_type = artifact_type
        self.validation_errors = validation_errors
        self.details = details or {}
        super().__init__(message)


class BaseArtifactParser(BaseOutputParser, ABC):
    """
    Base class for artifact parsers.

    Provides common validation logic for all artifact types.
    """

    @abstractmethod
    def parse(self, text: str) -> str:
        """
        Parse and validate artifact.

        Args:
            text: Raw artifact text from LLM

        Returns:
            Validated artifact text

        Raises:
            ArtifactValidationError: If validation fails
        """
        pass

    def _validate_semantic_coherence(self, text: str) -> Tuple[bool, List[str]]:
        """
        Validate semantic coherence of artifact.

        Checks for:
        - Incomplete sentences (ending with incomplete markers)
        - Truncated code blocks
        - Truncated lists
        - Incomplete sections

        Args:
            text: Artifact text to validate

        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors: List[str] = []

        # Strip trailing whitespace for checking
        stripped_text = text.rstrip()

        # Check for incomplete sentences
        incomplete_patterns = [
            (r"\.\.\.+$", "Artifact ends with ellipsis (incomplete)"),
            (r"\[.*\.\.\.\]$", "Artifact ends with bracketed ellipsis"),
        ]

        for pattern, error_msg in incomplete_patterns:
            if re.search(pattern, stripped_text, re.MULTILINE):
                errors.append(error_msg)

        # Check for unclosed code blocks
        code_block_count = len(re.findall(r"```", text))
        if code_block_count % 2 != 0:
            errors.append("Unclosed code block (odd number of ``` markers)")

        # Check for unclosed lists
        lines = text.split("\n")
        for i, line in enumerate(lines):
            # Check for incomplete list items
            if re.match(r"^\s*[-*+]\s+$", line):
                errors.append(f"Incomplete list item at line {i + 1}")

        # Check for incomplete sections (section header without content)
        section_pattern = r"^#+\s+.*$"
        for i, line in enumerate(lines):
            if re.match(section_pattern, line):
                # Check if next line exists and is not empty
                if i + 1 >= len(lines) or not lines[i + 1].strip():
                    if i + 1 >= len(lines):
                        errors.append(f"Section header at line {i + 1} with no content")

        # Check for truncated JSON/YAML blocks
        if "{" in text and text.count("{") != text.count("}"):
            errors.append("Unbalanced braces (possible truncated JSON)")

        if "[" in text and text.count("[") != text.count("]"):
            errors.append("Unbalanced brackets (possible truncated array)")

        return len(errors) == 0, errors

    def _get_artifact_type(self) -> str:
        """
        Get the artifact type for this parser.

        Returns:
            Artifact type string
        """
        class_name = self.__class__.__name__
        if "Markdown" in class_name:
            return "markdown"
        elif "PlantUML" in class_name:
            return "plantuml"
        elif "Code" in class_name:
            return "code"
        return "unknown"


class MarkdownArtifactParser(BaseArtifactParser):
    """
    OutputParser for Markdown artifacts.

    Validates:
    - Markdown syntax (headers, lists, code blocks, links)
    - Semantic coherence (no incomplete sentences, truncated blocks)
    """

    def parse(self, text: str) -> str:
        """
        Parse and validate Markdown artifact.

        Args:
            text: Raw Markdown text from LLM

        Returns:
            Validated Markdown text

        Raises:
            ArtifactValidationError: If validation fails
        """
        if not text or not text.strip():
            raise ArtifactValidationError(
                message="Markdown artifact is empty",
                artifact_type="markdown",
                validation_errors=["Empty artifact"],
            )

        errors: List[str] = []

        # Validate Markdown syntax
        syntax_valid, syntax_errors = self._validate_markdown_syntax(text)
        errors.extend(syntax_errors)

        # Validate semantic coherence
        coherence_valid, coherence_errors = self._validate_semantic_coherence(text)
        errors.extend(coherence_errors)

        if errors:
            logger.error(
                "Markdown artifact validation failed",
                extra={
                    "artifact_type": "markdown",
                    "error_count": len(errors),
                    "errors": errors,
                },
            )
            raise ArtifactValidationError(
                message=f"Markdown validation failed with {len(errors)} error(s)",
                artifact_type="markdown",
                validation_errors=errors,
                details={"text_length": len(text), "line_count": len(text.split("\n"))},
            )

        logger.info(
            "Markdown artifact validation passed",
            extra={
                "artifact_type": "markdown",
                "text_length": len(text),
                "line_count": len(text.split("\n")),
            },
        )

        return text

    def _validate_markdown_syntax(self, text: str) -> Tuple[bool, List[str]]:
        """
        Validate Markdown syntax.

        Args:
            text: Markdown text to validate

        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors: List[str] = []

        # Check for valid headers
        header_pattern = r"^#+\s+"
        lines = text.split("\n")
        in_code_block = False
        
        for i, line in enumerate(lines):
            # Track code blocks
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                continue
            
            # Skip validation inside code blocks
            if in_code_block:
                continue
            
            # Check for valid headers
            if line.startswith("#"):
                if not re.match(header_pattern, line):
                    errors.append(f"Invalid header format at line {i + 1}: {line[:50]}")

            # Check for balanced emphasis markers (outside code blocks)
            if line.count("*") % 2 != 0:
                errors.append(f"Unbalanced asterisks at line {i + 1}")
            if line.count("_") % 2 != 0:
                errors.append(f"Unbalanced underscores at line {i + 1}")

            # Check for unclosed inline code (outside code blocks)
            backtick_count = line.count("`")
            if backtick_count % 2 != 0:
                errors.append(f"Unbalanced backticks at line {i + 1}")

        # Check for valid links
        link_pattern = r"\[([^\]]*)\]\(([^)]*)\)"
        for i, line in enumerate(lines):
            # Find all links
            links = re.findall(link_pattern, line)
            for link_text, link_url in links:
                if not link_text.strip() or not link_url.strip():
                    errors.append(f"Invalid link format at line {i + 1}")

        return len(errors) == 0, errors


class PlantUMLArtifactParser(BaseArtifactParser):
    """
    OutputParser for PlantUML artifacts.

    Validates:
    - PlantUML diagram syntax
    - Semantic coherence (no incomplete diagrams)
    """

    def parse(self, text: str) -> str:
        """
        Parse and validate PlantUML artifact.

        Args:
            text: Raw PlantUML text from LLM

        Returns:
            Validated PlantUML text

        Raises:
            ArtifactValidationError: If validation fails
        """
        if not text or not text.strip():
            raise ArtifactValidationError(
                message="PlantUML artifact is empty",
                artifact_type="plantuml",
                validation_errors=["Empty artifact"],
            )

        errors: List[str] = []

        # Extract PlantUML code from markdown code block if present
        plantuml_text = self._extract_plantuml_code(text)

        # Validate PlantUML syntax
        syntax_valid, syntax_errors = self._validate_plantuml_syntax(plantuml_text)
        errors.extend(syntax_errors)

        # Validate semantic coherence
        coherence_valid, coherence_errors = self._validate_semantic_coherence(plantuml_text)
        errors.extend(coherence_errors)

        if errors:
            logger.error(
                "PlantUML artifact validation failed",
                extra={
                    "artifact_type": "plantuml",
                    "error_count": len(errors),
                    "errors": errors,
                },
            )
            raise ArtifactValidationError(
                message=f"PlantUML validation failed with {len(errors)} error(s)",
                artifact_type="plantuml",
                validation_errors=errors,
                details={"text_length": len(plantuml_text), "line_count": len(plantuml_text.split("\n"))},
            )

        logger.info(
            "PlantUML artifact validation passed",
            extra={
                "artifact_type": "plantuml",
                "text_length": len(plantuml_text),
                "line_count": len(plantuml_text.split("\n")),
            },
        )

        return text

    def _extract_plantuml_code(self, text: str) -> str:
        """
        Extract PlantUML code from markdown code block.

        Args:
            text: Text potentially containing PlantUML code block

        Returns:
            PlantUML code
        """
        # Look for ```plantuml ... ``` block
        plantuml_pattern = r"```plantuml\n(.*?)\n```"
        match = re.search(plantuml_pattern, text, re.DOTALL)
        if match:
            return match.group(1)

        # If no code block, return original text
        return text

    def _validate_plantuml_syntax(self, text: str) -> Tuple[bool, List[str]]:
        """
        Validate PlantUML syntax.

        Args:
            text: PlantUML text to validate

        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors: List[str] = []

        # Check for required diagram type
        diagram_types = ["@startuml", "@startclass", "@startstate", "@startactivity", "@startsequence"]
        has_diagram_type = any(dtype in text for dtype in diagram_types)
        if not has_diagram_type:
            errors.append("Missing diagram type declaration (@startuml, @startclass, etc.)")

        # Check for matching end tag
        if "@startuml" in text and "@enduml" not in text:
            errors.append("Missing @enduml closing tag")
        if "@startclass" in text and "@endclass" not in text:
            errors.append("Missing @endclass closing tag")
        if "@startstate" in text and "@endstate" not in text:
            errors.append("Missing @endstate closing tag")
        if "@startactivity" in text and "@endactivity" not in text:
            errors.append("Missing @endactivity closing tag")
        if "@startsequence" in text and "@endsequence" not in text:
            errors.append("Missing @endsequence closing tag")

        # Check for balanced quotes
        single_quote_count = text.count("'")
        if single_quote_count % 2 != 0:
            errors.append("Unbalanced single quotes")

        double_quote_count = text.count('"')
        if double_quote_count % 2 != 0:
            errors.append("Unbalanced double quotes")

        # Check for balanced parentheses
        if text.count("(") != text.count(")"):
            errors.append("Unbalanced parentheses")

        # Check for balanced brackets
        if text.count("[") != text.count("]"):
            errors.append("Unbalanced brackets")

        return len(errors) == 0, errors


class CodeArtifactParser(BaseArtifactParser):
    """
    OutputParser for code artifacts.

    Validates:
    - Code syntax (basic structure)
    - Semantic coherence (no incomplete code blocks)
    """

    def parse(self, text: str) -> str:
        """
        Parse and validate code artifact.

        Args:
            text: Raw code text from LLM

        Returns:
            Validated code text

        Raises:
            ArtifactValidationError: If validation fails
        """
        if not text or not text.strip():
            raise ArtifactValidationError(
                message="Code artifact is empty",
                artifact_type="code",
                validation_errors=["Empty artifact"],
            )

        errors: List[str] = []

        # Validate code syntax
        syntax_valid, syntax_errors = self._validate_code_syntax(text)
        errors.extend(syntax_errors)

        # Validate semantic coherence
        coherence_valid, coherence_errors = self._validate_semantic_coherence(text)
        errors.extend(coherence_errors)

        if errors:
            logger.error(
                "Code artifact validation failed",
                extra={
                    "artifact_type": "code",
                    "error_count": len(errors),
                    "errors": errors,
                },
            )
            raise ArtifactValidationError(
                message=f"Code validation failed with {len(errors)} error(s)",
                artifact_type="code",
                validation_errors=errors,
                details={"text_length": len(text), "line_count": len(text.split("\n"))},
            )

        logger.info(
            "Code artifact validation passed",
            extra={
                "artifact_type": "code",
                "text_length": len(text),
                "line_count": len(text.split("\n")),
            },
        )

        return text

    def _validate_code_syntax(self, text: str) -> Tuple[bool, List[str]]:
        """
        Validate code syntax (basic structure).

        Args:
            text: Code text to validate

        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors: List[str] = []

        # Check for balanced braces
        if text.count("{") != text.count("}"):
            errors.append("Unbalanced braces")

        # Check for balanced brackets
        if text.count("[") != text.count("]"):
            errors.append("Unbalanced brackets")

        # Check for balanced parentheses
        if text.count("(") != text.count(")"):
            errors.append("Unbalanced parentheses")

        # Check for balanced quotes
        single_quote_count = text.count("'")
        if single_quote_count % 2 != 0:
            errors.append("Unbalanced single quotes")

        double_quote_count = text.count('"')
        if double_quote_count % 2 != 0:
            errors.append("Unbalanced double quotes")

        # Check for unclosed comments
        lines = text.split("\n")
        in_multiline_comment = False
        for i, line in enumerate(lines):
            # Check for /* */ style comments
            if "/*" in line:
                in_multiline_comment = True
            if "*/" in line:
                in_multiline_comment = False

        if in_multiline_comment:
            errors.append("Unclosed multiline comment (/* without */)")

        return len(errors) == 0, errors


class ArtifactParserFactory:
    """
    Factory for creating appropriate artifact parsers.

    Determines artifact type and returns the correct parser.
    """

    # Mapping of artifact types to parser classes
    PARSER_MAP = {
        "markdown": MarkdownArtifactParser,
        "plantuml": PlantUMLArtifactParser,
        "code": CodeArtifactParser,
    }

    @staticmethod
    def get_parser(artifact_type: str) -> BaseArtifactParser:
        """
        Get parser for artifact type.

        Args:
            artifact_type: Type of artifact (markdown, plantuml, code)

        Returns:
            Appropriate artifact parser

        Raises:
            ValueError: If artifact type is not supported
        """
        parser_class = ArtifactParserFactory.PARSER_MAP.get(artifact_type.lower())
        if not parser_class:
            raise ValueError(
                f"Unsupported artifact type: {artifact_type}. "
                f"Supported types: {', '.join(ArtifactParserFactory.PARSER_MAP.keys())}"
            )

        return parser_class()

    @staticmethod
    def detect_artifact_type(text: str) -> str:
        """
        Detect artifact type from content.

        Args:
            text: Artifact content

        Returns:
            Detected artifact type (markdown, plantuml, code)
        """
        # Check for PlantUML markers
        if "@startuml" in text or "@startclass" in text or "```plantuml" in text:
            return "plantuml"

        # Check for code markers
        if "```" in text and any(
            lang in text for lang in ["python", "javascript", "java", "go", "rust", "cpp", "c"]
        ):
            return "code"

        # Check for Markdown markers
        if any(marker in text for marker in ["# ", "## ", "### ", "- ", "* ", "1. "]):
            return "markdown"

        # Default to markdown
        return "markdown"
