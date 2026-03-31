"""
LLM 叙事生成器 - 调用 LLM API 生成偏离叙事
支持多种 provider：OpenAI GPT 系列、Claude 系列
"""
import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Any

import httpx

from ..data.models import Deviation, DeviationReport
from ..engine.context import DeviationContext, DeviationContextExtractor
from ..engine.rules import RuleEngine, RuleMatchResult


class LLMProvider(str, Enum):
    """支持的 LLM Provider"""
    OPENAI = "openai"
    CLAUDE = "claude"
    MOCK = "mock"


@dataclass
class NarrativeOutput:
    """叙事输出结构"""
    deviation_id: str
    reason: str = ""           # 可能原因
    background: str = ""        # 背景说明
    risk_level: str = ""        # 风险等级描述
    suggestion: str = ""        # 建议措施
    provider: str = ""          # 使用的 provider
    raw_response: Optional[str] = None  # 原始响应（用于调试）
    is_fallback: bool = False   # 是否使用了降级方案

    def to_dict(self) -> dict:
        return {
            "deviation_id": self.deviation_id,
            "reason": self.reason,
            "background": self.background,
            "risk_level": self.risk_level,
            "suggestion": self.suggestion,
            "provider": self.provider,
            "is_fallback": self.is_fallback,
        }


class BaseLLMProvider(ABC):
    """LLM Provider 基类"""

    @abstractmethod
    def generate(self, prompt: str, schema: dict) -> dict:
        """生成叙事

        Args:
            prompt: 提示词
            schema: 输出 JSON Schema

        Returns:
            dict: 解析后的 JSON 响应
        """
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """获取 provider 名称"""
        pass


class OpenAIProvider(BaseLLMProvider):
    """OpenAI GPT 系列 Provider"""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-mini", base_url: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model
        self.base_url = base_url or "https://api.openai.com/v1"

    def get_provider_name(self) -> str:
        return f"openai/{self.model}"

    def generate(self, prompt: str, schema: dict) -> dict:
        """调用 OpenAI API 生成叙事"""
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is required for OpenAI provider")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你是一位专业的临床路径质控专家，负责分析偏离原因并提供建议。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "response_format": {"type": "json_object", "schema": schema},
        }

        with httpx.Client(timeout=60.0) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        content = result["choices"][0]["message"]["content"]
        return json.loads(content)


