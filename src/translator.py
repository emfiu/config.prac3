"""Translate the variant 7 configuration language to JSON."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import TypeAlias

from lark import Lark, Transformer, UnexpectedInput
from lark.exceptions import VisitError


GRAMMAR = r"""
start: statement*
?statement: constant_decl | value
constant_decl: "var" NAME ":=" value
?value: number
      | array
      | dictionary
      | constant_ref
number: NUMBER
array: "[" value* "]"
dictionary: "{" [pair ("," pair)* ","?] "}"
pair: NAME "=>" value
constant_ref: "$" NAME "$"
NUMBER: /-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?/
NAME: /[a-zA-Z][a-zA-Z0-9]*/
BLOCK_COMMENT.2: /\((?s:.*?)\)/
LINE_COMMENT.1: /\\[^\r\n]*/
%ignore BLOCK_COMMENT
%ignore LINE_COMMENT
%ignore /[\t\f\r\n ]+/
"""
SINGLE_OUTPUT_COUNT = 1


JsonValue: TypeAlias = int | float | list["JsonValue"] | dict[str, "JsonValue"]


@dataclass(frozen=True)
class ConstantDeclaration:
    name: str
    value: object


@dataclass(frozen=True)
class ConstantReference:
    name: str


@dataclass(frozen=True)
class Pair:
    name: str
    value: object


class LanguageError(ValueError):
    """An invalid program in the configuration language."""


class BuildTree(Transformer):
    """Convert the Lark parse tree into Python values and declarations."""

    def start(self, items: list[object]) -> list[object]:
        return list(items)

    def number(self, items: list[object]) -> int | float:
        token = str(items[0])
        if re.fullmatch(r"-?\d+", token):
            return int(token)
        return float(token)

    def array(self, items: list[object]) -> list[object]:
        return list(items)

    def pair(self, items: list[object]) -> Pair:
        return Pair(str(items[0]), items[1])

    def dictionary(self, items: list[object]) -> dict[str, object]:
        result: dict[str, object] = {}
        for item in items:
            pair = item
            if not isinstance(pair, Pair):
                raise LanguageError("invalid dictionary entry")
            if pair.name in result:
                raise LanguageError(f"duplicate dictionary key: {pair.name}")
            result[pair.name] = pair.value
        return result

    def constant_ref(self, items: list[object]) -> ConstantReference:
        return ConstantReference(str(items[0]))

    def constant_decl(self, items: list[object]) -> ConstantDeclaration:
        return ConstantDeclaration(str(items[0]), items[1])


PARSER = Lark(GRAMMAR, parser="lalr")


def resolve_value(value: object, constants: dict[str, object]) -> JsonValue:
    """Replace references with copies of previously declared constants."""
    if isinstance(value, ConstantReference):
        if value.name not in constants:
            raise LanguageError(f"unknown constant: {value.name}")
        return deepcopy(constants[value.name])  # type: ignore[return-value]
    if isinstance(value, list):
        return [resolve_value(item, constants) for item in value]
    if isinstance(value, dict):
        return {
            key: resolve_value(item, constants)
            for key, item in value.items()
        }
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise LanguageError("number is outside the JSON numeric range")
        return value
    raise LanguageError("expected a number, array, dictionary, or constant")


def translate(source: str) -> JsonValue:
    """Parse source text and return its single top-level JSON value."""
    try:
        tree = PARSER.parse(source)
        statements = BuildTree().transform(tree)
    except UnexpectedInput as error:
        raise LanguageError(
            f"syntax error at line {error.line}, column {error.column}"
        ) from error
    except VisitError as error:
        if isinstance(error.orig_exc, LanguageError):
            raise error.orig_exc from error
        raise LanguageError(str(error.orig_exc)) from error

    constants: dict[str, object] = {}
    outputs: list[JsonValue] = []
    for statement in statements:
        if isinstance(statement, ConstantDeclaration):
            if statement.name in constants:
                raise LanguageError(
                    f"constant already declared: {statement.name}"
                )
            constants[statement.name] = resolve_value(
                statement.value, constants
            )
        else:
            outputs.append(resolve_value(statement, constants))
    if len(outputs) != SINGLE_OUTPUT_COUNT:
        raise LanguageError(
            f"expected one top-level value, found {len(outputs)}"
        )
    return outputs[0]


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Translate the variant 7 language to JSON."
    )
    parser.add_argument("input", type=Path, help="source configuration file")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Read a source file, translate it, and write JSON to stdout."""
    args = build_parser().parse_args(argv)
    try:
        source = args.input.read_text(encoding="utf-8")
        result = translate(source)
    except (OSError, LanguageError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
