"""
偏离上下文提取模块
为 LLM 叙事生成提供结构化的背景数据
"""
from dataclasses import dataclass, field
from typing import Optional

from ..data.models import (
    ClinicalPathway,
    ClinicalPathwayItem,
    PatientRecord,
    ExecutedItem,
    Deviation,
    DeviationReport,
    DeviationType,
    Severity,
)


@dataclass
class PatientContext:
    """患者基础上下文"""
    patient_id: str
    name: Optional[str]
    age: Optional[int]
    gender: Optional[str]
    admission_day: int  # 当前住院天数
    diagnosis: list[str]
    pathway_id: Optional[str]


@dataclass
class PathwayContext:
    """路径阶段上下文"""
    pathway_name: str
    pathway_stage: str  # 如 "入院检查"、"手术治疗"、"术后恢复"
    stage_start_day: int
    stage_end_day: int
    total_pathway_days: int
    items_in_stage: int  # 该阶段总项目数
    items_completed: int  # 该阶段已完成项目数


@dataclass
class AdjacentItemsContext:
    """相邻路径项上下文"""
    before_items: list[dict] = field(default_factory=list)  # [{"name": str, "executed": bool, "execution_day": Optional[int]}]
    after_items: list[dict] = field(default_factory=list)    # [{"name": str, "executed": bool, "execution_day": Optional[int]}]


@dataclass
class RelatedDeviationsContext:
    """关联偏离上下文"""
    related_deviation_ids: list[str]
    related_deviations: list[dict] = field(default_factory=list)  # [{"deviation_id": str, "description": str, "severity": str}]


@dataclass
class DeviationContext:
    """完整偏离上下文（提供给 LLM 的结构化数据）"""
    deviation_id: str
    deviation_type: str
    deviation_description: str
    severity: str
    timing: int

    # 患者信息
    patient: PatientContext

    # 路径上下文
    pathway: PathwayContext

    # 偏离项信息
    pathway_item_name: Optional[str]
    pathway_item_type: Optional[str]
    pathway_item_required: bool

    # 实际执行项目信息（额外项目时）
    executed_item_name: Optional[str]
    executed_item_type: Optional[str]

    # 相邻项目
    adjacent_items: AdjacentItemsContext

    # 关联偏离
    related_deviations: RelatedDeviationsContext


