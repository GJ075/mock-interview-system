import re


def clean_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def split_text(
    text: str,
    chunk_size: int = 450,
    overlap: int = 50,
    min_size: int = 310,
    max_size: int = 600,
) -> list[str]:
    if chunk_size > max_size:
        raise ValueError("chunk_size 不能大于 max_size")
    if overlap >= chunk_size:
        raise ValueError("overlap 必须小于 chunk_size")

    cleaned = clean_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= max_size:
        return [cleaned]

    chunks: list[str] = []
    length = len(cleaned)
    start = 0

    while start < length:
        previous_start = start
        end = min(start + chunk_size, length)

        if end < length:
            remaining_after_overlap = length - (end - overlap)
            if remaining_after_overlap < min_size:
                if length - start <= max_size:
                    end = length
                else:
                    adjusted_end = length - min_size + overlap
                    if start + min_size <= adjusted_end <= length:
                        end = adjusted_end

        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break

        start = max(end - overlap, previous_start + 1)

    return chunks
