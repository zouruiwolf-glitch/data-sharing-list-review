"""
LLM 客户端（v3.0 平台层）

为规则引擎 L2/L3 层提供语义判断能力。
支持 OpenAI 兼容 API（Kimi、Moonshot、OpenAI 等），纯标准库实现，无外部依赖。
"""

from __future__ import annotations

import json
import os
import urllib.request
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseLLMClient(ABC):
    """LLM 客户端抽象基类。"""

    @abstractmethod
    def confirm(self, rule: dict, preliminary: dict) -> dict:
        """
        L2 层：语义复核。
        返回 {"status": "pass"|"fail", "confidence": float, "reasoning": str}
        """
        ...

    @abstractmethod
    def judge(self, rule: dict, data: dict, context: dict) -> dict:
        """
        L3 层：语义判断。
        返回 {"status": "pass"|"fail"|"manual_review", "confidence": float, "reasoning": str}
        """
        ...

    def generate(self, prompt: str) -> str:
        """通用文本生成，用于批量分析等场景。子类可覆盖。"""
        raise NotImplementedError("该 LLM 客户端未实现通用 generate 接口。")


class MockLLMClient(BaseLLMClient):
    """
    模拟 LLM 客户端，用于离线测试和开发。

    返回确定性结果，不发起网络请求。
    """

    def confirm(self, rule: dict, preliminary: dict) -> dict:
        """L2：总是确认 Python 初筛结果。"""
        return {
            "status": "fail",
            "confidence": 0.85,
            "reasoning": "【模拟】Python 初筛命中，LLM 确认属实。",
        }

    def judge(self, rule: dict, data: dict, context: dict) -> dict:
        """L3：根据关键词做简单兜底判断。"""
        value = str(data.get("value", "")).lower()
        t = rule.get("type", "")

        if t == "semantic_check" and any(kw in value for kw in ["log", "config", "sys", "tmp", "test", "temp"]):
            return {
                "status": "fail",
                "confidence": 0.75,
                "reasoning": "【模拟】名称包含常见无关表关键词，疑似业务无关表。",
            }
        return {
            "status": "pass",
            "confidence": 0.8,
            "reasoning": "【模拟】未检测到明显异常，建议通过。",
        }

    def generate(self, prompt: str) -> str:
        return f"MOCK_GENERATE: {prompt[:80]}..."


class OpenAICompatibleLLMClient(BaseLLMClient):
    """
    OpenAI 兼容 API 客户端。

    支持通过环境变量配置：
    - LLM_API_KEY: API 密钥
    - LLM_BASE_URL: 基础 URL（默认 https://api.moonshot.cn/v1）
    - LLM_MODEL: 模型名称（默认 moonshot-v1-8k）
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 30,
    ):
        self.api_key = api_key or os.getenv("LLM_API_KEY", "")
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "https://api.moonshot.cn/v1")).rstrip("/")
        self.model = model or os.getenv("LLM_MODEL", "moonshot-v1-8k")
        self.timeout = timeout

        if not self.api_key:
            raise ValueError("缺少 LLM API Key。请设置环境变量 LLM_API_KEY 或通过参数传入。")

    def _call(self, messages: list[dict[str, str]], temperature: float = 0.1) -> str:
        """发起 HTTP 请求并返回 LLM 的文本回复。"""
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode("utf-8")
            raise RuntimeError(f"LLM API 请求失败: {exc.code} {exc.reason} - {error_body}") from exc
        except Exception as exc:
            raise RuntimeError(f"LLM API 调用异常: {exc}") from exc

    def confirm(self, rule: dict, preliminary: dict) -> dict:
        """L2：语义复核。"""
        value = preliminary.get("value", "")
        prompt = f"""你是一位政务数据审核专家。请根据以下规则进行复核判断。

规则名称：{rule.get('name', '')}
规则说明：{rule.get('message', '')}
当前字段值：{value}

Python 初筛结果：命中该规则。

请判断 Python 初筛结果是否正确。如果是误报（字段值实际上不违规），返回 pass；如果确实违规，返回 fail。
必须按以下 JSON 格式返回，不要包含任何其他内容：
{{"status": "pass" 或 "fail", "confidence": 0.0-1.0, "reasoning": "简短判断理由"}}
"""
        return self._parse_json_response(self._call([{"role": "user", "content": prompt}]))

    def judge(self, rule: dict, data: dict, context: dict) -> dict:
        """L3：语义判断。"""
        value = data.get("value", "")
        prompt = f"""你是一位政务数据审核专家。请根据以下规则进行语义判断。

规则名称：{rule.get('name', '')}
规则说明：{rule.get('message', '')}
Prompt：{rule.get('prompt', '')}
当前字段值：{value}

请判断该字段值是否违规。
- 如果明确违规，返回 fail
- 如果不违规，返回 pass
- 如果不确定，返回 manual_review

必须按以下 JSON 格式返回，不要包含任何其他内容：
{{"status": "pass" 或 "fail" 或 "manual_review", "confidence": 0.0-1.0, "reasoning": "简短判断理由"}}
"""
        return self._parse_json_response(self._call([{"role": "user", "content": prompt}]))

    def generate(self, prompt: str) -> str:
        return self._call([{"role": "user", "content": prompt}])

    @staticmethod
    def _parse_json_response(text: str) -> dict:
        """从 LLM 返回的文本中提取 JSON。"""
        text = text.strip()
        # 尝试去除 markdown 代码块标记
        if text.startswith("```"):
            lines = text.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            result = json.loads(text)
            return {
                "status": result.get("status", "manual_review"),
                "confidence": float(result.get("confidence", 0.5)),
                "reasoning": result.get("reasoning", ""),
            }
        except json.JSONDecodeError as exc:
            # 兜底：如果 JSON 解析失败，返回 manual_review
            return {
                "status": "manual_review",
                "confidence": 0.0,
                "reasoning": f"LLM 返回格式异常，无法解析: {text[:200]}",
            }


def create_llm_client(client_type: str = "auto") -> Optional[BaseLLMClient]:
    """
    工厂函数：根据配置自动创建 LLM 客户端。

    参数：
        client_type: "auto" | "mock" | "openai"
            - auto: 若环境变量 LLM_API_KEY 存在则创建 OpenAICompatibleLLMClient，否则返回 MockLLMClient
            - mock: 始终返回 MockLLMClient
            - openai: 始终尝试创建 OpenAICompatibleLLMClient（缺少 key 时报错）
    """
    t = client_type.lower()
    if t == "mock":
        return MockLLMClient()
    if t == "openai":
        return OpenAICompatibleLLMClient()
    if t == "auto":
        if os.getenv("LLM_API_KEY"):
            return OpenAICompatibleLLMClient()
        return MockLLMClient()
    raise ValueError(f"未知的 LLM 客户端类型: {client_type}")
