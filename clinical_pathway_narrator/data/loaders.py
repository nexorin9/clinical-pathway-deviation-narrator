"""
患者数据导入器
支持从 CSV/JSON 导入患者数据
"""
import csv
import json
from datetime import date, datetime
from pathlib import Path
from typing import Union

from .models import (
    PatientRecord,
    ExecutedItem,
    PathwayItemType,
)


def _parse_item_type(type_str: str) -> PathwayItemType:
    """解析项目类型字符串"""
    type_map = {
        "examination": PathwayItemType.EXAMINATION,
        "lab_test": PathwayItemType.LAB_TEST,
        "laboratory": PathwayItemType.LAB_TEST,
        "medication": PathwayItemType.MEDICATION,
        "drug": PathwayItemType.MEDICATION,
        "treatment": PathwayItemType.TREATMENT,
        "therapy": PathwayItemType.TREATMENT,
        "surgery": PathwayItemType.SURGERY,
        "operation": PathwayItemType.SURGERY,
        "nursing": PathwayItemType.NURSING,
        "diet": PathwayItemType.DIET,
        "education": PathwayItemType.EDUCATION,
        "other": PathwayItemType.OTHER,
        "assessment": PathwayItemType.OTHER,
        "检查": PathwayItemType.EXAMINATION,
        "检验": PathwayItemType.LAB_TEST,
        "用药": PathwayItemType.MEDICATION,
        "治疗": PathwayItemType.TREATMENT,
        "手术": PathwayItemType.SURGERY,
        "护理": PathwayItemType.NURSING,
        "饮食": PathwayItemType.DIET,
        "教育": PathwayItemType.EDUCATION,
        "其他": PathwayItemType.OTHER,
        "评估": PathwayItemType.OTHER,
    }
    return type_map.get(type_str.lower(), PathwayItemType.OTHER)


def _parse_date(date_str: str) -> date:
    """解析日期字符串"""
    if not date_str or date_str.strip() == "":
        return date.today()

    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y%m%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).date()
        except ValueError:
            continue

    return date.today()


def _load_csv_patients(file_path: Path) -> list[PatientRecord]:
    """从 CSV 文件加载患者数据

    CSV 格式支持两种形式：
    1. 标准格式：每行包含完整患者信息和执行项目
    2. 展开格式：首行包含患者基本信息，后续行只包含执行项目（通过空患者ID标识续行）
    """
    patients = []
    current_patient = None
    executed_items = []

    # CSV 列位置映射
    COL_PATIENT_ID = 0
    COL_NAME = 1
    COL_AGE = 2
    COL_GENDER = 3
    COL_ADMISSION_DATE = 4
    COL_DISCHARGE_DATE = 5
    COL_DIAGNOSIS = 6
    COL_PATHWAY_ID = 7
    COL_EXECUTED_ITEM_NAME = 8
    COL_EXECUTED_ITEM_TYPE = 9
    COL_EXECUTION_DAY = 10
    COL_EXECUTION_ORDER = 11
    COL_EXECUTION_TIME = 12
    COL_EXECUTED_ITEM_NOTES = 13

    with open(file_path, encoding="utf-8") as f:
        reader = csv.reader(f)
        headers = next(reader)  # 获取表头（但不依赖列名）

        for row in reader:
            if not row or len(row) == 0:
                continue

            row_len = len(row)

            # 获取 patient_id（如果存在）
            patient_id = row[COL_PATIENT_ID].strip() if row_len > COL_PATIENT_ID else ""

            # 检查是否是续行：patient_id 非空，但 name（COL_NAME）为空或不存在
            # 续行的特征是只有部分字段（前8列为空，后面的执行项目列有数据）
            is_continuation = (
                patient_id and  # patient_id 非空
                (
                    row_len <= COL_NAME or  # 行太短，name列不存在
                    not row[COL_NAME].strip()  # name列为空
                ) and
                row_len > COL_EXECUTED_ITEM_NAME  # 有执行项目数据
            )

            if is_continuation:
                # 续行：复用上一个患者，不创建新患者记录
                pass
            elif patient_id:
                # 新患者：保存上一个患者
                if current_patient is not None:
                    current_patient.executed_items = executed_items.copy()
                    patients.append(current_patient)
                    executed_items = []

                # 解析新患者信息
                admission_date_str = row[COL_ADMISSION_DATE].strip() if row_len > COL_ADMISSION_DATE else ""
                admission_date = _parse_date(admission_date_str) if admission_date_str else None

                diagnosis_str = row[COL_DIAGNOSIS].strip() if row_len > COL_DIAGNOSIS else ""
                diagnosis = [d.strip() for d in diagnosis_str.split(";") if d.strip()] if diagnosis_str else []

                age_str = row[COL_AGE].strip() if row_len > COL_AGE else ""

                current_patient = PatientRecord(
                    patient_id=patient_id,
                    name=row[COL_NAME].strip() if row_len > COL_NAME and row[COL_NAME].strip() else None,
                    age=int(age_str) if age_str and age_str.isdigit() else None,
                    gender=row[COL_GENDER].strip() if row_len > COL_GENDER and row[COL_GENDER].strip() else None,
                    admission_date=admission_date,
                    diagnosis=diagnosis,
                    pathway_id=row[COL_PATHWAY_ID].strip() if row_len > COL_PATHWAY_ID and row[COL_PATHWAY_ID].strip() else None,
                    executed_items=[],
                )

            # 解析执行项目（如果存在）
            if row_len > COL_EXECUTED_ITEM_NAME:
                executed_item_name = row[COL_EXECUTED_ITEM_NAME].strip()
                if executed_item_name:
                    executed_item_type_str = row[COL_EXECUTED_ITEM_TYPE].strip() if row_len > COL_EXECUTED_ITEM_TYPE else "other"
                    execution_day_str = row[COL_EXECUTION_DAY].strip() if row_len > COL_EXECUTION_DAY else "1"
                    execution_order_str = row[COL_EXECUTION_ORDER].strip() if row_len > COL_EXECUTION_ORDER else "0"
                    execution_time = row[COL_EXECUTION_TIME].strip() if row_len > COL_EXECUTION_TIME else None
                    notes = row[COL_EXECUTED_ITEM_NOTES].strip() if row_len > COL_EXECUTED_ITEM_NOTES else None

                    executed_item = ExecutedItem(
                        name=executed_item_name,
                        item_type=_parse_item_type(executed_item_type_str),
                        execution_day=int(execution_day_str) if execution_day_str.isdigit() else 1,
                        order=int(execution_order_str) if execution_order_str.isdigit() else 0,
                        execution_time=execution_time or None,
                        notes=notes or None,
                    )
                    executed_items.append(executed_item)

        # 保存最后一个患者
        if current_patient is not None:
            current_patient.executed_items = executed_items
            patients.append(current_patient)

    return patients


