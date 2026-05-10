# Hakimi Guichu Autotuner

Old-school meme audio arranger prototype. It slices authorized meme audio into segments, maps those segments to target song slots, renders a hard-cut sampled `final.wav`, and exports editable timeline data plus a REAPER project.

## Minimal Flow

```bash
python -m guichu.cli ingest --input data/corpus/raw --out data/corpus/processed
python -m guichu.cli analyze-song --song data/songs/target.wav --midi data/songs/target.mid --out work/song_analysis.json
python -m guichu.cli plan --analysis work/song_analysis.json --corpus data/corpus/processed --style hard_mad --top-k 3 --out work/plans
python -m guichu.cli render --timeline work/plans/timeline_001.json --out data/outputs/demo_001
python -m guichu.cli export-rpp --timeline work/plans/timeline_001.json --audio-root data/outputs/demo_001 --out data/outputs/demo_001/project.rpp
```

The MVP deliberately favors hard cuts, classic playrate pitch changes, vowel loops, and repeat patterns over natural AI singing.
