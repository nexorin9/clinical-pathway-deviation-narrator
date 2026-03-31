"""
数据模型单元测试
"""
import pytest
from datetime import date

from clinical_pathway_narrator.data.models import (
    PathwayItemType,
    DeviationType,
    Severity,
    ClinicalPathwayItem,
    ClinicalPathway,
    ExecutedItem,
    PatientRecord,
    Deviation,
    DeviationReport,
)


class TestClinicalPathwayItem:
    """ClinicalPathwayItem 模型测试"""

    def test_create_valid_item(self):
        """测试创建有效路径项目"""
        item = ClinicalPathwayItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            timing=1,
            duration=1,
            required=True,
            order=1
        )
        assert item.name == "血常规检查"
        assert item.item_type == PathwayItemType.LAB_TEST
        assert item.timing == 1
        assert item.required is True

    def test_item_type_enum_values(self):
        """测试项目类型枚举值"""
        item = ClinicalPathwayItem(
            name="胸部X线",
            item_type=PathwayItemType.EXAMINATION,
            timing=1,
            order=1
        )
        assert item.item_type == PathwayItemType.EXAMINATION

    def test_optional_fields(self):
        """测试可选字段"""
        item = ClinicalPathwayItem(
            name="手术",
            item_type=PathwayItemType.SURGERY,
            timing=3,
            order=1,
            duration=2,
            description="腹腔镜手术"
        )
        assert item.description == "腹腔镜手术"
        assert item.duration == 2

    def test_required_default(self):
        """测试 required 字段默认值"""
        item = ClinicalPathwayItem(
            name="检查",
            item_type=PathwayItemType.EXAMINATION,
            timing=1,
            order=1
        )
        assert item.required is True


class TestClinicalPathway:
    """ClinicalPathway 模型测试"""

    def test_create_valid_pathway(self):
        """测试创建有效临床路径"""
        items = [
            ClinicalPathwayItem(
                name="血常规",
                item_type=PathwayItemType.LAB_TEST,
                timing=1,
                order=1
            ),
            ClinicalPathwayItem(
                name="腹部CT",
                item_type=PathwayItemType.EXAMINATION,
                timing=1,
                order=2
            ),
        ]
        pathway = ClinicalPathway(
            id="acute-appenditis-v1",
            name="急性阑尾炎临床路径",
            diagnosis=["急性阑尾炎"],
            entry_criteria="确诊急性阑尾炎",
            exit_criteria="体温正常3天",
            items=items,
            estimated_days=7
        )
        assert pathway.id == "acute-appenditis-v1"
        assert len(pathway.items) == 2
        assert pathway.estimated_days == 7
        assert pathway.entry_criteria == "确诊急性阑尾炎"
        assert pathway.exit_criteria == "体温正常3天"

    def test_pathway_with_optional_fields(self):
        """测试路径可选字段"""
        pathway = ClinicalPathway(
            id="test",
            name="Test",
            diagnosis=["测试"],
            entry_criteria="入径标准",
            exit_criteria="出径标准",
            items=[],
            estimated_days=5,
            description="测试路径描述"
        )
        assert pathway.description == "测试路径描述"


class TestExecutedItem:
    """ExecutedItem 模型测试"""

    def test_create_valid_executed_item(self):
        """测试创建有效执行项目"""
        item = ExecutedItem(
            name="血常规检查",
            item_type=PathwayItemType.LAB_TEST,
            execution_day=1,
            order=1
        )
        assert item.name == "血常规检查"
        assert item.item_type == PathwayItemType.LAB_TEST
        assert item.execution_day == 1

    def test_executed_item_with_optional_fields(self):
        """测试执行项目可选字段"""
        item = ExecutedItem(
            name="手术",
            item_type=PathwayItemType.SURGERY,
            execution_day=3,
            order=1,
            execution_time="2024-01-15 09:00:00",
            notes="手术顺利"
        )
        assert item.execution_time == "2024-01-15 09:00:00"
        assert item.notes == "手术顺利"


class TestPatientRecord:
    """PatientRecord 模型测试"""

    def test_create_valid_patient(self):
        """测试创建有效患者记录"""
        patient = PatientRecord(
            patient_id="P001",
            name="张三",
            age=45,
            gender="男",
            admission_date=date(2024, 1, 15),
            diagnosis=["急性阑尾炎"],
            pathway_id="acute-appenditis-v1",
            executed_items=[
                ExecutedItem(
                    name="血常规",
                    item_type=PathwayItemType.LAB_TEST,
                    execution_day=1,
                    order=1
                )
            ]
        )
        assert patient.patient_id == "P001"
        assert patient.name == "张三"
        assert len(patient.executed_items) == 1

    def test_patient_minimal_fields(self):
        """测试患者最少字段"""
        patient = PatientRecord(
            patient_id="P002",
            diagnosis=["测试"]
        )
        assert patient.patient_id == "P002"
        assert patient.name is None
        assert patient.age is None


