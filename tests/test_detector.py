"""
偏离检测引擎单元测试
覆盖：遗漏项目检测、额外项目检测、顺序错误检测、时机错误检测、批量检测
"""
import pytest
from datetime import date

from clinical_pathway_narrator.data.models import (
    ClinicalPathway,
    ClinicalPathwayItem,
    PatientRecord,
    ExecutedItem,
    DeviationType,
    Severity,
    PathwayItemType,
)
from clinical_pathway_narrator.engine.detector import (
    DeviationDetector,
    detect_deviations,
    detect_deviations_batch,
)


@pytest.fixture
def sample_pathway():
    """创建示例临床路径（急性阑尾炎）"""
    items = [
        ClinicalPathwayItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            timing=1,
            required=True,
            order=1,
        ),
        ClinicalPathwayItem(
            name="尿常规检查",
            item_type=PathwayItemType.LAB_TEST,
            timing=1,
            required=True,
            order=2,
        ),
        ClinicalPathwayItem(
            name="腹部超声",
            item_type=PathwayItemType.EXAMINATION,
            timing=1,
            required=True,
            order=3,
        ),
        ClinicalPathwayItem(
            name="静脉补液",
            item_type=PathwayItemType.MEDICATION,
            timing=1,
            required=True,
            order=4,
        ),
        ClinicalPathwayItem(
            name="腹部CT",
            item_type=PathwayItemType.EXAMINATION,
            timing=2,
            required=False,
            order=5,
        ),
        ClinicalPathwayItem(
            name="阑尾切除术",
            item_type=PathwayItemType.SURGERY,
            timing=3,
            required=True,
            order=6,
        ),
        ClinicalPathwayItem(
            name="术后抗感染",
            item_type=PathwayItemType.MEDICATION,
            timing=3,
            required=True,
            order=7,
        ),
        ClinicalPathwayItem(
            name="切口换药",
            item_type=PathwayItemType.NURSING,
            timing=5,
            required=True,
            order=8,
        ),
        ClinicalPathwayItem(
            name="出院评估",
            item_type=PathwayItemType.OTHER,
            timing=7,
            required=True,
            order=9,
        ),
    ]

    return ClinicalPathway(
        id="CW001",
        name="急性阑尾炎临床路径",
        diagnosis=["急性阑尾炎"],
        entry_criteria="符合急性阑尾炎诊断标准",
        exit_criteria="患者可出院",
        items=items,
        estimated_days=7,
    )


@pytest.fixture
def normal_patient():
    """创建合规患者（无偏离）"""
    executed_items = [
        ExecutedItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=1,
        ),
        ExecutedItem(
            name="尿常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=2,
        ),
        ExecutedItem(
            name="腹部超声",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=3,
        ),
        ExecutedItem(
            name="静脉补液",
            item_type=PathwayItemType.MEDICATION,
            execution_day=1,
            order=4,
        ),
        ExecutedItem(
            name="阑尾切除术",
            item_type=PathwayItemType.SURGERY,
            execution_day=3,
            order=5,
        ),
        ExecutedItem(
            name="术后抗感染",
            item_type=PathwayItemType.MEDICATION,
            execution_day=3,
            order=6,
        ),
        ExecutedItem(
            name="切口换药",
            item_type=PathwayItemType.NURSING,
            execution_day=5,
            order=7,
        ),
        ExecutedItem(
            name="出院评估",
            item_type=PathwayItemType.OTHER,
            execution_day=7,
            order=8,
        ),
    ]

    return PatientRecord(
        patient_id="P001",
        name="张三",
        age=35,
        gender="男",
        admission_date=date(2026, 3, 1),
        diagnosis=["急性阑尾炎"],
        pathway_id="CW001",
        executed_items=executed_items,
    )


