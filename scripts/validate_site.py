"""Lightweight checks for the static portfolio site."""
from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = ("index.html", "Manivel_R_Portfolio_Resume.html")


class SiteParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.duplicates: set[str] = set()
        self.fragments: list[str] = []
        self.local_files: list[str] = []
        self.jsonld: list[str] = []
        self._inside_jsonld = False
        self._jsonld_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        element_id = values.get("id")
        if element_id:
            if element_id in self.ids:
                self.duplicates.add(element_id)
            self.ids.add(element_id)

        for attr in ("href", "src"):
            value = values.get(attr)
            if not value:
                continue
            parsed = urlsplit(value)
            if parsed.scheme or parsed.netloc:
                continue
            if value.startswith("#"):
                self.fragments.append(value[1:])
            elif parsed.path:
                self.local_files.append(unquote(parsed.path))

        if tag == "script" and values.get("type") == "application/ld+json":
            self._inside_jsonld = True
            self._jsonld_parts = []

    def handle_data(self, data: str) -> None:
        if self._inside_jsonld:
            self._jsonld_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._inside_jsonld:
            self.jsonld.append("".join(self._jsonld_parts))
            self._inside_jsonld = False
            self._jsonld_parts = []


def main() -> None:
    errors: list[str] = []
    for document in DOCUMENTS:
        path = ROOT / document
        if not path.is_file():
            errors.append(f"Missing document: {document}")
            continue
        parser = SiteParser()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()

        for duplicate in sorted(parser.duplicates):
            errors.append(f"{document}: duplicate id '{duplicate}'")
        for fragment in parser.fragments:
            if fragment and fragment not in parser.ids:
                errors.append(f"{document}: missing fragment target '#{fragment}'")
        for relative in parser.local_files:
            target = (ROOT / relative).resolve()
            if not target.is_relative_to(ROOT) or not target.is_file():
                errors.append(f"{document}: missing or unsafe local reference '{relative}'")
        for block in parser.jsonld:
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{document}: invalid JSON-LD: {exc}")

    if errors:
        raise SystemExit("\n".join(errors))
    print("Portfolio validation passed: documents, local references, fragments, IDs and JSON-LD.")


if __name__ == "__main__":
    main()