class TestDeviation:
    """Deviation 模型测试"""

    def test_create_deviation(self):
        """测试创建偏离"""
        deviation = Deviation(
            deviation_id="D001",
            deviation_type=DeviationType.MISSING,
            description="未完成血常规检查",
            timing=1,
            severity=Severity.HIGH
        )
        assert deviation.deviation_id == "D001"
        assert deviation.deviation_type == DeviationType.MISSING
        assert deviation.severity == Severity.HIGH

    def test_deviation_with_related_ids(self):
        """测试关联偏离"""
        deviation = Deviation(
            deviation_id="D001",
            deviation_type=DeviationType.MISSING,
            description="遗漏检查",
            timing=1,
            severity=Severity.MEDIUM,
            related_deviation_ids=["D002", "D003"]
        )
        assert len(deviation.related_deviation_ids) == 2

    def test_deviation_with_pathway_item(self):
        """测试带路径项目的偏离"""
        pathway_item = ClinicalPathwayItem(
            name="血常规",
            item_type=PathwayItemType.LAB_TEST,
            timing=1,
            order=1,
            required=True
        )
        deviation = Deviation(
            deviation_id="D002",
            deviation_type=DeviationType.MISSING,
            description="遗漏血常规",
            timing=1,
            severity=Severity.MEDIUM,
            pathway_item=pathway_item
        )
        assert deviation.pathway_item is not None
        assert deviation.pathway_item.name == "血常规"


class TestDeviationReport:
    """DeviationReport 模型测试"""

    def _create_test_pathway(self) -> ClinicalPathway:
        """创建测试用临床路径"""
        return ClinicalPathway(
            id="test-pathway",
            name="测试路径",
            diagnosis=["测试诊断"],
            items=[
                ClinicalPathwayItem(name="必查项目", item_type=PathwayItemType.LAB_TEST, timing=1, required=True, order=1)
            ],
            estimated_days=5
        )

    def _create_test_patient(self) -> PatientRecord:
        """创建测试用患者"""
        return PatientRecord(
            patient_id="P001",
            admission_date=date(2024, 1, 15),
            diagnosis=["测试诊断"],
            executed_items=[]
        )

    def _create_test_deviation(self) -> Deviation:
        """创建测试用偏离"""
        return Deviation(
            deviation_id="D001",
            deviation_type=DeviationType.MISSING,
            description="遗漏检查",
            timing=1,
            severity=Severity.HIGH
        )

    def test_create_deviation_report(self):
        """测试创建偏离报告"""
        pathway = self._create_test_pathway()
        patient = self._create_test_patient()
        deviation = self._create_test_deviation()

        report = DeviationReport(
            patient=patient,
            pathway=pathway,
            deviations=[deviation],
            total_deviations=1,
            high_severity_count=1,
            medium_severity_count=0,
            low_severity_count=0
        )
        assert report.total_deviations == 1
        assert report.high_severity_count == 1

    def test_report_counts_match_deviations(self):
        """测试报告统计与偏离列表一致"""
        pathway = self._create_test_pathway()
        patient = self._create_test_patient()

        deviations = [
            Deviation(deviation_id="D001", deviation_type=DeviationType.MISSING, description="高风险", timing=1, severity=Severity.HIGH),
            Deviation(deviation_id="D002", deviation_type=DeviationType.MISSING, description="中风险", timing=1, severity=Severity.MEDIUM),
            Deviation(deviation_id="D003", deviation_type=DeviationType.MISSING, description="低风险", timing=1, severity=Severity.LOW),
        ]

        report = DeviationReport(
            patient=patient,
            pathway=pathway,
            deviations=deviations,
            total_deviations=3,
            high_severity_count=1,
            medium_severity_count=1,
            low_severity_count=1
        )
        assert len(report.deviations) == 3
        assert report.total_deviations == len(report.deviations)


class TestEnums:
    """枚举类型测试"""

    def test_pathway_item_types(self):
        """测试路径项目类型枚举"""
        assert PathwayItemType.EXAMINATION.value == "examination"
        assert PathwayItemType.LAB_TEST.value == "lab_test"
        assert PathwayItemType.TREATMENT.value == "treatment"
        assert PathwayItemType.SURGERY.value == "surgery"
        assert PathwayItemType.MEDICATION.value == "medication"
        assert PathwayItemType.NURSING.value == "nursing"

    def test_deviation_types(self):
        """测试偏离类型枚举"""
        assert DeviationType.MISSING.value == "missing"
        assert DeviationType.EXTRA.value == "extra"
        assert DeviationType.WRONG_ORDER.value == "wrong_order"
        assert DeviationType.WRONG_TIMING.value == "wrong_timing"

    def test_severity_levels(self):
        """测试严重程度枚举"""
        assert Severity.HIGH.value == "high"
        assert Severity.MEDIUM.value == "medium"
        assert Severity.LOW.value == "low"
        assert Severity.INFO.value == "info"