@pytest.fixture
def patient_with_missing_items():
    """创建有遗漏项目的患者"""
    executed_items = [
        # 遗漏了尿常规检查
        ExecutedItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=1,
        ),
        ExecutedItem(
            name="腹部超声",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=2,
        ),
        # 遗漏了静脉补液
        ExecutedItem(
            name="阑尾切除术",
            item_type=PathwayItemType.SURGERY,
            execution_day=3,
            order=3,
        ),
        ExecutedItem(
            name="术后抗感染",
            item_type=PathwayItemType.MEDICATION,
            execution_day=3,
            order=4,
        ),
    ]

    return PatientRecord(
        patient_id="P002",
        name="李四",
        age=40,
        gender="女",
        admission_date=date(2026, 3, 2),
        diagnosis=["急性阑尾炎"],
        pathway_id="CW001",
        executed_items=executed_items,
    )


@pytest.fixture
def patient_with_extra_items():
    """创建有额外项目的患者"""
    executed_items = [
        ExecutedItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=1,
        ),
        ExecutedItem(
            name="尿常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=2,
        ),
        ExecutedItem(
            name="腹部超声",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=3,
        ),
        ExecutedItem(
            name="静脉补液",
            item_type=PathwayItemType.MEDICATION,
            execution_day=1,
            order=4,
        ),
        # 心电图检查是路径外项目
        ExecutedItem(
            name="心电图检查",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=5,
        ),
        ExecutedItem(
            name="阑尾切除术",
            item_type=PathwayItemType.SURGERY,
            execution_day=3,
            order=6,
        ),
    ]

    return PatientRecord(
        patient_id="P003",
        name="王五",
        age=50,
        gender="男",
        admission_date=date(2026, 3, 3),
        diagnosis=["急性阑尾炎"],
        pathway_id="CW001",
        executed_items=executed_items,
    )


@pytest.fixture
def patient_with_timing_errors():
    """创建有时机错误的患者"""
    executed_items = [
        ExecutedItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=1,
        ),
        ExecutedItem(
            name="尿常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=2,
        ),
        ExecutedItem(
            name="腹部超声",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=3,
        ),
        ExecutedItem(
            name="静脉补液",
            item_type=PathwayItemType.MEDICATION,
            execution_day=1,
            order=4,
        ),
        # 阑尾切除术延迟2天（第3天→第5天），超过关键项目允许的1天偏差
        ExecutedItem(
            name="阑尾切除术",
            item_type=PathwayItemType.SURGERY,
            execution_day=5,
            order=5,
        ),
        # 术后抗感染随手术延迟
        ExecutedItem(
            name="术后抗感染",
            item_type=PathwayItemType.MEDICATION,
            execution_day=5,
            order=6,
        ),
        ExecutedItem(
            name="切口换药",
            item_type=PathwayItemType.NURSING,
            execution_day=5,
            order=7,
        ),
        ExecutedItem(
            name="出院评估",
            item_type=PathwayItemType.OTHER,
            execution_day=7,
            order=8,
        ),
    ]

    return PatientRecord(
        patient_id="P004",
        name="赵六",
        age=45,
        gender="男",
        admission_date=date(2026, 3, 4),
        diagnosis=["急性阑尾炎"],
        pathway_id="CW001",
        executed_items=executed_items,
    )


@pytest.fixture
def patient_with_order_errors():
    """创建有顺序错误的患者"""
    executed_items = [
        ExecutedItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=1,
        ),
        # 尿常规和腹部超声顺序颠倒（路径中尿常规=order2, 腹部超声=order3）
        ExecutedItem(
            name="腹部超声",
            item_type=PathwayItemType.EXAMINATION,
            execution_day=1,
            order=2,  # 实际执行顺序：超声在前
        ),
        ExecutedItem(
            name="尿常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=3,  # 实际执行顺序：尿常规在后
        ),
        ExecutedItem(
            name="静脉补液",
            item_type=PathwayItemType.MEDICATION,
            execution_day=1,
            order=4,
        ),
        ExecutedItem(
            name="阑尾切除术",
            item_type=PathwayItemType.SURGERY,
            execution_day=3,
            order=5,
        ),
        ExecutedItem(
            name="术后抗感染",
            item_type=PathwayItemType.MEDICATION,
            execution_day=3,
            order=6,
        ),
        ExecutedItem(
            name="切口换药",
            item_type=PathwayItemType.NURSING,
            execution_day=5,
            order=7,
        ),
        ExecutedItem(
            name="出院评估",
            item_type=PathwayItemType.OTHER,
            execution_day=7,
            order=8,
        ),
    ]

    return PatientRecord(
        patient_id="P005",
        name="钱七",
        age=38,
        gender="女",
        admission_date=date(2026, 3, 5),
        diagnosis=["急性阑尾炎"],
        pathway_id="CW001",
        executed_items=executed_items,
    )


