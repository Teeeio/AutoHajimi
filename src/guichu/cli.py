from __future__ import annotations

import argparse
from pathlib import Path

from guichu.config import load_config, load_style
from guichu.corpus.ingest import ingest_corpus
from guichu.dsp.render import render_timeline_file
from guichu.export.rpp import export_rpp_file
from guichu.planning.timeline import plan_from_files
from guichu.song.analyze import analyze_song


def _str_to_bool(value: str | bool) -> bool:
    if isinstance(value, bool):
        return value
    lowered = value.lower()
    if lowered in {"1", "true", "yes", "y", "on"}:
        return True
    if lowered in {"0", "false", "no", "n", "off"}:
        return False
    raise argparse.ArgumentTypeError(f"invalid boolean value: {value}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="guichu")
    parser.add_argument("--config", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest")
    ingest.add_argument("--input", required=True)
    ingest.add_argument("--out", required=True)
    ingest.add_argument("--auto-segment", type=_str_to_bool, default=True)
    ingest.add_argument("--allow-unknown-license", action="store_true")

    analyze = sub.add_parser("analyze-song")
    analyze.add_argument("--song", required=True)
    analyze.add_argument("--midi", default=None)
    analyze.add_argument("--bpm", type=float, default=None)
    analyze.add_argument("--midi-track", type=int, default=None)
    analyze.add_argument("--grid", choices=["8th", "16th"], default="16th")
    analyze.add_argument("--out", required=True)

    plan = sub.add_parser("plan")
    plan.add_argument("--analysis", required=True)
    plan.add_argument("--corpus", required=True)
    plan.add_argument("--style", default="hard_mad")
    plan.add_argument("--top-k", type=int, default=3)
    plan.add_argument("--seed", type=int, default=1234)
    plan.add_argument("--out", required=True)

    render = sub.add_parser("render")
    render.add_argument("--timeline", required=True)
    render.add_argument("--out", required=True)
    render.add_argument("--stems", type=_str_to_bool, default=True)

    rpp = sub.add_parser("export-rpp")
    rpp.add_argument("--timeline", required=True)
    rpp.add_argument("--audio-root", default=None)
    rpp.add_argument("--mode", choices=["stems", "items"], default="items")
    rpp.add_argument("--out", required=True)

    make = sub.add_parser("make")
    make.add_argument("--song", required=True)
    make.add_argument("--midi", default=None)
    make.add_argument("--corpus", required=True)
    make.add_argument("--style", default="hard_mad")
    make.add_argument("--top-k", type=int, default=3)
    make.add_argument("--bpm", type=float, default=None)
    make.add_argument("--out", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_config(args.config)
    sample_rate = int(config.get("sample_rate", 44100))
    if args.command == "ingest":
        ingest_config = config.get("ingest", {})
        sources, segments = ingest_corpus(
            args.input,
            args.out,
            sample_rate=sample_rate,
            auto_segment=args.auto_segment,
            allow_unknown_license=args.allow_unknown_license,
            min_segment_sec=float(ingest_config.get("min_segment_sec", 0.035)),
            max_segment_sec=float(ingest_config.get("max_segment_sec", 8.0)),
        )
        print(f"ingested sources={len(sources)} segments={len(segments)}")
        return 0
    if args.command == "analyze-song":
        analysis = analyze_song(
            args.song,
            midi_path=args.midi,
            bpm=args.bpm,
            midi_track=args.midi_track,
            grid=args.grid,
            out_path=args.out,
        )
        print(f"analysis slots={len(analysis.slots)} phrases={len(analysis.phrases)} bpm={analysis.bpm}")
        return 0
    if args.command == "plan":
        style = load_style(args.style)
        timelines = plan_from_files(
            args.analysis,
            args.corpus,
            args.out,
            style=style,
            top_k=args.top_k,
            seed=args.seed,
        )
        print(f"planned timelines={len(timelines)}")
        return 0
    if args.command == "render":
        report = render_timeline_file(args.timeline, args.out, stems=args.stems)
        print(f"rendered final={report.output_files.get('final')} events={report.event_count}")
        return 0
    if args.command == "export-rpp":
        export_rpp_file(args.timeline, args.out, audio_root=args.audio_root, mode=args.mode)
        print(f"exported rpp={args.out}")
        return 0
    if args.command == "make":
        out = Path(args.out)
        work = out / "work"
        work.mkdir(parents=True, exist_ok=True)
        analysis_path = work / "song_analysis.json"
        analyze_song(args.song, midi_path=args.midi, bpm=args.bpm, out_path=analysis_path)
        style = load_style(args.style)
        plans_dir = work / "plans"
        timelines = plan_from_files(analysis_path, args.corpus, plans_dir, style=style, top_k=args.top_k)
        for index, _timeline in enumerate(timelines, start=1):
            timeline_path = plans_dir / f"timeline_{index:03d}.json"
            candidate_dir = out / f"candidate_{index:02d}"
            render_timeline_file(timeline_path, candidate_dir, stems=True)
            export_rpp_file(timeline_path, candidate_dir / "project.rpp", audio_root=candidate_dir, mode="items")
        print(f"made candidates={len(timelines)} out={out}")
        return 0
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
