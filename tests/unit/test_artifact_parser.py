"""
Tests for Artifact Parser.

Tests cover:
- Markdown artifact validation (syntax and semantic coherence)
- PlantUML artifact validation (diagram validity)
- Code artifact validation (syntax validation)
- Semantic coherence validation (no incomplete sentences, truncated blocks)
- Artifact parser factory
"""

import pytest
from artifact_parser import (
    MarkdownArtifactParser,
    PlantUMLArtifactParser,
    CodeArtifactParser,
    ArtifactParserFactory,
    ArtifactValidationError,
)


class TestMarkdownArtifactParser:
    """Tests for Markdown artifact parser"""

    @pytest.fixture
    def parser(self) -> MarkdownArtifactParser:
        """Create a Markdown parser instance"""
        return MarkdownArtifactParser()

    def test_parse_valid_markdown(self, parser: MarkdownArtifactParser):
        """Test parsing valid Markdown artifact"""
        markdown = """# Feature Requirements

## User Stories

- As a user, I want to create a feature
- As a reviewer, I want to approve features

## Acceptance Criteria

1. Feature creation should be fast
2. Approval workflow should be clear
"""
        result = parser.parse(markdown)
        assert result == markdown

    def test_parse_empty_markdown(self, parser: MarkdownArtifactParser):
        """Test parsing empty Markdown artifact"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse("")

        assert exc_info.value.artifact_type == "markdown"
        assert "empty" in str(exc_info.value).lower()

    def test_parse_markdown_with_code_blocks(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with code blocks"""
        markdown = """# Implementation

```python
def create_feature(name: str) -> Feature:
    return Feature(name=name)
```

This is the implementation.
"""
        result = parser.parse(markdown)
        assert result == markdown

    def test_parse_markdown_unclosed_code_block(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with unclosed code block"""
        markdown = """# Implementation

```python
def create_feature(name: str) -> Feature:
    return Feature(name=name)

This is incomplete.
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(markdown)

        assert any("unclosed code block" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_markdown_with_emphasis(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with emphasis markers"""
        markdown = """# Feature

This is **bold text** and *italic text*.

More content here.
"""
        result = parser.parse(markdown)
        assert result == markdown

    def test_parse_markdown_invalid_link(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with invalid link"""
        markdown = """# Feature

Check out [this link]() for more info.
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(markdown)

        # The link validation should catch empty URL
        assert len(exc_info.value.validation_errors) > 0

    def test_parse_markdown_incomplete_sentence(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with incomplete sentence"""
        markdown = """# Feature

This is an incomplete sentence...
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(markdown)

        assert any("incomplete" in err.lower() or "ellipsis" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_markdown_with_valid_links(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with valid links"""
        markdown = """# Feature

Check out [this link](https://example.com) for more info.

Another [link](https://example.com/page).
"""
        result = parser.parse(markdown)
        assert result == markdown

    def test_parse_markdown_with_lists(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with lists"""
        markdown = """# Feature

## Bullet List
- Item 1
- Item 2
- Item 3

## Numbered List
1. First
2. Second
3. Third
"""
        result = parser.parse(markdown)
        assert result == markdown

    def test_parse_markdown_unbalanced_backticks(self, parser: MarkdownArtifactParser):
        """Test parsing Markdown with unbalanced backticks"""
        markdown = """# Feature

This has `unbalanced backticks

More content.
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(markdown)

        assert any("unbalanced backticks" in err.lower() for err in exc_info.value.validation_errors)


class TestPlantUMLArtifactParser:
    """Tests for PlantUML artifact parser"""

    @pytest.fixture
    def parser(self) -> PlantUMLArtifactParser:
        """Create a PlantUML parser instance"""
        return PlantUMLArtifactParser()

    def test_parse_valid_plantuml(self, parser: PlantUMLArtifactParser):
        """Test parsing valid PlantUML artifact"""
        plantuml = """@startuml
class Feature {
    - name: String
    - description: String
    + create(): void
}

class Reviewer {
    - user_id: String
    + approve(): void
}

Feature --> Reviewer
@enduml
"""
        result = parser.parse(plantuml)
        assert result == plantuml

    def test_parse_valid_plantuml_in_markdown(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML in markdown code block"""
        markdown = """# Architecture

```plantuml
@startuml
class Feature {
    - name: String
}
@enduml
```

This is the architecture.
"""
        result = parser.parse(markdown)
        assert result == markdown

    def test_parse_empty_plantuml(self, parser: PlantUMLArtifactParser):
        """Test parsing empty PlantUML artifact"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse("")

        assert exc_info.value.artifact_type == "plantuml"

    def test_parse_plantuml_missing_diagram_type(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML without diagram type"""
        plantuml = """class Feature {
    - name: String
}
@enduml
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(plantuml)

        assert any("diagram type" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_plantuml_missing_end_tag(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML without end tag"""
        plantuml = """@startuml
class Feature {
    - name: String
}
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(plantuml)

        assert any("@enduml" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_plantuml_unbalanced_quotes(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML with unbalanced quotes"""
        plantuml = """@startuml
class Feature {
    - name: "String
}
@enduml
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(plantuml)

        assert any("unbalanced" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_plantuml_unbalanced_parentheses(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML with unbalanced parentheses"""
        plantuml = """@startuml
class Feature (
    - name: String
}
@enduml
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(plantuml)

        assert any("unbalanced parentheses" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_plantuml_unbalanced_brackets(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML with unbalanced brackets"""
        plantuml = """@startuml
class Feature [
    - name: String
}
@enduml
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(plantuml)

        assert any("unbalanced brackets" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_plantuml_sequence_diagram(self, parser: PlantUMLArtifactParser):
        """Test parsing PlantUML sequence diagram"""
        plantuml = """@startuml
actor User
participant Feature
participant Reviewer

User -> Feature: Create
Feature -> Reviewer: Notify
Reviewer -> Feature: Approve
@enduml
"""
        result = parser.parse(plantuml)
        assert result == plantuml


class TestCodeArtifactParser:
    """Tests for code artifact parser"""

    @pytest.fixture
    def parser(self) -> CodeArtifactParser:
        """Create a code parser instance"""
        return CodeArtifactParser()

    def test_parse_valid_python_code(self, parser: CodeArtifactParser):
        """Test parsing valid Python code"""
        code = """def create_feature(name: str, description: str) -> Feature:
    '''Create a new feature.'''
    feature = Feature(name=name, description=description)
    return feature

class Feature:
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
"""
        result = parser.parse(code)
        assert result == code

    def test_parse_valid_javascript_code(self, parser: CodeArtifactParser):
        """Test parsing valid JavaScript code"""
        code = """function createFeature(name, description) {
    const feature = {
        name: name,
        description: description,
        created_at: new Date()
    };
    return feature;
}
"""
        result = parser.parse(code)
        assert result == code

    def test_parse_empty_code(self, parser: CodeArtifactParser):
        """Test parsing empty code artifact"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse("")

        assert exc_info.value.artifact_type == "code"

    def test_parse_code_unbalanced_braces(self, parser: CodeArtifactParser):
        """Test parsing code with unbalanced braces"""
        code = """def create_feature(name: str) -> Feature:
    feature = Feature(name=name
    return feature
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(code)

        assert any("unbalanced" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_code_unbalanced_brackets(self, parser: CodeArtifactParser):
        """Test parsing code with unbalanced brackets"""
        code = """def create_feature(name: str) -> Feature:
    items = [1, 2, 3
    return items
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(code)

        assert any("unbalanced brackets" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_code_unbalanced_parentheses(self, parser: CodeArtifactParser):
        """Test parsing code with unbalanced parentheses"""
        code = """def create_feature(name: str -> Feature:
    return Feature(name=name)
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(code)

        assert any("unbalanced parentheses" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_code_unbalanced_quotes(self, parser: CodeArtifactParser):
        """Test parsing code with unbalanced quotes"""
        code = """def create_feature(name: str) -> Feature:
    message = "Hello world
    return Feature(name=name)
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(code)

        assert any("unbalanced" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_code_unclosed_comment(self, parser: CodeArtifactParser):
        """Test parsing code with unclosed multiline comment"""
        code = """def create_feature(name: str) -> Feature:
    /* This is a comment
    feature = Feature(name=name)
    return feature
"""
        with pytest.raises(ArtifactValidationError) as exc_info:
            parser.parse(code)

        assert any("unclosed multiline comment" in err.lower() for err in exc_info.value.validation_errors)

    def test_parse_code_with_valid_comments(self, parser: CodeArtifactParser):
        """Test parsing code with valid comments"""
        code = """def create_feature(name: str) -> Feature:
    /* This is a comment */
    feature = Feature(name=name)
    return feature
"""
        result = parser.parse(code)
        assert result == code


class TestSemanticCoherence:
    """Tests for semantic coherence validation"""

    def test_markdown_incomplete_ellipsis(self):
        """Test Markdown with incomplete ellipsis"""
        parser = MarkdownArtifactParser()
        markdown = """# Feature

This is incomplete...
"""
        with pytest.raises(ArtifactValidationError):
            parser.parse(markdown)

    def test_markdown_unclosed_json(self):
        """Test Markdown with unclosed JSON"""
        parser = MarkdownArtifactParser()
        markdown = """# Feature

```json
{
    "name": "feature",
    "description": "test"
```
"""
        with pytest.raises(ArtifactValidationError):
            parser.parse(markdown)

    def test_code_unclosed_json(self):
        """Test code with unclosed JSON"""
        parser = CodeArtifactParser()
        code = """const data = {
    "name": "feature",
    "description": "test"
};
"""
        result = parser.parse(code)
        assert result == code

    def test_code_unclosed_array(self):
        """Test code with unclosed array"""
        parser = CodeArtifactParser()
        code = """const items = [
    1, 2, 3
];
"""
        result = parser.parse(code)
        assert result == code


class TestArtifactParserFactory:
    """Tests for artifact parser factory"""

    def test_get_parser_markdown(self):
        """Test getting Markdown parser"""
        parser = ArtifactParserFactory.get_parser("markdown")
        assert isinstance(parser, MarkdownArtifactParser)

    def test_get_parser_plantuml(self):
        """Test getting PlantUML parser"""
        parser = ArtifactParserFactory.get_parser("plantuml")
        assert isinstance(parser, PlantUMLArtifactParser)

    def test_get_parser_code(self):
        """Test getting code parser"""
        parser = ArtifactParserFactory.get_parser("code")
        assert isinstance(parser, CodeArtifactParser)

    def test_get_parser_case_insensitive(self):
        """Test getting parser with different case"""
        parser = ArtifactParserFactory.get_parser("MARKDOWN")
        assert isinstance(parser, MarkdownArtifactParser)

    def test_get_parser_invalid_type(self):
        """Test getting parser with invalid type"""
        with pytest.raises(ValueError) as exc_info:
            ArtifactParserFactory.get_parser("invalid")

        assert "unsupported" in str(exc_info.value).lower()

    def test_detect_artifact_type_plantuml(self):
        """Test detecting PlantUML artifact type"""
        text = "@startuml\nclass Feature\n@enduml"
        artifact_type = ArtifactParserFactory.detect_artifact_type(text)
        assert artifact_type == "plantuml"

    def test_detect_artifact_type_plantuml_markdown(self):
        """Test detecting PlantUML in markdown"""
        text = "```plantuml\n@startuml\nclass Feature\n@enduml\n```"
        artifact_type = ArtifactParserFactory.detect_artifact_type(text)
        assert artifact_type == "plantuml"

    def test_detect_artifact_type_code(self):
        """Test detecting code artifact type"""
        text = "```python\ndef create_feature():\n    pass\n```"
        artifact_type = ArtifactParserFactory.detect_artifact_type(text)
        assert artifact_type == "code"

    def test_detect_artifact_type_markdown(self):
        """Test detecting Markdown artifact type"""
        text = "# Feature\n\n- Item 1\n- Item 2"
        artifact_type = ArtifactParserFactory.detect_artifact_type(text)
        assert artifact_type == "markdown"

    def test_detect_artifact_type_default_markdown(self):
        """Test detecting artifact type defaults to markdown"""
        text = "Some plain text without markers"
        artifact_type = ArtifactParserFactory.detect_artifact_type(text)
        assert artifact_type == "markdown"

    def test_factory_integration(self):
        """Test factory integration with parser"""
        text = "@startuml\nclass Feature\n@enduml"
        artifact_type = ArtifactParserFactory.detect_artifact_type(text)
        parser = ArtifactParserFactory.get_parser(artifact_type)
        result = parser.parse(text)
        assert result == text