class TestMissingItemDetection:
    """遗漏项目检测测试"""

    def test_missing_required_item(self, sample_pathway, patient_with_missing_items):
        """测试必选项目遗漏检测"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_missing_items)

        missing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.MISSING
        ]
        assert len(missing_deviations) >= 2

        missing_names = [d.description for d in missing_deviations]
        assert any("尿常规" in name for name in missing_names)
        assert any("静脉补液" in name for name in missing_names)

    def test_missing_non_required_item_no_deviation(self, sample_pathway, normal_patient):
        """测试非必选项目遗漏不产生偏离"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(normal_patient)

        # 腹部CT是非必选项目，正常患者没做不应该算偏离
        missing_deviations = [
            d for d in report.deviations
            if d.deviation_type == DeviationType.MISSING and "腹部CT" in d.description
        ]
        assert len(missing_deviations) == 0

    def test_missing_critical_item_high_severity(self, sample_pathway, patient_with_missing_items):
        """测试关键项目遗漏为高风险"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_missing_items)

        # 静脉补液是MEDICATION类型，属于关键项目
        for deviation in report.deviations:
            if deviation.deviation_type == DeviationType.MISSING:
                if deviation.pathway_item and deviation.pathway_item.name == "静脉补液":
                    assert deviation.severity in [Severity.HIGH, Severity.MEDIUM]

    def test_missing_surgery_high_severity(self):
        """测试手术遗漏为高风险"""
        pathway = ClinicalPathway(
            id="CW002",
            name="测试路径",
            diagnosis=["测试"],
            entry_criteria="",
            exit_criteria="",
            items=[
                ClinicalPathwayItem(
                    name="手术",
                    item_type=PathwayItemType.SURGERY,
                    timing=1,
                    required=True,
                    order=1,
                ),
            ],
        )
        patient = PatientRecord(
            patient_id="P100",
            diagnosis=["测试"],
            pathway_id="CW002",
            executed_items=[],  # 遗漏了手术
        )

        detector = DeviationDetector(pathway)
        report = detector.detect(patient)

        assert len(report.deviations) == 1
        assert report.deviations[0].deviation_type == DeviationType.MISSING
        assert report.deviations[0].severity == Severity.HIGH


class TestExtraItemDetection:
    """额外项目检测测试"""

    def test_extra_item_detected(self, sample_pathway, patient_with_extra_items):
        """测试额外项目检测"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_extra_items)

        extra_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.EXTRA
        ]
        assert len(extra_deviations) >= 1

        extra_names = [d.description for d in extra_deviations]
        assert any("心电图" in name for name in extra_names)

    def test_extra_critical_item_medium_severity(self, sample_pathway, patient_with_extra_items):
        """测试额外关键项目为中风险"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_extra_items)

        extra_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.EXTRA
        ]
        for deviation in extra_deviations:
            if deviation.patient_item and deviation.patient_item.item_type in [
                PathwayItemType.SURGERY,
                PathwayItemType.MEDICATION,
                PathwayItemType.TREATMENT,
            ]:
                assert deviation.severity in [Severity.MEDIUM, Severity.HIGH]


class TestOrderErrorDetection:
    """顺序错误检测测试"""

    def test_wrong_order_detected(self, sample_pathway, patient_with_order_errors):
        """测试顺序错误检测"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_order_errors)

        order_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_ORDER
        ]
        assert len(order_deviations) >= 1

        order_names = [d.description for d in order_deviations]
        # 应该检测到尿常规和腹部超声的顺序错误
        assert any("尿常规" in name or "腹部超声" in name for name in order_names)

    def test_correct_order_no_deviation(self, sample_pathway, normal_patient):
        """测试正确顺序不产生偏离"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(normal_patient)

        order_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_ORDER
        ]
        assert len(order_deviations) == 0

    def test_order_error_critical_high_severity(self, sample_pathway, patient_with_order_errors):
        """测试关键项目顺序错误为高风险"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_order_errors)

        order_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_ORDER
        ]
        for deviation in order_deviations:
            if deviation.pathway_item and deviation.pathway_item.item_type in [
                PathwayItemType.SURGERY,
                PathwayItemType.MEDICATION,
                PathwayItemType.TREATMENT,
            ]:
                assert deviation.severity in [Severity.HIGH, Severity.MEDIUM]


