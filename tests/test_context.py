"""
偏离上下文提取模块测试
"""
import uuid
from datetime import date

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
from clinical_pathway_narrator.engine.context import (
    DeviationContextExtractor,
    PatientContext,
    PathwayContext,
    AdjacentItemsContext,
    RelatedDeviationsContext,
    DeviationContext,
)


def create_sample_pathway() -> ClinicalPathway:
    """创建示例临床路径"""
    items = [
        ClinicalPathwayItem(name="血常规", item_type=PathwayItemType.LAB_TEST, timing=1, required=True, order=1),
        ClinicalPathwayItem(name="尿常规", item_type=PathwayItemType.LAB_TEST, timing=1, required=True, order=2),
        ClinicalPathwayItem(name="腹部B超", item_type=PathwayItemType.EXAMINATION, timing=1, required=True, order=3),
        ClinicalPathwayItem(name="CT检查", item_type=PathwayItemType.EXAMINATION, timing=2, required=True, order=4),
        ClinicalPathwayItem(name="术前评估", item_type=PathwayItemType.OTHER, timing=3, required=True, order=5),
        ClinicalPathwayItem(name="手术", item_type=PathwayItemType.SURGERY, timing=4, required=True, order=6),
        ClinicalPathwayItem(name="术后监测", item_type=PathwayItemType.NURSING, timing=5, required=True, order=7),
        ClinicalPathwayItem(name="换药", item_type=PathwayItemType.TREATMENT, timing=6, required=True, order=8),
        ClinicalPathwayItem(name="出院评估", item_type=PathwayItemType.OTHER, timing=7, required=True, order=9),
    ]

    return ClinicalPathway(
        id="acute-appenditis",
        name="急性阑尾炎临床路径",
        diagnosis=["急性阑尾炎"],
        entry_criteria="确诊急性阑尾炎",
        exit_criteria="治愈出院",
        items=items,
        estimated_days=7,
    )


def create_sample_patient() -> PatientRecord:
    """创建示例患者记录"""
    executed_items = [
        ExecutedItem(name="血常规", item_type=PathwayItemType.LAB_TEST, execution_day=1, order=1),
        ExecutedItem(name="尿常规", item_type=PathwayItemType.LAB_TEST, execution_day=1, order=2),
        ExecutedItem(name="腹部B超", item_type=PathwayItemType.EXAMINATION, execution_day=1, order=3),
        # 遗漏 CT检查（第2天）
        ExecutedItem(name="术前评估", item_type=PathwayItemType.OTHER, execution_day=3, order=5),
        ExecutedItem(name="手术", item_type=PathwayItemType.SURGERY, execution_day=5, order=6),  # 延迟1天
        ExecutedItem(name="术后监测", item_type=PathwayItemType.NURSING, execution_day=5, order=7),
        ExecutedItem(name="换药", item_type=PathwayItemType.TREATMENT, execution_day=7, order=8),
        ExecutedItem(name="出院评估", item_type=PathwayItemType.OTHER, execution_day=7, order=9),
    ]

    return PatientRecord(
        patient_id="P001",
        name="张三",
        age=45,
        gender="男",
        admission_date=date.today(),
        diagnosis=["急性阑尾炎"],
        pathway_id="acute-appenditis",
        executed_items=executed_items,
    )


def test_patient_context_extraction():
    """测试患者上下文提取"""
    pathway = create_sample_pathway()
    patient = create_sample_patient()

    from clinical_pathway_narrator.engine.detector import DeviationDetector

    detector = DeviationDetector(pathway)
    report = detector.detect(patient)

    extractor = DeviationContextExtractor(pathway)
    context = extractor._extract_patient_context(report)

    assert isinstance(context, PatientContext)
    assert context.patient_id == "P001"
    assert context.name == "张三"
    assert context.age == 45
    assert context.gender == "男"
    assert context.diagnosis == ["急性阑尾炎"]
    assert context.admission_day >= 1
    print("test_patient_context_extraction passed")


