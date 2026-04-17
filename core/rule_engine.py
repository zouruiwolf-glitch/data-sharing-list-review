"""
规则引擎（v3.0 平台层）

支持 L1（确定性规则 100% Python 执行）、L2（Python 初筛 + LLM 复核）、
L3（纯 LLM 语义判断 + 置信度标注）三层执行模型。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Protocol


@dataclass
class Issue:
    rule_id: str
    rule_name: str
    field_name: str
    field_path: str
    severity: str  # high | medium | low
    message: str
    suggestion: str = ""
    value: Any = None
    layer: str = "L1"  # L1 | L2 | L3
    confidence: float = 1.0
    context: Dict[str, Any] = field(default_factory=dict)


class LLMClient(Protocol):
    """LLM 客户端协议，L2/L3 层使用。"""

    def confirm(self, rule: dict, preliminary: dict) -> dict:
        """L2 层：语义复核，返回 {"status": "pass"|"fail", "confidence": float, "reasoning": str}"""
        ...

    def judge(self, rule: dict, data: dict, context: dict) -> dict:
        """L3 层：语义判断，返回 {"status": "pass"|"fail"|"manual_review", "confidence": float, "reasoning": str}"""
        ...


class RuleEngine:
    """
    规则执行引擎。

    加载结构化规则 JSON，对提取结果执行分层检查。
    """

    def __init__(self, rules_path: str | Path, llm_client: Optional[LLMClient] = None):
        self.rules_path = Path(rules_path)
        self.llm = llm_client
        self.rules: List[Dict[str, Any]] = []
        self._load_rules()

    def _load_rules(self) -> None:
        if not self.rules_path.exists():
            raise FileNotFoundError(f"规则文件不存在: {self.rules_path}")
        with self.rules_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        self.rules = data.get("rules", [])

    # ------------------------------------------------------------------
    # 公共执行入口
    # ------------------------------------------------------------------
    def execute(self, data: Dict[str, Any]) -> List[Issue]:
        issues: List[Issue] = []
        for rule in self.rules:
            if not rule.get("enabled", True):
                continue
            layer = rule.get("layer", self._infer_layer(rule))
            if layer == "L1":
                issues.extend(self._run_l1(rule, data))
            elif layer == "L2":
                issues.extend(self._run_l2(rule, data))
            elif layer == "L3":
                issues.extend(self._run_l3(rule, data))
        return issues

    @staticmethod
    def _infer_layer(rule: dict) -> str:
        t = rule.get("type", "")
        if t in ("required", "conditional_required", "item_required", "regex", "enum", "range", "format", "conditional_format", "not_equal"):
            return "L1"
        elif t in ("sensitive_keyword", "keyword_match"):
            return "L2"
        return "L3"

    # ------------------------------------------------------------------
    # L1：确定性规则
    # ------------------------------------------------------------------
    def _run_l1(self, rule: dict, data: dict) -> List[Issue]:
        rule_type = rule.get("type", "")
        runner: Callable[[dict, dict], List[Issue]] = getattr(self, f"_l1_{rule_type}", self._l1_unsupported)
        return runner(rule, data)

    def _l1_unsupported(self, rule: dict, data: dict) -> List[Issue]:
        return []

    # --- required -------------------------------------------------------
    def _l1_required(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            value = ctx.get(key)
            if self._is_empty(value):
                issues.append(self._make_issue(rule, field_path, value, ctx))
        return issues

    # --- conditional_required -------------------------------------------
    def _l1_conditional_required(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        conditions = rule.get("conditions", [])
        exception = rule.get("exception")
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            if not self._eval_conditions(conditions, ctx, data):
                continue
            if exception and self._eval_condition(exception, ctx, data):
                continue
            value = ctx.get(key)
            if self._is_empty(value):
                issues.append(self._make_issue(rule, field_path, value, ctx))
        return issues

    # --- item_required --------------------------------------------------
    def _l1_item_required(self, rule: dict, data: dict) -> List[Issue]:
        # item_required 与 conditional_required 逻辑相同，只是没有附加条件
        return self._l1_conditional_required(rule, data)

    # --- regex ----------------------------------------------------------
    def _l1_regex(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        pattern = rule.get("pattern", "")
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            value = ctx.get(key)
            if not self._is_empty(value) and not re.search(pattern, str(value)):
                issues.append(self._make_issue(rule, field_path, value, ctx))
        return issues

    # --- enum -----------------------------------------------------------
    def _l1_enum(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        valid = rule.get("values", [])
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            value = ctx.get(key)
            if not self._is_empty(value) and str(value) not in valid:
                issues.append(self._make_issue(rule, field_path, value, ctx))
        return issues

    # --- range ----------------------------------------------------------
    def _l1_range(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        op = rule.get("operator", "gt")
        threshold = rule.get("value")
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            raw = ctx.get(key)
            num = self._to_number(raw)
            if num is None:
                continue
            if op == "gt" and not (num > threshold):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
            elif op == "gte" and not (num >= threshold):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
            elif op == "lt" and not (num < threshold):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
            elif op == "lte" and not (num <= threshold):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
            elif op == "eq" and not (num == threshold):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
            elif op == "ne" and not (num != threshold):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
                issues.append(self._make_issue(rule, field_path, raw, ctx))
        return issues

    # --- format ---------------------------------------------------------
    def _l1_format(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        fmt = rule.get("format", "")
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            raw = ctx.get(key)
            if self._is_empty(raw) and fmt != "not_only_slash":
                continue
            if self._format_fail(fmt, raw):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
        return issues

    # --- conditional_format ---------------------------------------------
    def _l1_conditional_format(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        fmt = rule.get("format", "")
        conditions = rule.get("conditions", [])
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            if not self._eval_conditions(conditions, ctx, data):
                continue
            raw = ctx.get(key)
            if self._is_empty(raw):
                continue
            if self._format_fail(fmt, raw):
                issues.append(self._make_issue(rule, field_path, raw, ctx))
        return issues

    @staticmethod
    def _format_fail(fmt: str, raw: Any) -> bool:
        if fmt == "not_pure_number":
            return bool(re.fullmatch(r"\d+", str(raw).strip()))
        if fmt == "positive_integer":
            return not bool(re.fullmatch(r"\d+", str(raw).strip()))
        if fmt == "not_only_slash":
            return str(raw).strip() == "/"
        return False

    # --- not_equal ------------------------------------------------------
    def _l1_not_equal(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        compare_path = rule.get("compare_path", "")
        field_targets = self._resolve_paths(data, field_path)
        compare_targets = self._resolve_paths(data, compare_path)
        issues: List[Issue] = []
        for (fctx, fkey), (cctx, ckey) in zip(field_targets, compare_targets):
            fval = str(fctx.get(fkey) or "").strip()
            cval = str(cctx.get(ckey) or "").strip()
            if not fval or not cval:
                continue
            if fval.lower() == cval.lower():
                issues.append(self._make_issue(rule, field_path, fval, fctx))
        return issues

    # ------------------------------------------------------------------
    # L2：半确定性规则（Python 初筛 + LLM 复核）
    # ------------------------------------------------------------------
    def _run_l2(self, rule: dict, data: dict) -> List[Issue]:
        rule_type = rule.get("type", "")
        if rule_type == "sensitive_keyword":
            return self._l2_sensitive_keyword(rule, data)
        return []

    def _l2_sensitive_keyword(self, rule: dict, data: dict) -> List[Issue]:
        field_path = rule["field_path"]
        keywords = rule.get("keywords", [])
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            value = str(ctx.get(key) or "")
            hit = any(kw.lower() in value.lower() for kw in keywords)
            if not hit:
                continue
            if self.llm:
                result = self.llm.confirm(rule, {"value": value, "context": ctx})
                if result.get("status") != "fail":
                    continue
                issues.append(self._make_issue(
                    rule, field_path, value, ctx,
                    layer="L2",
                    confidence=result.get("confidence", 0.8),
                ))
            else:
                # 无 LLM 时直接采纳 Python 初筛结果
                issues.append(self._make_issue(rule, field_path, value, ctx, layer="L2", confidence=0.8))
        return issues

    # ------------------------------------------------------------------
    # L3：纯 LLM 语义判断
    # ------------------------------------------------------------------
    def _run_l3(self, rule: dict, data: dict) -> List[Issue]:
        if not self.llm:
            return []
        field_path = rule["field_path"]
        targets = self._resolve_paths(data, field_path)
        issues: List[Issue] = []
        for ctx, key in targets:
            value = ctx.get(key)
            result = self.llm.judge(rule, {"value": value}, ctx)
            status = result.get("status", "manual_review")
            confidence = result.get("confidence", 0.5)
            if status == "fail" and confidence >= 0.6:
                issues.append(self._make_issue(
                    rule, field_path, value, ctx,
                    layer="L3", confidence=confidence
                ))
        return issues

    # ------------------------------------------------------------------
    # 路径解析与条件求值
    # ------------------------------------------------------------------
    @staticmethod
    def _resolve_paths(data: dict, field_path: str) -> List[tuple[dict, str]]:
        """
        解析字段路径，支持嵌套对象和数组遍历。

        例如：
        - "system_info.system_launch_time" -> [(system_info_dict, "system_launch_time")]
        - "data_resources[].data_items[].data_item_cn" -> 遍历所有 resource 和 item
        """
        parts = field_path.split(".")
        return list(RuleEngine._walk(data, parts))

    @staticmethod
    def _walk(obj: Any, parts: List[str]) -> Any:
        if not parts:
            return
        head, *tail = parts
        if head.endswith("[]"):
            key = head[:-2]
            arr = obj.get(key) if isinstance(obj, dict) else None
            if not isinstance(arr, list):
                return
            for item in arr:
                if tail:
                    yield from RuleEngine._walk(item, tail)
                else:
                    yield (obj, key)
        else:
            if not tail:
                if isinstance(obj, dict):
                    yield (obj, head)
            else:
                child = obj.get(head) if isinstance(obj, dict) else None
                if child is not None:
                    yield from RuleEngine._walk(child, tail)

    def _eval_conditions(self, conditions: List[dict], local_ctx: dict, root_data: dict) -> bool:
        return all(self._eval_condition(c, local_ctx, root_data) for c in conditions)

    def _eval_condition(self, condition: dict, local_ctx: dict, root_data: dict) -> bool:
        field_path = condition["field_path"]
        op = condition["operator"]
        threshold = condition["value"]

        # 优先从 local_ctx 解析（如果路径是单 key）
        if "." not in field_path and "[]" not in field_path:
            raw = local_ctx.get(field_path)
        else:
            targets = list(self._resolve_paths(root_data, field_path))
            if not targets:
                return False
            # 取与 local_ctx 关联度最高的值：简化处理，取第一个
            raw = targets[0][0].get(targets[0][1])

        if op == "eq":
            return str(raw) == str(threshold)
        if op == "ne":
            return str(raw) != str(threshold)

        num = self._to_number(raw)
        t_num = self._to_number(threshold)
        if num is None or t_num is None:
            return False

        if op == "gt":
            return num > t_num
        if op == "gte":
            return num >= t_num
        if op == "lt":
            return num < t_num
        if op == "lte":
            return num <= t_num
        return False

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------
    @staticmethod
    def _is_empty(value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str) and value.strip() in ("", "/"):
            return True
        return False

    @staticmethod
    def _to_number(value: Any) -> Optional[float]:
        if value is None:
            return None
        s = str(value).strip().replace(",", "").replace("条", "").replace("个", "")
        # 尝试提取第一个数字序列（如 "104,448条" -> 104448）
        m = re.search(r"-?\d+(?:\.\d+)?", s)
        if not m:
            return None
        try:
            return float(m.group())
        except ValueError:
            return None

    def _make_issue(
        self,
        rule: dict,
        field_path: str,
        value: Any,
        context: dict,
        layer: str = "L1",
        confidence: float = 1.0,
    ) -> Issue:
        return Issue(
            rule_id=rule.get("id", "UNKNOWN"),
            rule_name=rule.get("name", ""),
            field_name=rule.get("field_name", field_path.split(".")[-1]),
            field_path=field_path,
            severity=rule.get("severity", "medium"),
            message=rule.get("message", ""),
            suggestion=rule.get("suggestion", ""),
            value=value,
            layer=layer,
            confidence=confidence,
            context=dict(context),
        )
