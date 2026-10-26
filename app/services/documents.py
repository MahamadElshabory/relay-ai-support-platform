from io import BytesIO
from pypdf import PdfReader


def extract_text(filename: str, content: bytes) -> str:
    try:
        if filename.lower().endswith('.md'):
            result = content.decode('utf-8')
        elif filename.lower().endswith('.pdf'):
            reader = PdfReader(BytesIO(content))
            result = '\n'.join(page.extract_text() or '' for page in reader.pages)
        else:
            raise ValueError('Only PDF and Markdown are accepted')
    except Exception as e:
        # pypdf may raise several parsing errors; fail as a controlled API error.
        raise ValueError('Could not extract readable text from document') from e
    if not result.strip():
        raise ValueError('Document contains no extractable text')
    return result


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 120) -> list[str]:
    """Deterministic character chunking; future sprints benchmark other strategies."""
    if chunk_size <= overlap or overlap < 0:
        raise ValueError('Invalid chunk settings')
    normalized = ' '.join(text.split())
    step = chunk_size - overlap
    return [normalized[i:i+chunk_size] for i in range(0, len(normalized), step) if normalized[i:i+chunk_size]]
