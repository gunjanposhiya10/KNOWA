
import re
import unicodedata


def clean_extracted_text(text: str) -> str:

    if not text:
        return ""

    # 1. Normalize Unicode characters
    text = unicodedata.normalize("NFC", text)

    # 2. Normalize line endings
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # 3. Remove unwanted control characters
    text = "".join(
        char for char in text
        if char in "\n\t" or unicodedata.category(char) != "Cc"
    )

    # 4. Remove extra spaces and tabs
    text = re.sub(r"[ \t]+", " ", text)

    # 5. Remove spaces at the beginning and end of each line
    lines = [line.strip() for line in text.split("\n")]

    # 6. Remove excessive blank lines (keep paragraph separation)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 7. Remove leading and trailing whitespace
    return text.strip()
