"""Strict standard-library parser for the canonical memory-map YAML subset."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any


class YamlContractError(ValueError):
    def __init__(self, code: str, message: str, *, key: str = "<document>") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.key = key


@dataclass(frozen=True)
class _Line:
    number: int
    indent: int
    text: str


_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def _strip_comment(raw: str) -> str:
    quote: str | None = None
    escaped = False
    for index, char in enumerate(raw):
        if escaped:
            escaped = False
        elif char == "\\" and quote == '"':
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == "#" and (index == 0 or raw[index - 1].isspace()):
            return raw[:index]
    return raw


def _split(text: str, source: str, line: int) -> tuple[str, str]:
    quote: str | None = None
    escaped = False
    for index, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == "\\" and quote == '"':
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == ":":
            key = text[:index].strip()
            if not _KEY.fullmatch(key):
                raise YamlContractError("yaml-key", f"{source}:{line}: invalid key {key!r}")
            return key, text[index + 1 :].strip()
    raise YamlContractError("yaml-syntax", f"{source}:{line}: expected 'key: value'")


def _scalar(text: str, source: str, line: int) -> Any:
    if not text:
        raise YamlContractError("yaml-syntax", f"{source}:{line}: missing value")
    if text.startswith(('"', "'")):
        if len(text) < 2 or text[-1] != text[0]:
            raise YamlContractError("yaml-string", f"{source}:{line}: unterminated string")
        if text[0] == '"':
            try:
                return json.loads(text)
            except json.JSONDecodeError as exc:
                raise YamlContractError("yaml-string", f"{source}:{line}: {exc.msg}") from exc
        return text[1:-1].replace("''", "'")
    lowered = text.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if lowered in {"null", "~"}:
        return None
    numeric = text.replace("_", "")
    if numeric.startswith(("0x", "+0x", "-0x")):
        try:
            return int(numeric, 16)
        except ValueError as exc:
            raise YamlContractError(
                "yaml-number", f"{source}:{line}: malformed hexadecimal integer {text!r}"
            ) from exc
    if re.fullmatch(r"[+-]?[0-9]+", numeric):
        return int(numeric, 10)
    if re.match(r"^[+-]?(?:0[xX]|[0-9])", numeric):
        raise YamlContractError(
            "yaml-number",
            f"{source}:{line}: malformed integer {text!r}; floats are not allowed",
        )
    return text


def parse(text: str, *, source: str = "<memory>") -> dict[str, Any]:
    """Parse mappings/lists/scalars with two-space indentation and duplicate checks."""

    lines: list[_Line] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        leading = raw[: len(raw) - len(raw.lstrip())]
        if "\t" in leading:
            raise YamlContractError("yaml-indent", f"{source}:{number}: tabs are not allowed")
        cooked = _strip_comment(raw).rstrip()
        if not cooked.strip():
            continue
        indent = len(cooked) - len(cooked.lstrip(" "))
        if indent % 2:
            raise YamlContractError(
                "yaml-indent", f"{source}:{number}: indentation must use two-space steps"
            )
        lines.append(_Line(number, indent, cooked[indent:]))
    if not lines:
        raise YamlContractError("yaml-empty", f"{source}: document is empty")
    if lines[0].indent:
        raise YamlContractError("yaml-indent", f"{source}:{lines[0].number}: root is indented")

    def block(index: int, indent: int) -> tuple[Any, int]:
        is_list = lines[index].text == "-" or lines[index].text.startswith("- ")
        result: Any = [] if is_list else {}
        while index < len(lines) and lines[index].indent == indent:
            current = lines[index]
            current_is_list = current.text == "-" or current.text.startswith("- ")
            if current_is_list != is_list:
                raise YamlContractError(
                    "yaml-shape", f"{source}:{current.number}: mixed list and mapping entries"
                )
            if is_list:
                rest = current.text[1:].strip()
                index += 1
                if not rest:
                    if index >= len(lines) or lines[index].indent != indent + 2:
                        raise YamlContractError(
                            "yaml-indent", f"{source}:{current.number}: list item needs a value"
                        )
                    value, index = block(index, indent + 2)
                    result.append(value)
                    continue
                if ":" not in rest:
                    result.append(_scalar(rest, source, current.number))
                    continue
                key, value_text = _split(rest, source, current.number)
                item: dict[str, Any] = {}
                if value_text:
                    item[key] = _scalar(value_text, source, current.number)
                else:
                    if index >= len(lines) or lines[index].indent != indent + 2:
                        raise YamlContractError(
                            "yaml-indent", f"{source}:{current.number}: {key} needs a value", key=key
                        )
                    item[key], index = block(index, indent + 2)
                if index < len(lines) and lines[index].indent == indent + 2:
                    continuation, index = block(index, indent + 2)
                    if not isinstance(continuation, dict):
                        raise YamlContractError(
                            "yaml-shape", f"{source}:{current.number}: list continuation is not a mapping"
                        )
                    duplicate = set(item).intersection(continuation)
                    if duplicate:
                        name = sorted(duplicate)[0]
                        raise YamlContractError(
                            "yaml-duplicate-key",
                            f"{source}:{current.number}: duplicate key {name!r}",
                            key=name,
                        )
                    item.update(continuation)
                result.append(item)
            else:
                key, value_text = _split(current.text, source, current.number)
                if key in result:
                    raise YamlContractError(
                        "yaml-duplicate-key",
                        f"{source}:{current.number}: duplicate key {key!r}",
                        key=key,
                    )
                index += 1
                if value_text:
                    result[key] = _scalar(value_text, source, current.number)
                else:
                    if index >= len(lines) or lines[index].indent != indent + 2:
                        raise YamlContractError(
                            "yaml-indent", f"{source}:{current.number}: {key} needs a value", key=key
                        )
                    result[key], index = block(index, indent + 2)
            if index < len(lines) and lines[index].indent < indent:
                break
            if index < len(lines) and lines[index].indent > indent:
                raise YamlContractError(
                    "yaml-indent", f"{source}:{lines[index].number}: unexpected indentation"
                )
        return result, index

    document, next_index = block(0, 0)
    if next_index != len(lines):
        raise YamlContractError(
            "yaml-syntax", f"{source}:{lines[next_index].number}: trailing content"
        )
    if not isinstance(document, dict):
        raise YamlContractError("yaml-shape", f"{source}: root must be a mapping")
    return document
