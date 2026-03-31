"""
规则引擎兜底层
在 LLM 不可用时提供确定性规则基础的偏离解释
"""
from dataclasses import dataclass, field
from typing import Optional

from ..data.models import (
    Deviation,
    DeviationType,
    Severity,
    PathwayItemType,
)


@dataclass
class Rule:
    """规则定义"""
    rule_id: str
    name: str
    description: str
    # 匹配条件
    deviation_types: list[DeviationType]  # 适用的偏离类型
    severity: Optional[Severity] = None  # 可选的严重程度过滤
    item_types: Optional[list[PathwayItemType]] = None  # 可选的路径项目类型过滤
    # 规则内容
    reason: str = ""  # 可能原因
    background: str = ""  # 背景说明
    risk_level: str = ""  # 风险等级描述
    suggestion: str = ""  # 建议措施


@dataclass
class RuleMatchResult:
    """规则匹配结果"""
    matched: bool
    rule: Optional[Rule] = None
    reason: str = ""
    background: str = ""
    risk_level: str = ""
    suggestion: str = ""


class RuleEngine:
    """规则引擎兜底层

    在 LLM 不可用时，使用预定义的规则字典为偏离提供解释。
    规则按偏离类型、严重程度和项目类型进行匹配。
    """

    def __init__(self):
        self._rules: list[Rule] = []
        self._build_default_rules()

    def _build_default_rules(self) -> None:
        """构建默认规则字典"""
        self._rules = [
            # ========== 遗漏项目规则 ==========
            Rule(
                rule_id="missing_critical_surgery",
                name="关键手术遗漏",
                description="遗漏关键手术项目",
                deviation_types=[DeviationType.MISSING],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.SURGERY],
                reason="可能原因：患者病情变化不适合手术、手术室资源紧张、患者或家属拒绝手术、术前检查未完成",
                background="关键手术是临床路径的核心环节，遗漏可能导致治疗方案重大调整",
                risk_level="高风险：需立即评估患者当前状态和替代治疗方案",
                suggestion="建议立即联系主刀医生评估手术必要性，确认是否为病情变化所致，检查术前准备是否完整",
            ),
            Rule(
                rule_id="missing_critical_medication",
                name="关键用药遗漏",
                description="遗漏关键用药项目",
                deviation_types=[DeviationType.MISSING],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.MEDICATION],
                reason="可能原因：药房缺药、医嘱开具错误、护士执行漏项、患者拒绝用药、用药时间冲突",
                background="关键用药是治疗效果的重要保障，遗漏可能影响临床结局",
                risk_level="高风险：需立即补执行并评估对治疗效果的影响",
                suggestion="建议立即核实医嘱执行状态，确认是否需要补执行，加强用药核对流程",
            ),
            Rule(
                rule_id="missing_critical_treatment",
                name="关键治疗遗漏",
                description="遗漏关键治疗项目",
                deviation_types=[DeviationType.MISSING],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.TREATMENT],
                reason="可能原因：治疗设备故障、治疗室资源紧张、医嘱沟通不畅、患者状态不适合",
                background="关键治疗是路径核心内容，遗漏可能延长住院时间",
                risk_level="高风险：需立即评估补治疗的可行性",
                suggestion="建议评估患者当前状态是否适合补执行治疗，必要时调整后续治疗计划",
            ),
            Rule(
                rule_id="missing_examination",
                name="检查项目遗漏",
                description="遗漏检查项目",
                deviation_types=[DeviationType.MISSING],
                item_types=[PathwayItemType.EXAMINATION, PathwayItemType.LAB_TEST],
                reason="可能原因：检查预约失败、患者拒绝配合、检查结果延迟、医嘱传递问题",
                background="检查是诊断的重要依据，遗漏可能影响诊断完整性",
                risk_level="中等风险：需确认是否影响诊断或治疗决策",
                suggestion="建议核实检查状态，如已完成但未录入需补录，如未完成需评估对临床决策的影响",
            ),
            Rule(
                rule_id="missing_nursing",
                name="护理项目遗漏",
                description="遗漏护理项目",
                deviation_types=[DeviationType.MISSING],
                item_types=[PathwayItemType.NURSING],
                reason="可能原因：护理人力不足、交班遗漏、护理计划调整",
                background="护理项目是患者安全的基础保障",
                risk_level="低-中等风险：需评估对患者安全的影响",
                suggestion="建议补充执行必要的护理项目，完善护理交接班制度",
            ),
            Rule(
                rule_id="missing_required",
                name="必选项目遗漏",
                description="遗漏其他必选项目",
                deviation_types=[DeviationType.MISSING],
                severity=Severity.MEDIUM,
                reason="可能原因：医务人员漏执行、医嘱传递问题、患者拒绝配合、计划调整未更新",
                background="必选项目是路径标准的重要组成部分",
                risk_level="中等风险：需评估偏离对整体治疗计划的影响",
                suggestion="建议核实项目执行情况，确认是否需要补执行或调整治疗计划",
            ),
            Rule(
                rule_id="missing_optional",
                name="可选项目遗漏",
                description="遗漏可选项目",
                deviation_types=[DeviationType.MISSING],
                severity=Severity.LOW,
                reason="可能原因：患者状态不适合、计划调整、资源限制",
                background="可选项目非路径核心内容，遗漏通常影响较小",
                risk_level="低风险：通常无需特殊干预",
                suggestion="建议记录遗漏原因，如为患者因素需充分告知并获取知情同意",
            ),

            # ========== 额外项目规则 ==========
            Rule(
                rule_id="extra_critical",
                name="关键额外项目",
                description="执行了关键类额外项目",
                deviation_types=[DeviationType.EXTRA],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.SURGERY, PathwayItemType.MEDICATION, PathwayItemType.TREATMENT],
                reason="可能原因：患者病情变化需要紧急干预、路径更新未同步、医嘱开具有误",
                background="额外执行关键项目可能反映病情变化或路径执行偏差",
                risk_level="高风险：需确认是否为病情变化所致的必要干预",
                suggestion="建议核实患者当前病情状态，确认额外项目的必要性，必要时更新路径记录",
            ),
            Rule(
                rule_id="extra_examination",
                name="额外检查项目",
                description="执行了额外的检查项目",
                deviation_types=[DeviationType.EXTRA],
                item_types=[PathwayItemType.EXAMINATION, PathwayItemType.LAB_TEST],
                reason="可能原因：诊断需要进一步明确、复查确认、患者主诉需排查、过度医疗",
                background="额外检查可能增加医疗成本或反映诊断不确定性",
                risk_level="中等风险：需评估检查必要性和费用效益",
                suggestion="建议评估额外检查的临床必要性，确认是否有更优的诊断路径",
            ),
            Rule(
                rule_id="extra_other",
                name="其他额外项目",
                description="执行了其他额外项目",
                deviation_types=[DeviationType.EXTRA],
                severity=Severity.LOW,
                reason="可能原因：患者要求、病情需要、路径调整未记录",
                background="额外项目需评估其必要性和合理性",
                risk_level="低风险：需记录原因供质控审查",
                suggestion="建议记录额外执行原因，评估是否与原路径目标一致",
            ),

            # ========== 顺序错误规则 ==========
            Rule(
                rule_id="order_critical",
                name="关键项目顺序错误",
                description="关键项目执行顺序错误",
                deviation_types=[DeviationType.WRONG_ORDER],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.SURGERY, PathwayItemType.MEDICATION, PathwayItemType.TREATMENT],
                reason="可能原因：手术安排调整、用药方案优化、治疗计划变更、沟通不及时",
                background="关键项目的执行顺序可能影响治疗效果和患者安全",
                risk_level="高风险：需评估对治疗效果和安全的影响",
                suggestion="建议立即评估顺序调整对患者的影响，确认是否需要调整后续治疗方案",
            ),
            Rule(
                rule_id="order_examination",
                name="检查顺序错误",
                description="检查项目执行顺序错误",
                deviation_types=[DeviationType.WRONG_ORDER],
                item_types=[PathwayItemType.EXAMINATION, PathwayItemType.LAB_TEST],
                reason="可能原因：检查预约调整、患者配合问题、设备排程变化",
                background="检查顺序通常对诊断影响较小，但可能影响效率",
                risk_level="低-中等风险：需确认对诊断时效性的影响",
                suggestion="建议评估是否影响诊断和治疗的及时性，如影响不大可记录调整原因",
            ),
            Rule(
                rule_id="order_other",
                name="其他顺序错误",
                description="其他项目执行顺序错误",
                deviation_types=[DeviationType.WRONG_ORDER],
                severity=Severity.MEDIUM,
                reason="可能原因：工作流程调整、资源协调问题、临时变更未充分沟通",
                background="顺序调整可能反映执行效率或协调问题",
                risk_level="中等风险：需评估调整的合理性",
                suggestion="建议记录调整原因，评估是否需要优化后续流程",
            ),

            # ========== 时机错误规则 ==========
            Rule(
                rule_id="timing_delay_critical",
                name="关键项目执行延迟",
                description="关键项目执行时间延迟",
                deviation_types=[DeviationType.WRONG_TIMING],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.SURGERY, PathwayItemType.MEDICATION, PathwayItemType.TREATMENT],
                reason="可能原因：手术室排程紧张、药品配送延迟、患者状态不稳定、等待检查结果",
                background="关键项目延迟可能影响治疗效果和住院时间",
                risk_level="高风险：需评估对整体治疗计划的影响",
                suggestion="建议优先安排关键项目执行，评估延迟对预后的影响，必要时调整后续计划",
            ),
            Rule(
                rule_id="timing_advance_critical",
                name="关键项目执行提前",
                description="关键项目执行时间提前",
                deviation_types=[DeviationType.WRONG_TIMING],
                severity=Severity.HIGH,
                item_types=[PathwayItemType.SURGERY, PathwayItemType.MEDICATION, PathwayItemType.TREATMENT],
                reason="可能原因：患者状态提前达标、手术室临时有空、设备提前可用",
                background="关键项目提前执行需评估对患者是否适宜",
                risk_level="高风险：需确认患者状态是否适合提前执行",
                suggestion="建议评估患者是否满足提前执行的条件，确认安全性",
            ),
            Rule(
                rule_id="timing_delay_examination",
                name="检查项目延迟",
                description="检查项目执行时间延迟",
                deviation_types=[DeviationType.WRONG_TIMING],
                item_types=[PathwayItemType.EXAMINATION, PathwayItemType.LAB_TEST],
                reason="可能原因：预约已满、设备故障、患者配合问题、标本采集失败",
                background="检查延迟可能影响诊断时效和住院时间",
                risk_level="中等风险：需评估对诊断和治疗决策的影响",
                suggestion="建议尽快安排检查，如影响关键决策需考虑替代方案",
            ),
            Rule(
                rule_id="timing_other",
                name="其他时机错误",
                description="其他项目时机偏差",
                deviation_types=[DeviationType.WRONG_TIMING],
                severity=Severity.LOW,
                reason="可能原因：工作安排调整、患者状态变化、资源协调问题",
                background="非关键项目的时机偏差通常影响较小",
                risk_level="低风险：通常无需特殊干预",
                suggestion="建议记录调整原因，关注对整体住院时间的影响",
            ),

            # ========== 通用兜底规则 ==========
            Rule(
                rule_id="general_missing",
                name="一般遗漏",
                description="其他遗漏项目",
                deviation_types=[DeviationType.MISSING],
                severity=Severity.INFO,
                reason="可能原因：执行漏项、记录延迟、计划变更",
                background="此类偏离通常不影响核心治疗目标",
                risk_level="低风险：记录观察即可",
                suggestion="建议核实并补充执行，如不影响治疗可记录说明",
            ),
            Rule(
                rule_id="general_extra",
                name="一般额外",
                description="其他额外项目",
                deviation_types=[DeviationType.EXTRA],
                severity=Severity.INFO,
                reason="可能原因：病情需要、患方要求、合理调整",
                background="此类偏离需评估合理性",
                risk_level="低风险：记录原因供审查",
                suggestion="建议记录执行原因，评估是否符合路径目标",
            ),
        ]

    def match(self, deviation: Deviation) -> RuleMatchResult:
        """匹配规则

        Args:
            deviation: 偏离对象

        Returns:
            RuleMatchResult: 匹配结果
        """
        best_match: Optional[Rule] = None
        best_score = 0

        for rule in self._rules:
            score = self._calculate_match_score(rule, deviation)
            if score > best_score:
                best_score = score
                best_match = rule

        if best_match and best_score > 0:
            return RuleMatchResult(
                matched=True,
                rule=best_match,
                reason=best_match.reason,
                background=best_match.background,
                risk_level=best_match.risk_level,
                suggestion=best_match.suggestion,
            )

        # 未匹配到任何规则，返回默认兜底结果
        return self._get_default_result(deviation)

    def _calculate_match_score(self, rule: Rule, deviation: Deviation) -> int:
        """计算规则匹配分数"""
        score = 0

        # 必须匹配偏离类型
        if deviation.deviation_type not in rule.deviation_types:
            return 0

        score += 10  # 基础分数

        # 严重程度匹配
        if rule.severity is not None:
            if rule.severity == deviation.severity:
                score += 5
            else:
                return 0  # 严重程度不匹配，规则不适用

        # 项目类型匹配
        if rule.item_types is not None:
            pathway_item = deviation.pathway_item
            patient_item = deviation.patient_item

            if pathway_item and pathway_item.item_type in rule.item_types:
                score += 3
            elif patient_item and patient_item.item_type in rule.item_types:
                score += 3
            else:
                # 规则要求特定项目类型但不匹配
                return 0

        return score

    def _get_default_result(self, deviation: Deviation) -> RuleMatchResult:
        """获取默认兜底结果（当无规则匹配时）"""
        deviation_type_names = {
            DeviationType.MISSING: "遗漏项目",
            DeviationType.EXTRA: "额外项目",
            DeviationType.WRONG_ORDER: "顺序错误",
            DeviationType.WRONG_TIMING: "时机错误",
            DeviationType.WRONG_DURATION: "持续时间错误",
        }

        severity_names = {
            Severity.HIGH: "高",
            Severity.MEDIUM: "中",
            Severity.LOW: "低",
            Severity.INFO: "信息",
        }

        dev_type = deviation.deviation_type.value if isinstance(deviation.deviation_type, DeviationType) else deviation.deviation_type
        sev = deviation.severity.value if isinstance(deviation.severity, Severity) else deviation.severity

        type_name = deviation_type_names.get(deviation.deviation_type, dev_type)
        sev_name = severity_names.get(deviation.severity, sev)

        return RuleMatchResult(
            matched=False,
            rule=None,
            reason=f"该{sev_name}风险{type_name}的具体原因需结合临床实际情况分析",
            background="规则引擎未匹配到合适的解释模板，建议使用 LLM 叙事生成获取更精确的分析",
            risk_level=f"{sev_name}风险：{deviation.description}",
            suggestion="建议质控人员结合患者实际情况进行判断，必要时咨询临床专家",
        )

    def match_batch(self, deviations: list[Deviation]) -> list[RuleMatchResult]:
        """批量匹配规则

        Args:
            deviations: 偏离对象列表

        Returns:
            list[RuleMatchResult]: 匹配结果列表
        """
        return [self.match(deviation) for deviation in deviations]

    def get_available_rules(self) -> list[Rule]:
        """获取所有可用规则"""
        return self._rules.copy()


# 便捷函数
def explain_deviation(deviation: Deviation) -> RuleMatchResult:
    """解释单个偏离（便捷函数）"""
    engine = RuleEngine()
    return engine.match(deviation)


def explain_deviations(deviations: list[Deviation]) -> list[RuleMatchResult]:
    """批量解释偏离（便捷函数）"""
    engine = RuleEngine()
    return engine.match_batch(deviations)
