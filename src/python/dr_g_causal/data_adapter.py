"""ICD编码标准化模块。

支持 ICD-10（诊断）和 ICD-9-CM（手术操作）编码的标准化：
- 前缀归一化
- 智能模糊匹配（容许编码尾部省略）
- 编码有效性校验
- 编码类型检测
- 严格输入校验（字符集、长度、格式）
"""

import re
from typing import Literal

from dr_g_causal.exceptions import InvalidCodeError, InvalidInputError

# 允许的字符集：字母、数字、点号、分号、逗号
ALLOWED_CHARS_PATTERN = re.compile(r"^[A-Za-z0-9.;,\s\-]+$")
# 最大编码长度
MAX_CODE_LENGTH = 50
# 最大总输入长度
MAX_INPUT_LENGTH = 2000


def _validate_input_string(input_str: str, field_name: str = "输入") -> None:
    """严格校验输入字符串（不包括空字符串校验）。

    Args:
        input_str: 输入字符串
        field_name: 字段名称（用于错误信息）

    Raises:
        InvalidInputError: 输入校验失败
    """
    if len(input_str) > MAX_INPUT_LENGTH:
        raise InvalidInputError(
            f"{field_name}过长：{len(input_str)} 字符（最大 {MAX_INPUT_LENGTH} 字符）"
        )

    # 检查字符集
    if not ALLOWED_CHARS_PATTERN.match(input_str):
        # 找出非法字符
        invalid_chars = set(re.findall(r"[^A-Za-z0-9.;,\s\-]", input_str))
        raise InvalidInputError(
            f"{field_name}包含非法字符：{', '.join(repr(c) for c in invalid_chars)}"
        )


