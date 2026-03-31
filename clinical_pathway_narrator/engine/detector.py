"""
偏离检测核心引擎
将患者实际执行项目与临床路径标准对比，检测偏离
"""
import uuid
from typing import Optional
from datetime import timedelta

from ..data.models import (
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


class DeviationDetector:
    """偏离检测器"""

    # 关键路径项目类型（偏离时严重程度更高）
    CRITICAL_ITEM_TYPES = {
        PathwayItemType.SURGERY,
        PathwayItemType.MEDICATION,
        PathwayItemType.TREATMENT,
    }

    # 名称相似度阈值（用于匹配路径项目和执行项目）
    SIMILARITY_THRESHOLD = 0.75

    def __init__(self, pathway: ClinicalPathway):
        self.pathway = pathway
        self._build_item_index()

    def _build_item_index(self) -> None:
        """构建项目索引，加速匹配"""
        self.items_by_timing: dict[int, list[ClinicalPathwayItem]] = {}
        self.items_by_type: dict[PathwayItemType, list[ClinicalPathwayItem]] = {}
        self.all_items: list[ClinicalPathwayItem] = self.pathway.items

        for item in self.pathway.items:
            # 按时机索引
            if item.timing not in self.items_by_timing:
                self.items_by_timing[item.timing] = []
            self.items_by_timing[item.timing].append(item)

            # 按类型索引
            if item.item_type not in self.items_by_type:
                self.items_by_type[item.item_type] = []
            self.items_by_type[item.item_type].append(item)

    def detect(self, patient: PatientRecord) -> DeviationReport:
        """检测单个患者的偏离"""
        deviations = []

        # 1. 检测遗漏项目
        missing_deviations = self._detect_missing_items(patient)
        deviations.extend(missing_deviations)

        # 2. 检测额外项目
        extra_deviations = self._detect_extra_items(patient)
        deviations.extend(extra_deviations)

        # 3. 检测顺序错误
        order_deviations = self._detect_order_errors(patient)
        deviations.extend(order_deviations)

        # 4. 检测时机错误
        timing_deviations = self._detect_timing_errors(patient)
        deviations.extend(timing_deviations)

        # 按严重程度排序
        severity_order = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2, Severity.INFO: 3}
        deviations.sort(key=lambda d: severity_order.get(d.severity, 4))

        # 统计偏离数量
        high_count = sum(1 for d in deviations if d.severity == Severity.HIGH)
        medium_count = sum(1 for d in deviations if d.severity == Severity.MEDIUM)
        low_count = sum(1 for d in deviations if d.severity == Severity.LOW)

        return DeviationReport(
            patient=patient,
            pathway=self.pathway,
            deviations=deviations,
            total_deviations=len(deviations),
            high_severity_count=high_count,
            medium_severity_count=medium_count,
            low_severity_count=low_count,
        )

    def detect_batch(self, patients: list[PatientRecord]) -> list[DeviationReport]:
        """批量检测多个患者的偏离"""
        return [self.detect(patient) for patient in patients]

    def _detect_missing_items(self, patient: PatientRecord) -> list[Deviation]:
        """检测遗漏的项目"""
        deviations = []
        executed_names = self._normalize_names([item.name for item in patient.executed_items])

        for pathway_item in self.pathway.items:
            if not pathway_item.required:
                continue

            # 查找匹配的执行项目
            matched = self._find_matching_item(pathway_item.name, patient.executed_items)

            if matched is None:
                # 遗漏了必选项目
                severity = self._assess_severity(pathway_item, DeviationType.MISSING)
                deviation = Deviation(
                    deviation_id=str(uuid.uuid4()),
                    pathway_item=pathway_item,
                    deviation_type=DeviationType.MISSING,
                    description=f"遗漏必选项目「{pathway_item.name}」，应于第{pathway_item.timing}天执行",
                    timing=pathway_item.timing,
                    severity=severity,
                    patient_item=None,
                    related_deviation_ids=[],
                )
                deviations.append(deviation)

        return deviations

    def _detect_extra_items(self, patient: PatientRecord) -> list[Deviation]:
        """检测额外的项目（路径中未计划但实际执行了）"""
        deviations = []
        pathway_names = self._normalize_names([item.name for item in self.pathway.items])

        for executed_item in patient.executed_items:
            # 检查是否在路径中
            matched_pathway_item = self._find_matching_pathway_item(
                executed_item.name, self.pathway.items
            )

            if matched_pathway_item is None:
                # 额外项目
                severity = self._assess_severity(None, DeviationType.EXTRA, executed_item)
                deviation = Deviation(
                    deviation_id=str(uuid.uuid4()),
                    pathway_item=None,
                    deviation_type=DeviationType.EXTRA,
                    description=f"执行了路径外项目「{executed_item.name}」",
                    timing=executed_item.execution_day,
                    severity=severity,
                    patient_item=executed_item,
                    related_deviation_ids=[],
                )
                deviations.append(deviation)

        return deviations

    def _detect_order_errors(self, patient: PatientRecord) -> list[Deviation]:
        """检测顺序错误"""
        deviations = []

        # 获取同一天内执行项目的顺序
        items_by_day: dict[int, list[tuple[ClinicalPathwayItem, ExecutedItem]]] = {}

        for pathway_item in self.pathway.items:
            matched = self._find_matching_item(pathway_item.name, patient.executed_items)
            if matched:
                day = matched.execution_day
                if day not in items_by_day:
                    items_by_day[day] = []
                items_by_day[day].append((pathway_item, matched))

        # 检查同一天内执行顺序是否与路径顺序一致
        for day, items in items_by_day.items():
            if len(items) < 2:
                continue

            pathway_order = [p.order for p, _ in items]
            executed_order = [e.order for _, e in items]

            # 检查是否有顺序不一致
            for i in range(len(items) - 1):
                curr_pathway_order = items[i][0].order
                next_pathway_order = items[i + 1][0].order
                curr_executed_order = items[i][1].order
                next_executed_order = items[i + 1][1].order

                # 如果路径中 curr 在 next 之前，但执行时 curr 在 next 之后
                if curr_pathway_order < next_pathway_order and curr_executed_order > next_executed_order:
                    severity = self._assess_severity(items[i][0], DeviationType.WRONG_ORDER)
                    deviation = Deviation(
                        deviation_id=str(uuid.uuid4()),
                        pathway_item=items[i][0],
                        deviation_type=DeviationType.WRONG_ORDER,
                        description=f"「{items[i][0].name}」与「{items[i + 1][0].name}」执行顺序与路径不符",
                        timing=day,
                        severity=severity,
                        patient_item=items[i][1],
                        related_deviation_ids=[],
                    )
                    deviations.append(deviation)

        return deviations

    def _detect_timing_errors(self, patient: PatientRecord) -> list[Deviation]:
        """检测时机错误"""
        deviations = []

        for pathway_item in self.pathway.items:
            matched = self._find_matching_item(pathway_item.name, patient.executed_items)
            if matched:
                # 计算时机偏差
                timing_diff = abs(matched.execution_day - pathway_item.timing)

                # 允许时机偏差范围：关键项目1天，非关键项目2天
                allowed_diff = 1 if pathway_item.item_type in self.CRITICAL_ITEM_TYPES else 2

                if timing_diff > allowed_diff:
                    severity = self._assess_severity(pathway_item, DeviationType.WRONG_TIMING)

                    # 判断是延迟还是提前
                    if matched.execution_day > pathway_item.timing:
                        desc = f"「{pathway_item.name}」执行延迟，应于第{pathway_item.timing}天执行，实际于第{matched.execution_day}天执行"
                    else:
                        desc = f"「{pathway_item.name}」执行提前，应于第{pathway_item.timing}天执行，实际于第{matched.execution_day}天执行"

                    deviation = Deviation(
                        deviation_id=str(uuid.uuid4()),
                        pathway_item=pathway_item,
                        deviation_type=DeviationType.WRONG_TIMING,
                        description=desc,
                        timing=matched.execution_day,
                        severity=severity,
                        patient_item=matched,
                        related_deviation_ids=[],
                    )
                    deviations.append(deviation)

        return deviations

    def _find_matching_item(
        self, pathway_item_name: str, executed_items: list[ExecutedItem]
    ) -> Optional[ExecutedItem]:
        """根据名称相似度查找匹配的执行项目"""
        normalized_pathway = self._normalize_name(pathway_item_name)

        best_match: Optional[ExecutedItem] = None
        best_similarity = 0.0

        for executed_item in executed_items:
            similarity = self._calculate_similarity(
                normalized_pathway, self._normalize_name(executed_item.name)
            )
            if similarity > best_similarity and similarity >= self.SIMILARITY_THRESHOLD:
                best_similarity = similarity
                best_match = executed_item

        return best_match

    def _find_matching_pathway_item(
        self, executed_name: str, pathway_items: list[ClinicalPathwayItem]
    ) -> Optional[ClinicalPathwayItem]:
        """根据名称相似度查找匹配的路径项目"""
        normalized_executed = self._normalize_name(executed_name)

        best_match: Optional[ClinicalPathwayItem] = None
        best_similarity = 0.0

        for pathway_item in pathway_items:
            similarity = self._calculate_similarity(
                normalized_executed, self._normalize_name(pathway_item.name)
            )
            if similarity > best_similarity and similarity >= self.SIMILARITY_THRESHOLD:
                best_similarity = similarity
                best_match = pathway_item

        return best_match

    def _normalize_name(self, name: str) -> str:
        """标准化项目名称（去除空格、全角转半角、小写化）"""
        import unicodedata

        # 全角转半角
        normalized = unicodedata.normalize('NFKC', name)
        # 转小写并去除空格
        normalized = normalized.lower().replace(" ", "").replace("　", "")
        return normalized

    def _normalize_names(self, names: list[str]) -> set[str]:
        """标准化名称列表为集合"""
        return set(self._normalize_name(name) for name in names)

    def _calculate_similarity(self, name1: str, name2: str) -> float:
        """计算两个名称的相似度（简单基于字符重叠率）"""
        if name1 == name2:
            return 1.0

        # 使用 Jaccard 相似系数（字符级别）
        set1 = set(name1)
        set2 = set(name2)

        if not set1 or not set2:
            return 0.0

        intersection = len(set1 & set2)
        union = len(set1 | set2)

        return intersection / union if union > 0 else 0.0

    def _assess_severity(
        self,
        pathway_item: Optional[ClinicalPathwayItem],
        deviation_type: DeviationType,
        executed_item: Optional[ExecutedItem] = None,
    ) -> Severity:
        """评估偏离严重程度"""
        # 遗漏关键项目 = 高风险
        if deviation_type == DeviationType.MISSING and pathway_item:
            if pathway_item.item_type in self.CRITICAL_ITEM_TYPES:
                return Severity.HIGH
            elif pathway_item.required:
                return Severity.MEDIUM
            else:
                return Severity.LOW

        # 额外项目：关键类型 = 中风险，其他 = 低风险
        if deviation_type == DeviationType.EXTRA and executed_item:
            if executed_item.item_type in self.CRITICAL_ITEM_TYPES:
                return Severity.MEDIUM
            return Severity.LOW

        # 顺序错误：关键类型 = 高风险，其他 = 中风险
        if deviation_type == DeviationType.WRONG_ORDER and pathway_item:
            if pathway_item.item_type in self.CRITICAL_ITEM_TYPES:
                return Severity.HIGH
            return Severity.MEDIUM

        # 时机错误：关键类型 = 高风险，其他 = 中风险
        if deviation_type == DeviationType.WRONG_TIMING and pathway_item:
            if pathway_item.item_type in self.CRITICAL_ITEM_TYPES:
                return Severity.HIGH
            return Severity.MEDIUM

        return Severity.INFO


def detect_deviations(
    pathway: ClinicalPathway, patient: PatientRecord
) -> DeviationReport:
    """便捷函数：检测单个患者偏离"""
    detector = DeviationDetector(pathway)
    return detector.detect(patient)


def detect_deviations_batch(
    pathway: ClinicalPathway, patients: list[PatientRecord]
) -> list[DeviationReport]:
    """便捷函数：批量检测患者偏离"""
    detector = DeviationDetector(pathway)
    return detector.detect_batch(patients)