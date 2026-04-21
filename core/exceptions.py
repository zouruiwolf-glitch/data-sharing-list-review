"""
错误分类模块（v3.1）

区分用户错误（输入问题）和程序错误（内部异常），
提供更友好的错误提示和整改建议。
"""

from __future__ import annotations

from typing import Optional


class ErrorCategory:
    """错误类别常量"""
    USER_ERROR = "user_error"      # 用户输入错误
    PROGRAM_ERROR = "program_error"  # 程序内部错误


class ReviewError(Exception):
    """
    分类审核错误。

    Attributes:
        message: 错误描述
        category: 错误类别（user_error / program_error）
        suggestion: 整改建议（仅对用户错误有效）
        original_error: 原始异常（仅对程序错误有效）
    """

    def __init__(
        self,
        message: str,
        category: str = ErrorCategory.PROGRAM_ERROR,
        suggestion: str = "",
        original_error: Optional[Exception] = None
    ):
        self.category = category
        self.suggestion = suggestion
        self.original_error = original_error
        super().__init__(message)

    def to_user_message(self) -> str:
        """生成面向用户的错误提示"""
        if self.category == ErrorCategory.USER_ERROR:
            lines = [f"⚠️ 输入错误：{self.message}"]
            if self.suggestion:
                lines.append(f"💡 建议：{self.suggestion}")
            return "\n".join(lines)
        else:
            lines = [f"❌ 程序错误：{self.message}"]
            if self.original_error:
                lines.append(f"原始错误：{self.original_error}")
            lines.append("请联系技术支持。")
            return "\n".join(lines)

    def is_user_error(self) -> bool:
        """判断是否为用户错误"""
        return self.category == ErrorCategory.USER_ERROR


# 预定义的常见错误
def file_not_found(path: str) -> ReviewError:
    """文件不存在错误"""
    return ReviewError(
        f"文件不存在: {path}",
        category=ErrorCategory.USER_ERROR,
        suggestion="请检查文件路径是否正确，确保文件已保存"
    )


def document_corrupted(file_name: str, original: Exception = None) -> ReviewError:
    """文档损坏错误"""
    return ReviewError(
        f"文档格式损坏: {file_name}",
        category=ErrorCategory.USER_ERROR,
        suggestion="请确保文件是有效的 Word 文档(.docx)，尝试用 Word 打开检查",
        original_error=original
    )


def document_type_unknown(file_name: str) -> ReviewError:
    """文档类型无法识别"""
    return ReviewError(
        f"无法识别文档类型: {file_name}",
        category=ErrorCategory.USER_ERROR,
        suggestion="文件名需包含环节关键词：立项、初设需求、初设共享、初验、试运行"
    )


def extraction_failed(file_name: str, original: Exception = None) -> ReviewError:
    """文档解析失败"""
    return ReviewError(
        f"文档解析失败: {file_name}",
        category=ErrorCategory.PROGRAM_ERROR,
        original_error=original
    )


def rule_file_missing(rule_path: str) -> ReviewError:
    """规则文件缺失"""
    return ReviewError(
        f"规则文件缺失: {rule_path}",
        category=ErrorCategory.PROGRAM_ERROR,
        suggestion="请检查 rules/ 目录是否完整"
    )