"""
Markdown 审核报告生成器（v3.1 平台层）

支持三种风格：government（正式）、friendly（友好）、technical（技术）。
纯 Python 实现，无外部模板依赖。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class ReportGenerator:
    """
    报告生成器。

    输入：提取结果 + 规则引擎 issues 列表 + 风格参数
    输出：标准 Markdown 字符串（符合 SKILL.md 6.2 节格式）
    """

    def generate(
        self,
        extraction: Dict[str, Any],
        issues: List[Any],
        style: str = "government",
        quality_report: Optional[Dict[str, Any]] = None,
    ) -> str:
        style = style.lower()
        if style == "friendly":
            return self._generate_friendly(extraction, issues, quality_report)
        if style == "technical":
            return self._generate_technical(extraction, issues, quality_report)
        return self._generate_government(extraction, issues, quality_report)

    # ------------------------------------------------------------------
    # 公共辅助方法
    # ------------------------------------------------------------------
    @staticmethod
    def _conclusion_from_issues(issues: List[Any]) -> str:
        highs = [i for i in issues if i.severity == "high"]
        if highs:
            return "❌ 不通过"
        mediums = [i for i in issues if i.severity == "medium"]
        if mediums:
            return "⚠️ 需人工复核"
        return "✅ 通过"

    @staticmethod
    def _quality_score(extraction: Dict[str, Any]) -> int:
        """基于提取元数据计算一个简单质量分（0-100）。"""
        meta = extraction.get("meta", {})
        score = 100
        if not meta.get("title_detected"):
            score -= 10
        if not meta.get("system_info_found"):
            score -= 15
        if not meta.get("data_resource_found"):
            score -= 20
        total_items = meta.get("total_data_items", 0)
        if total_items == 0:
            score -= 15
        elif total_items < 10:
            score -= 5
        return max(0, score)

    @staticmethod
    def _quality_label(score: int) -> str:
        if score >= 90:
            return "优秀"
        if score >= 70:
            return "良好"
        if score >= 50:
            return "一般"
        return "较差"

    @staticmethod
    def _group_issues(issues: List[Any]) -> Dict[str, List[Any]]:
        groups: Dict[str, List[Any]] = {"high": [], "medium": [], "low": []}
        for i in issues:
            groups.setdefault(i.severity, []).append(i)
        return groups

    # ------------------------------------------------------------------
    # Government 风格：正式公文
    # ------------------------------------------------------------------
    def _generate_government(self, extraction: Dict[str, Any], issues: List[Any], quality_report: Optional[Dict[str, Any]]) -> str:
        lines: List[str] = ["# 数据共享清单审核报告", ""]
        lines.extend(self._build_conclusion_section(extraction, issues, quality_report))
        if quality_report and quality_report.get("overall_score", 100) < 90:
            lines.extend(self._build_quality_section(quality_report))
        lines.extend(self._build_issue_section(issues, style="government"))
        lines.extend(self._build_data_summary(extraction, issues, style="government"))
        lines.extend(self._build_rectification(issues, style="government"))
        lines.extend(self._build_checklist(issues, style="government", extraction=extraction))
        lines.append("")
        lines.append(f"*依据：{extraction.get('document_type', '')}*")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Friendly 风格：通俗易懂
    # ------------------------------------------------------------------
    def _generate_friendly(self, extraction: Dict[str, Any], issues: List[Any], quality_report: Optional[Dict[str, Any]]) -> str:
        lines: List[str] = ["# 数据共享清单审核报告", ""]
        lines.extend(self._build_conclusion_section(extraction, issues, quality_report))
        if quality_report and quality_report.get("overall_score", 100) < 90:
            lines.extend(self._build_quality_section(quality_report, style="friendly"))
        lines.extend(self._build_issue_section(issues, style="friendly"))
        lines.extend(self._build_data_summary(extraction, issues, style="friendly"))
        lines.extend(self._build_rectification(issues, style="friendly"))
        lines.extend(self._build_checklist(issues, style="friendly", extraction=extraction))
        lines.append("")
        lines.append(f"*如有疑问，请联系数据管理科。*")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Technical 风格：精确技术
    # ------------------------------------------------------------------
    def _generate_technical(self, extraction: Dict[str, Any], issues: List[Any], quality_report: Optional[Dict[str, Any]]) -> str:
        lines: List[str] = ["# 数据共享清单审核报告（技术版）", ""]
        lines.extend(self._build_conclusion_section(extraction, issues, quality_report))
        if quality_report:
            lines.extend(self._build_quality_section(quality_report, style="technical"))
        lines.extend(self._build_issue_section(issues, style="technical"))
        lines.extend(self._build_data_summary(extraction, issues, style="technical"))
        lines.extend(self._build_rectification(issues, style="technical"))
        lines.extend(self._build_checklist(issues, style="technical", extraction=extraction))
        lines.append("")
        lines.append(f"*文档类型：{extraction.get('document_type', '')}*")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # 报告各章节构造
    # ------------------------------------------------------------------
    def _build_conclusion_section(self, extraction: Dict[str, Any], issues: List[Any], quality_report: Optional[Dict[str, Any]] = None) -> List[str]:
        conclusion = self._conclusion_from_issues(issues)
        groups = self._group_issues(issues)
        h, m, l = len(groups["high"]), len(groups["medium"]), len(groups["low"])
        score = self._quality_score(extraction)
        label = self._quality_label(score)

        q_score = quality_report.get("overall_score", 100) if quality_report else 100
        q_label = self._quality_label(q_score)

        lines = [
            "## 审核结论",
            "",
            "| **总体结论** | **问题统计** | **提取质量** |",
            "|:---:|:---:|:---:|",
            f"| **{conclusion}** | 🔴高{h} / 🟡中{m} / 🟢低{l} | ⭐{q_score}/100 {q_label} |",
            "",
        ]

        # 核心问题一句话
        if h > 0:
            top = groups["high"][0]
            lines.append(f"**核心问题**：{top.message}，共发现 {h} 个高优先级问题，需立即整改后重新提交。")
        elif m > 0:
            top = groups["medium"][0]
            lines.append(f"**核心问题**：{top.message}，建议优化后确认是否通过。")
        else:
            lines.append("**核心问题**：未发现明显问题，审核通过。")
        lines.append("")
        lines.append("---")
        lines.append("")
        return lines

    def _build_issue_section(self, issues: List[Any], style: str) -> List[str]:
        lines: List[str] = ["## 问题清单", ""]
        groups = self._group_issues(issues)
        severity_map = {
            "high": ("🔴 高优先级（立即整改）", "立即整改"),
            "medium": ("🟡 中优先级（建议优化）", "建议优化"),
            "low": ("🟢 低优先级（可选优化）", "可选优化"),
        }

        for sev in ("high", "medium", "low"):
            items = groups.get(sev, [])
            if not items:
                continue
            title, action = severity_map[sev]
            if style == "friendly":
                friendly_title = {
                    "high": "🚨 这些问题必须改，不改通不过",
                    "medium": "💡 这些问题建议改，改了更容易通过",
                    "low": "✅ 这些小问题可以改，锦上添花",
                }[sev]
                lines.append(f"### {friendly_title}")
            else:
                lines.append(f"### {title}")
            lines.append("")

            if style == "technical":
                lines.append("| # | 规则 | 字段 | 路径 | 层级 | 问题描述 | 当前值 | 修改建议 |")
                lines.append("|:---:|:---|:---|:---|:---|:---|:---|:---|")
            else:
                lines.append("| # | 规则 | 字段 | 问题描述 | 修改建议 |")
                lines.append("|:---:|:---|:---|:---|:---|")

            for idx, i in enumerate(items, 1):
                rule_id = i.rule_id
                field = i.field_name
                desc = i.message
                sugg = i.suggestion
                if style == "friendly":
                    desc = desc.replace("不能为空", "还没填呢").replace("必填", "必须填")
                if style == "technical":
                    path = i.field_path
                    layer = i.layer
                    value = f"`{i.value}`" if i.value is not None else "—"
                    lines.append(f"| {idx} | {rule_id} | {field} | {path} | {layer} | {desc} | {value} | {sugg} |")
                else:
                    lines.append(f"| {idx} | {rule_id} | {field} | {desc} | {sugg} |")
            lines.append("")
        return lines

    def _build_quality_section(self, quality_report: Dict[str, Any], style: str = "government") -> List[str]:
        score = quality_report.get("overall_score", 100)
        label = self._quality_label(score)
        emoji = "✅" if score >= 90 else "✓" if score >= 70 else "⚠️" if score >= 50 else "❌"

        lines = [
            "## 数据提取质量说明",
            "",
            f"- **提取质量评分**：{emoji} {score}/100（{label}）",
        ]

        if style == "technical":
            lines.append("- **检查项明细**：")
            for check in quality_report.get("checks", []):
                status = "✅" if check["passed"] else "❌"
                lines.append(f"  - {status} {check['name']}: {check['details']}")
        else:
            failed_checks = [c for c in quality_report.get("checks", []) if not c["passed"]]
            if failed_checks:
                lines.append("- **未通过检查项**：")
                for check in failed_checks:
                    lines.append(f"  - ❌ {check['name']}: {check['details']}")

        warnings = quality_report.get("warnings", [])
        if warnings:
            lines.append("- **质量警告**：")
            for w in warnings[:3]:
                lines.append(f"  - {w}")

        field_issues = quality_report.get("field_issues", [])
        if field_issues:
            high_issues = [i for i in field_issues if i.get("severity") == "high"]
            if high_issues:
                lines.append(f"- **可疑提取项**：{len(high_issues)} 个字段可能存在提取异常，建议人工复核")

        lines.append("")
        lines.append("---")
        lines.append("")
        return lines

    def _build_data_summary(self, extraction: Dict[str, Any], issues: List[Any], style: str = "government") -> List[str]:
        lines: List[str] = ["## 数据摘要", ""]
        lines.append("| 项目 | 内容 | 状态 |")
        lines.append("|:---|:---|:---|")

        system = extraction.get("system_info") or {}
        resources = extraction.get("data_resources") or []
        records = extraction.get("records") or []
        share_records = extraction.get("share_records") or []
        collect_records = extraction.get("collect_records") or []
        primary = resources[0] if resources else {}

        def row(label: str, value: str, ok: bool) -> str:
            status = "✅" if ok else "🔴"
            return f"| {label} | {value or '（未填写）'} | {status} |"

        lines.append(row("单位/部门", system.get("unit_and_department", ""), bool(system.get("unit_and_department"))))
        lines.append(row("系统名称", system.get("system_name", ""), bool(system.get("system_name"))))
        lines.append(row("上线时间", system.get("system_launch_time", ""), bool(system.get("system_launch_time"))))

        if resources:
            lines.append(row("数据资源", primary.get("resource_name_cn", ""), bool(primary.get("resource_name_cn"))))
            lines.append(row("目前数据量", primary.get("current_data_volume", ""), bool(primary.get("current_data_volume"))))
            lines.append(row("数据增量", primary.get("data_increment", ""), True))
            lines.append(row("更新频率", primary.get("update_frequency", ""), bool(primary.get("update_frequency"))))
            total_items = sum(len(r.get("data_items", [])) for r in resources)
            lines.append(f"| 数据项数 | {total_items} 项 | ✅ |")
        elif share_records or collect_records:
            lines.append(f"| 共享需求记录 | {len(share_records)} 条 | ✅ |")
            lines.append(f"| 采集需求记录 | {len(collect_records)} 条 | ✅ |")
        elif records:
            lines.append(f"| 记录数 | {len(records)} 条 | ✅ |")

        lines.append("")

        # technical 风格增加原始值详情
        if style == "technical" and resources and primary.get("data_items"):
            lines.append("### 数据项原始值（前5项）")
            lines.append("")
            lines.append("| 字段名 | 中文描述 | 类型 | 共享类型 | 备注 |")
            lines.append("|:---|:---|:---|:---|:---|")
            for item in primary.get("data_items", [])[:5]:
                lines.append(f"| {item.get('data_item_en', '—')} | {item.get('data_item_cn', '—')} | {item.get('data_item_type', '—')} | {item.get('share_type', '—')} | {item.get('remarks', '—')} |")
            lines.append("")

        lines.append("---")
        lines.append("")
        return lines

    def _build_rectification(self, issues: List[Any], style: str) -> List[str]:
        lines: List[str] = ["## 整改指引", ""]
        groups = self._group_issues(issues)
        highs = groups.get("high", [])
        mediums = groups.get("medium", [])
        all_issues = highs + mediums

        if not all_issues:
            lines.append("未发现需要整改的问题。" if style != "friendly" else "太棒了！这份材料没什么大问题，可以直接提交啦~ 🎉")
            lines.append("")
            lines.append("---")
            lines.append("")
            return lines

        if style == "friendly":
            lines.append("👇 按下面的步骤改，很快就能通过：")
            lines.append("")
            for idx, i in enumerate(all_issues, 1):
                lines.append(f"**第 {idx} 步：修改「{i.field_name}」**")
                lines.append(f"- 😕 问题：{i.message}")
                if i.suggestion:
                    lines.append(f"- ✅ 做法：{i.suggestion}")
                if i.value is not None and str(i.value):
                    lines.append(f"- 📝 当前填的是：`{i.value}`")
                    if i.suggestion and "例如" in i.suggestion:
                        example = i.suggestion.split("例如")[-1].strip("：: ")
                        lines.append(f"- 💡 参考写法：{example}")
                lines.append("")
        else:
            if highs:
                lines.append("### 🚨 立即整改")
                lines.append("")
                for idx, i in enumerate(highs, 1):
                    lines.append(f"**{idx}. {i.field_name}**")
                    lines.append(f"- 规则：{i.rule_id} [{i.layer}]")
                    lines.append(f"- 路径：`{i.field_path}`")
                    lines.append(f"- 问题：{i.message}")
                    if i.suggestion:
                        lines.append(f"- 建议：{i.suggestion}")
                    if i.value is not None and str(i.value):
                        lines.append(f"- 当前值：`{i.value}`")
                    lines.append("")

            if mediums:
                lines.append("### 💡 建议优化")
                lines.append("")
                for idx, i in enumerate(mediums, 1):
                    lines.append(f"**{idx}. {i.field_name}**")
                    lines.append(f"- 规则：{i.rule_id} [{i.layer}]")
                    lines.append(f"- 路径：`{i.field_path}`")
                    lines.append(f"- 问题：{i.message}")
                    if i.suggestion:
                        lines.append(f"- 建议：{i.suggestion}")
                    lines.append("")

        lines.append("---")
        lines.append("")
        return lines

    def _build_checklist(self, issues: List[Any], style: str, extraction: Dict[str, Any]) -> List[str]:
        lines: List[str] = ["## 审核检查项", ""]
        lines.append("| 检查项 | 状态 |")
        lines.append("|:---|:---|")

        doc_type = extraction.get("document_type", "")
        failed_ids = {i.rule_id for i in issues}

        # 尝试加载对应规则文件，列出所有规则状态
        rules_path = Path(__file__).resolve().parent.parent / "rules" / f"{doc_type}.json"
        check_items: List[Tuple[str, str]] = []
        if rules_path.exists():
            import json
            try:
                with rules_path.open("r", encoding="utf-8") as f:
                    rules_data = json.load(f)
                for rule in rules_data.get("rules", []):
                    if not rule.get("enabled", True):
                        continue
                    check_items.append((rule.get("name", rule.get("id", "")), rule.get("id", "")))
            except Exception:
                pass

        # 如果加载失败，回退到从 issues 中提取
        if not check_items:
            for i in issues:
                check_items.append((i.rule_name, i.rule_id))

        for name, rid in check_items:
            status = "🔴 不通过" if rid in failed_ids else "✅ 通过"
            lines.append(f"| {name} | {status} |")

        lines.append("")
        conclusion = self._conclusion_from_issues(issues)
        lines.append(f"**综合评定**：{conclusion}")
        lines.append("")
        return lines
