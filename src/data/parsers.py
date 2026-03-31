"""
临床路径解析器
支持从 XML/JSON/文本格式解析临床路径文件
"""
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Union

from .models import (
    ClinicalPathway,
    ClinicalPathwayItem,
    PathwayItemType,
)


# 路径缓存（避免重复解析）
_path_cache: dict[str, ClinicalPathway] = {}


def _parse_pathway_item_type(type_str: str) -> PathwayItemType:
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
    }
    return type_map.get(type_str.lower(), PathwayItemType.OTHER)


def _parse_xml_pathway(xml_content: str) -> ClinicalPathway:
    """解析 XML 格式临床路径（国家卫健委格式）"""
    root = ET.fromstring(xml_content)

    # 提取路径基本信息
    pathway_id = root.findtext("pathway_id", root.findtext("id", "unknown"))
    pathway_name = root.findtext("pathway_name", root.findtext("name", "未知路径"))

    # 解析诊断
    diagnosis_elem = root.find("diagnosis")
    diagnosis = []
    if diagnosis_elem is not None:
        for diag in diagnosis_elem.findall("item"):
            text = diag.text or ""
            if text.strip():
                diagnosis.append(text.strip())

    # 解析入径/出径标准
    entry_criteria = root.findtext("entry_criteria", "")
    exit_criteria = root.findtext("exit_criteria", "")

    # 解析路径项目
    items = []
    items_elem = root.find("pathway_items")
    if items_elem is not None:
        for idx, item_elem in enumerate(items_elem.findall("item")):
            name = item_elem.findtext("name", "未命名项目")
            type_str = item_elem.findtext("type", "other")
            timing = int(item_elem.findtext("timing", "1"))
            duration = item_elem.findtext("duration")
            required_str = item_elem.findtext("required", "true")

            item = ClinicalPathwayItem(
                name=name,
                item_type=_parse_pathway_item_type(type_str),
                timing=timing,
                duration=int(duration) if duration else None,
                required=required_str.lower() in ("true", "1", "是"),
                order=idx,
                description=item_elem.findtext("description"),
            )
            items.append(item)

    return ClinicalPathway(
        id=pathway_id,
        name=pathway_name,
        diagnosis=diagnosis,
        entry_criteria=entry_criteria,
        exit_criteria=exit_criteria,
        items=items,
        estimated_days=max([i.timing for i in items], default=7) if items else 7,
    )


def _parse_json_pathway(json_content: str) -> ClinicalPathway:
    """解析 JSON 格式临床路径"""
    data = json.loads(json_content)

    pathway_id = data.get("pathway_id", data.get("id", "unknown"))
    pathway_name = data.get("pathway_name", data.get("name", "未知路径"))
    diagnosis = data.get("diagnosis", [])
    if isinstance(diagnosis, str):
        diagnosis = [d.strip() for d in diagnosis.split(";") if d.strip()]

    entry_criteria = data.get("entry_criteria", "")
    exit_criteria = data.get("exit_criteria", "")

    items = []
    items_data = data.get("items", data.get("pathway_items", []))
    for idx, item_data in enumerate(items_data):
        if isinstance(item_data, dict):
            item = ClinicalPathwayItem(
                name=item_data.get("name", "未命名项目"),
                item_type=_parse_pathway_item_type(item_data.get("type", item_data.get("item_type", "other"))),
                timing=int(item_data.get("timing", item_data.get("day", 1))),
                duration=item_data.get("duration"),
                required=item_data.get("required", True),
                order=idx,
                description=item_data.get("description"),
            )
            items.append(item)

    estimated_days = data.get("estimated_days", max([i.timing for i in items], default=7) if items else 7)

    return ClinicalPathway(
        id=pathway_id,
        name=pathway_name,
        diagnosis=diagnosis,
        entry_criteria=entry_criteria,
        exit_criteria=exit_criteria,
        items=items,
        estimated_days=estimated_days,
    )


