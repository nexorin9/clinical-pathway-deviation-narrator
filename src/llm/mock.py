"""
模拟 LLM 叙事生成器 - Mock Mode 实现
无需真实 API key，用于演示、测试和 CI 环境
"""
import random
import time
from typing import Optional

from ..data.models import Deviation, DeviationType, Severity


class MockNarrativeGenerator:
    """模拟叙事生成器

    基于规则的模拟叙事生成，根据偏离类型和严重程度返回预设叙事。
    支持随机变体和延迟模拟，用于无 API key 场景下的演示和测试。
    """

    # 按偏离类型分类的预设叙事
    NARRATIVE_TEMPLATES = {
        # 遗漏项目叙事
        DeviationType.MISSING: {
            Severity.HIGH: {
                "reason": "可能原因：患者病情急剧变化需紧急处理、关键检查设备故障、紧急手术占用资源、主治医师评估认为暂不适用",
                "background": "关键路径项目的遗漏可能显著影响治疗效果和患者预后，属于高风险偏离",
                "risk_level": "高风险：需立即评估并考虑补救措施",
                "suggestion": "建议：(1)立即核实遗漏原因 (2)评估补执行的可行性 (3)如无法补执行，需在病程记录中详细说明原因 (4)密切监测患者病情变化"
            },
            Severity.MEDIUM: {
                "reason": "可能原因：医嘱传递环节沟通不畅、节假日期间人手不足、患者主诉不适延迟检查、预约排程冲突",
                "background": "中等优先级项目的遗漏可能影响诊疗完整性，需确认是否影响核心治疗目标",
                "risk_level": "中等风险：建议核实并评估是否需要补执行",
                "suggestion": "建议：(1)联系相关科室确认执行状态 (2)评估对整体治疗计划的影响 (3)必要时调整后续安排 (4)记录原因"
            },
            Severity.LOW: {
                "reason": "可能原因：患者因个人原因拒绝执行、护理计划调整、信息记录延迟、非核心辅助项目",
                "background": "低优先级项目的遗漏对整体治疗影响较小，但仍需记录原因",
                "risk_level": "低风险：建议完善记录，必要时补执行",
                "suggestion": "建议：(1)确认患者意愿 (2)如为信息延迟，及时补录 (3)在病历中记录原因"
            },
            Severity.INFO: {
                "reason": "可能原因：正常的信息更新延迟、护理记录时间差、系统同步问题",
                "background": "信息类偏离通常不影响实际诊疗过程",
                "risk_level": "信息提示：无需特殊干预",
                "suggestion": "建议：确认系统数据同步正常，无需额外操作"
            }
        },
        # 额外项目叙事
        DeviationType.EXTRA: {
            Severity.HIGH: {
                "reason": "可能原因：患者病情突然变化需紧急干预、疑似并发症需排查、路径标准未覆盖的特殊情况",
                "background": "额外执行高风险项目可能反映病情变化或路径不适用，需重点关注",
                "risk_level": "高风险：需确认执行的临床必要性",
                "suggestion": "建议：(1)核查额外执行的医嘱依据 (2)评估对患者的经济负担 (3)在病程记录中说明原因 (4)考虑是否需调整治疗方案"
            },
            Severity.MEDIUM: {
                "reason": "可能原因：主诊医师基于临床经验增加检查项目、患者要求或同意、联合查房建议",
                "background": "额外项目可能提供更多信息，但需确认其必要性和成本效益",
                "risk_level": "中等风险：需评估执行的合理性",
                "suggestion": "建议：(1)确认医嘱的临床依据 (2)评估对住院费用的影响 (3)记录增加项目的原因"
            },
            Severity.LOW: {
                "reason": "可能原因：患者依从性较好主动配合、护理评估发现的额外需求、常规预防性措施",
                "background": "低风险额外项目通常对诊疗有辅助作用",
                "risk_level": "低风险：可接受，建议记录",
                "suggestion": "建议：在病程记录中备注增加的背景，供质控参考"
            },
            Severity.INFO: {
                "reason": "可能原因：正常的信息补录、系统数据延迟显示",
                "background": "信息类额外项目通常不影响实际诊疗",
                "risk_level": "信息提示：核实数据来源即可",
                "suggestion": "建议：确认系统数据准确性"
            }
        },
        # 顺序错误叙事
        DeviationType.WRONG_ORDER: {
            Severity.HIGH: {
                "reason": "可能原因：患者病情紧急需优先处理、手术室紧急调整、多学科会诊临时变更计划",
                "background": "关键项目执行顺序错误可能影响治疗效果甚至患者安全",
                "risk_level": "高风险：需评估对治疗效果的影响",
                "suggestion": "建议：(1)立即评估顺序调整的合理性 (2)检查因此产生的潜在影响 (3)必要时调整后续治疗计划 (4)在病程记录中详细说明"
            },
            Severity.MEDIUM: {
                "reason": "可能原因：科室排程协调问题、患者转运延迟、设备临时故障、信息传递不及时",
                "background": "执行顺序的调整可能影响诊疗效率，但不直接影响治疗效果",
                "risk_level": "中等风险：需确认调整的合理性",
                "suggestion": "建议：(1)核实顺序调整的原因 (2)评估对住院时间的影响 (3)调整后续安排尽量补偿 (4)记录原因"
            },
            Severity.LOW: {
                "reason": "可能原因：患者个人安排调整、护理计划微调、非关键项目的时间窗口宽裕",
                "background": "低优先级项目的顺序调整对整体影响较小",
                "risk_level": "低风险：建议记录调整原因",
                "suggestion": "建议：在病历中记录顺序调整的原因即可"
            },
            Severity.INFO: {
                "reason": "可能原因：信息记录时间与实际执行时间差",
                "background": "信息类顺序问题通常不影响实际诊疗",
                "risk_level": "信息提示：核实时间戳记录",
                "suggestion": "建议：检查系统时间同步"
            }
        },
        # 时机错误叙事
        DeviationType.WRONG_TIMING: {
            Severity.HIGH: {
                "reason": "可能原因：患者病情突变需延迟关键检查、紧急手术取消原定计划、设备故障影响时间窗口",
                "background": "关键项目时机偏差可能显著影响治疗效果，如抗感染治疗窗口、手术时机等",
                "risk_level": "高风险：需立即评估影响并采取补救措施",
                "suggestion": "建议：(1)评估延迟对治疗效果的具体影响 (2)考虑是否需要调整后续用药/手术方案 (3)密切监测病情变化 (4)在病程记录中详细记录原因"
            },
            Severity.MEDIUM: {
                "reason": "可能原因：手术室排程紧张、检查设备排队、节假日期间部分检查暂停、患者主诉不适要求推迟",
                "background": "时机偏差可能影响诊疗效率或轻微影响效果，需确认可接受性",
                "risk_level": "中等风险：评估影响后决定是否调整方案",
                "suggestion": "建议：(1)评估延迟对患者预后的潜在影响 (2)尽量安排尽快补执行 (3)调整后续治疗计划 (4)记录原因"
            },
            Severity.LOW: {
                "reason": "可能原因：患者因个人原因推迟、非必须项目的灵活安排、信息录入延迟",
                "background": "低优先级项目的时机偏差对整体影响较小",
                "risk_level": "低风险：建议记录原因即可",
                "suggestion": "建议：确认后续安排，避免进一步延迟"
            },
            Severity.INFO: {
                "reason": "可能原因：记录时间与实际执行时间不一致",
                "background": "信息类时机偏差通常不影响诊疗",
                "risk_level": "信息提示：核实时间记录准确性",
                "suggestion": "建议：检查时间戳来源"
            }
        },
        # 时长错误叙事
        DeviationType.WRONG_DURATION: {
            Severity.HIGH: {
                "reason": "可能原因：患者出现不良反应需延长观察、治疗效果不佳需调整方案、并发症需额外处理时间",
                "background": "疗程异常延长可能反映治疗效果不佳或出现并发症，需重点关注",
                "risk_level": "高风险：需评估原因并调整后续方案",
                "suggestion": "建议：(1)分析疗程延长的具体原因 (2)评估对整体治疗计划的影响 (3)考虑是否需要更改治疗方案 (4)在病程记录中详细记录"
            },
            Severity.MEDIUM: {
                "reason": "可能原因：患者恢复速度低于预期、需额外康复时间、合并症需同步治疗",
                "background": "疗程调整可能影响住院时间和费用，需评估合理性",
                "risk_level": "中等风险：评估调整的必要性",
                "suggestion": "建议：(1)评估患者当前状态 (2)预估后续住院时间 (3)与患者沟通预期 (4)记录调整原因"
            },
            Severity.LOW: {
                "reason": "可能原因：患者个人安排、季节性因素（如节假日）、非关键项目的时间调整",
                "background": "低风险疗程调整对整体影响较小",
                "risk_level": "低风险：建议记录即可",
                "suggestion": "建议：确认后续安排是否符合路径标准"
            },
            Severity.INFO: {
                "reason": "可能原因：信息记录与实际执行时间不一致",
                "background": "信息类偏差通常不影响实际治疗",
                "risk_level": "信息提示：核实时间记录",
                "suggestion": "建议：检查数据来源"
            }
        }
    }

    # 随机变体池
    SUGGESTION_VARIATIONS = [
        "建议加强医护沟通，确保信息传递及时准确",
        "建议完善交接班制度，避免信息遗漏",
        "建议评估患者当前状态，确认无其他异常",
        "建议在病程记录中详细记录原因和决策依据",
        "建议关注患者主诉，及时响应病情变化",
        "建议核查执行记录，确保数据完整性",
        "建议与患者充分沟通，争取配合",
        "建议优化科室内部协调流程"
    ]

    def __init__(self, enable_delay: bool = True, min_delay: float = 0.5, max_delay: float = 2.0):
        """
        初始化模拟叙事生成器

        Args:
            enable_delay: 是否启用延迟模拟
            min_delay: 最小延迟时间（秒）
            max_delay: 最大延迟时间（秒）
        """
        self.enable_delay = enable_delay
        self.min_delay = min_delay
        self.max_delay = max_delay

    def generate(self, deviation: Deviation) -> dict:
        """
        根据偏离生成模拟叙事

        Args:
            deviation: 偏离对象

        Returns:
            dict: 包含 reason, background, risk_level, suggestion 的字典
        """
        # 模拟 API 延迟
        if self.enable_delay:
            delay = random.uniform(self.min_delay, self.max_delay)
            time.sleep(delay)

        # 获取对应类型的预设叙事
        deviation_type_templates = self.NARRATIVE_TEMPLATES.get(
            deviation.deviation_type,
            self.NARRATIVE_TEMPLATES[DeviationType.MISSING]
        )

        # 获取对应严重程度的预设叙事
        narrative = deviation_type_templates.get(
            deviation.severity,
            deviation_type_templates[Severity.INFO]
        ).copy()

        # 添加随机变体到建议中
        variation = random.choice(self.SUGGESTION_VARIATIONS)
        if variation not in narrative["suggestion"]:
            narrative["suggestion"] = narrative["suggestion"].rstrip("。") + "，" + variation

        return narrative

    def generate_for_type(self, deviation_type: DeviationType, severity: Severity = Severity.MEDIUM) -> dict:
        """
        根据偏离类型和严重程度生成叙事（不依赖实际偏离对象）

        Args:
            deviation_type: 偏离类型
            severity: 严重程度

        Returns:
            dict: 模拟叙事字典
        """
        if self.enable_delay:
            delay = random.uniform(self.min_delay, self.max_delay)
            time.sleep(delay)

        templates = self.NARRATIVE_TEMPLATES.get(
            deviation_type,
            self.NARRATIVE_TEMPLATES[DeviationType.MISSING]
        )

        narrative = templates.get(
            severity,
            templates[Severity.INFO]
        ).copy()

        variation = random.choice(self.SUGGESTION_VARIATIONS)
        narrative["suggestion"] = narrative["suggestion"].rstrip("。") + "，" + variation

        return narrative

    def is_mock_mode(self) -> bool:
        """返回 True 表示这是 Mock 模式生成器"""
        return True


def create_mock_generator(enable_delay: bool = True) -> MockNarrativeGenerator:
    """
    便捷函数：创建 Mock 叙事生成器

    Args:
        enable_delay: 是否启用延迟模拟

    Returns:
        MockNarrativeGenerator 实例
    """
    return MockNarrativeGenerator(enable_delay=enable_delay)