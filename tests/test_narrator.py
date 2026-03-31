"""
LLM 叙事生成器测试
使用 mock 测试叙事生成功能
"""
import json
import pytest
from datetime import date
from unittest.mock import patch, MagicMock

from clinical_pathway_narrator.data.models import (
    ClinicalPathway,
    ClinicalPathwayItem,
    PatientRecord,
    ExecutedItem,
    Deviation,
    DeviationReport,
    DeviationType,
    Severity,
    PathwayItemType,
)
from clinical_pathway_narrator.llm.narrator import (
    NarrativeGenerator,
    NarrativeOutput,
    LLMProvider,
    OpenAIProvider,
    ClaudeProvider,
    MockProvider,
    generate_narrative,
    generate_narratives_batch,
)


@pytest.fixture
def sample_pathway():
    """创建示例临床路径"""
    return ClinicalPathway(
        id="pathway-001",
        name="急性阑尾炎临床路径",
        diagnosis=["急性阑尾炎"],
        entry_criteria="确诊急性阑尾炎",
        exit_criteria="体温正常，伤口愈合良好",
        items=[
            ClinicalPathwayItem(
                name="血常规检查",
                item_type=PathwayItemType.LAB_TEST,
                timing=1,
                duration=1,
                required=True,
                order=1,
            ),
            ClinicalPathwayItem(
                name="腹部CT",
                item_type=PathwayItemType.EXAMINATION,
                timing=1,
                duration=1,
                required=True,
                order=2,
            ),
            ClinicalPathwayItem(
                name="阑尾切除术",
                item_type=PathwayItemType.SURGERY,
                timing=2,
                duration=1,
                required=True,
                order=3,
            ),
            ClinicalPathwayItem(
                name="术后抗感染治疗",
                item_type=PathwayItemType.MEDICATION,
                timing=3,
                duration=2,
                required=True,
                order=4,
            ),
        ],
        estimated_days=5,
    )


@pytest.fixture
def sample_patient():
    """创建示例患者"""
    return PatientRecord(
        patient_id="P001",
        name="张三",
        age=45,
        gender="男",
        admission_date=date(2024, 1, 15),
        diagnosis=["急性阑尾炎"],
        pathway_id="pathway-001",
        executed_items=[
            ExecutedItem(
                name="血常规检查",
                item_type=PathwayItemType.LAB_TEST,
                execution_day=1,
                order=1,
            ),
            # 遗漏了腹部CT
            ExecutedItem(
                name="阑尾切除术",
                item_type=PathwayItemType.SURGERY,
                execution_day=3,  # 延迟了1天
                order=3,
            ),
            ExecutedItem(
                name="术后抗感染治疗",
                item_type=PathwayItemType.MEDICATION,
                execution_day=3,
                order=4,
            ),
        ],
    )


@pytest.fixture
def sample_deviation():
    """创建示例偏离"""
    return Deviation(
        deviation_id="dev-001",
        deviation_type=DeviationType.MISSING,
        description="遗漏必选项目「腹部CT」，应于第1天执行",
        timing=1,
        severity=Severity.MEDIUM,
        pathway_item=ClinicalPathwayItem(
            name="腹部CT",
            item_type=PathwayItemType.EXAMINATION,
            timing=1,
            duration=1,
            required=True,
            order=2,
        ),
    )


@pytest.fixture
def sample_report(sample_pathway, sample_patient):
    """创建示例偏离报告"""
    return DeviationReport(
        patient=sample_patient,
        pathway=sample_pathway,
        deviations=[],
        total_deviations=0,
        high_severity_count=0,
        medium_severity_count=0,
        low_severity_count=0,
    )


