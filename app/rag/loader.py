"""Document loaders for restaurant knowledge base."""

from pathlib import Path
from typing import Iterator

from langchain_core.documents import Document


def load_text_file(path: Path) -> list[Document]:
    text = path.read_text(encoding="utf-8")
    return [
        Document(
            page_content=text,
            metadata={"source": str(path.name), "category": path.parent.name},
        )
    ]


def load_directory(data_dir: str | Path) -> list[Document]:
    root = Path(data_dir)
    documents: list[Document] = []
    if not root.exists():
        return documents

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix in {".md", ".txt"}:
            documents.extend(load_text_file(path))
        elif suffix == ".pdf":
            try:
                from pypdf import PdfReader

                reader = PdfReader(str(path))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                documents.append(
                    Document(
                        page_content=text,
                        metadata={"source": path.name, "category": path.parent.name},
                    )
                )
            except Exception:
                continue
    return documents


def iter_chunks(text: str, chunk_size: int, overlap: int) -> Iterator[str]:
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        yield text[start:end]
        if end >= length:
            break
        start = max(end - overlap, start + 1)
