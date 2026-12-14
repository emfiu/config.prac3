"""Tests for the educational configuration language."""

import unittest

from src.translator import LanguageError, translate


class TranslatorTests(unittest.TestCase):
    def test_integer_and_negative_float(self) -> None:
        self.assertEqual(translate("{count => 12, delta => -2.5}"), {
            "count": 12,
            "delta": -2.5,
        })

    def test_fraction_and_exponent_numbers(self) -> None:
        self.assertEqual(translate("{a => .5, b => 2e2}"), {
            "a": 0.5,
            "b": 200.0,
        })

    def test_arrays_allow_whitespace_separators(self) -> None:
        self.assertEqual(translate("[1 2 [3 4]]"), [1, 2, [3, 4]])

    def test_nested_dictionary_and_trailing_comma(self) -> None:
        self.assertEqual(translate("{a => {b => 3,},}"), {"a": {"b": 3}})

    def test_constant_reference_in_nested_values(self) -> None:
        source = "var base := [4 {limit => 9}] {copy => $base$}"
        self.assertEqual(translate(source), {"copy": [4, {"limit": 9}]})

    def test_line_and_multiline_comments(self) -> None:
        source = "\\ comment\n(var notes\n can span lines) [1 2]"
        self.assertEqual(translate(source), [1, 2])

    def test_unknown_constant_fails(self) -> None:
        with self.assertRaisesRegex(LanguageError, "unknown constant"):
            translate("{port => $missing$}")

    def test_duplicate_constant_fails(self) -> None:
        with self.assertRaisesRegex(LanguageError, "already declared"):
            translate("var size := 1 var size := 2 {size => $size$}")

    def test_duplicate_dictionary_key_fails(self) -> None:
        with self.assertRaisesRegex(LanguageError, "duplicate dictionary key"):
            translate("{size => 1, size => 2}")

    def test_malformed_input_fails(self) -> None:
        with self.assertRaisesRegex(LanguageError, "syntax error"):
            translate("{size = 2}")


if __name__ == "__main__":
    unittest.main()
