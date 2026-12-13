#!/usr/bin/env python3
"""Gestione creazione, controllo e sincronizzazione del template Beamer."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

START_MARKER = "% === TEMPLATE:START ==="
END_MARKER = "% === TEMPLATE:END ==="
EXCLUDED_DIRS = {"99_Template", "build", "fonts", ".vscode", ".git"}


def get_root_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def get_template_path(root: Path) -> Path:
    return root / "99_Template" / "document.tex"


def find_marker_span(content: str, file_label: str) -> tuple[int, int]:
    """Restituisce gli indici (start, end) del blocco delimitato dai marcatori."""
    start_pattern = re.compile(rf"^{re.escape(START_MARKER)}[ \t]*$", re.MULTILINE)
    end_pattern = re.compile(rf"^{re.escape(END_MARKER)}[ \t]*$", re.MULTILINE)

    start_matches = list(start_pattern.finditer(content))
    end_matches = list(end_pattern.finditer(content))

    if len(start_matches) != 1 or len(end_matches) != 1:
        raise ValueError(
            f"{file_label}: atteso esattamente un marcatore "
            f"'{START_MARKER}' e un '{END_MARKER}' "
            f"(trovati {len(start_matches)} start, {len(end_matches)} end)."
        )

    start_idx = start_matches[0].start()
    end_idx = end_matches[0].end()
    if start_idx >= end_idx:
        raise ValueError(
            f"{file_label}: '{START_MARKER}' deve precedere '{END_MARKER}'."
        )

    return start_idx, end_idx


def extract_template_block(template_path: Path) -> str:
    if not template_path.is_file():
        raise FileNotFoundError(f"Template non trovato: {template_path}")
    content = template_path.read_text(encoding="utf-8")
    start_idx, end_idx = find_marker_span(content, str(template_path))
    return content[start_idx:end_idx]


def discover_lessons(root: Path) -> list[str]:
    lessons: list[str] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name.startswith(".") or entry.name in EXCLUDED_DIRS:
            continue
        tex_file = entry / f"{entry.name}.tex"
        if tex_file.is_file():
            lessons.append(entry.name)
    return lessons


def resolve_lessons(root: Path, requested: list[str]) -> list[tuple[str, Path]]:
    if not requested:
        names = discover_lessons(root)
        return [(name, root / name / f"{name}.tex") for name in names]

    resolved: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for raw in requested:
        name = raw.strip().rstrip("/")
        if not name or name in seen:
            continue
        seen.add(name)
        lesson_dir = root / name
        tex_file = lesson_dir / f"{name}.tex"
        if not tex_file.is_file():
            if lesson_dir.is_dir():
                raise FileNotFoundError(
                    f"La cartella '{name}' esiste ma non contiene '{name}/{name}.tex'. "
                    f"Crealo con: make new NAME={name}"
                )
            raise FileNotFoundError(
                f"Lezione '{name}' non trovata (atteso '{name}/{name}.tex')."
            )
        resolved.append((name, tex_file))
    return resolved


def default_title_from_name(name: str) -> str:
    # Rimuove prefisso numerico tipo "00_" o "01-"
    cleaned = re.sub(r"^\d+[_-]+", "", name)
    cleaned = cleaned.replace("_", " ").replace("-", " ")
    # Inserisce spazio nel CamelCase (es. IntroduzioneCorso -> Introduzione Corso)
    cleaned = re.sub(r"([a-zàèéìòù])([A-Z])", r"\1 \2", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or name


def cmd_list(root: Path) -> int:
    lessons = discover_lessons(root)
    if not lessons:
        print("Nessuna lezione trovata. Crea la prima con: make new NAME=00_IntroduzioneCorso")
        return 0
    for name in lessons:
        print(f"  - {name} ({name}/{name}.tex)")
    return 0


def cmd_check(root: Path, requested: list[str]) -> int:
    template_block = extract_template_block(get_template_path(root))
    targets = resolve_lessons(root, requested)

    if not targets:
        print("Nessuna lezione trovata da verificare.")
        return 0

    out_of_sync = 0
    for name, tex_file in targets:
        content = tex_file.read_text(encoding="utf-8")
        try:
            start_idx, end_idx = find_marker_span(content, str(tex_file))
        except ValueError as exc:
            print(f"[ERRORE]      {name}: {exc}")
            out_of_sync += 1
            continue

        current_block = content[start_idx:end_idx]
        if current_block == template_block:
            print(f"[ALLINEATA]   {name}")
        else:
            print(f"[DISALLINEATA] {name}")
            out_of_sync += 1

    if out_of_sync:
        print(
            f"\n{out_of_sync} lezione/i non allineata/e. "
            "Esegui 'make sync' (o 'make sync LESSONS=\"...\"') per aggiornare."
        )
        return 1

    print("\nTutte le lezioni verificate sono allineate al template.")
    return 0


def cmd_sync(root: Path, requested: list[str]) -> int:
    template_block = extract_template_block(get_template_path(root))
    targets = resolve_lessons(root, requested)

    if not targets:
        print("Nessuna lezione trovata da sincronizzare.")
        return 0

    updated_count = 0
    for name, tex_file in targets:
        content = tex_file.read_text(encoding="utf-8")
        start_idx, end_idx = find_marker_span(content, str(tex_file))
        current_block = content[start_idx:end_idx]

        if current_block == template_block:
            print(f"[GIA' AGGIORNATA] {name}")
            continue

        new_content = content[:start_idx] + template_block + content[end_idx:]
        tex_file.write_text(new_content, encoding="utf-8")
        print(f"[AGGIORNATA]      {name}")
        updated_count += 1

    print(f"\nSincronizzazione completata ({updated_count} file aggiornati su {len(targets)}).")
    return 0


def cmd_new(root: Path, name: str, title: str | None, subtitle: str | None) -> int:
    clean_name = name.strip().rstrip("/")
    if not clean_name or "/" in clean_name or "\\" in clean_name or clean_name in {".", ".."}:
        raise ValueError(f"Nome lezione non valido: '{name}'")
    if clean_name.startswith(".") or clean_name in EXCLUDED_DIRS:
        raise ValueError(f"Nome riservato non utilizzabile per una lezione: '{clean_name}'")

    lesson_dir = root / clean_name
    tex_file = lesson_dir / f"{clean_name}.tex"
    if tex_file.exists():
        raise FileExistsError(f"Il file della lezione esiste già: {tex_file}")

    template_block = extract_template_block(get_template_path(root))
    lesson_title = title.strip() if title and title.strip() else default_title_from_name(clean_name)
    lesson_subtitle = (
        subtitle.strip()
        if subtitle and subtitle.strip()
        else r"\corsonome\ -- Lezione"
    )

    lesson_body = f"""{template_block}