class TestMockProvider:
    """Mock Provider 测试"""

    def test_mock_provider_generate(self):
        """测试 Mock Provider 生成"""
        provider = MockProvider()
        schema = {"type": "object", "properties": {}}

        result = provider.generate("测试遗漏项目", schema)

        assert "reason" in result
        assert "background" in result
        assert "risk_level" in result
        assert "suggestion" in result
        assert isinstance(result["reason"], str)

    def test_mock_provider_get_name(self):
        """测试获取 Provider 名称"""
        provider = MockProvider()
        assert provider.get_provider_name() == "mock"


class TestOpenAIProvider:
    """OpenAI Provider 测试"""

    def test_openai_provider_init(self):
        """测试 OpenAI Provider 初始化"""
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            provider = OpenAIProvider(model="gpt-4o-mini")
            assert provider.model == "gpt-4o-mini"
            assert provider.api_key == "test-key"

    def test_openai_provider_no_key_raises(self):
        """测试无 API Key 时抛出异常"""
        with patch.dict("os.environ", {}, clear=True):
            provider = OpenAIProvider(api_key="")
            with pytest.raises(ValueError, match="OPENAI_API_KEY is required"):
                provider.generate("test", {})


class TestClaudeProvider:
    """Claude Provider 测试"""

    def test_claude_provider_init(self):
        """测试 Claude Provider 初始化"""
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"}):
            provider = ClaudeProvider(model="claude-sonnet-4-20250514")
            assert provider.model == "claude-sonnet-4-20250514"
            assert provider.api_key == "test-key"

    def test_claude_provider_no_key_raises(self):
        """测试无 API Key 时抛出异常"""
        with patch.dict("os.environ", {}, clear=True):
            provider = ClaudeProvider(api_key="")
            with pytest.raises(ValueError, match="ANTHROPIC_API_KEY is required"):
                provider.generate("test", {})


class TestNarrativeGenerator:
    """叙事生成器测试"""

    def test_generator_init_with_mock(self):
        """测试使用 Mock 初始化生成器"""
        with patch.dict("os.environ", {}, clear=True):
            generator = NarrativeGenerator(provider=LLMProvider.MOCK)
            assert isinstance(generator._provider, MockProvider)
            assert not generator.is_llm_available()

    def test_generator_init_auto_detect_no_key(self):
        """测试无 API Key 时自动降级到 Mock"""
        with patch.dict("os.environ", {}, clear=True):
            generator = NarrativeGenerator()
            assert isinstance(generator._provider, MockProvider)

    def test_generator_init_openai_key(self):
        """测试有 OpenAI Key 时使用 OpenAI"""
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}):
            generator = NarrativeGenerator()
            assert isinstance(generator._provider, OpenAIProvider)
            assert generator.is_llm_available()

    def test_generator_init_claude_key(self):
        """测试有 Claude Key 时使用 Claude（优先于 OpenAI）"""
        with patch.dict("os.environ", {
            "OPENAI_API_KEY": "",
            "ANTHROPIC_API_KEY": "claude-key"
        }):
            generator = NarrativeGenerator()
            assert isinstance(generator._provider, ClaudeProvider)
            assert generator.is_llm_available()

    def test_generate_single_deviation(self, sample_deviation, sample_report):
        """测试生成单个偏离叙事"""
        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        result = generator.generate(sample_deviation, sample_report)

        assert isinstance(result, NarrativeOutput)
        assert result.deviation_id == "dev-001"
        assert result.reason != ""
        assert result.background != ""
        assert result.risk_level != ""
        assert result.suggestion != ""
        assert result.provider == "mock"
        assert result.is_fallback is False

    def test_generate_batch_deviations(self, sample_pathway, sample_patient, sample_report):
        """测试批量生成偏离叙事"""
        deviations = [
            Deviation(
                deviation_id="dev-001",
                deviation_type=DeviationType.MISSING,
                description="遗漏腹部CT",
                timing=1,
                severity=Severity.MEDIUM,
                pathway_item=sample_pathway.items[1],  # 腹部CT
            ),
            Deviation(
                deviation_id="dev-002",
                deviation_type=DeviationType.WRONG_TIMING,
                description="阑尾切除术执行延迟",
                timing=3,
                severity=Severity.HIGH,
                pathway_item=sample_pathway.items[2],  # 阑尾切除术
            ),
        ]

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        results = generator.generate_batch(deviations, sample_report)

        assert len(results) == 2
        assert results[0].deviation_id == "dev-001"
        assert results[1].deviation_id == "dev-002"
        assert all(isinstance(r, NarrativeOutput) for r in results)

    def test_generate_with_fallback_on_error(self, sample_deviation, sample_report):
        """测试 LLM 调用失败时降级到规则引擎"""
        # 创建一个会失败的 provider
        class FailingProvider:
            def get_provider_name(self):
                return "failing"
            def generate(self, prompt, schema):
                raise Exception("API Error")

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        generator._provider = FailingProvider()

        result = generator.generate(sample_deviation, sample_report)

        assert result.is_fallback is True
        assert result.provider == "rule_engine"
        assert result.reason != ""

    def test_set_provider(self):
        """测试切换 Provider"""
        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        generator.set_provider(LLMProvider.MOCK)
        assert isinstance(generator._provider, MockProvider)