class CodeNormalizer:
    """ICD编码标准化器。

    支持 ICD-10 诊断编码和 ICD-9-CM 手术操作编码的标准化与校验。
    """

    # ICD-10 诊断编码正则：A开头的字母 + 数字，最长7位
    ICD10_PATTERN = re.compile(r"^[A-Z][0-9]{2}\.?[0-9A-Z]{0,4}$", re.IGNORECASE)

    # ICD-9-CM 手术操作编码正则：2位数字 + 可选小数位
    ICD9_PROCEDURE_PATTERN = re.compile(r"^[0-9]{2}\.?[0-9]{0,2}$")

    def __init__(self, allow_fuzzy: bool = True):
        """初始化标准化器。

        Args:
            allow_fuzzy: 是否允许模糊匹配（尾部省略的编码）
        """
        self.allow_fuzzy = allow_fuzzy

    def normalize(self, code: str) -> str:
        """自动检测编码类型并标准化。

        Args:
            code: 原始编码字符串

        Returns:
            标准化后的编码字符串

        Raises:
            InvalidInputError: 输入校验失败（非空但格式不正确）
            InvalidCodeError: 编码无法识别
        """
        # 空字符串：保持原始行为，通过 detect_code_type 返回 "unknown"
        if not code:
            code_type = self.detect_code_type(code)
            if code_type == "unknown":
                raise InvalidCodeError(f"无法识别的编码类型: {code}")
            return code

        # 非空：进行严格输入校验
        _validate_input_string(code, "编码")

        code_type = self.detect_code_type(code)
        if code_type == "diagnosis":
            return self.normalize_diagnosis(code)
        elif code_type == "procedure":
            return self.normalize_procedure(code)
        else:
            raise InvalidCodeError(f"无法识别的编码类型: {code}")

    def normalize_diagnosis(self, code: str) -> str:
        """ICD-10 诊断编码标准化。

        - 去除空白
        - 转为大写
        - 去除小数点（下标会被标准化）
        - 严格长度校验（最大20字符）

        Args:
            code: ICD-10 诊断编码

        Returns:
            标准化后的编码（如 "A00" -> "A00", "A00.0" -> "A000"）

        Raises:
            InvalidCodeError: 编码为空或格式无效
            InvalidInputError: 输入校验失败
        """
        # 保留原始的空字符串校验（返回 InvalidCodeError 以保持向后兼容）
        if not code:
            raise InvalidCodeError("诊断编码不能为空")

        _validate_input_string(code, "诊断编码")

        if len(code.strip()) > 20:
            raise InvalidInputError(
                f"诊断编码过长：{len(code.strip())} 字符（最大 20 字符）"
            )

        original = code
        # 去除空白
        code = code.strip()
        # 转为大写
        code = code.upper()
        # 去除小数点（保留数字）
        code = code.replace(".", "")

        # 验证格式
        if not self.is_valid_diagnosis(code):
            raise InvalidCodeError(f"无效的 ICD-10 诊断编码格式: {original}")

        return code

    def normalize_procedure(self, code: str) -> str:
        """ICD-9-CM 手术操作编码标准化。

        - 去除空白
        - 保持前导零（标准格式要求）
        - 去除小数点
        - 严格长度校验（最大10字符）

        Args:
            code: ICD-9-CM 手术操作编码

        Returns:
            标准化后的编码（如 "01" -> "01", "01.0" -> "010", "99.99" -> "9999"）

        Raises:
            InvalidCodeError: 编码为空或格式无效
            InvalidInputError: 输入校验失败
        """
        # 保留原始的空字符串校验（返回 InvalidCodeError 以保持向后兼容）
        if not code:
            raise InvalidCodeError("手术操作编码不能为空")

        _validate_input_string(code, "手术操作编码")

        if len(code.strip()) > 10:
            raise InvalidInputError(
                f"手术操作编码过长：{len(code.strip())} 字符（最大 10 字符）"
            )

        original = code
        # 去除空白
        code = code.strip()
        # 检查是否包含多个小数点（无效格式）
        if code.count(".") > 1:
            raise InvalidCodeError(f"无效的 ICD-9-CM 手术操作编码格式: {original}")
        # 去除小数点
        code = code.replace(".", "")

        # 验证格式
        if not self.is_valid_procedure(code):
            raise InvalidCodeError(f"无效的 ICD-9-CM 手术操作编码格式: {original}")

        return code

    def is_valid_diagnosis(self, code: str) -> bool:
        """诊断编码有效性校验。

        Args:
            code: ICD-10 诊断编码

        Returns:
            是否有效
        """
        if not code:
            return False

        # 去除空白
        code = code.strip().upper()

        # 去除小数点后验证
        code_no_dot = code.replace(".", "")

        # 必须以字母开头，后跟2-7位数字/字母
        if not re.match(r"^[A-Z][0-9]{2}[0-9A-Z]{0,4}$", code_no_dot):
            return False

        return True

    def is_valid_procedure(self, code: str) -> bool:
        """手术操作编码有效性校验。

        Args:
            code: ICD-9-CM 手术操作编码

        Returns:
            是否有效
        """
        if not code:
            return False

        # 去除空白
        code = code.strip()

        # 检查是否包含多个小数点（无效格式）
        if code.count(".") > 1:
            return False

        # 去除小数点后验证
        code_no_dot = code.replace(".", "")

        # 必须是1-4位数字（1-2位主码 + 最多2位小数位）
        if not re.match(r"^[0-9]{1,4}$", code_no_dot):
            return False

        return True

    def detect_code_type(self, code: str) -> Literal["diagnosis", "procedure", "unknown"]:
        """自动检测编码类型（诊断/手术操作/未知）。

        Args:
            code: 编码字符串

        Returns:
            'diagnosis' - 诊断编码
            'procedure' - 手术操作编码
            'unknown' - 无法识别
        """
        if not code:
            return "unknown"

        code = code.strip()

        # ICD-10 诊断：以字母开头
        if re.match(r"^[A-Za-z]", code):
            return "diagnosis"

        # ICD-9-CM 手术操作：纯数字开头
        if re.match(r"^[0-9]", code):
            return "procedure"

        return "unknown"

    def fuzzy_match(self, code: str, valid_codes: list[str]) -> list[str]:
        """模糊匹配：在有效编码列表中查找可能匹配的编码。

        用于容许编码尾部省略的情况。

        Args:
            code: 输入编码（可能不完整）
            valid_codes: 有效编码列表

        Returns:
            可能的匹配列表（按相似度排序）
        """
        if not code or not valid_codes:
            return []

        normalized = self.normalize(code) if self.detect_code_type(code) != "unknown" else code.upper()

        matches = []
        for valid in valid_codes:
            # 前缀匹配
            if valid.startswith(normalized):
                matches.append((valid, len(normalized)))
            # 标准化后前缀匹配
            elif self.allow_fuzzy:
                try:
                    norm_valid = self.normalize(valid) if self.detect_code_type(valid) != "unknown" else valid.upper()
                    if norm_valid.startswith(normalized):
                        matches.append((valid, len(normalized)))
                except InvalidCodeError:
                    continue

        # 按匹配长度降序排序
        matches.sort(key=lambda x: x[1], reverse=True)
        return [m[0] for m in matches]


def normalize_diagnosis(code: str) -> str:
    """ICD-10 诊断编码标准化（便捷函数）。

    Args:
        code: ICD-10 诊断编码

    Returns:
        标准化后的编码
    """
    return CodeNormalizer().normalize_diagnosis(code)


def normalize_procedure(code: str) -> str:
    """ICD-9-CM 手术操作编码标准化（便捷函数）。

    Args:
        code: ICD-9-CM 手术操作编码

    Returns:
        标准化后的编码
    """
    return CodeNormalizer().normalize_procedure(code)


def is_valid_diagnosis(code: str) -> bool:
    """诊断编码有效性校验（便捷函数）。

    Args:
        code: ICD-10 诊断编码

    Returns:
        是否有效
    """
    return CodeNormalizer().is_valid_diagnosis(code)


def is_valid_procedure(code: str) -> bool:
    """手术操作编码有效性校验（便捷函数）。

    Args:
        code: ICD-9-CM 手术操作编码

    Returns:
        是否有效
    """
    return CodeNormalizer().is_valid_procedure(code)


def detect_code_type(code: str) -> Literal["diagnosis", "procedure", "unknown"]:
    """编码类型自动检测（便捷函数）。

    Args:
        code: 编码字符串

    Returns:
        编码类型
    """
    return CodeNormalizer().detect_code_type(code)