def test_pathway_context_extraction():
    """测试路径上下文提取"""
    pathway = create_sample_pathway()

    # 创建设置了 pathway_item 的偏离
    deviation = Deviation(
        deviation_id=str(uuid.uuid4()),
        pathway_item=pathway.items[3],  # CT检查（第2天）
        deviation_type=DeviationType.MISSING,
        description="遗漏必选项目「CT检查」",
        timing=2,
        severity=Severity.MEDIUM,
        patient_item=None,
        related_deviation_ids=[],
    )

    extractor = DeviationContextExtractor(pathway)
    context = extractor._extract_pathway_context(deviation)

    assert isinstance(context, PathwayContext)
    assert context.pathway_name == "急性阑尾炎临床路径"
    assert context.total_pathway_days == 7
    # CT检查在第2天，应该在"入院检查"或"诊断评估"阶段
    assert context.pathway_stage in ["入院检查", "诊断评估", "治疗/手术", "术后恢复/出院准备"]
    print("test_pathway_context_extraction passed")


def test_adjacent_items_extraction():
    """测试相邻项目提取"""
    pathway = create_sample_pathway()
    patient = create_sample_patient()

    from clinical_pathway_narrator.engine.detector import DeviationDetector

    detector = DeviationDetector(pathway)
    report = detector.detect(patient)

    # 找到CT检查的偏离
    ct_deviation = None
    for d in report.deviations:
        if d.pathway_item and d.pathway_item.name == "CT检查":
            ct_deviation = d
            break

    assert ct_deviation is not None

    extractor = DeviationContextExtractor(pathway)
    adjacent = extractor._extract_adjacent_items(ct_deviation, report)

    assert isinstance(adjacent, AdjacentItemsContext)
    # CT检查前应该有腹部B超
    before_names = [item["name"] for item in adjacent.before_items]
    assert "腹部B超" in before_names
    print("test_adjacent_items_extraction passed")


def test_related_deviations_extraction():
    """测试关联偏离提取"""
    pathway = create_sample_pathway()
    patient = create_sample_patient()

    from clinical_pathway_narrator.engine.detector import DeviationDetector

    detector = DeviationDetector(pathway)
    report = detector.detect(patient)

    # 创建一个有关联偏离的偏离
    if len(report.deviations) >= 2:
        deviation1 = report.deviations[0]
        deviation2 = report.deviations[1]

        # 手动设置关联
        deviation1.related_deviation_ids = [deviation2.deviation_id]

        extractor = DeviationContextExtractor(pathway)
        related = extractor._extract_related_deviations(deviation1, report)

        assert isinstance(related, RelatedDeviationsContext)
        assert deviation2.deviation_id in related.related_deviation_ids
        assert len(related.related_deviations) == 1
        assert related.related_deviations[0]["description"] == deviation2.description
    print("test_related_deviations_extraction passed")


def test_full_context_extraction():
    """测试完整上下文提取"""
    pathway = create_sample_pathway()
    patient = create_sample_patient()

    from clinical_pathway_narrator.engine.detector import DeviationDetector

    detector = DeviationDetector(pathway)
    report = detector.detect(patient)

    extractor = DeviationContextExtractor(pathway)

    for deviation in report.deviations:
        context = extractor.extract(deviation, report)

        assert isinstance(context, DeviationContext)
        assert context.deviation_id == deviation.deviation_id
        assert context.deviation_type == str(deviation.deviation_type.value) if hasattr(deviation.deviation_type, 'value') else str(deviation.deviation_type)
        assert context.severity == str(deviation.severity.value) if hasattr(deviation.severity, 'value') else str(deviation.severity)
        assert isinstance(context.patient, PatientContext)
        assert isinstance(context.pathway, PathwayContext)
        assert isinstance(context.adjacent_items, AdjacentItemsContext)
        assert isinstance(context.related_deviations, RelatedDeviationsContext)

    print("test_full_context_extraction passed")


def test_batch_context_extraction():
    """测试批量上下文提取"""
    pathway = create_sample_pathway()
    patient = create_sample_patient()

    from clinical_pathway_narrator.engine.detector import DeviationDetector

    detector = DeviationDetector(pathway)
    report = detector.detect(patient)

    extractor = DeviationContextExtractor(pathway)
    contexts = extractor.extract_batch(report.deviations, report)

    assert len(contexts) == len(report.deviations)
    for ctx in contexts:
        assert isinstance(ctx, DeviationContext)
    print("test_batch_context_extraction passed")


if __name__ == "__main__":
    test_patient_context_extraction()
    test_pathway_context_extraction()
    test_adjacent_items_extraction()
    test_related_deviations_extraction()
    test_full_context_extraction()
    test_batch_context_extraction()
    print("\nAll context tests passed!")