class TestNarrativeOutput:
    """叙事输出测试"""

    def test_narrative_output_to_dict(self):
        """测试转换为字典"""
        output = NarrativeOutput(
            deviation_id="dev-001",
            reason="测试原因",
            background="测试背景",
            risk_level="中等风险",
            suggestion="测试建议",
            provider="mock",
            is_fallback=False,
        )

        result = output.to_dict()

        assert result["deviation_id"] == "dev-001"
        assert result["reason"] == "测试原因"
        assert result["background"] == "测试背景"
        assert result["risk_level"] == "中等风险"
        assert result["suggestion"] == "测试建议"
        assert result["provider"] == "mock"
        assert result["is_fallback"] is False


class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_generate_narrative(self, sample_deviation, sample_report):
        """测试便捷函数 generate_narrative"""
        result = generate_narrative(sample_deviation, sample_report, provider=LLMProvider.MOCK)

        assert isinstance(result, NarrativeOutput)
        assert result.deviation_id == "dev-001"

    def test_generate_narratives_batch(self, sample_pathway, sample_patient, sample_report):
        """测试便捷函数 generate_narratives_batch"""
        deviations = [
            Deviation(
                deviation_id="dev-001",
                deviation_type=DeviationType.MISSING,
                description="遗漏项目",
                timing=1,
                severity=Severity.MEDIUM,
            ),
        ]

        results = generate_narratives_batch(deviations, sample_report, provider=LLMProvider.MOCK)

        assert len(results) == 1
        assert isinstance(results[0], NarrativeOutput)


class TestJSONSchemaOutput:
    """JSON Schema 输出测试"""

    def test_schema_structure(self):
        """测试 Schema 结构正确"""
        schema = NarrativeGenerator.OUTPUT_SCHEMA

        assert schema["type"] == "object"
        assert "properties" in schema
        assert "reason" in schema["properties"]
        assert "background" in schema["properties"]
        assert "risk_level" in schema["properties"]
        assert "suggestion" in schema["properties"]

        # 验证 required 字段
        assert "required" in schema
        assert "reason" in schema["required"]
        assert "background" in schema["required"]
        assert "risk_level" in schema["required"]
        assert "suggestion" in schema["required"]


