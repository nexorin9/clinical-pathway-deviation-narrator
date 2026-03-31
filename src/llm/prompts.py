"""
Prompt 模板管理模块
管理偏离叙事生成的 Prompt 模板，支持多版本和变量填充
"""
import json
import os
from pathlib import Path
from typing import Optional, Protocol

from ..engine.context import DeviationContext


class PromptTemplate(Protocol):
    """Prompt 模板协议"""
    @property
    def version(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def description(self) -> str: ...
    @property
    def system_prompt(self) -> Optional[str]: ...
    def render(self, context: DeviationContext) -> tuple[str, Optional[str]]: ...


class BasePromptTemplate:
    """Prompt 模板基类"""

    def __init__(
        self,
        version: str,
        name: str,
        description: str,
        template: str,
        system_prompt: Optional[str] = None,
        variables: Optional[list[dict]] = None
    ):
        self._version = version
        self._name = name
        self._description = description
        self._template = template
        self._system_prompt = system_prompt
        self._variables = variables or []

    @property
    def version(self) -> str:
        return self._version

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def system_prompt(self) -> Optional[str]:
        return self._system_prompt

    @property
    def variables(self) -> list[dict]:
        return self._variables

    def render(self, context: DeviationContext) -> tuple[str, Optional[str]]:
        """渲染模板为最终 prompt

        Args:
            context: 偏离上下文

        Returns:
            tuple[str, Optional[str]]: (渲染后的 prompt, system prompt)
        """
        raise NotImplementedError

    def _fill_template(self, template: str, context: DeviationContext) -> str:
        """通用模板填充方法"""
        # 构建患者信息
        patient_parts = []
        if context.patient.name:
            patient_parts.append(f"{context.patient.name}")
        if context.patient.age:
            patient_parts.append(f"{context.patient.age}岁")
        if context.patient.gender:
            patient_parts.append(f"{context.patient.gender}")
        patient_parts.append(f"住院第{context.patient.admission_day}天")
        patient_info = "，".join(filter(None, patient_parts))

        # 诊断信息
        diagnosis = "、".join(context.patient.diagnosis) if context.patient.diagnosis else "未知"

        # 路径信息
        pathway_parts = []
        if hasattr(context.pathway, 'pathway_name'):
            pathway_parts.append(f"临床路径：{context.pathway.pathway_name}")
        if hasattr(context.pathway, 'pathway_stage'):
            pathway_parts.append(f"当前阶段：{context.pathway.pathway_stage}")
        pathway_info = "，".join(pathway_parts)

        # 偏离详情
        deviation_info = f"偏离类型：{context.deviation_type}，描述：{context.deviation_description}，严重程度：{context.severity}"

        # 项目信息
        item_parts = []
        if context.pathway_item_name:
            item_parts.append(f"路径项目：{context.pathway_item_name}")
            if context.pathway_item_type:
                item_parts.append(f"（类型：{context.pathway_item_type}")
            if context.pathway_item_required:
                item_parts.append("，必选：是")
            if context.pathway_item_type:
                item_parts[-1] += ")"
        if context.executed_item_name:
            item_parts.append(f"执行项目：{context.executed_item_name}")
            if context.executed_item_type:
                item_parts.append(f"（类型：{context.executed_item_type}）")
        item_info = "".join(item_parts) if item_parts else "无"

        # 相邻项目信息
        adjacent_parts = []
        if context.adjacent_items.before_items:
            executed_before = [i["name"] for i in context.adjacent_items.before_items if i.get("executed")]
            if executed_before:
                adjacent_parts.append(f"已执行的相邻项目：{', '.join(executed_before)}")
        if context.adjacent_items.after_items:
            after_info = []
            for item in context.adjacent_items.after_items:
                status = "已执行" if item.get("executed") else "待执行"
                after_info.append(f"{item['name']}({status})")
            if after_info:
                adjacent_parts.append(f"后续项目：{', '.join(after_info)}")
        adjacent_info = "；".join(adjacent_parts) if adjacent_parts else "无"

        # 关联偏离信息
        if context.related_deviations and context.related_deviations.related_deviations:
            related_info = "、".join([
                f"{d['description']}({d['severity']}风险)"
                for d in context.related_deviations.related_deviations
            ])
            related_deviations_info = related_info
        else:
            related_deviations_info = "无"

        # 替换模板变量
        replacements = {
            "{{patient_info}}": patient_info,
            "{{diagnosis}}": diagnosis,
            "{{pathway_info}}": pathway_info,
            "{{pathway_name}}": context.pathway.pathway_name if hasattr(context.pathway, 'pathway_name') else "",
            "{{total_days}}": str(context.pathway.total_pathway_days) if hasattr(context.pathway, 'total_pathway_days') else "",
            "{{pathway_stage}}": context.pathway.pathway_stage if hasattr(context.pathway, 'pathway_stage') else "",
            "{{stage_start_day}}": str(context.pathway.stage_start_day) if hasattr(context.pathway, 'stage_start_day') else "",
            "{{stage_end_day}}": str(context.pathway.stage_end_day) if hasattr(context.pathway, 'stage_end_day') else "",
            "{{items_in_stage}}": str(context.pathway.items_in_stage) if hasattr(context.pathway, 'items_in_stage') else "",
            "{{items_completed}}": str(context.pathway.items_completed) if hasattr(context.pathway, 'items_completed') else "",
            "{{deviation_type}}": context.deviation_type,
            "{{deviation_description}}": context.deviation_description,
            "{{timing}}": str(context.timing),
            "{{severity}}": context.severity,
            "{{item_info}}": item_info,
            "{{adjacent_info}}": adjacent_info,
            "{{related_deviations_info}}": related_deviations_info,
        }

        result = template
        for key, value in replacements.items():
            result = result.replace(key, value)

        return result


class JSONPromptTemplate(BasePromptTemplate):
    """从 JSON 文件加载的 Prompt 模板"""

    def __init__(self, file_path: str):
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        super().__init__(
            version=data["version"],
            name=data["name"],
            description=data["description"],
            template=data["template"],
            system_prompt=data.get("system_prompt"),
            variables=data.get("variables", [])
        )
        self._file_path = file_path

    @property
    def file_path(self) -> str:
        return self._file_path

    def render(self, context: DeviationContext) -> tuple[str, Optional[str]]:
        """渲染模板"""
        rendered = self._fill_template(self._template, context)
        return rendered, self._system_prompt


class PromptTemplateManager:
    """Prompt 模板管理器

    管理多个版本的 Prompt 模板，支持动态切换和变量填充
    """

    def __init__(self, templates_dir: Optional[str] = None):
        """
        初始化模板管理器

        Args:
            templates_dir: 模板文件目录，默认为项目下的 prompts/ 目录
        """
        if templates_dir is None:
            # 默认使用项目下的 prompts 目录
            self._templates_dir = Path(__file__).parent.parent.parent / "prompts"
        else:
            self._templates_dir = Path(templates_dir)

        self._templates: dict[str, JSONPromptTemplate] = {}
        self._current_version: str = "v2"  # 默认使用 v2
        self._loaded = False

    def load_templates(self) -> None:
        """加载所有模板文件"""
        if not self._templates_dir.exists():
            return

        for file_path in self._templates_dir.glob("*.json"):
            try:
                template = JSONPromptTemplate(str(file_path))
                self._templates[template.version] = template
            except Exception:
                # 跳过无效的模板文件
                pass

        self._loaded = True

    def get_template(self, version: Optional[str] = None) -> JSONPromptTemplate:
        """
        获取指定版本的模板

        Args:
            version: 模板版本，如 "v1", "v2"，None 则使用当前版本

        Returns:
            PromptTemplate: 模板对象

        Raises:
            ValueError: 指定的版本不存在
        """
        if not self._loaded:
            self.load_templates()

        version = version or self._current_version

        if version not in self._templates:
            raise ValueError(f"Template version '{version}' not found. Available: {list(self._templates.keys())}")

        return self._templates[version]

    def set_version(self, version: str) -> None:
        """
        设置当前使用的模板版本

        Args:
            version: 模板版本

        Raises:
            ValueError: 指定的版本不存在
        """
        if not self._loaded:
            self.load_templates()

        if version not in self._templates:
            raise ValueError(f"Template version '{version}' not found. Available: {list(self._templates.keys())}")

        self._current_version = version

    @property
    def available_versions(self) -> list[str]:
        """获取所有可用版本"""
        if not self._loaded:
            self.load_templates()
        return list(self._templates.keys())

    @property
    def current_version(self) -> str:
        """获取当前版本"""
        return self._current_version

    def render(self, context: DeviationContext, version: Optional[str] = None) -> tuple[str, Optional[str]]:
        """
        渲染指定版本的模板

        Args:
            context: 偏离上下文
            version: 模板版本，None 则使用当前版本

        Returns:
            tuple[str, Optional[str]]: (渲染后的 prompt, system prompt)
        """
        template = self.get_template(version)
        return template.render(context)


# 全局默认模板管理器实例
_default_manager: Optional[PromptTemplateManager] = None


def get_default_manager() -> PromptTemplateManager:
    """获取全局默认模板管理器"""
    global _default_manager
    if _default_manager is None:
        _default_manager = PromptTemplateManager()
        _default_manager.load_templates()
    return _default_manager


def render_prompt(context: DeviationContext, version: Optional[str] = None) -> tuple[str, Optional[str]]:
    """
    使用默认模板管理器渲染 prompt（便捷函数）

    Args:
        context: 偏离上下文
        version: 模板版本

    Returns:
        tuple[str, Optional[str]]: (渲染后的 prompt, system prompt)
    """
    return get_default_manager().render(context, version)