class ClaudeProvider(BaseLLMProvider):
    """Claude 系列 Provider"""

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-sonnet-4-20250514"):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        self.model = model
        self.base_url = "https://api.anthropic.com/v1"

    def get_provider_name(self) -> str:
        return f"claude/{self.model}"

    def generate(self, prompt: str, schema: dict) -> dict:
        """调用 Claude API 生成叙事"""
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY is required for Claude provider")

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }

        # 将 schema 转换为 prompt 中的输出要求
        schema_desc = json.dumps(schema, ensure_ascii=False)

        full_prompt = f"""{prompt}

请严格按照以下 JSON Schema 输出：
{schema_desc}

只输出 JSON，不要有其他内容。"""

        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": full_prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 1024,
        }

        with httpx.Client(timeout=60.0) as client:
            response = client.post(
                f"{self.base_url}/messages",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        content = result["content"][0]["text"]
        return json.loads(content)


class MockProvider(BaseLLMProvider):
    """Mock Provider - 用于测试和演示"""

    def __init__(self):
        self.provider_name = "mock"

    def get_provider_name(self) -> str:
        return self.provider_name

    def generate(self, prompt: str, schema: dict) -> dict:
        """返回基于规则的模拟叙事"""
        import random

        # 从 prompt 中提取关键信息
        deviation_type = "missing"
        if "遗漏" in prompt:
            deviation_type = "missing"
        elif "额外" in prompt:
            deviation_type = "extra"
        elif "顺序" in prompt:
            deviation_type = "wrong_order"
        elif "时机" in prompt or "延迟" in prompt or "提前" in prompt:
            deviation_type = "wrong_timing"

        # 根据偏离类型返回预设叙事
        narratives = {
            "missing": {
                "reason": "可能原因：患者病情变化不适合执行、医嘱传递延迟、医务人员漏执行、资源协调问题",
                "background": "该项目的遗漏可能影响诊疗计划的完整性，需评估对治疗效果的影响",
                "risk_level": "中等风险：需确认是否影响核心诊疗目标",
                "suggestion": "建议核实执行状态，如确属遗漏需评估补执行的必要性及可行性"
            },
            "extra": {
                "reason": "可能原因：患者病情变化需要额外干预、路径更新未同步、诊断需要进一步明确",
                "background": "额外项目的执行可能反映病情变化或路径调整，需评估其必要性",
                "risk_level": "低-中等风险：需评估合理性",
                "suggestion": "建议核实额外执行的临床必要性，记录原因供质控审查"
            },
            "wrong_order": {
                "reason": "可能原因：手术安排调整、治疗计划变更、资源协调问题、沟通不及时",
                "background": "执行顺序的调整可能影响治疗效果和患者安全",
                "risk_level": "中等风险：需评估对整体治疗计划的影响",
                "suggestion": "建议评估顺序调整的合理性，必要时调整后续治疗方案"
            },
            "wrong_timing": {
                "reason": "可能原因：手术室排程紧张、设备故障、患者状态不稳定、预约已满",
                "background": "执行时机的偏差可能影响诊疗效果和住院时间",
                "risk_level": "中等风险：需评估对治疗效果的影响",
                "suggestion": "建议优先安排关键项目执行，评估延迟对预后的影响"
            },
        }

        result = narratives.get(deviation_type, narratives["missing"])

        # 添加随机性
        variations = ["建议加强医护沟通", "建议完善交接班制度", "建议评估患者当前状态"]
        result = result.copy()
        result["suggestion"] += "，" + random.choice(variations)

        return result


class NarrativeGenerator:
    """偏离叙事生成器

    支持多种 LLM Provider，自动检测可用性并切换
    当 LLM 不可用时自动降级到规则引擎
    """

    # JSON Schema 用于约束输出格式
    OUTPUT_SCHEMA = {
        "type": "object",
        "properties": {
            "reason": {
                "type": "string",
                "description": "偏离的可能原因分析"
            },
            "background": {
                "type": "string",
                "description": "偏离的临床背景说明"
            },
            "risk_level": {
                "type": "string",
                "description": "风险等级描述"
            },
            "suggestion": {
                "type": "string",
                "description": "建议的后续处理措施"
            }
        },
        "required": ["reason", "background", "risk_level", "suggestion"]
    }

    def __init__(self, provider: Optional[LLMProvider] = None, llm_model: Optional[str] = None):
        """
        初始化叙事生成器

        Args:
            provider: 指定 provider，不指定则自动检测
            llm_model: 指定模型名称
        """
        self._provider = self._detect_provider(provider, llm_model)
        self._rule_engine = RuleEngine()
        self._context_extractor: Optional[DeviationContextExtractor] = None

    def _detect_provider(self, provider: Optional[LLMProvider], llm_model: Optional[str]) -> BaseLLMProvider:
        """自动检测可用 provider"""
        if provider and provider != LLMProvider.MOCK:
            return self._create_provider(provider, llm_model)

        # 检查环境变量
        openai_key = os.getenv("OPENAI_API_KEY", "")
        claude_key = os.getenv("ANTHROPIC_API_KEY", "")

        if openai_key:
            model = llm_model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            return OpenAIProvider(api_key=openai_key, model=model)
        elif claude_key:
            model = llm_model or os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")
            return ClaudeProvider(api_key=claude_key, model=model)
        else:
            # 降级到 Mock
            return MockProvider()

    def _create_provider(self, provider: LLMProvider, llm_model: Optional[str]) -> BaseLLMProvider:
        """根据枚举创建 provider"""
        if provider == LLMProvider.OPENAI:
            model = llm_model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            return OpenAIProvider(model=model)
        elif provider == LLMProvider.CLAUDE:
            model = llm_model or os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")
            return ClaudeProvider(model=model)
        else:
            return MockProvider()

    def _build_prompt(self, context: DeviationContext) -> str:
        """构建叙事 prompt"""
        patient_info = ""
        if context.patient.name:
            patient_info += f"患者姓名：{context.patient.name}，"
        if context.patient.age:
            patient_info += f"年龄：{context.patient.age}岁，"
        if context.patient.gender:
            patient_info += f"性别：{context.patient.gender}，"
        patient_info += f"住院第{context.patient.admission_day}天"

        pathway_info = f"临床路径：{context.pathway.pathway_name}，当前阶段：{context.pathway.pathway_stage}"

        deviation_info = f"偏离类型：{context.deviation_type}，描述：{context.deviation_description}，严重程度：{context.severity}"

        item_info = ""
        if context.pathway_item_name:
            item_info += f"路径项目：{context.pathway_item_name}（类型：{context.pathway_item_type}，必选：{context.pathway_item_required}）"
        if context.executed_item_name:
            item_info += f"执行项目：{context.executed_item_name}（类型：{context.executed_item_type}）"

        adjacent_info = ""
        if context.adjacent_items.before_items:
            before_names = [i["name"] for i in context.adjacent_items.before_items if i["executed"]]
            if before_names:
                adjacent_info += f"已执行的相邻项目：{', '.join(before_names)}；"
        if context.adjacent_items.after_items:
            after_names = [i["name"] for i in context.adjacent_items.after_items if i["executed"]]
            if after_names:
                adjacent_info += f"待执行或已执行的相邻项目：{', '.join(after_names)}"

        prompt = f"""分析以下临床路径偏离事件，生成结构化的叙事报告。

## 患者信息
{patient_info}

## 诊断
{', '.join(context.patient.diagnosis)}

## 路径信息
{pathway_info}
路径阶段项目数：{context.pathway.items_in_stage}，已完成：{context.pathway.items_completed}

## 偏离详情
{deviation_info}

## 项目信息
{item_info}

## 相邻项目状态
{adjacent_info}

## 输出要求
请以 JSON 格式输出，包含以下字段：
- reason: 偏离的可能原因分析（临床角度，2-3句话）
- background: 偏离的临床背景和上下文（1-2句话）
- risk_level: 风险等级描述（高/中/低风险，简要说明）
- suggestion: 建议的后续处理措施（2-3条具体建议）

请只输出 JSON，不要有其他内容。"""

        return prompt

    def generate(self, deviation: Deviation, report: DeviationReport) -> NarrativeOutput:
        """生成单个偏离的叙事

        Args:
            deviation: 偏离对象
            report: 偏离检测报告

        Returns:
            NarrativeOutput: 叙事输出
        """
        # 提取上下文
        if self._context_extractor is None:
            self._context_extractor = DeviationContextExtractor(report.pathway)

        context = self._context_extractor.extract(deviation, report)

        # 构建 prompt
        prompt = self._build_prompt(context)

        # 尝试调用 LLM
        try:
            result = self._provider.generate(prompt, self.OUTPUT_SCHEMA)
            return NarrativeOutput(
                deviation_id=deviation.deviation_id,
                reason=result.get("reason", ""),
                background=result.get("background", ""),
                risk_level=result.get("risk_level", ""),
                suggestion=result.get("suggestion", ""),
                provider=self._provider.get_provider_name(),
                raw_response=json.dumps(result, ensure_ascii=False),
                is_fallback=False,
            )
        except Exception as e:
            # LLM 调用失败，降级到规则引擎
            return self._fallback_to_rule_engine(deviation, str(e))

    def _fallback_to_rule_engine(self, deviation: Deviation, error_msg: str) -> NarrativeOutput:
        """降级到规则引擎"""
        rule_result: RuleMatchResult = self._rule_engine.match(deviation)

        return NarrativeOutput(
            deviation_id=deviation.deviation_id,
            reason=rule_result.reason,
            background=rule_result.background,
            risk_level=rule_result.risk_level,
            suggestion=rule_result.suggestion,
            provider="rule_engine",
            raw_response=f"Fallback reason: {error_msg}",
            is_fallback=True,
        )

    def generate_batch(self, deviations: list[Deviation], report: DeviationReport) -> list[NarrativeOutput]:
        """批量生成偏离叙事

        Args:
            deviations: 偏离列表
            report: 偏离检测报告

        Returns:
            list[NarrativeOutput]: 叙事输出列表
        """
        return [self.generate(deviation, report) for deviation in deviations]

    def set_provider(self, provider: LLMProvider, llm_model: Optional[str] = None) -> None:
        """切换 LLM Provider

        Args:
            provider: Provider 类型
            llm_model: 模型名称
        """
        self._provider = self._create_provider(provider, llm_model)

    def is_llm_available(self) -> bool:
        """检查 LLM 是否可用"""
        return not isinstance(self._provider, MockProvider)


# 便捷函数
def generate_narrative(deviation: Deviation, report: DeviationReport, provider: Optional[LLMProvider] = None) -> NarrativeOutput:
    """生成单个偏离叙事（便捷函数）"""
    generator = NarrativeGenerator(provider=provider)
    return generator.generate(deviation, report)


def generate_narratives_batch(
    deviations: list[Deviation],
    report: DeviationReport,
    provider: Optional[LLMProvider] = None
) -> list[NarrativeOutput]:
    """批量生成偏离叙事（便捷函数）"""
    generator = NarrativeGenerator(provider=provider)
    return generator.generate_batch(deviations, report)