class TestTimingErrorDetection:
    """时机错误检测测试"""

    def test_timing_error_detected(self, sample_pathway, patient_with_timing_errors):
        """测试时机错误检测"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_timing_errors)

        timing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_TIMING
        ]
        assert len(timing_deviations) >= 1

        timing_names = [d.description for d in timing_deviations]
        assert any("阑尾切除术" in name for name in timing_names)

    def test_timing_within_allowed_range_no_deviation(self, sample_pathway, normal_patient):
        """测试时机在允许范围内不产生偏离"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(normal_patient)

        timing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_TIMING
        ]
        assert len(timing_deviations) == 0

    def test_critical_item_timing_error_high_severity(self, sample_pathway, patient_with_timing_errors):
        """测试关键项目时机错误为高风险"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_timing_errors)

        timing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_TIMING
        ]
        for deviation in timing_deviations:
            if deviation.pathway_item and deviation.pathway_item.item_type in [
                PathwayItemType.SURGERY,
                PathwayItemType.MEDICATION,
                PathwayItemType.TREATMENT,
            ]:
                assert deviation.severity == Severity.HIGH

    def test_early_timing_error(self):
        """测试时机提前错误"""
        pathway = ClinicalPathway(
            id="CW003",
            name="测试路径",
            diagnosis=["测试"],
            entry_criteria="",
            exit_criteria="",
            items=[
                ClinicalPathwayItem(
                    name="检查",
                    item_type=PathwayItemType.EXAMINATION,
                    timing=5,  # 计划第5天
                    required=True,
                    order=1,
                ),
            ],
        )
        patient = PatientRecord(
            patient_id="P101",
            diagnosis=["测试"],
            pathway_id="CW003",
            executed_items=[
                ExecutedItem(
                    name="检查",
                    item_type=PathwayItemType.EXAMINATION,
                    execution_day=1,  # 提前到第1天（偏差4天，超过允许的2天）
                    order=1,
                ),
            ],
        )

        detector = DeviationDetector(pathway)
        report = detector.detect(patient)

        timing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_TIMING
        ]
        assert len(timing_deviations) == 1
        assert "提前" in timing_deviations[0].description

    def test_delayed_timing_error(self):
        """测试时机延迟错误"""
        pathway = ClinicalPathway(
            id="CW004",
            name="测试路径",
            diagnosis=["测试"],
            entry_criteria="",
            exit_criteria="",
            items=[
                ClinicalPathwayItem(
                    name="检查",
                    item_type=PathwayItemType.EXAMINATION,
                    timing=1,
                    required=True,
                    order=1,
                ),
            ],
        )
        patient = PatientRecord(
            patient_id="P102",
            diagnosis=["测试"],
            pathway_id="CW004",
            executed_items=[
                ExecutedItem(
                    name="检查",
                    item_type=PathwayItemType.EXAMINATION,
                    execution_day=4,  # 延迟到第4天
                    order=1,
                ),
            ],
        )

        detector = DeviationDetector(pathway)
        report = detector.detect(patient)

        timing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.WRONG_TIMING
        ]
        assert len(timing_deviations) == 1
        assert "延迟" in timing_deviations[0].description


class TestBatchDetection:
    """批量检测测试"""

    def test_batch_detection_multiple_patients(
        self,
        sample_pathway,
        normal_patient,
        patient_with_missing_items,
        patient_with_extra_items,
    ):
        """测试多患者批量检测"""
        patients = [normal_patient, patient_with_missing_items, patient_with_extra_items]
        detector = DeviationDetector(sample_pathway)
        reports = detector.detect_batch(patients)

        assert len(reports) == 3
        assert reports[0].total_deviations == 0
        assert reports[1].total_deviations >= 2
        assert reports[2].total_deviations >= 1

    def test_batch_empty_patient_list(self, sample_pathway):
        """测试空患者列表"""
        detector = DeviationDetector(sample_pathway)
        reports = detector.detect_batch([])

        assert len(reports) == 0


class TestSimilarityMatching:
    """名称相似度匹配测试"""

    def test_exact_match(self, sample_pathway):
        """测试精确匹配"""
        detector = DeviationDetector(sample_pathway)

        matched = detector._find_matching_item(
            "血常规检查",
            [
                ExecutedItem(
                    name="血常规检查",
                    item_type=PathwayItemType.LAB_TEST,
                    execution_day=1,
                    order=1,
                )
            ],
        )

        assert matched is not None
        assert matched.name == "血常规检查"

    def test_similar_name_match(self, sample_pathway):
        """测试相似名称匹配（阈值0.75）"""
        detector = DeviationDetector(sample_pathway)

        # "血常规检" (4 chars) should match "血常规检查" (5 chars)
        # similarity = 4/5 = 0.8 which is above 0.75 threshold
        matched = detector._find_matching_item(
            "血常规检",
            [
                ExecutedItem(
                    name="血常规检查",
                    item_type=PathwayItemType.LAB_TEST,
                    execution_day=1,
                    order=1,
                )
            ],
        )

        assert matched is not None

    def test_no_match_below_threshold(self, sample_pathway):
        """测试低于阈值无匹配"""
        detector = DeviationDetector(sample_pathway)

        matched = detector._find_matching_item(
            "不存在的项目",
            [
                ExecutedItem(
                    name="血常规检查",
                    item_type=PathwayItemType.LAB_TEST,
                    execution_day=1,
                    order=1,
                )
            ],
        )

        assert matched is None

    def test_fuzzy_match_medical_terms(self, sample_pathway):
        """测试医学术语模糊匹配"""
        detector = DeviationDetector(sample_pathway)

        # "血常规检" (4 chars) vs "血常规检查" (5 chars)
        # set("血常规检") = {'血','常','规','检'} = 4
        # set("血常规检查") = {'血','常','规','检','查'} = 5
        # intersection = 4, union = 5, similarity = 0.8 >= 0.75
        matched = detector._find_matching_item(
            "血常规检",
            [
                ExecutedItem(
                    name="血常规检查",
                    item_type=PathwayItemType.LAB_TEST,
                    execution_day=1,
                    order=1,
                )
            ],
        )

        assert matched is not None


class TestNameNormalization:
    """名称规范化测试"""

    def test_normalize_fullwidth_chars(self, sample_pathway):
        """测试全角字符转半角"""
        detector = DeviationDetector(sample_pathway)

        # 全角空格应该被去除
        normalized = detector._normalize_name("血  常  规  检  查")
        assert " " not in normalized

    def test_normalize_lowercase(self, sample_pathway):
        """测试大小写规范化"""
        detector = DeviationDetector(sample_pathway)

        normalized = detector._normalize_name(" BLOOD TEST ")
        assert normalized == "bloodtest"


class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_detect_deviations_single(self, sample_pathway, normal_patient):
        """测试便捷函数检测单个患者"""
        report = detect_deviations(sample_pathway, normal_patient)
        assert report.total_deviations == 0

    def test_detect_deviations_batch(
        self, sample_pathway, normal_patient, patient_with_missing_items
    ):
        """测试便捷函数批量检测"""
        reports = detect_deviations_batch(
            sample_pathway, [normal_patient, patient_with_missing_items]
        )
        assert len(reports) == 2
        assert reports[0].total_deviations == 0
        assert reports[1].total_deviations >= 2


class TestReportSummary:
    """偏离报告汇总测试"""

    def test_report_counts_correct(self, sample_pathway, patient_with_timing_errors):
        """测试报告统计准确性"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_timing_errors)

        assert report.total_deviations == len(report.deviations)
        assert (
            report.high_severity_count
            + report.medium_severity_count
            + report.low_severity_count
            <= report.total_deviations
        )

    def test_report_sorted_by_severity(self, sample_pathway, patient_with_timing_errors):
        """测试偏离按严重程度排序"""
        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient_with_timing_errors)

        severity_order = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2, Severity.INFO: 3}
        for i in range(len(report.deviations) - 1):
            current_severity = severity_order.get(report.deviations[i].severity, 4)
            next_severity = severity_order.get(report.deviations[i + 1].severity, 4)
            assert current_severity <= next_severity


