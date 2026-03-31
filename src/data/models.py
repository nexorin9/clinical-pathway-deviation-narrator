"""
数据模型定义
使用 Pydantic 定义临床路径、 患者记录和偏离检测的数据结构
"""
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional


class PathwayItemType(str, Enum):
    """路径项目类型"""
    EXAMINATION = "examination"      # 检查
    LAB_TEST = "lab_test"           # 检验
    MEDICATION = "medication"       # 用药
    TREATMENT = "treatment"          # 治疗
    SURGERY = "surgery"            # 手术
    NURSING = "nursing"             # 护理
    DIET = "diet"                   # 饮食
    EDUCATION = "education"         # 健康教育
    OTHER = "other"                 # 其他


class DeviationType(str, Enum):
    """偏离类型"""
    MISSING = "missing"             # 遗漏项目
    EXTRA = "extra"                # 额外项目
    WRONG_ORDER = "wrong_order"     # 顺序错误
    WRONG_TIMING = "wrong_timing"   # 时机错误
    WRONG_DURATION = "wrong_duration"  # 时长错误


class Severity(str, Enum):
    """严重程度"""
    HIGH = "high"       # 高风险
    MEDIUM = "medium"   # 中风险
    LOW = "low"         # 低风险
    INFO = "info"       # 信息


@dataclass
class ClinicalPathwayItem:
    """临床路径中的单个项目"""
    name: str                           # 项目名称
    item_type: PathwayItemType          # 项目类型
    timing: int                         # 计划执行时机（住院第N天）
    duration: Optional[int] = None      # 持续时间（天）
    required: bool = True               # 是否为必选项目
    order: int = 0                      # 执行顺序（同类项目内的顺序）
    description: Optional[str] = None   # 项目描述


@dataclass
class ClinicalPathway:
    """临床路径定义"""
    id: str                             # 路径ID
    name: str                            # 路径名称
    diagnosis: list[str]                # 适用诊断
    entry_criteria: str = ""            # 入径标准
    exit_criteria: str = ""             # 出径标准
    items: list[ClinicalPathwayItem] = field(default_factory=list)  # 路径项目列表
    estimated_days: int = 7              # 预计住院天数
    description: Optional[str] = None    # 路径描述


@dataclass
class ExecutedItem:
    """患者实际执行的单个项目"""
    name: str                           # 项目名称
    item_type: PathwayItemType          # 项目类型
    execution_day: int                  # 执行时机（住院第N天）
    order: int = 0                     # 执行顺序
    execution_time: Optional[str] = None # 具体执行时间
    notes: Optional[str] = None         # 备注


@dataclass
class PatientRecord:
    """患者记录"""
    patient_id: str                     # 患者ID
    name: Optional[str] = None          # 患者姓名
    age: Optional[int] = None           # 年龄
    gender: Optional[str] = None         # 性别
    admission_date: Optional[date] = None  # 入院日期
    diagnosis: list[str] = field(default_factory=list)  # 诊断
    pathway_id: Optional[str] = None    # 对应临床路径ID
    executed_items: list[ExecutedItem] = field(default_factory=list)  # 实际执行的检查/治疗/手术列表


@dataclass
class Deviation:
    """偏离记录"""
    deviation_id: str                   # 偏离唯一标识
    deviation_type: DeviationType       # 偏离类型
    description: str                    # 偏离描述
    timing: int                         # 偏离发生的时机（天数）
    severity: Severity                 # 严重程度
    pathway_item: Optional[ClinicalPathwayItem] = None  # 对应的路径项目（遗漏/顺序/时机类偏离）
    patient_item: Optional[ExecutedItem] = None        # 对应的执行项目（额外类偏离）
    related_deviation_ids: list[str] = field(default_factory=list)  # 关联的偏离ID列表


@dataclass
class DeviationReport:
    """偏离检测报告"""
    patient: PatientRecord              # 患者信息
    pathway: ClinicalPathway            # 对应的临床路径
    deviations: list[Deviation] = field(default_factory=list)  # 偏离列表
    total_deviations: int = 0           # 偏离总数
    high_severity_count: int = 0        # 高风险偏离数
    medium_severity_count: int = 0      # 中风险偏离数
    low_severity_count: int = 0         # 低风险偏离数
