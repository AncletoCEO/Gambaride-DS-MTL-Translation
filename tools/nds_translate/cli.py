"""Command line interface for the NDS translation pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .batches import batch_stats, make_batches, write_batches
from .audit import audit_sample
from .budget import budget_report
from .dstproj import write_dstproj
from .glossary import DEFAULT_GLOSSARY
from .ingest import ingest
from .paz.ganbaride import (
    extract_manifest as gb_extract_manifest,
    inject as gb_inject,
    write_manifest as gb_write_manifest,
)
from .injector import InjectionError, inject, write_rom
from .manifest import build_manifest, load_manifest, write_manifest
from .mt_bulk import fit_budget, translate_lines
from .rom import Rom
from .scanner import scan_prefixed, scan_raw_japanese
from .translations import (
    Translation,
    coverage_report,
    load_translations,
    validate_translations,
    write_translations,
)
from .validator import validate

ALLOWED_TOP = {
    "Event",
    "Gallery",
    "Shop",
    "Password",
    "Stage",
    "Bonus",
    "MainTitle",
    "Status",
    "Staffroll",
    "ModeSelect",
    "CharaSelect",
    "WorldMap",
    "EyeCatch",
    "Manual",
}

EXCLUDED_EXT = {
    ".sdat",
    ".adx",
    ".ahx",
    ".ncgr",
    ".nclr",
    ".ncer",
    ".nscr",
    ".b2n",
    ".dfl",
    ".mods",
    ".nsbca",
    ".nsbmd",
    ".nsbtx",
    ".ncbr",
    ".nanr",
    ".nftr",
}


def _is_candidate(name: str | None, include_all: bool) -> bool:
    if not name:
        return False
    suffix = Path(name).suffix.lower()
    if suffix in EXCLUDED_EXT:
        return False
    if include_all:
        return True
    parts = name.split("/")
    top = parts[1] if len(parts) > 1 and parts[0] == "_Data" else parts[0]
    if top == "CharaSelect":
        return False
    if top == "Stage":
        return any(
            marker in name
            for marker in ("/Stage/EnemyNameList/", "/Stage/ShowNameList/")
        )
    return top in ALLOWED_TOP


def _requires_kana(name: str | None) -> bool:
    if not name:
        return True
    return not any(
        marker in name
        for marker in ("/Gallery/", "/Stage/EnemyNameList/", "/Stage/ShowNameList/")
    )


def _write_tsv(path: Path, manifest: dict[str, object]) -> None:
    lines = [
        "id\tfile\tfile_offset\trom_offset\tbyte_len\tchar_count\tjp_count\toriginal"
    ]
    for entry in manifest.get("strings", []):  # type: ignore[union-attr]
        original = str(entry["original"]).replace("\t", "\\t").replace("\n", "\\n")
        lines.append(
            "\t".join(
                [
                    str(entry["id"]),
                    str(entry["file"]),
                    str(entry["file_offset"]),
                    str(entry["rom_offset"]),
                    str(entry["byte_len"]),
                    str(entry["char_count"]),
                    str(entry["jp_count"]),
                    original,
                ]
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_extract(args: argparse.Namespace) -> int:
    rom = Rom(args.rom)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    hits_by_file = []
    files_report: list[dict[str, object]] = []
    skipped = 0
    scanned = 0
    for rom_file in rom.files():
        if args.only_file and rom_file.name != args.only_file:
            continue
        if not _is_candidate(rom_file.name, args.include_all):
            skipped += 1
            continue
        data = rom.read_file(rom_file)
        hits = scan_prefixed(
            data,
            min_len=args.min_len,
            max_len=args.max_len,
            min_jp=args.min_jp,
            require_kana=_requires_kana(rom_file.name),
        )
        scanned += 1
        if hits:
            hits_by_file.append((rom_file, hits))
            files_report.append(
                {
                    "file": rom_file.name,
                    "file_id": rom_file.id,
                    "size": rom_file.size,
                    "strings": len(hits),
                    "chars": sum(hit.char_count for hit in hits),
                }
            )

    manifest = build_manifest(
        rom,
        hits_by_file,
        source_lang=args.source_lang,
        target_lang=args.target_lang,
        scan_settings={
            "min_len": args.min_len,
            "max_len": args.max_len,
            "min_jp": args.min_jp,
            "include_all": args.include_all,
            "only_file": args.only_file,
        },
    )
    manifest_path = out_dir / "manifest.json"
    write_manifest(manifest_path, manifest)
    _write_tsv(out_dir / "strings.tsv", manifest)
    report = {
        "game": manifest["game"],
        "counts": manifest["counts"],
        "files": sorted(files_report, key=lambda item: -int(item["strings"])),
        "scanned_files": scanned,
        "skipped_files": skipped,
    }
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    counts = manifest["counts"]
    print(
        f"Extracted {counts['total_strings']} strings "
        f"({counts['unique_strings']} unique) from {counts['files_with_text']} files"
    )
    print(f"Manifest: {manifest_path}")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    rom = Rom(args.rom)
    rom_file = rom.file_by_name(args.file)
    data = rom.read_file(rom_file)
    hits = (
        scan_raw_japanese(data, min_chars=args.min_jp)
        if args.raw
        else scan_prefixed(data, min_jp=args.min_jp, min_len=args.min_len, max_len=args.max_len)
    )
    prefix_ok = sum(1 for hit in hits if data[hit.file_offset] == hit.byte_len)
    print(f"file: {args.file}")
    print(f"size: {len(data)}")
    print(f"hits: {len(hits)}")
    print(f"prefix_matches: {prefix_ok}/{len(hits)}")
    for hit in hits[: args.limit]:
        print(
            f"{hit.file_offset:08x}\t{hit.byte_len}\t{hit.char_count}\t"
            f"{hit.jp_count}\t{hit.text}"
        )
    return 0


def cmd_batches(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    batches = make_batches(
        manifest,
        max_strings=args.max_strings,
        glossary=DEFAULT_GLOSSARY,
        unique=not args.all_instances,
    )
    output = Path(args.out) if args.out else Path(args.manifest).parent / "batches.jsonl"
    write_batches(output, batches)
    stats = batch_stats(batches)
    print(f"Wrote {stats['batches']} batches ({stats['items']} items) to {output}")
    print(f"Largest batch: {stats['max_items']} items")
    return 0


def cmd_dstproj(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    translations = load_translations(args.translations) if args.translations else []
    output = Path(args.out)
    written = write_dstproj(
        output,
        manifest,
        translations,
        glossary=DEFAULT_GLOSSARY,
        rom_path=manifest.get("game", {}).get("path"),  # type: ignore[union-attr]
        max_strings=args.max_strings,
        context=args.context,
    )
    for path in written:
        print(f"Wrote {path}")
    return 0


def cmd_inject(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    translations = load_translations(args.translations)
    original = Path(args.rom).read_bytes()
    try:
        final, report = inject(
            original,
            manifest,
            translations,
            strict=not args.allow_untranslated,
            verify_sha1=not args.no_sha1_check,
        )
    except InjectionError as error:
        report_path = Path(args.report) if args.report else Path(args.out).with_suffix(".report.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(error.report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(error.report, ensure_ascii=False, indent=2))
        print(f"Injection blocked. Report: {report_path}", file=sys.stderr)
        return 1
    write_rom(args.out, final)
    report_path = Path(args.report) if args.report else Path(args.out).with_suffix(".report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {args.out}: {report['written']}/{report['total_strings']} strings, "
        f"{report['changed_bytes']} bytes changed"
    )
    print(f"Report: {report_path}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    translations = load_translations(args.translations)
    original = Path(args.original).read_bytes()
    final = Path(args.final).read_bytes()
    report = validate(original, final, manifest, translations)
    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Report: {report_path}")
    print(
        f"Valid: {report['ok']} | strings: {report['validated_strings']}/"
        f"{report['total_strings']} | changed bytes: {report['changed_bytes']}"
    )
    if not report["ok"]:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    sample = audit_sample(manifest, per_directory=args.per_dir)
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("file\tbyte_len\toriginal\n")
        for entry in sample:
            original = str(entry["original"]).replace("\t", " ").replace("\n", " ")
            handle.write(f"{entry['file']}\t{entry['byte_len']}\t{original}\n")
    print(f"Audit sample: {path} ({len(sample)} strings)")
    return 0


def cmd_ganbaride_extract(args: argparse.Namespace) -> int:
    rom = Rom(args.rom)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = gb_extract_manifest(
        rom, min_chars=args.min_chars, include_adt=not args.no_adt
    )
    gb_write_manifest(out_dir / "manifest.json", manifest)
    _write_tsv(out_dir / "strings.tsv", manifest)
    (out_dir / "report.json").write_text(
        json.dumps(
            {"game": manifest["game"], "counts": manifest["counts"]},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    counts = manifest["counts"]
    print(
        f"Extracted {counts['unique_strings']} unique Ganbaride strings "
        f"({counts['copies']} copies) from {len(counts['by_member'])} members"
    )
    print(f"By format: {counts['by_format']}")
    print(f"Manifest: {out_dir / 'manifest.json'}")
    return 0


def cmd_ganbaride_coverage(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    translations = load_translations(args.translations)
    report = coverage_report(manifest, translations)
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Report: {path}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1
    print(f"Coverage ok: {report['ok']} | unique: {report['total_unique']} | copies: {report['total_copies']}")
    for member, stats in report["members"].items():
        print(
            f"  {member:20s} unique={stats['unique']:6d} copies={stats['copies']:6d} "
            f"done={stats['percent']:5.1f}% missing={stats['missing']} draft={stats['draft']} "
            f"skipped={stats['skipped']} overflow={stats['overflow']}"
        )
    return 0 if report["ok"] else 1


def cmd_ganbaride_inject(args: argparse.Namespace) -> int:
    rom = Rom(args.rom)
    manifest = load_manifest(args.manifest)
    translations = load_translations(args.translations)
    try:
        if args.rebuild:
            from .paz.ganbaride import inject_rebuild

            report = inject_rebuild(
                rom,
                manifest,
                translations,
                args.out,
                strict=not args.allow_untranslated,
            )
            final = None
        else:
            final, report = gb_inject(
                rom,
                manifest,
                translations,
                strict=not args.allow_untranslated,
            )
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    if final is not None:
        write_rom(args.out, final)
    report_path = Path(args.report) if args.report else Path(args.out).with_suffix(".report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {args.out}: {report['patched_instances']} instances, "
        f"ROM {report['rom_size_in']} -> {report['rom_size_out']} bytes"
    )
    print(f"Report: {report_path}")
    return 0


def cmd_ganbaride_tex_dump(args: argparse.Namespace) -> int:
    from .paz.ui import DEFAULT_FILTER, dump_textures, render_catalog_markdown

    rom = Rom(args.rom)
    paz_names = set(args.paz.split(",")) if args.paz else None
    catalog = dump_textures(
        rom,
        args.out,
        name_filter=None if args.all else DEFAULT_FILTER,
        paz_names=paz_names,
        max_assets=args.max_assets,
    )
    json_path = Path(args.out) / "catalog.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Dumped {len(catalog['assets'])} textures to {args.out}")
    print(f"Catalog: {json_path}")
    if catalog["errors"]:
        print(f"Decode errors: {len(catalog['errors'])}")
    if args.catalog_md:
        path = Path(args.catalog_md)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_catalog_markdown(catalog), encoding="utf-8")
        print(f"Markdown: {path}")
    return 0


def cmd_ganbaride_dump(args: argparse.Namespace) -> int:
    from .paz.ganbaride import ADT_MARKER, iter_paz_archives
    from .paz.add import read_member
    from .scanner import scan_marker_nul

    rom = Rom(args.rom)
    found = False
    for rom_file, add_data, members in iter_paz_archives(rom):
        if args.paz and rom_file.name != args.paz:
            continue
        for member_name in sorted(members):
            if args.member and member_name != args.member:
                continue
            data = read_member(add_data, member_name)
            hits = scan_marker_nul(data, marker=ADT_MARKER)
            if not hits:
                continue
            found = True
            print(f"== {rom_file.name}/{member_name}: {len(hits)} records")
            for hit in hits[: args.limit]:
                print(f"{hit.file_offset:08x}\t{hit.byte_len}\t{hit.text}")
    if not found:
        print("No marker+nul text found for that filter", file=sys.stderr)
        return 1
    return 0


def cmd_ganbaride_fill(args: argparse.Namespace) -> int:
    from .fill import fill

    manifest = load_manifest(args.manifest)
    existing = (
        load_translations(args.existing)
        if args.existing and Path(args.existing).is_file()
        else []
    )
    result = fill(
        manifest,
        existing,
        args.out,
        cache_path=args.cache,
        limit=args.limit,
        batch_size=args.batch_size,
        delay=args.delay,
        status=args.status,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_ganbaride_bundle(args: argparse.Namespace) -> int:
    from .bundle import build_bundle

    manifest = load_manifest(args.manifest)
    translations = load_translations(args.translations)
    result = build_bundle(
        manifest, translations, args.out_dir, instances_path=args.instances
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_ganbaride_line_fill(args: argparse.Namespace) -> int:
    from .linefill import fill_pages, group_pages

    rom = Rom(args.rom)
    manifest = load_manifest(args.manifest)
    if args.dry_run:
        print(json.dumps({"pages": len(group_pages(rom))}, ensure_ascii=False))
        return 0
    existing = (
        load_translations(args.existing)
        if args.existing and Path(args.existing).is_file()
        else []
    )
    result = fill_pages(
        rom,
        manifest,
        existing,
        args.out,
        cache_path=args.cache,
        batch_size=args.batch_size,
        delay=args.delay,
        limit=args.limit,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_ganbaride_menu_build(args: argparse.Namespace) -> int:
    from .menu_edit import write_texture_patches

    rom = Rom(args.rom)
    document = write_texture_patches(rom, args.out)
    print(
        json.dumps(
            {
                "patches": len(document["patches"]),
                "bytes": [len(entry["bytes"]) for entry in document["patches"]],
                "out": args.out,
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_ganbaride_scr_dump(args: argparse.Namespace) -> int:
    from .paz.add import read_member
    from .paz.ganbaride import iter_paz_archives
    from .scr import save_png as save_scr_png
    from .tex import parse as parse_tex

    rom = Rom(args.rom)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rendered = 0
    for rom_file, add_data, members in iter_paz_archives(rom):
        for name in sorted(members):
            if not name.endswith(".scr"):
                continue
            char_name = name[:-4] + ".char"
            if char_name not in members and "tut_font0.char" in members:
                char_name = "tut_font0.char"
            if char_name not in members:
                continue
            try:
                tileset = parse_tex(read_member(add_data, char_name))
                save_scr_png(
                    read_member(add_data, name),
                    tileset,
                    out / f"{rom_file.name[:-4]}__{name[:-4]}.png",
                )
                rendered += 1
            except Exception as error:
                print(f"skip {rom_file.name}/{name}: {error}", file=sys.stderr)
    print(f"Rendered {rendered} .scr screens to {out}")
    return 0


def cmd_budget(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    report = budget_report(manifest)
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Report: {path}")
    print(json.dumps({key: report[key] for key in ("unique_strings", "buckets", "tight_count")}, ensure_ascii=False, indent=2))
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    result = ingest(
        args.batches,
        args.text,
        args.out,
        status=args.status,
        existing=args.existing,
    )
    print(
        f"Ingested {result['added']} translations; total {result['total']}; "
        f"missing from batch {result['missing_from_batch']}"
    )
    if result["unknown_ids"]:
        print(f"Unknown ids ignored: {result['unknown_ids']}")
    return 0


def cmd_mt_fill(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    existing: list[Translation] = (
        load_translations(args.existing) if args.existing and Path(args.existing).is_file() else []
    )
    existing_keys = {translation.tm_key for translation in existing if translation.tm_key}
    existing_ids = {translation.id for translation in existing if translation.id is not None}

    entries: list[dict[str, object]] = list(manifest.get("strings", []))  # type: ignore[arg-type]
    pending = [
        entry
        for entry in entries
        if entry["tm_key"] not in existing_keys and int(entry["id"]) not in existing_ids
    ]
    if args.limit:
        pending = pending[: args.limit]
    originals = [str(entry["original"]) for entry in pending]
    cache_path = Path(args.cache) if args.cache else Path(args.out).parent / "mt_cache.json"
    translated = translate_lines(
        originals,
        batch_size=args.batch_size,
        delay=args.delay,
        cache_path=cache_path,
    )

    translations = list(existing)
    for entry in pending:
        text = fit_budget(translated[str(entry["original"])], int(entry["byte_len"]))
        translations.append(
            Translation(
                id=int(entry["id"]),
                tm_key=str(entry["tm_key"]),
                translation=text,
                status="reviewed",
                notes="machine-assisted draft",
            )
        )
    translations.sort(key=lambda item: item.id if item.id is not None else -1)
    write_translations(args.out, translations)
    validation = validate_translations(manifest, translations)
    print(
        f"Translated {len(pending)} entries with {len(existing)} existing; "
        f"total {len(translations)}"
    )
    print(f"Validation: {validation['counts']}")
    if validation["overflows"]:
        print(f"First overflow: {validation['overflows'][0]}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    manifest = load_manifest(args.manifest)
    report: dict[str, object] = {"counts": manifest["counts"]}
    if args.translations:
        translations = load_translations(args.translations)
        validation = validate_translations(manifest, translations)
        report["translation"] = {
            "ok": validation["ok"],
            "counts": validation["counts"],
            "missing": validation["missing"][:20],
            "overflows": validation["overflows"][:20],
            "non_ascii": validation["non_ascii"][:20],
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nds_translate")
    subparsers = parser.add_subparsers(dest="command", required=True)

    extract = subparsers.add_parser("extract", help="Extract strings and write a manifest")
    extract.add_argument("rom")
    extract.add_argument("--out", required=True)
    extract.add_argument("--include-all", action="store_true")
    extract.add_argument("--only-file")
    extract.add_argument("--min-len", type=int, default=4)
    extract.add_argument("--max-len", type=int, default=200)
    extract.add_argument("--min-jp", type=int, default=3)
    extract.add_argument("--source-lang", default="ja")
    extract.add_argument("--target-lang", default="en")
    extract.set_defaults(func=cmd_extract)

    scan = subparsers.add_parser("scan", help="Scan one ROM file for diagnostics")
    scan.add_argument("rom")
    scan.add_argument("--file", required=True)
    scan.add_argument("--raw", action="store_true")
    scan.add_argument("--min-len", type=int, default=4)
    scan.add_argument("--max-len", type=int, default=200)
    scan.add_argument("--min-jp", type=int, default=3)
    scan.add_argument("--limit", type=int, default=50)
    scan.set_defaults(func=cmd_scan)

    batches = subparsers.add_parser("batches", help="Create translation batches")
    batches.add_argument("manifest")
    batches.add_argument("--out")
    batches.add_argument("--max-strings", type=int, default=300)
    batches.add_argument("--all-instances", action="store_true")
    batches.set_defaults(func=cmd_batches)

    dstproj = subparsers.add_parser("dstproj", help="Export an optional .dstproj")
    dstproj.add_argument("manifest")
    dstproj.add_argument("--out", required=True)
    dstproj.add_argument("--translations")
    dstproj.add_argument("--max-strings", type=int, default=7500)
    dstproj.add_argument("--context", default="")
    dstproj.set_defaults(func=cmd_dstproj)

    inject_cmd = subparsers.add_parser("inject", help="Inject translations into a ROM copy")
    inject_cmd.add_argument("rom")
    inject_cmd.add_argument("--manifest", required=True)
    inject_cmd.add_argument("--translations", required=True)
    inject_cmd.add_argument("--out", required=True)
    inject_cmd.add_argument("--report")
    inject_cmd.add_argument("--allow-untranslated", action="store_true")
    inject_cmd.add_argument("--no-sha1-check", action="store_true")
    inject_cmd.set_defaults(func=cmd_inject)

    validate_cmd = subparsers.add_parser("validate", help="Validate a patched ROM")
    validate_cmd.add_argument("original")
    validate_cmd.add_argument("final")
    validate_cmd.add_argument("--manifest", required=True)
    validate_cmd.add_argument("--translations", required=True)
    validate_cmd.add_argument("--report")
    validate_cmd.set_defaults(func=cmd_validate)

    report = subparsers.add_parser("report", help="Summarize manifest and translations")
    report.add_argument("manifest")
    report.add_argument("--translations")
    report.set_defaults(func=cmd_report)

    budget = subparsers.add_parser("budget", help="Analyze byte budgets for translations")
    budget.add_argument("manifest")
    budget.add_argument("--out")
    budget.set_defaults(func=cmd_budget)

    audit = subparsers.add_parser("audit", help="Write a stratified sample for manual review")
    audit.add_argument("manifest")
    audit.add_argument("--out", required=True)
    audit.add_argument("--per-dir", type=int, default=10)
    audit.set_defaults(func=cmd_audit)

    gb_extract = subparsers.add_parser("ganbaride-extract", help="Extract LZS+ADD text")
    gb_extract.add_argument("rom")
    gb_extract.add_argument("--out", required=True)
    gb_extract.add_argument("--min-chars", type=int, default=4)
    gb_extract.add_argument("--no-adt", action="store_true", help="Skip adt_* story scripts")
    gb_extract.set_defaults(func=cmd_ganbaride_extract)

    gb_coverage = subparsers.add_parser(
        "ganbaride-coverage", help="Per-member translation coverage for a Ganbaride manifest"
    )
    gb_coverage.add_argument("--manifest", required=True)
    gb_coverage.add_argument("--translations", required=True)
    gb_coverage.add_argument("--out")
    gb_coverage.add_argument("--json", action="store_true")
    gb_coverage.set_defaults(func=cmd_ganbaride_coverage)

    gb_tex = subparsers.add_parser(
        "ganbaride-tex-dump", help="Decode tex\\0 UI assets to PNG and write a catalog"
    )
    gb_tex.add_argument("rom")
    gb_tex.add_argument("--out", required=True)
    gb_tex.add_argument("--paz", help="Comma-separated .paz names to include")
    gb_tex.add_argument("--all", action="store_true", help="Ignore the default name filter")
    gb_tex.add_argument("--max-assets", type=int)
    gb_tex.add_argument("--catalog-md")
    gb_tex.set_defaults(func=cmd_ganbaride_tex_dump)

    gb_dump = subparsers.add_parser(
        "ganbaride-dump", help="Print decoded adt_* records for a member"
    )
    gb_dump.add_argument("rom")
    gb_dump.add_argument("--paz")
    gb_dump.add_argument("--member")
    gb_dump.add_argument("--limit", type=int, default=50)
    gb_dump.set_defaults(func=cmd_ganbaride_dump)

    gb_fill = subparsers.add_parser(
        "ganbaride-fill", help="Line up and fill pending translations (machine-assisted)"
    )
    gb_fill.add_argument("--manifest", required=True)
    gb_fill.add_argument("--existing", help="Existing translations JSONL to reuse")
    gb_fill.add_argument("--out", required=True)
    gb_fill.add_argument("--cache")
    gb_fill.add_argument("--limit", type=int)
    gb_fill.add_argument("--batch-size", type=int, default=30)
    gb_fill.add_argument("--delay", type=float, default=0.8)
    gb_fill.add_argument("--status", default="reviewed")
    gb_fill.add_argument("--dry-run", action="store_true")
    gb_fill.set_defaults(func=cmd_ganbaride_fill)

    gb_bundle = subparsers.add_parser(
        "ganbaride-bundle", help="Build the compact data bundle for translate.py"
    )
    gb_bundle.add_argument("--manifest", required=True)
    gb_bundle.add_argument("--translations", required=True)
    gb_bundle.add_argument("--out-dir", required=True)
    gb_bundle.add_argument("--instances", help="Per-instance translations JSONL")
    gb_bundle.set_defaults(func=cmd_ganbaride_bundle)

    gb_lines = subparsers.add_parser(
        "ganbaride-line-fill",
        help="Translate story pages as whole sentences and word-wrap them into the line budgets",
    )
    gb_lines.add_argument("--rom", required=True)
    gb_lines.add_argument("--manifest", required=True)
    gb_lines.add_argument("--existing")
    gb_lines.add_argument("--out", required=True)
    gb_lines.add_argument("--cache")
    gb_lines.add_argument("--batch-size", type=int, default=20)
    gb_lines.add_argument("--delay", type=float, default=0.8)
    gb_lines.add_argument("--limit", type=int)
    gb_lines.add_argument("--dry-run", action="store_true")
    gb_lines.set_defaults(func=cmd_ganbaride_line_fill)

    gb_menu = subparsers.add_parser(
        "ganbaride-menu-build", help="Redraw menu labels with the game font and export byte patches"
    )
    gb_menu.add_argument("rom")
    gb_menu.add_argument("--out", required=True)
    gb_menu.set_defaults(func=cmd_ganbaride_menu_build)

    gb_scr = subparsers.add_parser(
        "ganbaride-scr-dump", help="Render every .scr + .char pair to PNG"
    )
    gb_scr.add_argument("rom")
    gb_scr.add_argument("--out", required=True)
    gb_scr.set_defaults(func=cmd_ganbaride_scr_dump)

    gb_inject = subparsers.add_parser("ganbaride-inject", help="Inject LZS+ADD text")
    gb_inject.add_argument("rom")
    gb_inject.add_argument("--manifest", required=True)
    gb_inject.add_argument("--translations", required=True)
    gb_inject.add_argument("--out", required=True)
    gb_inject.add_argument("--report")
    gb_inject.add_argument("--allow-untranslated", action="store_true")
    gb_inject.add_argument("--rebuild", action="store_true")
    gb_inject.set_defaults(func=cmd_ganbaride_inject)

    ingest_cmd = subparsers.add_parser("ingest", help="Convert id<TAB>translation into JSONL")
    ingest_cmd.add_argument("batches")
    ingest_cmd.add_argument("--text", required=True)
    ingest_cmd.add_argument("--out", required=True)
    ingest_cmd.add_argument("--existing")
    ingest_cmd.add_argument("--status", default="reviewed")
    ingest_cmd.set_defaults(func=cmd_ingest)

    mt_fill = subparsers.add_parser("mt-fill", help="Bulk machine-assisted translation")
    mt_fill.add_argument("manifest")
    mt_fill.add_argument("--out", required=True)
    mt_fill.add_argument("--existing")
    mt_fill.add_argument("--cache")
    mt_fill.add_argument("--batch-size", type=int, default=30)
    mt_fill.add_argument("--delay", type=float, default=0.8)
    mt_fill.add_argument("--limit", type=int)
    mt_fill.set_defaults(func=cmd_mt_fill)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
