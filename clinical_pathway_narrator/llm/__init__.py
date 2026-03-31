"""LLM 叙事生成模块 - 调用 LLM API 生成偏离叙事"""
from .narrator import (
    NarrativeGenerator,
    NarrativeOutput,
    LLMProvider,
    BaseLLMProvider,
    OpenAIProvider,
    ClaudeProvider,
    MockProvider,
    generate_narrative,
    generate_narratives_batch,
)
from .prompts import (
    PromptTemplateManager,
    JSONPromptTemplate,
    BasePromptTemplate,
    get_default_manager,
    render_prompt,
)
from .mock import (
    MockNarrativeGenerator,
    create_mock_generator,
)

__all__ = [
    # narrator
    "NarrativeGenerator",
    "NarrativeOutput",
    "LLMProvider",
    "BaseLLMProvider",
    "OpenAIProvider",
    "ClaudeProvider",
    "MockProvider",
    "generate_narrative",
    "generate_narratives_batch",
    # prompts
    "PromptTemplateManager",
    "JSONPromptTemplate",
    "BasePromptTemplate",
    "get_default_manager",
    "render_prompt",
    # mock
    "MockNarrativeGenerator",
    "create_mock_generator",
]