class TestDeviationTypeNarratives:
    """偏离类型对应的叙事内容正确性测试"""

    def test_missing_item_narrative(self, sample_pathway, sample_patient):
        """测试遗漏项目的叙事内容"""
        deviation = Deviation(
            deviation_id="dev-missing",
            deviation_type=DeviationType.MISSING,
            description="遗漏腹部CT检查",
            timing=1,
            severity=Severity.MEDIUM,
            pathway_item=sample_pathway.items[1],  # 腹部CT
        )

        report = DeviationReport(
            patient=sample_patient,
            pathway=sample_pathway,
            deviations=[deviation],
            total_deviations=1,
            high_severity_count=0,
            medium_severity_count=1,
            low_severity_count=0,
        )

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        result = generator.generate(deviation, report)

        # 验证叙事内容非空
        assert len(result.reason) > 0
        assert len(result.background) > 0
        assert len(result.risk_level) > 0
        assert len(result.suggestion) > 0

    def test_extra_item_narrative(self, sample_pathway, sample_patient):
        """测试额外项目的叙事内容"""
        extra_item = ExecutedItem(
            name="心电图检查",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=10,
        )
        patient_with_extra = PatientRecord(
            patient_id="P002",
            name="李四",
            age=50,
            gender="男",
            admission_date=date(2024, 1, 15),
            diagnosis=["急性阑尾炎"],
            pathway_id="pathway-001",
            executed_items=[
                ExecutedItem(
                    name="血常规检查",
                    item_type=PathwayItemType.LAB_TEST,
                    execution_day=1,
                    order=1,
                ),
                ExecutedItem(
                    name="腹部CT",
                    item_type=PathwayItemType.EXAMINATION,
                    execution_day=1,
                    order=2,
                ),
                extra_item,
            ],
        )

        deviation = Deviation(
            deviation_id="dev-extra",
            deviation_type=DeviationType.EXTRA,
            description="执行了路径外项目：心电图检查",
            timing=1,
            severity=Severity.LOW,
            patient_item=extra_item,
        )

        report = DeviationReport(
            patient=patient_with_extra,
            pathway=sample_pathway,
            deviations=[deviation],
            total_deviations=1,
            high_severity_count=0,
            medium_severity_count=0,
            low_severity_count=1,
        )

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        result = generator.generate(deviation, report)

        # 验证叙事内容非空
        assert len(result.reason) > 0
        assert len(result.background) > 0
        assert len(result.risk_level) > 0
        assert len(result.suggestion) > 0

    def test_wrong_timing_narrative(self, sample_pathway, sample_patient):
        """测试时机错误的叙事内容"""
        deviation = Deviation(
            deviation_id="dev-timing",
            deviation_type=DeviationType.WRONG_TIMING,
            description="阑尾切除术延迟执行",
            timing=3,
            severity=Severity.HIGH,
            pathway_item=sample_pathway.items[2],  # 阑尾切除术
        )

        report = DeviationReport(
            patient=sample_patient,
            pathway=sample_pathway,
            deviations=[deviation],
            total_deviations=1,
            high_severity_count=1,
            medium_severity_count=0,
            low_severity_count=0,
        )

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        result = generator.generate(deviation, report)

        # 验证叙事内容非空
        assert len(result.reason) > 0
        assert len(result.background) > 0
        assert len(result.risk_level) > 0
        assert len(result.suggestion) > 0


class TestMockModeOutput:
    """Mock 模式输出格式测试"""

    def test_mock_output_has_required_fields(self):
        """测试 Mock 模式输出包含所有必需字段"""
        provider = MockProvider()
        result = provider.generate("测试", NarrativeGenerator.OUTPUT_SCHEMA)

        assert "reason" in result
        assert "background" in result
        assert "risk_level" in result
        assert "suggestion" in result

    def test_mock_output_types(self):
        """测试 Mock 模式输出字段类型"""
        provider = MockProvider()
        result = provider.generate("遗漏项目测试", NarrativeGenerator.OUTPUT_SCHEMA)

        assert isinstance(result["reason"], str)
        assert isinstance(result["background"], str)
        assert isinstance(result["risk_level"], str)
        assert isinstance(result["suggestion"], str)

    def test_mock_output_not_empty(self):
        """测试 Mock 模式输出内容非空"""
        provider = MockProvider()
        result = provider.generate("遗漏项目", NarrativeGenerator.OUTPUT_SCHEMA)

        assert len(result["reason"]) > 0
        assert len(result["background"]) > 0
        assert len(result["risk_level"]) > 0
        assert len(result["suggestion"]) > 0