class DeviationContextExtractor:
    """偏离上下文提取器"""

    def __init__(self, pathway: ClinicalPathway):
        self.pathway = pathway

    def extract(self, deviation: Deviation, report: DeviationReport) -> DeviationContext:
        """提取单个偏离的完整上下文"""
        patient_context = self._extract_patient_context(report)
        pathway_context = self._extract_pathway_context(deviation)
        adjacent_items = self._extract_adjacent_items(deviation, report)
        related_deviations = self._extract_related_deviations(deviation, report)

        return DeviationContext(
            deviation_id=deviation.deviation_id,
            deviation_type=deviation.deviation_type.value if isinstance(deviation.deviation_type, DeviationType) else deviation.deviation_type,
            deviation_description=deviation.description,
            severity=deviation.severity.value if isinstance(deviation.severity, Severity) else deviation.severity,
            timing=deviation.timing,
            patient=patient_context,
            pathway=pathway_context,
            pathway_item_name=deviation.pathway_item.name if deviation.pathway_item else None,
            pathway_item_type=str(deviation.pathway_item.item_type) if deviation.pathway_item and deviation.pathway_item.item_type else None,
            pathway_item_required=deviation.pathway_item.required if deviation.pathway_item else False,
            executed_item_name=deviation.patient_item.name if deviation.patient_item else None,
            executed_item_type=str(deviation.patient_item.item_type) if deviation.patient_item and deviation.patient_item.item_type else None,
            adjacent_items=adjacent_items,
            related_deviations=related_deviations,
        )

    def extract_batch(self, deviations: list[Deviation], report: DeviationReport) -> list[DeviationContext]:
        """批量提取偏离上下文"""
        return [self.extract(deviation, report) for deviation in deviations]

    def _extract_patient_context(self, report: DeviationReport) -> PatientContext:
        """提取患者基础信息"""
        patient = report.patient

        # 计算当前住院天数
        from datetime import date
        today = date.today()
        admission_day = (today - patient.admission_date).days + 1 if patient.admission_date else 1

        return PatientContext(
            patient_id=patient.patient_id,
            name=patient.name,
            age=patient.age,
            gender=patient.gender,
            admission_day=admission_day,
            diagnosis=patient.diagnosis,
            pathway_id=patient.pathway_id,
        )

    def _extract_pathway_context(self, deviation: Deviation) -> PathwayContext:
        """提取路径阶段上下文"""
        timing = deviation.timing

        # 根据时机推算路径阶段
        total_days = self.pathway.estimated_days
        stage_info = self._get_pathway_stage(timing, total_days)

        # 统计该阶段的项目数和完成数
        stage_items = [item for item in self.pathway.items if stage_info["start"] <= item.timing <= stage_info["end"]]
        items_in_stage = len(stage_items)

        # 统计该阶段已完成的项目（相对于偏离时机之前或同期）
        items_completed = sum(
            1 for item in stage_items if item.timing < timing or
            (item.timing == timing and deviation.pathway_item and item.order < deviation.pathway_item.order)
        )

        return PathwayContext(
            pathway_name=self.pathway.name,
            pathway_stage=stage_info["name"],
            stage_start_day=stage_info["start"],
            stage_end_day=stage_info["end"],
            total_pathway_days=total_days,
            items_in_stage=items_in_stage,
            items_completed=items_completed,
        )

    def _get_pathway_stage(self, timing: int, total_days: int) -> dict:
        """获取路径阶段信息"""
        if total_days <= 0:
            total_days = 1

        # 将路径分为四个阶段
        stage_size = total_days / 4

        if timing <= stage_size:
            return {"name": "入院检查", "start": 1, "end": int(stage_size)}
        elif timing <= stage_size * 2:
            return {"name": "诊断评估", "start": int(stage_size) + 1, "end": int(stage_size * 2)}
        elif timing <= stage_size * 3:
            return {"name": "治疗/手术", "start": int(stage_size * 2) + 1, "end": int(stage_size * 3)}
        else:
            return {"name": "术后恢复/出院准备", "start": int(stage_size * 3) + 1, "end": total_days}

    def _extract_adjacent_items(self, deviation: Deviation, report: DeviationReport) -> AdjacentItemsContext:
        """提取相邻路径项的上下文"""
        if not deviation.pathway_item:
            return AdjacentItemsContext()

        current_item = deviation.pathway_item
        current_timing = current_item.timing
        current_order = current_item.order

        before_items = []
        after_items = []

        # 获取患者已执行项目
        executed_items = report.patient.executed_items

        # 查找前后相邻的项目（同一时机或相邻时机）
        for item in self.pathway.items:
            if item == current_item:
                continue

            # 检查该项目是否已执行
            executed_item = self._find_matching_executed_item(item, executed_items)

            item_info = {
                "name": item.name,
                "executed": executed_item is not None,
                "execution_day": executed_item.execution_day if executed_item else None,
            }

            # 前一项：时机更早，或时机相同但顺序更早
            if item.timing < current_timing or (item.timing == current_timing and item.order < current_order):
                if len(before_items) < 3:  # 最多保留3项
                    before_items.append(item_info)
            # 后一项：时机更晚，或时机相同但顺序更晚
            elif item.timing > current_timing or (item.timing == current_timing and item.order > current_order):
                if len(after_items) < 3:  # 最多保留3项
                    after_items.append(item_info)

        # 按执行时间排序
        before_items.sort(key=lambda x: (x["execution_day"] is None, x["execution_day"] or 999))
        after_items.sort(key=lambda x: (x["execution_day"] is None, x["execution_day"] or 999))

        return AdjacentItemsContext(before_items=before_items, after_items=after_items)

    def _find_matching_executed_item(
        self, pathway_item: ClinicalPathwayItem, executed_items: list[ExecutedItem]
    ) -> Optional[ExecutedItem]:
        """根据名称相似度查找匹配的执行项目"""
        normalized_pathway = self._normalize_name(pathway_item.name)

        best_match: Optional[ExecutedItem] = None
        best_similarity = 0.0
        threshold = 0.75

        for executed_item in executed_items:
            similarity = self._calculate_similarity(
                normalized_pathway, self._normalize_name(executed_item.name)
            )
            if similarity > best_similarity and similarity >= threshold:
                best_similarity = similarity
                best_match = executed_item

        return best_match

    def _normalize_name(self, name: str) -> str:
        """标准化项目名称"""
        import unicodedata
        normalized = unicodedata.normalize('NFKC', name)
        normalized = normalized.lower().replace(" ", "").replace("　", "")
        return normalized

    def _calculate_similarity(self, name1: str, name2: str) -> float:
        """计算两个名称的相似度"""
        if name1 == name2:
            return 1.0

        set1 = set(name1)
        set2 = set(name2)

        if not set1 or not set2:
            return 0.0

        intersection = len(set1 & set2)
        union = len(set1 | set2)

        return intersection / union if union > 0 else 0.0

    def _extract_related_deviations(self, deviation: Deviation, report: DeviationReport) -> RelatedDeviationsContext:
        """提取关联偏离信息"""
        related_ids = deviation.related_deviation_ids or []
        related_devs = []

        for related_id in related_ids:
            for d in report.deviations:
                if d.deviation_id == related_id:
                    related_devs.append({
                        "deviation_id": d.deviation_id,
                        "description": d.description,
                        "severity": d.severity.value if isinstance(d.severity, Severity) else d.severity,
                    })

        return RelatedDeviationsContext(
            related_deviation_ids=related_ids,
            related_deviations=related_devs,
        )
