"""
Policy RAG (Retrieval-Augmented Generation) Service for policy retrieval and injection.

This module implements:
- LangChain RetrievalQA chain for policy retrieval
- Policy retrieval based on feature description and phase
- Policy injection into LLM prompts as constraints
- Policy context formatting for LLM consumption
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.documents import Document
from langchain_core.language_models import BaseLanguageModel
from langchain_core.retrievers import BaseRetriever
from pinecone_client import get_pinecone_client

logger = logging.getLogger(__name__)


class PolicyRetriever(BaseRetriever):
    """
    Custom LangChain Retriever for policy documents from Pinecone.

    Implements the BaseRetriever interface to enable integration with
    LangChain chains and RAG pipelines.
    """

    pinecone_client: Any
    k: int = 3
    category_filter: Optional[str] = None

    def __init__(
        self,
        pinecone_client: Any,
        k: int = 3,
        category_filter: Optional[str] = None,
    ):
        """
        Initialize policy retriever.

        Args:
            pinecone_client: PineconeClientWrapper instance
            k: Number of policies to retrieve (default 3)
            category_filter: Optional category filter (e.g., "security")
        """
        super().__init__(
            pinecone_client=pinecone_client,
            k=k,
            category_filter=category_filter,
        )

    def _get_relevant_documents(self, query: str) -> List[Document]:
        """
        Retrieve relevant policy documents based on query.

        Args:
            query: Query text (feature description or artifact content)

        Returns:
            List of Document objects with policy content and metadata
        """
        try:
            # Retrieve policies from Pinecone
            results = self.pinecone_client.retrieve_policies(
                query=query,
                k=self.k,
                category_filter=self.category_filter,
            )

            # Convert results to LangChain Document objects
            documents = []
            for policy_content, similarity_score, metadata in results:
                doc = Document(
                    page_content=policy_content,
                    metadata={
                        **metadata,
                        "similarity_score": similarity_score,
                    },
                )
                documents.append(doc)

            logger.info(
                "Retrieved policies from Pinecone",
                extra={
                    "query_length": len(query),
                    "k": self.k,
                    "results_count": len(documents),
                },
            )

            return documents

        except Exception as e:
            logger.error(f"Failed to retrieve policies: {e}", exc_info=True)
            return []

    async def _aget_relevant_documents(self, query: str) -> List[Document]:
        """
        Async version of _get_relevant_documents.

        Args:
            query: Query text

        Returns:
            List of Document objects
        """
        # For now, use sync version in thread
        import asyncio

        return await asyncio.to_thread(self._get_relevant_documents, query)


class PolicyRAGService:
    """
    Service for managing policy retrieval and injection into LLM prompts.

    Provides:
    - Policy retrieval based on feature description and phase
    - Policy context formatting for LLM consumption
    - Policy injection into prompts as constraints
    - Policy metadata tracking for audit trails
    """

    # Phase-specific policy categories
    PHASE_POLICY_CATEGORIES = {
        1: "security",  # Requirements phase - focus on security policies
        2: "security",  # Architecture phase - focus on security policies
        3: "security",  # Implementation phase - focus on security policies
        4: "security",  # Tests phase - focus on security policies
        5: "compliance",  # CI/CD phase - focus on compliance policies
        6: "compliance",  # Deployment phase - focus on compliance policies
        7: "compliance",  # Monitoring phase - focus on compliance policies
    }

    def __init__(self, k: int = 3):
        """
        Initialize policy RAG service.

        Args:
            k: Number of policies to retrieve per query (default 3)
        """
        self.pinecone_client = get_pinecone_client()
        self.k = k
        self.retriever: Optional[PolicyRetriever] = None

    def initialize(self) -> bool:
        """
        Initialize policy retriever.

        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Create policy retriever
            self.retriever = PolicyRetriever(
                pinecone_client=self.pinecone_client,
                k=self.k,
                category_filter=None,  # No category filter initially
            )

            logger.info("Policy RAG service initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize policy RAG service: {e}", exc_info=True)
            return False

    def retrieve_policies(
        self,
        query: str,
        phase: Optional[int] = None,
        k: Optional[int] = None,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Retrieve relevant policies based on query and phase.

        Args:
            query: Query text (feature description or artifact content)
            phase: Phase number (1-7) for category filtering (optional)
            k: Number of policies to retrieve (uses default if not specified)

        Returns:
            List of tuples: (policy_content, similarity_score, metadata)
        """
        if not query or not query.strip():
            logger.warning("Empty query provided to retrieve_policies")
            return []

        try:
            # Determine category filter based on phase
            category_filter = None
            if phase and phase in self.PHASE_POLICY_CATEGORIES:
                category_filter = self.PHASE_POLICY_CATEGORIES[phase]

            # Use provided k or default
            num_policies = k or self.k

            # Retrieve policies from Pinecone
            results = self.pinecone_client.retrieve_policies(
                query=query,
                k=num_policies,
                category_filter=category_filter,
            )

            logger.info(
                "Retrieved policies for RAG",
                extra={
                    "query_length": len(query),
                    "phase": phase,
                    "category_filter": category_filter,
                    "k": num_policies,
                    "results_count": len(results),
                },
            )

            return results

        except Exception as e:
            logger.error(f"Failed to retrieve policies: {e}", exc_info=True)
            return []

    def format_policies_for_prompt(
        self,
        policies: List[Tuple[str, float, Dict[str, Any]]],
    ) -> str:
        """
        Format retrieved policies into a string for LLM prompt injection.

        Args:
            policies: List of policy tuples from retrieve_policies()

        Returns:
            Formatted policy string for prompt injection
        """
        if not policies:
            return ""

        try:
            formatted_parts = ["## Applicable Policies\n"]

            for idx, (policy_content, similarity_score, metadata) in enumerate(policies, 1):
                policy_name = metadata.get("policy_name", "Unknown Policy")
                category = metadata.get("category", "general")
                version = metadata.get("version", "1.0")

                # Add policy header
                formatted_parts.append(f"\n### Policy {idx}: {policy_name}")
                formatted_parts.append(f"(Category: {category}, Version: {version}, Relevance: {similarity_score:.2%})\n")

                # Add policy content
                formatted_parts.append(policy_content)
                formatted_parts.append("\n")

            formatted_string = "".join(formatted_parts)

            logger.info(
                "Formatted policies for prompt",
                extra={
                    "policy_count": len(policies),
                    "formatted_length": len(formatted_string),
                },
            )

            return formatted_string

        except Exception as e:
            logger.error(f"Failed to format policies: {e}", exc_info=True)
            return ""

    def create_policy_constraint_prompt(
        self,
        policies: List[Tuple[str, float, Dict[str, Any]]],
    ) -> str:
        """
        Create a constraint prompt section from retrieved policies.

        Args:
            policies: List of policy tuples from retrieve_policies()

        Returns:
            Constraint prompt section for LLM
        """
        if not policies:
            return ""

        try:
            constraint_parts = [
                "## Compliance Requirements\n",
                "Ensure the generated artifact complies with the following policies:\n",
            ]

            for idx, (policy_content, similarity_score, metadata) in enumerate(policies, 1):
                policy_name = metadata.get("policy_name", "Unknown Policy")
                constraint_parts.append(f"\n{idx}. **{policy_name}** (Relevance: {similarity_score:.2%})")
                constraint_parts.append(f"\n{policy_content}\n")

            constraint_string = "".join(constraint_parts)

            logger.info(
                "Created policy constraint prompt",
                extra={
                    "policy_count": len(policies),
                    "constraint_length": len(constraint_string),
                },
            )

            return constraint_string

        except Exception as e:
            logger.error(f"Failed to create policy constraint prompt: {e}", exc_info=True)
            return ""

    def inject_policies_into_prompt(
        self,
        base_prompt: str,
        policies: List[Tuple[str, float, Dict[str, Any]]],
        position: str = "before",
    ) -> str:
        """
        Inject retrieved policies into a base prompt.

        Args:
            base_prompt: Original prompt template
            policies: List of policy tuples from retrieve_policies()
            position: Where to inject policies ("before" or "after" base prompt)

        Returns:
            Prompt with injected policies
        """
        if not policies:
            return base_prompt

        try:
            policy_constraint = self.create_policy_constraint_prompt(policies)

            if position == "before":
                injected_prompt = f"{policy_constraint}\n\n{base_prompt}"
            else:
                injected_prompt = f"{base_prompt}\n\n{policy_constraint}"

            logger.info(
                "Injected policies into prompt",
                extra={
                    "policy_count": len(policies),
                    "position": position,
                    "original_length": len(base_prompt),
                    "injected_length": len(injected_prompt),
                },
            )

            return injected_prompt

        except Exception as e:
            logger.error(f"Failed to inject policies into prompt: {e}", exc_info=True)
            return base_prompt

    def get_retriever(self) -> Optional[PolicyRetriever]:
        """
        Get the policy retriever for use in LangChain chains.

        Returns:
            PolicyRetriever instance or None if not initialized
        """
        return self.retriever

    def create_retrieval_qa_chain(
        self,
        llm: BaseLanguageModel,
    ) -> Any:
        """
        Create a LangChain RetrievalQA chain for policy retrieval.

        Args:
            llm: LangChain LLM instance

        Returns:
            RetrievalQA chain instance

        Raises:
            ValueError: If retriever not initialized
        """
        if not self.retriever:
            raise ValueError("Policy retriever not initialized. Call initialize() first.")

        try:
            from langchain.chains import RetrievalQA

            # Create RetrievalQA chain
            qa_chain = RetrievalQA.from_chain_type(
                llm=llm,
                chain_type="stuff",  # Use "stuff" chain type for policy retrieval
                retriever=self.retriever,
                return_source_documents=True,
                verbose=False,
            )

            logger.info("Created RetrievalQA chain for policy retrieval")
            return qa_chain

        except Exception as e:
            logger.error(f"Failed to create RetrievalQA chain: {e}", exc_info=True)
            raise

    def retrieve_and_format_policies(
        self,
        query: str,
        phase: Optional[int] = None,
        k: Optional[int] = None,
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Retrieve policies and return both formatted string and metadata.

        Args:
            query: Query text
            phase: Phase number (optional)
            k: Number of policies to retrieve (optional)

        Returns:
            Tuple of (formatted_policy_string, policy_metadata_list)
        """
        try:
            # Retrieve policies
            policies = self.retrieve_policies(query=query, phase=phase, k=k)

            if not policies:
                logger.info("No policies retrieved for query")
                return ("", [])

            # Format policies for prompt
            formatted_policies = self.format_policies_for_prompt(policies)

            # Extract metadata
            metadata_list = [
                {
                    "policy_name": metadata.get("policy_name", "Unknown"),
                    "category": metadata.get("category", "general"),
                    "version": metadata.get("version", "1.0"),
                    "similarity_score": similarity_score,
                }
                for _, similarity_score, metadata in policies
            ]

            logger.info(
                "Retrieved and formatted policies",
                extra={
                    "policy_count": len(policies),
                    "formatted_length": len(formatted_policies),
                },
            )

            return (formatted_policies, metadata_list)

        except Exception as e:
            logger.error(f"Failed to retrieve and format policies: {e}", exc_info=True)
            return ("", [])


# Global policy RAG service instance
_policy_rag_service: Optional[PolicyRAGService] = None


def get_policy_rag_service() -> PolicyRAGService:
    """
    Get or create the global policy RAG service instance.

    Returns:
        PolicyRAGService instance
    """
    global _policy_rag_service
    if _policy_rag_service is None:
        _policy_rag_service = PolicyRAGService()
    return _policy_rag_service


def init_policy_rag() -> bool:
    """
    Initialize policy RAG service.

    Returns:
        True if initialization successful, False otherwise
    """
    try:
        service = get_policy_rag_service()
        if service.initialize():
            logger.info("Policy RAG service initialized successfully")
            return True
        else:
            logger.warning("Policy RAG service initialization returned False")
            return False
    except Exception as e:
        logger.error(f"Error initializing policy RAG service: {e}", exc_info=True)
        return False
