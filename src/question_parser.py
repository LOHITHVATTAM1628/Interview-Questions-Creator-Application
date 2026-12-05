import html
import re


_TYPE_PREFIX = re.compile(
    r"^\s*\*{0,2}\s*\d+\s*[-–—‑]\s*(?:MC|T/F|SA|FIB|CODE)\s*\*{0,2}\s*[:.)-]?\s*",
    re.IGNORECASE,
)
_LIST_PREFIX = re.compile(r"^\s*(?:[-+*]\s+|\d+[.)]\s*)")
_TABLE_SEPARATOR = re.compile(r":?-{3,}:?")


def parse_questions(output: str) -> list[str]:
    """Extract questions from the markdown table or plain text returned by the LLM."""
    table_questions = _parse_markdown_tables(output)
    if table_questions:
        return _deduplicate(table_questions)

    return _deduplicate(_parse_plain_text(output))


def _parse_markdown_tables(output: str) -> list[str]:
    questions = []
    question_column = None

    for line in output.splitlines():
        if "|" not in line:
            if line.strip():
                question_column = None
            continue

        cells = _split_table_row(line)
        normalized = [re.sub(r"[^a-z0-9#]+", "", cell.lower()) for cell in cells]
        if "type" in normalized and "question" in normalized:
            question_column = normalized.index("question")
            continue

        if question_column is None or question_column >= len(cells):
            continue
        if all(_TABLE_SEPARATOR.fullmatch(cell.replace(" ", "")) for cell in cells):
            continue
        if not any(cell.strip() for cell in cells[:question_column]):
            continue

        question = _clean_question(" | ".join(cells[question_column:]))
        if question:
            questions.append(question)

    return questions


def _parse_plain_text(output: str) -> list[str]:
    questions = []

    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("```"):
            continue

        type_match = _TYPE_PREFIX.match(line)
        if type_match:
            line = line[type_match.end():]
            is_typed_question = True
        else:
            line = _LIST_PREFIX.sub("", line, count=1)
            is_typed_question = False

        question = _clean_question(line)
        if question and (is_typed_question or "?" in question):
            questions.append(question)

    return questions


def _split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def _clean_question(question: str) -> str:
    question = re.sub(r"<br\s*/?>", " ", question, flags=re.IGNORECASE)
    question = html.unescape(question)
    question = re.sub(r"(\*\*|__)(.*?)\1", r"\2", question)
    question = re.sub(r"`([^`]*)`", r"\1", question)
    question = re.sub(r"^\s*question\s*:\s*", "", question, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", question).strip()


def _deduplicate(questions: list[str]) -> list[str]:
    unique_questions = []
    seen = set()
    for question in questions:
        normalized = question.casefold()
        if normalized not in seen:
            seen.add(normalized)
            unique_questions.append(question)
    return unique_questions
