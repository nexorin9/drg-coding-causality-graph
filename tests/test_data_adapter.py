"""data_adapter 模块单元测试。"""

import pytest

from dr_g_causal.data_adapter import (
    CodeNormalizer,
    detect_code_type,
    is_valid_diagnosis,
    is_valid_procedure,
    normalize_diagnosis,
    normalize_procedure,
)
from dr_g_causal.exceptions import InvalidCodeError


class TestCodeNormalizer:
    """CodeNormalizer 类测试。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.normalizer = CodeNormalizer()

    # normalize_diagnosis 测试
    def test_normalize_diagnosis_basic(self):
        """测试基本诊断编码标准化。"""
        assert self.normalizer.normalize_diagnosis("A00") == "A00"
        assert self.normalizer.normalize_diagnosis("J18") == "J18"

    def test_normalize_diagnosis_with_dot(self):
        """测试带小数点的诊断编码标准化。"""
        assert self.normalizer.normalize_diagnosis("A00.0") == "A000"
        assert self.normalizer.normalize_diagnosis("J18.9") == "J189"
        assert self.normalizer.normalize_diagnosis("E11.65") == "E1165"

    def test_normalize_diagnosis_lowercase(self):
        """测试小写转大写。"""
        assert self.normalizer.normalize_diagnosis("a00") == "A00"
        assert self.normalizer.normalize_diagnosis("j18.9") == "J189"

    def test_normalize_diagnosis_with_spaces(self):
        """测试去除空白。"""
        assert self.normalizer.normalize_diagnosis("  A00  ") == "A00"
        assert self.normalizer.normalize_diagnosis(" J18.9 ") == "J189"

    def test_normalize_diagnosis_invalid(self):
        """测试无效诊断编码。"""
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize_diagnosis("")
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize_diagnosis("123")
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize_diagnosis("A")

    # normalize_procedure 测试
    def test_normalize_procedure_basic(self):
        """测试基本手术操作编码标准化。"""
        assert self.normalizer.normalize_procedure("01") == "01"
        assert self.normalizer.normalize_procedure("99") == "99"

    def test_normalize_procedure_with_dot(self):
        """测试带小数点的手术操作编码标准化。"""
        assert self.normalizer.normalize_procedure("01.0") == "010"
        assert self.normalizer.normalize_procedure("99.99") == "9999"

    def test_normalize_procedure_leading_zero_removal(self):
        """测试前导零处理。"""
        assert self.normalizer.normalize_procedure("01") == "01"
        assert self.normalizer.normalize_procedure("1") == "1"

    def test_normalize_procedure_invalid(self):
        """测试无效手术操作编码。"""
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize_procedure("")
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize_procedure("ABC")
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize_procedure("1.2.3")

    # is_valid_diagnosis 测试
    def test_is_valid_diagnosis_true(self):
        """测试有效诊断编码。"""
        assert self.normalizer.is_valid_diagnosis("A00") is True
        assert self.normalizer.is_valid_diagnosis("J18.9") is True
        assert self.normalizer.is_valid_diagnosis("E11.65") is True
        assert self.normalizer.is_valid_diagnosis("Z100") is True

    def test_is_valid_diagnosis_false(self):
        """测试无效诊断编码。"""
        assert self.normalizer.is_valid_diagnosis("") is False
        assert self.normalizer.is_valid_diagnosis("123") is False
        assert self.normalizer.is_valid_diagnosis("A") is False
        assert self.normalizer.is_valid_diagnosis("A1") is False

    # is_valid_procedure 测试
    def test_is_valid_procedure_true(self):
        """测试有效手术操作编码。"""
        assert self.normalizer.is_valid_procedure("01") is True
        assert self.normalizer.is_valid_procedure("99") is True
        assert self.normalizer.is_valid_procedure("1") is True
        assert self.normalizer.is_valid_procedure("99.9") is True

    def test_is_valid_procedure_false(self):
        """测试无效手术操作编码。"""
        assert self.normalizer.is_valid_procedure("") is False
        assert self.normalizer.is_valid_procedure("ABC") is False
        assert self.normalizer.is_valid_procedure("1.2.3") is False
        assert self.normalizer.is_valid_procedure("A1") is False

    # detect_code_type 测试
    def test_detect_code_type_diagnosis(self):
        """测试诊断编码类型检测。"""
        assert self.normalizer.detect_code_type("A00") == "diagnosis"
        assert self.normalizer.detect_code_type("J18.9") == "diagnosis"
        assert self.normalizer.detect_code_type("Z100") == "diagnosis"

    def test_detect_code_type_procedure(self):
        """测试手术操作编码类型检测。"""
        assert self.normalizer.detect_code_type("01") == "procedure"
        assert self.normalizer.detect_code_type("99.99") == "procedure"

    def test_detect_code_type_unknown(self):
        """测试未知编码类型。"""
        assert self.normalizer.detect_code_type("") == "unknown"
        # 以字母开头会被识别为诊断类型（结构检测，非有效性检测）
        assert self.normalizer.detect_code_type("ABC") == "diagnosis"
        assert self.normalizer.detect_code_type("XYZ123") == "diagnosis"

    # normalize 测试（自动检测类型）
    def test_normalize_auto_detect_diagnosis(self):
        """测试自动检测并标准化诊断编码。"""
        assert self.normalizer.normalize("A00") == "A00"
        assert self.normalizer.normalize("a00.0") == "A000"

    def test_normalize_auto_detect_procedure(self):
        """测试自动检测并标准化手术操作编码。"""
        assert self.normalizer.normalize("01") == "01"
        assert self.normalizer.normalize("01.0") == "010"

    def test_normalize_auto_detect_invalid(self):
        """测试自动检测无效编码。"""
        with pytest.raises(InvalidCodeError):
            self.normalizer.normalize("")

    # fuzzy_match 测试
    def test_fuzzy_match(self):
        """测试模糊匹配。"""
        valid_codes = ["A000", "A001", "A00.1", "A00.2", "B00", "J18", "J18.9"]
        normalizer = CodeNormalizer(allow_fuzzy=True)

        matches = normalizer.fuzzy_match("A00", valid_codes)
        assert "A000" in matches
        assert "A001" in matches

        # 精确匹配优先
        matches = normalizer.fuzzy_match("J18.9", valid_codes)
        assert matches[0] == "J18.9"


class TestConvenienceFunctions:
    """便捷函数测试。"""

    def test_normalize_diagnosis(self):
        """测试 normalize_diagnosis 便捷函数。"""
        assert normalize_diagnosis("A00") == "A00"
        assert normalize_diagnosis("A00.0") == "A000"

    def test_normalize_procedure(self):
        """测试 normalize_procedure 便捷函数。"""
        assert normalize_procedure("01") == "01"
        assert normalize_procedure("01.0") == "010"

    def test_is_valid_diagnosis(self):
        """测试 is_valid_diagnosis 便捷函数。"""
        assert is_valid_diagnosis("A00") is True
        assert is_valid_diagnosis("A") is False

    def test_is_valid_procedure(self):
        """测试 is_valid_procedure 便捷函数。"""
        assert is_valid_procedure("01") is True
        assert is_valid_procedure("ABC") is False

    def test_detect_code_type(self):
        """测试 detect_code_type 便捷函数。"""
        assert detect_code_type("A00") == "diagnosis"
        assert detect_code_type("01") == "procedure"
        assert detect_code_type("") == "unknown"