"""
Форматирование ответов для Telegram.
Telegram не поддерживает markdown-таблицы — конвертируем в HTML.
"""

import html
import re
from typing import List


def _parse_table_row(line: str) -> List[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_table_separator(line: str) -> bool:
    return bool(re.match(r"^\|[\s\-:|]+\|$", line.strip()))


def _convert_markdown_table(table_lines: List[str]) -> str:
    if len(table_lines) < 2:
        return "\n".join(table_lines)

    headers = _parse_table_row(table_lines[0])
    data_start = 2 if _is_table_separator(table_lines[1]) else 1
    rows = [_parse_table_row(line) for line in table_lines[data_start:]]

    blocks = []
    for row in rows:
        if not any(row):
            continue
        if len(headers) >= 2 and len(row) >= 2:
            blocks.append(
                f"<b>{html.escape(row[0])}</b>\n{html.escape(row[1])}"
            )
        elif len(row) >= 2:
            blocks.append(
                f"<b>{html.escape(row[0])}</b>\n{html.escape(' '.join(row[1:]))}"
            )
        else:
            blocks.append(html.escape(" — ".join(row)))

    return "\n\n".join(blocks)


def _apply_inline_markdown(text: str) -> str:
    """Конвертирует **жирный** и `код` в HTML."""
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


def format_for_telegram(text: str) -> str:
    """
    Подготавливает текст для отправки с parse_mode=HTML.
    Markdown-таблицы преобразуются в блоки «заголовок + описание».
    """
    lines = text.split("\n")
    result_parts: List[str] = []
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("|") and "|" in stripped[1:]:
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            result_parts.append(_convert_markdown_table(table_lines))
            continue

        result_parts.append(_apply_inline_markdown(line))
        i += 1

    return "\n".join(result_parts)


def split_message(text: str, max_length: int = 4096) -> List[str]:
    """Разбивает длинное сообщение на части для лимита Telegram."""
    if len(text) <= max_length:
        return [text]

    parts = []
    while text:
        if len(text) <= max_length:
            parts.append(text)
            break
        split_at = text.rfind("\n\n", 0, max_length)
        if split_at == -1:
            split_at = text.rfind("\n", 0, max_length)
        if split_at == -1:
            split_at = max_length
        parts.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return parts