class TestAPIFailureFallback:
    """API 失败降级处理测试"""

    def test_openai_failure_fallback_to_rule_engine(self, sample_deviation, sample_report):
        """测试 OpenAI API 失败时降级到规则引擎"""
        class FailingOpenAIProvider:
            def get_provider_name(self):
                return "openai/gpt-4o-mini"
            def generate(self, prompt, schema):
                raise Exception("OpenAI API Error: rate limit exceeded")

        generator = NarrativeGenerator(provider=LLMProvider.OPENAI)
        generator._provider = FailingOpenAIProvider()

        result = generator.generate(sample_deviation, sample_report)

        assert result.is_fallback is True
        assert result.provider == "rule_engine"
        assert result.deviation_id == sample_deviation.deviation_id

    def test_claude_failure_fallback_to_rule_engine(self, sample_deviation, sample_report):
        """测试 Claude API 失败时降级到规则引擎"""
        class FailingClaudeProvider:
            def get_provider_name(self):
                return "claude/claude-sonnet-4-20250514"
            def generate(self, prompt, schema):
                raise Exception("Claude API Error: connection timeout")

        generator = NarrativeGenerator(provider=LLMProvider.CLAUDE)
        generator._provider = FailingClaudeProvider()

        result = generator.generate(sample_deviation, sample_report)

        assert result.is_fallback is True
        assert result.provider == "rule_engine"
        assert result.deviation_id == sample_deviation.deviation_id


class TestBatchNarrativeGeneration:
    """批量叙事生成测试"""

    def test_batch_generation_order_preserved(self, sample_pathway, sample_patient, sample_report):
        """测试批量生成保持偏离顺序"""
        deviations = [
            Deviation(
                deviation_id="dev-001",
                deviation_type=DeviationType.MISSING,
                description="遗漏1",
                timing=1,
                severity=Severity.LOW,
            ),
            Deviation(
                deviation_id="dev-002",
                deviation_type=DeviationType.EXTRA,
                description="额外1",
                timing=1,
                severity=Severity.MEDIUM,
            ),
            Deviation(
                deviation_id="dev-003",
                deviation_type=DeviationType.WRONG_TIMING,
                description="时机错误1",
                timing=2,
                severity=Severity.HIGH,
            ),
        ]

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        results = generator.generate_batch(deviations, sample_report)

        assert len(results) == 3
        assert results[0].deviation_id == "dev-001"
        assert results[1].deviation_id == "dev-002"
        assert results[2].deviation_id == "dev-003"

    def test_empty_batch(self, sample_report):
        """测试空批量生成"""
        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        results = generator.generate_batch([], sample_report)

        assert len(results) == 0

    def test_batch_all_fallback(self, sample_report):
        """测试批量生成中全部降级"""
        class AlwaysFailingProvider:
            def get_provider_name(self):
                return "failing"
            def generate(self, prompt, schema):
                raise Exception("Always failing")

        deviations = [
            Deviation(
                deviation_id="dev-001",
                deviation_type=DeviationType.MISSING,
                description="遗漏",
                timing=1,
                severity=Severity.MEDIUM,
            ),
            Deviation(
                deviation_id="dev-002",
                deviation_type=DeviationType.EXTRA,
                description="额外",
                timing=1,
                severity=Severity.LOW,
            ),
        ]

        generator = NarrativeGenerator(provider=LLMProvider.MOCK)
        generator._provider = AlwaysFailingProvider()

        results = generator.generate_batch(deviations, sample_report)

        assert len(results) == 2
        assert all(r.is_fallback for r in results)
        assert all(r.provider == "rule_engine" for r in results)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])