def _parse_text_pathway(text_content: str) -> ClinicalPathway:
    """解析文本格式临床路径（简单格式，自动推断结构）"""
    lines = [line.strip() for line in text_content.strip().split("\n") if line.strip()]

    if not lines:
        return ClinicalPathway(id="unknown", name="未知路径", diagnosis=[], items=[])

    # 第一行通常是路径名称或诊断
    pathway_name = "文本路径"
    diagnosis = []

    # 尝试识别标题行
    items = []
    timing = 1
    order = 0

    for line in lines:
        # 跳过注释和空行
        if line.startswith("#") or line.startswith("//"):
            continue

        # 尝试解析 "第N天" 格式
        import re
        day_match = re.search(r"第?\s*(\d+)\s*天", line)
        if day_match:
            timing = int(day_match.group(1))

        # 尝试识别项目类型关键词
        item_type = PathwayItemType.OTHER
        lower_line = line.lower()
        if any(k in lower_line for k in ["检查", "超声", "ct", "mri", "x光", "x-ray"]):
            item_type = PathwayItemType.EXAMINATION
        elif any(k in lower_line for k in ["检验", "血常规", "尿常规", "生化"]):
            item_type = PathwayItemType.LAB_TEST
        elif any(k in lower_line for k in ["用药", "药物", "输液", "注射"]):
            item_type = PathwayItemType.MEDICATION
        elif any(k in lower_line for k in ["手术", "切除", "吻合"]):
            item_type = PathwayItemType.SURGERY
        elif any(k in lower_line for k in ["治疗", "化疗", "放疗", "透析"]):
            item_type = PathwayItemType.TREATMENT
        elif any(k in lower_line for k in ["护理", "换药", "引流"]):
            item_type = PathwayItemType.NURSING

        # 提取项目名称（去除日期和类型前缀）
        name = re.sub(r"^[\d一二三四五六七八九十]+[、.)\s]+", "", line)
        name = re.sub(r"^(检查|检验|用药|手术|治疗|护理|饮食|教育)[:：\s]*", "", name)
        name = name.strip() or line

        if name:
            items.append(ClinicalPathwayItem(
                name=name,
                item_type=item_type,
                timing=timing,
                required=True,
                order=order,
            ))
            order += 1

    return ClinicalPathway(
        id="text_pathway",
        name=pathway_name,
        diagnosis=diagnosis,
        items=items,
        estimated_days=max([i.timing for i in items], default=7) if items else 7,
    )


def parse_pathway(file_path: Union[str, Path]) -> ClinicalPathway:
    """解析临床路径文件

    Args:
        file_path: 临床路径文件路径（支持 XML/JSON/TXT）

    Returns:
        ClinicalPathway: 解析后的临床路径对象
    """
    path = Path(file_path)

    # 检查缓存
    cache_key = str(path.absolute())
    if cache_key in _path_cache:
        return _path_cache[cache_key]

    # 根据文件扩展名选择解析器
    suffix = path.suffix.lower()

    if suffix == ".xml":
        content = path.read_text(encoding="utf-8")
        pathway = _parse_xml_pathway(content)
    elif suffix == ".json":
        content = path.read_text(encoding="utf-8")
        pathway = _parse_json_pathway(content)
    elif suffix == ".txt":
        content = path.read_text(encoding="utf-8")
        pathway = _parse_text_pathway(content)
    else:
        # 尝试自动检测格式
        content = path.read_text(encoding="utf-8").strip()
        if content.startswith("<"):
            pathway = _parse_xml_pathway(content)
        elif content.startswith("["):
            pathway = _parse_json_pathway(content)
        else:
            pathway = _parse_text_pathway(content)

    # 缓存结果
    _path_cache[cache_key] = pathway

    return pathway


def clear_cache() -> None:
    """清除路径缓存"""
    _path_cache.clear()