def _load_json_patients(file_path: Path) -> list[PatientRecord]:
    """从 JSON 文件加载患者数据"""
    with open(file_path, encoding="utf-8") as f:
        data = json.load(f)

    # 支持单患者对象或多患者数组
    if isinstance(data, dict):
        data = [data]

    patients = []
    for patient_data in data:
        # 解析日期
        admission_date_str = patient_data.get("admission_date", "")
        admission_date = _parse_date(admission_date_str) if admission_date_str else None

        # 解析诊断
        diagnosis = patient_data.get("diagnosis", [])
        if isinstance(diagnosis, str):
            diagnosis = [d.strip() for d in diagnosis.split(";") if d.strip()]

        # 解析执行项目
        executed_items = []
        for idx, item_data in enumerate(patient_data.get("executed_items", [])):
            if isinstance(item_data, dict):
                executed_item = ExecutedItem(
                    name=item_data.get("name", "未命名项目"),
                    item_type=_parse_item_type(item_data.get("item_type", "other")),
                    execution_day=int(item_data.get("execution_day", item_data.get("day", 1))),
                    order=int(item_data.get("execution_order", item_data.get("order", idx))),
                    execution_time=item_data.get("execution_time"),
                    notes=item_data.get("notes"),
                )
                executed_items.append(executed_item)

        patient = PatientRecord(
            patient_id=patient_data.get("patient_id", "unknown"),
            name=patient_data.get("name"),
            age=patient_data.get("age"),
            gender=patient_data.get("gender"),
            admission_date=admission_date,
            diagnosis=diagnosis,
            pathway_id=patient_data.get("pathway_id"),
            executed_items=executed_items,
        )
        patients.append(patient)

    return patients


def load_patients(file_path: Union[str, Path]) -> list[PatientRecord]:
    """加载患者数据

    Args:
        file_path: 患者数据文件路径（支持 CSV/JSON）

    Returns:
        list[PatientRecord]: 患者记录列表

    Raises:
        ValueError: 不支持的文件格式
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"患者数据文件不存在: {file_path}")

    suffix = path.suffix.lower()

    if suffix == ".csv":
        return _load_csv_patients(path)
    elif suffix == ".json":
        return _load_json_patients(path)
    else:
        raise ValueError(f"不支持的患者数据文件格式: {suffix}，仅支持 CSV 和 JSON")