class TestEdgeCases:
    """边界情况测试"""

    def test_empty_pathway(self):
        """测试空路径"""
        pathway = ClinicalPathway(
            id="CW005",
            name="空路径",
            diagnosis=["测试"],
            entry_criteria="",
            exit_criteria="",
            items=[],
        )
        patient = PatientRecord(
            patient_id="P200",
            diagnosis=["测试"],
            pathway_id="CW005",
            executed_items=[
                ExecutedItem(
                    name="检查",
                    item_type=PathwayItemType.EXAMINATION,
                    execution_day=1,
                    order=1,
                ),
            ],
        )

        detector = DeviationDetector(pathway)
        report = detector.detect(patient)

        # 空路径下所有执行项目都是额外的
        extra_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.EXTRA
        ]
        assert len(extra_deviations) == 1

    def test_empty_executed_items(self, sample_pathway):
        """测试无执行项目患者"""
        patient = PatientRecord(
            patient_id="P201",
            name="测试",
            age=30,
            gender="男",
            admission_date=date(2026, 3, 1),
            diagnosis=["急性阑尾炎"],
            pathway_id="CW001",
            executed_items=[],
        )

        detector = DeviationDetector(sample_pathway)
        report = detector.detect(patient)

        # 所有必选项目都应该被报告为遗漏
        missing_deviations = [
            d for d in report.deviations if d.deviation_type == DeviationType.MISSING
        ]
        assert len(missing_deviations) >= 7  # 至少7个必选项目

    def test_single_day_execution(self):
        """测试单日执行"""
        pathway = ClinicalPathway(
            id="CW006",
            name="单日路径",
            diagnosis=["测试"],
            entry_criteria="",
            exit_criteria="",
            items=[
                ClinicalPathwayItem(
                    name="检查1",
                    item_type=PathwayItemType.EXAMINATION,
                    timing=1,
                    required=True,
                    order=1,
                ),
                ClinicalPathwayItem(
                    name="检查2",
                    item_type=PathwayItemType.EXAMINATION,
                    timing=1,
                    required=True,
                    order=2,
                ),
            ],
        )
        patient = PatientRecord(
            patient_id="P202",
            diagnosis=["测试"],
            pathway_id="CW006",
            executed_items=[
                ExecutedItem(
                    name="检查1",
                    item_type=PathwayItemType.EXAMINATION,
                    execution_day=1,
                    order=1,
                ),
                ExecutedItem(
                    name="检查2",
                    item_type=PathwayItemType.EXAMINATION,
                    execution_day=1,
                    order=2,
                ),
            ],
        )

        detector = DeviationDetector(pathway)
        report = detector.detect(patient)

        assert report.total_deviations == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])