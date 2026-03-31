"""
规则引擎单元测试
"""
import pytest
from datetime import date

from clinical_pathway_narrator.data.models import (
    ClinicalPathway,
    ClinicalPathwayItem,
    PatientRecord,
    ExecutedItem,
    Deviation,
    DeviationType,
    Severity,
    PathwayItemType,
)
from clinical_pathway_narrator.engine.rules import (
    RuleEngine,
    RuleMatchResult,
    Rule,
    explain_deviation,
    explain_deviations,
)


@pytest.fixture
def rule_engine():
    """创建规则引擎实例"""
    return RuleEngine()


@pytest.fixture
def sample_pathway():
    """创建示例临床路径"""
    items = [
        ClinicalPathwayItem(
            name="血常规检查", item_type=PathwayItemType.LAB_TEST,
            timing=1, required=True, order=1
        ),
        ClinicalPathwayItem(
            name="腹部CT", item_type=PathwayItemType.EXAMINATION,
            timing=2, required=True, order=2
        ),
        ClinicalPathwayItem(
            name="阑尾切除术", item_type=PathwayItemType.SURGERY,
            timing=3, required=True, order=3
        ),
        ClinicalPathwayItem(
            name="术后抗感染", item_type=PathwayItemType.MEDICATION,
            timing=3, required=True, order=4
        ),
    ]
    return ClinicalPathway(
        id="CW001",
        name="急性阑尾炎临床路径",
        diagnosis=["急性阑尾炎"],
        items=items,
        estimated_days=7,
    )


