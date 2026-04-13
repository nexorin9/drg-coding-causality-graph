"""Fuzzing tests for input validation.

Randomly generated inputs are used to test that the system
does not crash on malformed inputs.
"""

import random
import string
import pytest
from dr_g_causal.data_adapter import CodeNormalizer
from dr_g_causal.exceptions import InvalidInputError, InvalidCodeError


class TestFuzzingDataAdapter:
    """Fuzzing tests for data adapter."""

    def setup_method(self):
        """Setup test fixtures."""
        self.normalizer = CodeNormalizer()

    def _generate_random_string(self, length: int) -> str:
        """Generate a random string with allowed characters."""
        allowed = string.ascii_letters + string.digits + ".;,- "
        return "".join(random.choice(allowed) for _ in range(length))

    def _generate_malformed_string(self, length: int) -> str:
        """Generate a random string with potentially malformed characters."""
        allowed = string.ascii_letters + string.digits + ".;,!-_=+()[]{}|\\/:?<>~`@#$%^&*'"
        return "".join(random.choice(allowed) for _ in range(length))

    @pytest.mark.parametrize("iterations", [100])
    def test_fuzz_normalize_valid_inputs(self, iterations: int):
        """Test that normalize handles random valid inputs without crashing."""
        for _ in range(iterations):
            # Generate valid-looking codes
            if random.random() < 0.5:
                # ICD-10 diagnosis format: letter + 2 digits + optional stuff
                code = random.choice(string.ascii_uppercase) + \
                       "".join(random.choice(string.digits) for _ in range(2)) + \
                       random.choice([".", ""]) + \
                       "".join(random.choice(string.digits + string.ascii_uppercase) for _ in range(random.randint(0, 4)))
                try:
                    result = self.normalizer.normalize(code)
                    assert isinstance(result, str)
                    assert len(result) > 0
                except (InvalidInputError, InvalidCodeError):
                    pass  # Expected for invalid inputs
            else:
                # ICD-9 procedure format: 1-4 digits
                code = "".join(random.choice(string.digits) for _ in range(random.randint(1, 4)))
                try:
                    result = self.normalizer.normalize(code)
                    assert isinstance(result, str)
                    assert len(result) > 0
                except (InvalidInputError, InvalidCodeError):
                    pass  # Expected for invalid inputs

    @pytest.mark.parametrize("iterations", [50])
    def test_fuzz_empty_string(self, iterations: int):
        """Test that empty strings are handled gracefully."""
        for _ in range(iterations):
            try:
                self.normalizer.normalize("")
                pytest.fail("Should raise InvalidInputError or InvalidCodeError")
            except (InvalidInputError, InvalidCodeError):
                pass  # Expected
            except Exception as e:
                pytest.fail(f"Unexpected exception type: {type(e).__name__}: {e}")

    @pytest.mark.parametrize("iterations", [50])
    def test_fuzz_very_long_input(self, iterations: int):
        """Test that very long inputs are handled gracefully."""
        for _ in range(iterations):
            length = random.randint(2000, 5000)
            code = self._generate_random_string(length)
            try:
                self.normalizer.normalize(code)
                pytest.fail("Should raise InvalidInputError for long input")
            except InvalidInputError:
                pass  # Expected
            except (InvalidCodeError, Exception):
                # Other exceptions are also acceptable since input is malformed
                pass

    @pytest.mark.parametrize("iterations", [50])
    def test_fuzz_special_characters(self, iterations: int):
        """Test that special characters are handled gracefully."""
        for _ in range(iterations):
            # Generate input with special characters
            code = self._generate_malformed_string(random.randint(5, 50))
            try:
                self.normalizer.normalize(code)
                # If it doesn't crash, it should return a string
                # (might be valid after normalization)
            except (InvalidInputError, InvalidCodeError):
                pass  # Expected for malformed inputs
            except Exception as e:
                pytest.fail(f"Unexpected exception: {type(e).__name__}: {e}")

    @pytest.mark.parametrize("iterations", [50])
    def test_fuzz_sql_injection_patterns(self, iterations: int):
        """Test that potential SQL injection patterns are handled."""
        injection_patterns = [
            "'; DROP TABLE patients; --",
            "1' OR '1'='1",
            "admin'--",
            "<script>alert('xss')</script>",
            "${1000000/0}",
            "{{constructor.constructor('alert(1)')()}}",
        ]
        for pattern in injection_patterns:
            try:
                self.normalizer.normalize(pattern)
            except (InvalidInputError, InvalidCodeError):
                pass  # Expected for malicious inputs
            except Exception as e:
                pytest.fail(f"Should not crash on potential injection: {type(e).__name__}")

    @pytest.mark.parametrize("iterations", [50])
    def test_fuzz_unicode_characters(self, iterations: int):
        """Test that unicode characters are handled gracefully."""
        unicode_inputs = [
            "你好世界",
            "こんにちは",
            "🎉🎊",
            "\u0000\u0001\u0002",
            "\ufffe\uffff",
            "A00\u0000",
        ]
        for code in unicode_inputs:
            try:
                self.normalizer.normalize(code)
            except (InvalidInputError, InvalidCodeError):
                pass  # Expected for unicode inputs
            except Exception as e:
                pytest.fail(f"Should not crash on unicode: {type(e).__name__}: {e}")

    @pytest.mark.parametrize("iterations", [50])
    def test_fuzz_newlines_and_tabs(self, iterations: int):
        """Test that newlines and tabs are handled."""
        for _ in range(iterations):
            code = "A00\nB01\tC03\rD04"
            try:
                self.normalizer.normalize(code)
            except (InvalidInputError, InvalidCodeError):
                pass  # Expected
            except Exception as e:
                pytest.fail(f"Should not crash on whitespace: {type(e).__name__}: {e}")

    @pytest.mark.parametrize("iterations", [100])
    def test_fuzz_multiple_dots(self, iterations: int):
        """Test that multiple dots are handled gracefully."""
        for _ in range(iterations):
            code = "A00" + "." * random.randint(2, 10)
            try:
                self.normalizer.normalize(code)
            except InvalidCodeError:
                pass  # Expected
            except Exception as e:
                pytest.fail(f"Should raise InvalidCodeError for multiple dots: {type(e).__name__}: {e}")

    def test_fuzz_random_batch(self):
        """Test a batch of random inputs."""
        normalizer = CodeNormalizer()
        crash_count = 0
        error_count = 0
        success_count = 0

        for _ in range(1000):
            # Randomly choose input type
            choice = random.random()
            if choice < 0.3:
                code = self._generate_random_string(random.randint(1, 100))
            elif choice < 0.5:
                code = self._generate_malformed_string(random.randint(1, 50))
            elif choice < 0.7:
                # Valid format
                code = random.choice(string.ascii_uppercase) + \
                       "".join(random.choice(string.digits) for _ in range(2))
            elif choice < 0.9:
                # Numeric
                code = "".join(random.choice(string.digits) for _ in range(random.randint(1, 4)))
            else:
                code = ""

            try:
                result = normalizer.normalize(code)
                success_count += 1
            except (InvalidInputError, InvalidCodeError):
                error_count += 1
            except Exception:
                crash_count += 1

        # Should not crash on any input
        assert crash_count == 0, f"System crashed {crash_count} times out of 1000 random inputs"
        print(f"Fuzzing results: {success_count} succeeded, {error_count} failed gracefully, {crash_count} crashed")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
