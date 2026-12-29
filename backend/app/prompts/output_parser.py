"""Turn the model's raw text into a subject + body, and flag quality problems."""
import re

_SUBJECT_LINE = re.compile(r"^\s*\**\s*subject\s*:\s*\**\s*(.+?)\s*$", re.IGNORECASE)
_PLACEHOLDER = re.compile(r"\[[^\]\n]{1,40}\]|\{[^}\n]{1,40}\}")
_WRAPPING_QUOTES = ('"', "'", "“", "”")


def parse_output(raw_text: str, has_subject: bool) -> tuple[str | None, str]:
    """Split 'Subject: ...' from the body. Returns (subject, body)."""
    text = raw_text.strip()
    subject: str | None = None

    if has_subject:
        lines = text.splitlines()
        for index, line in enumerate(lines[:3]):  # subject should be at the very top
            match = _SUBJECT_LINE.match(line)
            if match:
                subject = match.group(1).strip().strip("*").strip()
                text = "\n".join(lines[index + 1:]).strip()
                break

    # Some models wrap a short message in quotes; remove one matching pair.
    if len(text) >= 2 and text[0] in _WRAPPING_QUOTES and text[-1] in _WRAPPING_QUOTES:
        text = text[1:-1].strip()

    return subject, text


def quality_warnings(
    subject: str | None, body: str, has_subject: bool, max_chars: int | None, finish_reason: str | None
) -> list[str]:
    """Cheap checks that catch common LLM mistakes. Warnings are shown, not hidden."""
    warnings: list[str] = []
    if has_subject and not subject:
        warnings.append("The model did not return a subject line.")
    if _PLACEHOLDER.search(body):
        warnings.append("The text contains a placeholder in brackets; fill it in or regenerate.")
    if max_chars is not None and len(body) > max_chars:
        warnings.append(
            f"The message is {len(body)} characters; the limit is {max_chars}. Shorten it before sending."
        )
    if finish_reason == "length":
        warnings.append("The model stopped because it hit the token limit; the text may be cut off.")
    return warnings