class TestRuleEngine:
    """规则引擎测试"""

    def test_engine_initialization(self, rule_engine):
        """测试规则引擎初始化"""
        assert rule_engine is not None
        assert len(rule_engine.get_available_rules()) > 0

    def test_match_missing_surgery(self, rule_engine, sample_pathway):
        """测试遗漏手术项目匹配"""
        pathway_item = sample_pathway.items[2]  # 阑尾切除术

        deviation = Deviation(
            deviation_id="D001",
            pathway_item=pathway_item,
            deviation_type=DeviationType.MISSING,
            description="遗漏必选项目「阑尾切除术」，应于第3天执行",
            timing=3,
            severity=Severity.HIGH,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert result.matched is True
        assert result.rule is not None
        assert result.reason != ""
        assert result.suggestion != ""

    def test_match_missing_medication(self, rule_engine, sample_pathway):
        """测试遗漏用药项目匹配"""
        pathway_item = sample_pathway.items[3]  # 术后抗感染

        deviation = Deviation(
            deviation_id="D002",
            pathway_item=pathway_item,
            deviation_type=DeviationType.MISSING,
            description="遗漏必选项目「术后抗感染」，应于第3天执行",
            timing=3,
            severity=Severity.HIGH,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert result.matched is True
        assert result.rule is not None
        assert result.risk_level != ""

    def test_match_missing_lab_test(self, rule_engine, sample_pathway):
        """测试遗漏检验项目匹配"""
        pathway_item = sample_pathway.items[0]  # 血常规检查

        deviation = Deviation(
            deviation_id="D003",
            pathway_item=pathway_item,
            deviation_type=DeviationType.MISSING,
            description="遗漏必选项目「血常规检查」，应于第1天执行",
            timing=1,
            severity=Severity.MEDIUM,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert result.matched is True
        assert result.rule is not None

    def test_match_extra_examination(self, rule_engine, sample_pathway):
        """测试额外检查项目匹配"""
        executed_item = ExecutedItem(
            name="心电图检查",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=10,
        )

        deviation = Deviation(
            deviation_id="D004",
            pathway_item=None,
            deviation_type=DeviationType.EXTRA,
            description="执行了路径外项目「心电图检查」",
            timing=1,
            severity=Severity.LOW,
            patient_item=executed_item,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert result.matched is True
        assert result.rule is not None

    def test_match_wrong_timing_surgery(self, rule_engine, sample_pathway):
        """测试手术时机错误匹配"""
        pathway_item = sample_pathway.items[2]  # 阑尾切除术

        deviation = Deviation(
            deviation_id="D006",
            pathway_item=pathway_item,
            deviation_type=DeviationType.WRONG_TIMING,
            description="「阑尾切除术」执行延迟，应于第3天执行，实际于第5天执行",
            timing=5,
            severity=Severity.HIGH,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert result.matched is True
        assert result.rule is not None
        assert result.risk_level != ""

    def test_match_wrong_order(self, rule_engine, sample_pathway):
        """测试顺序错误匹配"""
        pathway_item = sample_pathway.items[0]

        deviation = Deviation(
            deviation_id="D008",
            pathway_item=pathway_item,
            deviation_type=DeviationType.WRONG_ORDER,
            description="「血常规检查」与「腹部CT」执行顺序与路径不符",
            timing=1,
            severity=Severity.MEDIUM,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert result.matched is True
        assert result.rule is not None


class TestRuleMatchResult:
    """规则匹配结果测试"""

    def test_result_fields(self, rule_engine, sample_pathway):
        """测试匹配结果字段"""
        pathway_item = sample_pathway.items[2]  # 阑尾切除术

        deviation = Deviation(
            deviation_id="D010",
            pathway_item=pathway_item,
            deviation_type=DeviationType.MISSING,
            description="遗漏必选项目「阑尾切除术」",
            timing=3,
            severity=Severity.HIGH,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        assert isinstance(result, RuleMatchResult)
        assert result.matched is not None
        assert isinstance(result.reason, str)
        assert isinstance(result.background, str)
        assert isinstance(result.risk_level, str)
        assert isinstance(result.suggestion, str)

    def test_result_has_content(self, rule_engine, sample_pathway):
        """测试匹配结果有实际内容"""
        pathway_item = sample_pathway.items[2]

        deviation = Deviation(
            deviation_id="D011",
            pathway_item=pathway_item,
            deviation_type=DeviationType.MISSING,
            description="遗漏必选项目「阑尾切除术」",
            timing=3,
            severity=Severity.HIGH,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        # 所有字段都应有内容
        assert len(result.reason) > 0
        assert len(result.background) > 0
        assert len(result.risk_level) > 0
        assert len(result.suggestion) > 0


class TestBatchMatching:
    """批量匹配测试"""

    def test_batch_match(self, rule_engine, sample_pathway):
        """测试批量匹配"""
        deviations = [
            Deviation(
                deviation_id="D012",
                pathway_item=sample_pathway.items[0],
                deviation_type=DeviationType.MISSING,
                description="遗漏血常规检查",
                timing=1,
                severity=Severity.MEDIUM,
                patient_item=None,
                related_deviation_ids=[],
            ),
            Deviation(
                deviation_id="D013",
                pathway_item=sample_pathway.items[2],
                deviation_type=DeviationType.MISSING,
                description="遗漏阑尾切除术",
                timing=3,
                severity=Severity.HIGH,
                patient_item=None,
                related_deviation_ids=[],
            ),
        ]

        results = rule_engine.match_batch(deviations)

        assert len(results) == 2
        assert all(isinstance(r, RuleMatchResult) for r in results)
        assert all(r.matched for r in results)


class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_explain_deviation(self, sample_pathway):
        """测试便捷解释函数"""
        pathway_item = sample_pathway.items[2]

        deviation = Deviation(
            deviation_id="D014",
            pathway_item=pathway_item,
            deviation_type=DeviationType.MISSING,
            description="遗漏阑尾切除术",
            timing=3,
            severity=Severity.HIGH,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = explain_deviation(deviation)

        assert isinstance(result, RuleMatchResult)
        assert result.matched is True

    def test_explain_deviations_batch(self, sample_pathway):
        """测试批量便捷解释函数"""
        deviations = [
            Deviation(
                deviation_id="D015",
                pathway_item=sample_pathway.items[0],
                deviation_type=DeviationType.MISSING,
                description="遗漏血常规检查",
                timing=1,
                severity=Severity.MEDIUM,
                patient_item=None,
                related_deviation_ids=[],
            ),
        ]

        results = explain_deviations(deviations)

        assert len(results) == 1
        assert results[0].matched is True


class TestDefaultFallback:
    """默认兜底测试"""

    def test_unknown_deviation_gets_default(self, rule_engine):
        """测试未知偏离类型获得默认兜底"""
        # 创建一个非常特殊的偏离组合
        deviation = Deviation(
            deviation_id="D016",
            pathway_item=None,
            deviation_type=DeviationType.WRONG_DURATION,
            description="持续时间错误",
            timing=1,
            severity=Severity.INFO,
            patient_item=None,
            related_deviation_ids=[],
        )

        result = rule_engine.match(deviation)

        # 应该返回默认结果
        assert isinstance(result, RuleMatchResult)
        # reason 应该包含默认提示
        assert "该" in result.reason or "规则引擎" in result.reason


class TestAvailableRules:
    """可用规则测试"""

    def test_get_available_rules(self, rule_engine):
        """测试获取可用规则"""
        rules = rule_engine.get_available_rules()

        assert len(rules) > 0
        assert all(isinstance(r, Rule) for r in rules)

        # 验证规则有基本字段
        for rule in rules:
            assert rule.rule_id != ""
            assert rule.name != ""
            assert len(rule.deviation_types) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])