% ==============================================================================
% METADATI SPECIFICI DELLA LEZIONE (preservati da make sync)
% ==============================================================================
\\title[{lesson_title}]{{{lesson_title}}}
\\subtitle{{{lesson_subtitle}}}
\\date{{\\annoscolastico}}

\\begin{{document}}

\\makelessontitle
\\makelessontoc

% ==============================================================================
\\section{{Introduzione}}
% ==============================================================================

\\begin{{frame}}{{Obiettivi della lezione}}
  \\begin{{itemize}}
    \\item Primo obiettivo didattico
    \\item Secondo obiettivo didattico
    \\item Terzo obiettivo didattico
  \\end{{itemize}}
\\end{{frame}}

% ==============================================================================
\\section{{Sviluppo}}
% ==============================================================================

\\begin{{frame}}{{Contenuto principale}}
  \\begin{{definizione}}{{1.1.1}}{{Concetto chiave}}
    Inserisci qui la definizione principale della lezione.
  \\end{{definizione}}
\\end{{frame}}

\\end{{document}}
"""

    lesson_dir.mkdir(parents=True, exist_ok=True)
    (lesson_dir / "img").mkdir(exist_ok=True)
    tex_file.write_text(lesson_body, encoding="utf-8")

    print(f"Lezione creata: {clean_name}/{clean_name}.tex")
    print(f"Cartella immagini pronta: {clean_name}/img/")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gestione template Beamer e sincronizzazione lezioni."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="Elenca le lezioni presenti nel corso.")

    p_check = sub.add_parser("check", help="Verifica l'allineamento delle lezioni al template.")
    p_check.add_argument("lessons", nargs="*", help="Lezioni specifiche da controllare.")

    p_sync = sub.add_parser("sync", help="Allinea il blocco template nelle lezioni.")
    p_sync.add_argument("lessons", nargs="*", help="Lezioni specifiche da sincronizzare.")

    p_new = sub.add_parser("new", help="Crea una nuova lezione a partire dal template.")
    p_new.add_argument("name", help="Nome cartella/file lezione (es. 01_Reti).")
    p_new.add_argument("--title", default=None, help="Titolo della lezione.")
    p_new.add_argument("--subtitle", default=None, help="Sottotitolo della lezione.")

    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    root = get_root_dir()
    args = parse_args(argv)
    try:
        if args.command == "list":
            return cmd_list(root)
        if args.command == "check":
            return cmd_check(root, args.lessons)
        if args.command == "sync":
            return cmd_sync(root, args.lessons)
        if args.command == "new":
            return cmd_new(root, args.name, args.title, args.subtitle)
        return 1
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"Errore: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
