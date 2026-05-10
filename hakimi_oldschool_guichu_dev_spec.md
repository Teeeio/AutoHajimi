# 古法鬼畜“哈基米音乐”自动填词机开发文档

版本：v0.1  
目标读者：Coding Agent / 后端音频工程 Agent / 原型开发 Agent  
项目代号：`hakimi-guichu-autotuner`  
核心定位：**自动化古法鬼畜剪辑器，不是 AI 无缝歌声生成器。**

---

## 0. 一句话需求

实现一个自动化系统，将“哈基米、叮咚鸡、胖宝宝、搞核酸”等授权热门语料音频切成可调教采样，按目标歌曲的节拍、旋律和段落结构自动排列、硬切、硬变调、变速、母音循环、机关枪重复，并导出 `final.wav`、`timeline.json` 和可人工继续编辑的 REAPER `.rpp` 工程。

系统追求的是：

- 古法鬼畜 / 音 MAD / 采样拼贴感。
- 像人工在剪辑软件里一刀一刀摆出来。
- 拍点准，梗识别度高，手工感明显。
- 不追求 AI 翻唱式自然、顺滑、无缝。

---

## 1. 非目标

开发时必须避免把项目做偏。

### 1.1 不做的事情

- 不训练 AI 歌手。
- 不做 RVC / SVC / DiffSinger 式无缝歌声生成作为 MVP 主路径。
- 不要求所有采样自然连读。
- 不消除所有切片感。

### 1.2 允许但后置的事情

- 后期可以接入神经网络做辅助切分、辅助 F0 分析、辅助评分。
- 后期可以做“较自然版本”，但默认风格仍是古法拼贴。
- 后期可以训练偏好排序模型，但 MVP 先用规则评分。

---

## 2. 产品目标

### 2.1 MVP 必须完成

输入：

1. 一首目标歌曲音频，最好带伴奏或 MIDI。
2. 一组已授权的梗音频素材。
3. 梗音频的基础文本标签，例如 `哈基米`、`叮咚鸡`、`胖宝宝`。
4. 可选：目标歌曲 MIDI、歌词、BPM、段落标记。

输出：

1. `final.wav`：自动渲染的鬼畜调教音频。
2. `stems/`：伴奏、人声音轨、机关枪轨、长语料轨等分轨。
3. `timeline.json`：所有采样事件、时间、音高、播放速率、淡入淡出、轨道信息。
4. `project.rpp`：REAPER 工程，可人工继续编辑。
5. `report.json`：候选版本评分、素材使用统计、可能问题。

### 2.2 体验目标

- 一首 3 分钟歌曲，MVP 能在数分钟内生成 3 到 5 个候选版本。
- 生成结果能听出原曲节奏和大致旋律。
- 梗词能被听懂。
- 副歌具备重复、洗脑、硬切、抽搐感。
- 打开 REAPER 工程后，时间线上应能看到大量小采样块，符合“手工鬼畜工程”的直觉。

---

## 3. 推荐技术栈

### 3.1 MVP 技术栈

语言：

- Python 3.11+

音频：

- `ffmpeg`：格式转换、重采样、响度预处理。
- `numpy`：音频数组处理。
- `soundfile`：读写 wav/flac。
- `librosa`：BPM、拍点、onset、RMS、简单 F0/特征分析。
- `pydub` 或自写 numpy renderer：快速拼接原型。
- 可选 `pyrubberband` / Rubber Band CLI：现代独立变速变调模式。
- MVP 默认优先实现 `classic_playrate`，即播放速度变化连带音高变化。

工程导出：

- 自写 `timeline.json`。
- 自写最小 REAPER `.rpp` emitter。
- 建议先生成 wav stems，再让 `.rpp` 引用这些 wav stems 或每个 sample item。

CLI/API：

- `typer` 或 `argparse`：CLI。
- `pydantic`：数据结构校验。
- `fastapi`：后期服务化，MVP 可不做。

存储：

- 本地文件系统即可。
- 元数据使用 JSON / SQLite。
- 后期可替换为 PostgreSQL + S3/MinIO。

---

## 4. 项目目录结构

建议生成如下仓库结构：

```text
hakimi-guichu-autotuner/
  README.md
  pyproject.toml
  requirements.txt
  config/
    default.yaml
    styles.yaml
  data/
    corpus/
      sources/
      segments/
      metadata/
    songs/
    outputs/
  src/
    guichu/
      __init__.py
      cli.py
      config.py
      models.py
      audio_io.py
      dsp/
        slicing.py
        onset.py
        pitch.py
        stretch.py
        envelopes.py
        render.py
        loudness.py
      corpus/
        ingest.py
        segmenter.py
        index.py
        graph.py
      song/
        analyze.py
        midi.py
        beat.py
        phrase.py
      planning/
        candidates.py
        patterns.py
        scoring.py
        beam_search.py
        timeline.py
      export/
        rpp.py
        stems.py
        report.py
      eval/
        metrics.py
        diagnostics.py
  tests/
    fixtures/
      samples/
      songs/
    test_slicing.py
    test_scoring.py
    test_timeline.py
    test_render.py
    test_rpp_export.py
  examples/
    tiny_corpus/
    make_demo.sh
```

---

## 5. 核心概念

### 5.1 Source Audio

原始梗素材音频。比如一条完整的“哈基米的专属叮咚鸡”。

### 5.2 Segment

从原始素材中切出的片段，可以是长句、短语、音节、母音或瞬态。

类型：

```text
chunk       长句，例如“楼上的哈基米下来搞核酸”
phrase      短语，例如“哈基米”
syllable    音节，例如“哈”“基”“米”
vowel       母音主体，例如“啊——”“衣——”
transient   瞬态/辅音/爆破头，例如“叮”的起音
sfx         尖叫、鸡叫、笑声等音效
```

### 5.3 Note Slot

目标歌曲中需要被采样覆盖的音符槽位。

一个 slot 包含：开始时间、结束时间、目标音高、强弱、所属段落。

### 5.4 Phrase Slot

目标歌曲的一句或一小节范围，用于长语料整段替换。

### 5.5 Timeline Event

最终时间线上的一个采样事件：某个采样，在某个时间，用某个播放速率、音高、长度、淡入淡出方式播放。

### 5.6 Manualness

手工感参数。数值越高，越保留硬切、微小错位、粗糙变调、机关枪重复和不均匀音量。

---

## 6. 数据结构

所有核心结构放在 `src/guichu/models.py`，使用 Pydantic。

### 6.1 SourceAudio

```python
class SourceAudio(BaseModel):
    source_id: str
    path: str
    text: str | None = None
    tags: list[str] = []
    license_status: Literal["authorized", "owned", "public_domain", "unknown"]
    speaker: str | None = None
    created_at: str | None = None
    notes: str | None = None
```

要求：

- `license_status == "unknown"` 的素材不得进入默认生成流程。
- 入库时记录原文件路径和规范化 wav 路径。

### 6.2 Segment

```python
class Segment(BaseModel):
    segment_id: str
    source_id: str
    source_path: str
    type: Literal["chunk", "phrase", "syllable", "vowel", "transient", "sfx"]
    text: str
    tags: list[str] = []

    start_sec: float
    end_sec: float
    duration_sec: float

    attack_start_sec: float | None = None
    vowel_start_sec: float | None = None
    vowel_end_sec: float | None = None
    tail_end_sec: float | None = None

    pitch_center_hz: float | None = None
    energy_rms: float | None = None
    transient_strength: float | None = None
    voiced_ratio: float | None = None

    recognizability: float = 0.5
    stretchability: float = 0.5
    repeatability: float = 0.5
    roughness: float = 0.5

    graph_cluster: str | None = None
    popularity: float = 0.0
```

字段解释：

- `recognizability`：一听能否识别出梗词。
- `stretchability`：母音是否适合拉长。
- `repeatability`：重复多次是否洗脑。
- `roughness`：素材自身粗糙感。古法风格中可作为正向特征。

### 6.3 NoteSlot

```python
class NoteSlot(BaseModel):
    slot_id: str
    phrase_id: str | None = None
    start_sec: float
    end_sec: float
    duration_sec: float
    beat_index: int | None = None
    beat_phase: float | None = None
    bar_index: int | None = None
    pitch_midi: float | None = None
    accent: float = 0.5
    role: Literal["normal", "downbeat", "long_note", "fast_note", "ending"] = "normal"
```

### 6.4 PhraseSlot

```python
class PhraseSlot(BaseModel):
    phrase_id: str
    start_sec: float
    end_sec: float
    duration_sec: float
    slots: list[str]
    section: str | None = None
    accent_profile: list[float] = []
    pitch_profile: list[float] = []
```

### 6.5 TimelineEvent

```python
class TimelineEvent(BaseModel):
    event_id: str
    track: str
    segment_id: str
    source_path: str

    timeline_start_sec: float
    timeline_end_sec: float
    event_duration_sec: float

    source_start_sec: float
    source_end_sec: float

    gain_db: float = 0.0
    pan: float = 0.0

    pitch_shift_semitones: float = 0.0
    playrate: float = 1.0
    stretch_mode: Literal[
        "classic_playrate",
        "modern_stretch",
        "loop_vowel",
        "hard_repeat",
        "none"
    ] = "classic_playrate"

    fade_in_sec: float = 0.002
    fade_out_sec: float = 0.006
    reverse: bool = False

    manualness_applied: float = 0.0
    tags: list[str] = []
```

### 6.6 Timeline

```python
class Timeline(BaseModel):
    project_id: str
    sample_rate: int = 44100
    bpm: float | None = None
    duration_sec: float
    style: str
    tracks: list[str]
    events: list[TimelineEvent]
    source_song_path: str | None = None
    accompaniment_path: str | None = None
    metadata: dict = {}
```

---

## 7. 配置文件

### 7.1 `config/default.yaml`

```yaml
sample_rate: 44100
channels: 2
bit_depth: float32

paths:
  corpus_dir: data/corpus
  output_dir: data/outputs

ingest:
  normalize_peak_db: -1.0
  min_segment_sec: 0.035
  max_segment_sec: 8.0
  onset_threshold: 0.35

planning:
  beam_size: 32
  candidates_per_slot: 20
  candidates_per_phrase: 12
  max_events_per_phrase: 128
  allow_unknown_license: false

render:
  default_fade_in_sec: 0.002
  default_fade_out_sec: 0.006
  limiter_peak_db: -0.8
  master_gain_db: -1.5

rpp:
  create_item_level_project: true
  create_stem_level_project: true
```

### 7.2 `config/styles.yaml`

```yaml
clean_oldschool:
  manualness: 0.25
  beat_jitter_ms: 4
  pitch_jitter_cents: 8
  fade_scale: 1.0
  repeat_bias: 0.4
  long_chunk_bias: 0.4
  roughness_weight: 0.08

hard_mad:
  manualness: 0.65
  beat_jitter_ms: 14
  pitch_jitter_cents: 35
  fade_scale: 0.65
  repeat_bias: 0.85
  long_chunk_bias: 0.55
  roughness_weight: 0.16

low_quality_2012:
  manualness: 0.75
  beat_jitter_ms: 18
  pitch_jitter_cents: 45
  fade_scale: 0.5
  repeat_bias: 0.9
  long_chunk_bias: 0.5
  roughness_weight: 0.22
  post_fx:
    bitcrush: true
    mp3_like_lowpass: true

long_chunk_focus:
  manualness: 0.45
  beat_jitter_ms: 8
  pitch_jitter_cents: 20
  fade_scale: 0.8
  repeat_bias: 0.3
  long_chunk_bias: 0.95
  roughness_weight: 0.12
```

---

## 8. 处理流水线

完整命令：

```bash
guichu make \
  --song data/songs/target.wav \
  --midi data/songs/target.mid \
  --corpus data/corpus \
  --style hard_mad \
  --out data/outputs/demo_001
```

等价拆分：

```bash
guichu ingest --corpus data/corpus/raw --out data/corpus/processed
guichu analyze-song --song data/songs/target.wav --midi data/songs/target.mid --out work/song_analysis.json
guichu plan --analysis work/song_analysis.json --corpus data/corpus/processed --style hard_mad --out work/timeline.json
guichu render --timeline work/timeline.json --out data/outputs/demo_001/final.wav
guichu export-rpp --timeline work/timeline.json --out data/outputs/demo_001/project.rpp
```

---

## 9. 模块详细设计

## 9.1 音频 IO 模块：`audio_io.py`

职责：

- 读取音频。
- 统一采样率。
- 单声道/立体声转换。
- 写 wav。
- 调用 ffmpeg 做格式转换。

接口：

```python
def load_audio(path: str, sr: int = 44100, mono: bool = True) -> tuple[np.ndarray, int]:
    ...

def write_audio(path: str, y: np.ndarray, sr: int = 44100) -> None:
    ...

def ensure_wav(input_path: str, output_path: str, sr: int = 44100) -> str:
    ...
```

要求：

- 内部统一使用 float32，范围约为 `[-1.0, 1.0]`。
- 渲染前不要过早转 int16。
- 写最终 wav 时可选择 `PCM_16` 或 float wav。

---

## 9.2 素材入库模块：`corpus/ingest.py`

职责：

- 扫描原始素材。
- 校验授权状态。
- 转 wav。
- 生成 SourceAudio 元数据。
- 调用切片器生成 Segment。

输入目录示例：

```text
data/corpus/raw/
  hakimi_001.wav
  hakimi_001.json
  dingdongji_001.wav
  dingdongji_001.json
```

原始素材旁边的 json：

```json
{
  "text": "哈基米的专属叮咚鸡",
  "tags": ["哈基米", "叮咚鸡", "宠物", "抽象"],
  "license_status": "authorized",
  "speaker": "meme_pack_01"
}
```

入库命令：

```bash
guichu ingest --input data/corpus/raw --out data/corpus/processed
```

输出：

```text
data/corpus/processed/
  sources.jsonl
  segments.jsonl
  wav/
    source_xxx.wav
  segment_audio/
    segment_xxx.wav
```

MVP 可以直接把每个 Segment 单独导出 wav，方便 renderer 和 RPP 引用。

---

## 9.3 切片模块：`corpus/segmenter.py` 与 `dsp/slicing.py`

### 9.3.1 MVP 切片策略

优先支持两种模式：

#### A. 人工标注优先

如果素材旁边存在 `.lab.json`，直接使用人工切片。

```json
{
  "source_id": "hakimi_001",
  "segments": [
    {
      "text": "哈",
      "type": "syllable",
      "start_sec": 0.12,
      "end_sec": 0.31,
      "vowel_start_sec": 0.17,
      "vowel_end_sec": 0.29,
      "tags": ["哈基米"]
    },
    {
      "text": "基",
      "type": "syllable",
      "start_sec": 0.31,
      "end_sec": 0.48,
      "vowel_start_sec": 0.35,
      "vowel_end_sec": 0.46,
      "tags": ["哈基米"]
    }
  ]
}
```

#### B. 自动粗切

没有标注时：

1. 用 onset 检测切出瞬态。
2. 用能量低谷找边界。
3. 按素材文本长度估算音节数量。
4. 均分或按能量峰拆分。
5. 生成低置信度 segment。

MVP 自动粗切不追求完美；要求能被人工后续修正。

### 9.3.2 母音区估计

对每个 syllable segment：

- 前 15% 到 35% 视为 attack。
- 中间 40% 到 80% 视为 vowel。
- 末尾 10% 到 20% 视为 tail。

启发式：

```python
def estimate_vowel_region(start, end):
    dur = end - start
    attack_end = start + min(0.08, dur * 0.35)
    vowel_start = attack_end
    vowel_end = start + dur * 0.85
    return vowel_start, vowel_end
```

后期可使用音素对齐或声学特征优化。

---

## 9.4 目标歌曲分析模块：`song/analyze.py`

职责：

- 读取目标歌曲。
- 检测 BPM 和拍点。
- 生成 NoteSlot 和 PhraseSlot。
- 如果提供 MIDI，则优先从 MIDI 读取音符。
- 如果没有 MIDI，则使用 beat grid + onset + 简单旋律估计生成伪 slots。

### 9.4.1 输入优先级

从准确到粗略：

1. MIDI + 音频。
2. 歌词/LRC + 音频。
3. 只有音频。

MVP 强烈建议先支持 MIDI 路线。

### 9.4.2 Beat 提取

接口：

```python
def analyze_beats(song_path: str) -> BeatAnalysis:
    """Return bpm and beat times."""
```

输出：

```python
class BeatAnalysis(BaseModel):
    bpm: float
    beat_times: list[float]
    downbeat_times: list[float] = []
```

MVP：

- 使用 librosa beat tracker。
- 允许用户手动传入 BPM 覆盖自动检测。

### 9.4.3 MIDI 转 NoteSlot

接口：

```python
def midi_to_slots(midi_path: str, bpm: float | None = None) -> list[NoteSlot]:
    ...
```

规则：

- 选主旋律轨道。MVP 可让用户指定 `--midi-track`。
- 每个 MIDI note 变成一个 NoteSlot。
- 时长小于 180ms 标记为 `fast_note`。
- 时长大于 500ms 标记为 `long_note`。
- 落在小节第一拍附近标记为 `downbeat`。

### 9.4.4 无 MIDI 的伪 slot

没有 MIDI 时：

- 按 beat grid 生成 8 分或 16 分音符 slot。
- 每个 slot 的 pitch 设为 `None` 或估计旋律。
- 此时系统主要做节奏鬼畜，不做旋律调教。

---

## 9.5 梗图模块：`corpus/graph.py`

职责：

- 记录梗之间的关联。
- 在规划时给相邻 segment 加分。

### 9.5.1 Graph 输入格式

```json
{
  "nodes": [
    {"id": "hakimi", "tags": ["宠物", "抽象"]},
    {"id": "dingdongji", "tags": ["哈基米", "回应"]},
    {"id": "pangbaobao", "tags": ["宠物", "可爱"]},
    {"id": "gaohesuan", "tags": ["口号", "抽象"]}
  ],
  "edges": [
    {"from": "hakimi", "to": "dingdongji", "weight": 0.95, "type": "co_meme"},
    {"from": "hakimi", "to": "pangbaobao", "weight": 0.75, "type": "same_scene"},
    {"from": "pangbaobao", "to": "gaohesuan", "weight": 0.65, "type": "absurd_transition"}
  ]
}
```

### 9.5.2 Graph score

```python
def graph_transition_score(prev: Segment | None, cur: Segment, graph: MemeGraph) -> float:
    if prev is None:
        return 0.0
    score = 0.0
    score += edge_weight(prev.tags, cur.tags)
    score += 0.2 if prev.graph_cluster == cur.graph_cluster else 0.0
    score += phonetic_tail_head_bonus(prev.text, cur.text)
    return clamp(score, 0.0, 1.0)
```

---

## 9.6 候选生成模块：`planning/candidates.py`

职责：

- 针对 NoteSlot 和 PhraseSlot 召回可用 Segment。
- 生成不同古法 pattern。

### 9.6.1 单音候选

对每个 NoteSlot，召回：

- `syllable` 类型。
- `vowel` 类型，用于长音。
- `transient` 类型，用于快速音。
- `sfx` 类型，用于鼓点或段落点缀。

过滤：

```text
license_status 必须合规
segment.duration_sec 不能太长
long_note 优先 stretchability 高的片段
fast_note 优先 transient_strength / repeatability 高的片段
downbeat 优先 recognizability 高的片段
```

### 9.6.2 长语料候选

对每个 PhraseSlot，召回：

- `chunk` 类型。
- `phrase` 类型。
- 时长在 phrase 时长 0.4x 到 2.2x 的长片段。

允许强行压缩或扩展，但必须计算惩罚。

### 9.6.3 Pattern 候选

每个 PhraseSlot 生成若干 pattern：

1. `syllable_melody`：逐音节唱旋律。
2. `machine_gun`：同一短音节机关枪重复。
3. `long_chunk_fit`：长语料整句塞入。
4. `call_response`：主梗 + 回应梗。
5. `vowel_hold`：句尾母音拉长。
6. `sfx_punctuate`：强拍插入尖叫/鸡叫/叮咚。

输出：

```python
class CandidatePlan(BaseModel):
    plan_id: str
    phrase_id: str
    pattern_type: str
    events: list[TimelineEvent]
    raw_score: float = 0.0
    debug: dict = {}
```

---

## 9.7 打分模块：`planning/scoring.py`

### 9.7.1 单 segment 对 slot 打分

公式：

```text
score_segment_slot =
  0.24 * beat_hit_score
+ 0.18 * recognizability_score
+ 0.14 * vowel_drag_score
+ 0.12 * transient_punch_score
+ 0.10 * meme_graph_score
+ 0.08 * melodic_hint_score
+ 0.06 * repeat_fun_score
+ 0.05 * roughness_score
+ 0.03 * artifact_control_score
```

实现：

```python
def score_segment_for_slot(seg: Segment, slot: NoteSlot, ctx: ScoringContext) -> float:
    beat_hit = score_beat_hit(slot)
    recog = seg.recognizability
    vowel_drag = seg.stretchability if slot.role in ["long_note", "ending"] else 0.5
    punch = seg.transient_strength or 0.5
    graph = ctx.graph_score
    melodic = score_pitch_fit(seg, slot)
    repeat = seg.repeatability if slot.role == "fast_note" else 0.5
    rough = seg.roughness
    artifact = score_artifact_risk(seg, slot)

    return weighted_sum({
        "beat_hit": (0.24, beat_hit),
        "recognizability": (0.18, recog),
        "vowel_drag": (0.14, vowel_drag),
        "transient_punch": (0.12, punch),
        "meme_graph": (0.10, graph),
        "melodic_hint": (0.08, melodic),
        "repeat_fun": (0.06, repeat),
        "roughness": (ctx.style.roughness_weight, rough),
        "artifact_control": (0.03, artifact),
    })
```

### 9.7.2 长语料打分

```text
long_chunk_score =
  0.25 * phrase_recognizability
+ 0.20 * downbeat_alignment
+ 0.15 * keyword_placement
+ 0.12 * meme_graph_consistency
+ 0.10 * chantability
+ 0.08 * funny_overflow
+ 0.05 * rough_cut_charm
+ 0.05 * artifact_control
```

注意：`funny_overflow` 是正向特征。长语料稍微塞不下但仍能听懂，有时更鬼畜。

```python
def funny_overflow_score(chunk_dur: float, phrase_dur: float) -> float:
    ratio = chunk_dur / phrase_dur
    if 0.75 <= ratio <= 1.25:
        return 0.65
    if 1.25 < ratio <= 1.75:
        return 0.95  # 稍微赶拍，可能更好笑
    if 0.45 <= ratio < 0.75:
        return 0.75  # 稍微拉长，也可接受
    return 0.25
```

### 9.7.3 风格权重

不同风格调整权重：

- `clean_oldschool`：更重视旋律和可听性。
- `hard_mad`：更重视重复、硬切、粗糙、识别度。
- `low_quality_2012`：更重视粗糙和低保真后处理。
- `long_chunk_focus`：更重视长语料整句覆盖。

---

## 9.8 时间线规划模块：`planning/beam_search.py`

职责：

- 对每个 PhraseSlot 生成候选方案。
- 用 beam search 选择全曲最佳组合。
- 同时保留 Top K 个版本。

### 9.8.1 Beam Search 状态

```python
class BeamState(BaseModel):
    phrase_index: int
    events: list[TimelineEvent]
    score: float
    last_segment_id: str | None = None
    used_segment_counts: dict[str, int] = {}
    debug: dict = {}
```

### 9.8.2 转移得分

```text
new_score =
  state.score
+ candidate.raw_score
+ graph_transition_bonus
+ section_consistency_bonus
- overuse_penalty
- collision_penalty
```

### 9.8.3 防止过度随机

同一段落内部要有主题一致性：

- 主歌低密度。
- 副歌高重复。
- 过门可机关枪。
- 句尾可母音拉长。

实现：为每个 section 选择一个 `theme_cluster`。

```python
def choose_section_theme(section, graph, style):
    # MVP: choose top cluster by corpus popularity or user config
    return cluster_id
```

---

## 9.9 古法渲染模块：`dsp/render.py`

职责：

- 根据 timeline 把所有 event 渲染成 wav。
- 支持多轨 stem。
- 应用硬切、变速、变调、母音循环、机关枪重复、淡入淡出、手工感偏移。

### 9.9.1 必须实现的 DSP 操作

#### A. 裁剪

```python
def crop(y: np.ndarray, sr: int, start_sec: float, end_sec: float) -> np.ndarray:
    ...
```

#### B. classic_playrate

播放速度改变，音高跟着改变。

```python
def resample_playrate(y: np.ndarray, playrate: float) -> np.ndarray:
    """
    playrate > 1: 更快、更短、更高。
    playrate < 1: 更慢、更长、更低。
    """
```

实现方式：

- MVP 可用线性插值或 scipy resample。
- 要保留粗糙感，不要求最高质量。

#### C. hard pitch shift

如果需要只变调不变速，可以后置接 Rubber Band 或 librosa phase vocoder，但 MVP 默认可弱化。

```python
def pitch_shift_rough(y: np.ndarray, semitones: float) -> np.ndarray:
    # 可通过 playrate 改变 pitch 后再拉回时长实现，粗糙感可接受
```

#### D. loop_vowel

将 segment 拆成 attack/vowel/tail，循环 vowel 填满目标时长。

```python
def loop_vowel_to_duration(
    attack: np.ndarray,
    vowel: np.ndarray,
    tail: np.ndarray,
    target_samples: int,
    crossfade_samples: int = 96,
) -> np.ndarray:
    ...
```

规则：

- attack 保持原样。
- vowel 循环补足。
- tail 可保留，也可省略。
- 每个循环之间做极短 crossfade，避免刺耳爆音。
- 不要做太平滑；保留“拉条”感。

#### E. hard_repeat

把短采样按 8 分/16 分格重复。

```python
def hard_repeat(segment_audio, repeat_times, step_sec, sr):
    ...
```

#### F. apply_envelope

```python
def apply_fade(y, sr, fade_in_sec, fade_out_sec):
    ...
```

淡入淡出非常短：

- 古法默认 fade in 1 到 3ms。
- fade out 3 到 8ms。
- hard_mad 可更短。

### 9.9.2 手工感扰动

```python
def apply_manualness(event: TimelineEvent, style: StyleConfig, rng: random.Random) -> TimelineEvent:
    amount = style.manualness
    event.timeline_start_sec += rng.uniform(-style.beat_jitter_ms, style.beat_jitter_ms) / 1000.0 * amount
    event.gain_db += rng.uniform(-1.5, 1.5) * amount
    event.pitch_shift_semitones += rng.uniform(-0.35, 0.35) * amount
    event.fade_in_sec *= rng.uniform(0.6, 1.2)
    event.fade_out_sec *= rng.uniform(0.4, 1.1)
    return event
```

限制：

- downbeat 事件最多只偏移 `beat_jitter_ms * 0.35`。
- 关键词 chunk 不得被剪掉开头。
- 输出峰值不得超过 limiter。

### 9.9.3 混音

轨道建议：

```text
accompaniment
main_meme
machine_gun
long_chunk
sfx
reference_vocal_muted
```

输出：

```text
final.wav
stems/accompaniment.wav
stems/main_meme.wav
stems/machine_gun.wav
stems/long_chunk.wav
stems/sfx.wav
```

---

## 9.10 REAPER 导出模块：`export/rpp.py`

职责：

- 从 `timeline.json` 生成 `project.rpp`。
- 让用户可以在 REAPER 中打开继续手工剪。

### 9.10.1 实现原则

REAPER `.rpp` 是文本工程文件。MVP 不要实现完整 parser，只做 emitter。

建议两种导出：

#### A. Stem-level RPP

最稳：

- 每条 stem 一个 item。
- 引用已经渲染好的 stem wav。
- 容易打开，兼容性高。

#### B. Item-level RPP

更像手工工程：

- 每个 TimelineEvent 一个 item。
- 每个 item 引用对应 segment wav。
- 设置 POSITION、LENGTH、SOFFS、PLAYRATE、TAKE。

MVP 先实现 A，再实现 B。

### 9.10.2 RPP 生成建议

为了避免格式细节错误，推荐流程：

1. 在 REAPER 里手动创建一个最小模板工程。
2. 放入 2 到 3 个 wav item。
3. 保存为 `.rpp`。
4. 观察 item 块结构。
5. 在代码里以模板字符串生成相同结构。
6. 测试打开工程是否正常。

### 9.10.3 简化 emitter 接口

```python
def export_rpp(timeline: Timeline, output_path: str, mode: Literal["stems", "items"] = "items") -> None:
    ...
```

生成 track：

```python
def rpp_track(name: str, items: list[RppItem]) -> str:
    ...
```

生成 item：

```python
def rpp_item(event: TimelineEvent) -> str:
    ...
```

### 9.10.4 RPP 验收

- REAPER 能打开。
- 每个 track 命名正确。
- 每个 item 位置与 `timeline.json` 一致，误差小于 5ms。
- item 引用的 wav 路径存在。
- stem-level 和 item-level 至少一种可正常播放。

---

## 9.11 评估模块：`eval/metrics.py`

输出 `report.json`。

### 9.11.1 必须输出的指标

```json
{
  "project_id": "demo_001",
  "style": "hard_mad",
  "duration_sec": 183.2,
  "event_count": 1240,
  "segments_used": 87,
  "top_segments": [
    ["hakimi_ha_001", 128],
    ["ding_002", 84]
  ],
  "estimated_peak_db": -0.7,
  "clip_count": 0,
  "mean_beat_error_ms": 8.4,
  "long_chunk_count": 9,
  "machine_gun_count": 17,
  "warnings": []
}
```

### 9.11.2 质量检查

- 是否爆音。
- 是否静音过长。
- 是否某个采样被过度使用。
- 是否事件重叠导致削波。
- 是否找不到引用文件。
- 是否未授权素材被使用。

---

## 10. Pattern 生成细节

## 10.1 syllable_melody

适合：主旋律、副歌。

输入：PhraseSlot 的 note slots。  
输出：每个 NoteSlot 对应一个 syllable segment。

规则：

- 强拍选识别度高的 segment。
- 长音选 stretchability 高的 vowel/syllable。
- 快音可重复同一 segment。
- pitch shift 只按半音硬转，不做滑音。

伪代码：

```python
def propose_syllable_melody(phrase, corpus, style):
    events = []
    for slot in phrase.slots:
        candidates = find_syllable_candidates(slot, corpus)
        seg = argmax(candidates, lambda s: score_segment_for_slot(s, slot, ctx))
        event = make_event_from_slot(seg, slot, mode=choose_mode(seg, slot))
        events.append(event)
    return CandidatePlan(pattern_type="syllable_melody", events=events)
```

## 10.2 machine_gun

适合：过门、快节奏、鼓点密集段。

规则：

- 选一个 repeatability 高、duration 短、transient 强的 segment。
- 按 8 分、16 分或 32 分网格重复。
- 可逐步升调或降调。

```python
def propose_machine_gun(phrase, corpus, grid="16th"):
    seg = choose_repeatable_segment(corpus)
    step = beat_duration / 4 if grid == "16th" else beat_duration / 2
    times = np.arange(phrase.start_sec, phrase.end_sec, step)
    events = []
    for i, t in enumerate(times):
        events.append(TimelineEvent(
            segment_id=seg.segment_id,
            timeline_start_sec=t,
            timeline_end_sec=min(t + step * 0.8, phrase.end_sec),
            pitch_shift_semitones=(i % 8) * 1.0,
            stretch_mode="classic_playrate",
            fade_in_sec=0.001,
            fade_out_sec=0.004,
            track="machine_gun"
        ))
    return CandidatePlan(pattern_type="machine_gun", events=events)
```

## 10.3 long_chunk_fit

适合：整句替换。

规则：

- 句首对齐 phrase start。
- 关键词尽量对强拍。
- 长度不合适时优先 classic_playrate 强行塞入。
- 太长时允许删掉部分弱语气词或中间重复。
- 太短时允许重复最后一个关键词或拉长末尾母音。

```python
def propose_long_chunk_fit(phrase, corpus):
    chunks = find_chunk_candidates(phrase, corpus)
    plans = []
    for chunk in chunks:
        playrate = chunk.duration_sec / phrase.duration_sec
        # event playrate: >1 means sample is played faster and becomes shorter
        event = TimelineEvent(
            segment_id=chunk.segment_id,
            timeline_start_sec=phrase.start_sec,
            timeline_end_sec=phrase.end_sec,
            source_start_sec=chunk.start_sec,
            source_end_sec=chunk.end_sec,
            playrate=playrate,
            stretch_mode="classic_playrate",
            track="long_chunk",
            fade_in_sec=0.003,
            fade_out_sec=0.012,
        )
        plans.append(CandidatePlan(pattern_type="long_chunk_fit", events=[event]))
    return plans
```

## 10.4 call_response

适合：有空隙的段落。

例：

```text
哈基米 —— 叮咚鸡
胖宝宝 —— 搞核酸
```

规则：

- phrase 前半句放主梗。
- 后半句放 graph 关联最高的回应梗。
- 中间留 80 到 200ms 空隙，增强对话感。

## 10.5 vowel_hold

适合：句尾、长音、高音。

规则：

- 选 vowel 或 syllable。
- 保留 attack，循环 vowel。
- 音高可阶梯式上升。

---

## 11. 渲染数学和参数约定

### 11.1 半音到播放速率

```python
def semitone_to_rate(semitones: float) -> float:
    return 2 ** (semitones / 12.0)
```

如果使用 `classic_playrate`，音高和速度一起变：

```text
higher pitch  => playrate > 1 => 音频变短
lower pitch   => playrate < 1 => 音频变长
```

如果还要匹配目标时长：

MVP 策略：

1. 先按 pitch 得到 pitch_rate。
2. 再按目标时长得到 duration_rate。
3. 对古法模式，允许二者不完全一致，优先节奏。
4. 需要时使用裁剪或母音循环补齐。

### 11.2 长度处理优先级

```text
短音：裁剪 > 变速 > fade
长音：attack 保留 + vowel loop > modern stretch
长句：classic_playrate 强行塞入 > 局部切碎
机关枪：重复短采样 > 每个音换新采样
```

### 11.3 防爆音

即使追求硬切，也要避免刺耳数字爆音：

- 所有 item 至少 1ms fade in。
- 所有 item 至少 3ms fade out。
- 最终 master peak 限制在 -0.8 dBFS。
- 如果相邻 item 无缝硬接，做 1 到 3ms crossfade。

---

## 12. CLI 规格

## 12.1 `guichu ingest`

```bash
guichu ingest \
  --input data/corpus/raw \
  --out data/corpus/processed \
  --auto-segment true
```

参数：

```text
--input          原始素材目录
--out            处理后语料目录
--auto-segment   没有 lab 时是否自动粗切
--allow-unknown-license 默认 false
```

## 12.2 `guichu analyze-song`

```bash
guichu analyze-song \
  --song data/songs/target.wav \
  --midi data/songs/target.mid \
  --bpm 128 \
  --out work/song_analysis.json
```

参数：

```text
--song       目标歌曲音频
--midi       可选 MIDI
--bpm        可选 BPM 覆盖
--grid       无 MIDI 时使用 8th/16th 网格
--out        输出分析 JSON
```

## 12.3 `guichu plan`

```bash
guichu plan \
  --analysis work/song_analysis.json \
  --corpus data/corpus/processed \
  --style hard_mad \
  --top-k 5 \
  --out work/plans
```

输出：

```text
work/plans/timeline_001.json
work/plans/timeline_002.json
...
work/plans/scores.json
```

## 12.4 `guichu render`

```bash
guichu render \
  --timeline work/plans/timeline_001.json \
  --out data/outputs/demo_001 \
  --stems true
```

输出：

```text
data/outputs/demo_001/final.wav
data/outputs/demo_001/stems/*.wav
data/outputs/demo_001/report.json
```

## 12.5 `guichu export-rpp`

```bash
guichu export-rpp \
  --timeline work/plans/timeline_001.json \
  --audio-root data/outputs/demo_001 \
  --mode items \
  --out data/outputs/demo_001/project.rpp
```

## 12.6 `guichu make`

一键全流程。

```bash
guichu make \
  --song data/songs/target.wav \
  --midi data/songs/target.mid \
  --corpus data/corpus/processed \
  --style hard_mad \
  --top-k 5 \
  --out data/outputs/demo_001
```

---

## 13. 测试要求

### 13.1 单元测试

必须覆盖：

- 音频裁剪长度正确。
- playrate 后长度变化正确。
- loop_vowel 输出长度接近目标长度。
- fade 不产生 NaN。
- Segment / Timeline JSON 可序列化和反序列化。
- scoring 输出在 0 到 1 范围内。
- beam search 返回非空 timeline。
- RPP 导出文件存在，包含预期 track 和 item。

### 13.2 集成测试

准备一个极小 demo：

```text
fixtures/samples/
  ha.wav
  ji.wav
  mi.wav
  ding.wav
  dong.wav
  chicken.wav

fixtures/songs/
  simple_8bar.wav
  simple_8bar.mid
```

测试命令：

```bash
guichu make \
  --song tests/fixtures/songs/simple_8bar.wav \
  --midi tests/fixtures/songs/simple_8bar.mid \
  --corpus tests/fixtures/samples \
  --style hard_mad \
  --out /tmp/guichu_test
```

验收：

- `final.wav` 存在且非空。
- `timeline.json` event_count > 0。
- `project.rpp` 存在。
- 所有 event 引用文件存在。
- 输出无 NaN、无无限值。

---

## 14. MVP 里程碑

### Milestone 0：仓库骨架

交付：

- 项目结构。
- CLI 空命令。
- Pydantic models。
- 配置加载。

### Milestone 1：素材入库和手工切片

交付：

- 读取 raw corpus。
- 支持 `.lab.json`。
- 生成 `segments.jsonl`。
- 导出单个 segment wav。

验收：

- 能把 10 个梗素材变成 30 到 100 个 segments。

### Milestone 2：目标歌曲 MIDI 分析

交付：

- 读取目标 wav。
- 读取 MIDI。
- 生成 NoteSlot / PhraseSlot。
- 输出 `song_analysis.json`。

验收：

- 8 小节 MIDI 可生成准确 slots。

### Milestone 3：基础规划器

交付：

- syllable_melody pattern。
- machine_gun pattern。
- 简单 scoring。
- 输出 `timeline.json`。

验收：

- 同一首歌能生成 3 个不同 timeline。

### Milestone 4：古法渲染器

交付：

- crop。
- classic_playrate。
- fade。
- loop_vowel。
- hard_repeat。
- 多轨 mixdown。

验收：

- 能输出可听的 `final.wav`。
- 结果有明显硬切采样感。

### Milestone 5：REAPER 导出

交付：

- stem-level `.rpp`。
- item-level `.rpp`。

验收：

- REAPER 能打开工程。
- item 位置与 timeline 一致。

### Milestone 6：长语料和梗图

交付：

- `long_chunk_fit` pattern。
- `graph.json` 关联加分。
- `long_chunk_focus` 风格。

验收：

- 目标歌曲中至少部分 phrase 被完整长语料替换。
- 关联梗更容易相邻出现。

---

## 15. 示例 timeline.json

```json
{
  "project_id": "demo_001",
  "sample_rate": 44100,
  "bpm": 128,
  "duration_sec": 32.0,
  "style": "hard_mad",
  "tracks": ["main_meme", "machine_gun", "long_chunk", "sfx"],
  "events": [
    {
      "event_id": "evt_000001",
      "track": "main_meme",
      "segment_id": "hakimi_ha_001",
      "source_path": "data/corpus/processed/segment_audio/hakimi_ha_001.wav",
      "timeline_start_sec": 4.000,
      "timeline_end_sec": 4.180,
      "event_duration_sec": 0.180,
      "source_start_sec": 0.0,
      "source_end_sec": 0.190,
      "gain_db": 0.0,
      "pan": 0.0,
      "pitch_shift_semitones": 0.0,
      "playrate": 1.0,
      "stretch_mode": "classic_playrate",
      "fade_in_sec": 0.002,
      "fade_out_sec": 0.006,
      "reverse": false,
      "manualness_applied": 0.65,
      "tags": ["哈基米", "downbeat"]
    },
    {
      "event_id": "evt_000002",
      "track": "machine_gun",
      "segment_id": "ding_001",
      "source_path": "data/corpus/processed/segment_audio/ding_001.wav",
      "timeline_start_sec": 4.250,
      "timeline_end_sec": 4.330,
      "event_duration_sec": 0.080,
      "source_start_sec": 0.0,
      "source_end_sec": 0.080,
      "gain_db": -1.0,
      "pan": 0.0,
      "pitch_shift_semitones": 2.0,
      "playrate": 1.12246,
      "stretch_mode": "classic_playrate",
      "fade_in_sec": 0.001,
      "fade_out_sec": 0.004,
      "reverse": false,
      "manualness_applied": 0.65,
      "tags": ["叮咚鸡", "machine_gun"]
    }
  ],
  "source_song_path": "data/songs/target.wav",
  "accompaniment_path": null,
  "metadata": {
    "generator": "hakimi-guichu-autotuner",
    "version": "0.1"
  }
}
```

---

## 16. Coding Agent 实现注意事项

### 16.1 优先级

必须优先实现能跑通的端到端 MVP：

```text
人工切片素材 + MIDI 目标歌 + syllable_melody + classic_playrate + final.wav + timeline.json
```

不要一开始实现复杂 ASR、神经网络、云端服务、向量数据库。

### 16.2 代码风格

- 所有核心函数要有类型注解。
- 所有 JSON 模型由 Pydantic 校验。
- 所有音频长度计算统一使用秒和 sample 两套工具函数，避免 off-by-one。
- 所有随机行为必须可设置 seed。
- 所有输出文件路径必须写入 report。

### 16.3 可调试性

每个候选计划必须保留 debug 信息：

```json
{
  "score_breakdown": {
    "beat_hit": 0.92,
    "recognizability": 0.88,
    "roughness": 0.73
  },
  "pattern_type": "machine_gun",
  "reason": "fast phrase with high accent density"
}
```

渲染时输出：

- 每轨 wav。
- 总混 wav。
- 每个 event 的实际 sample 区间。
- 被裁剪、被限幅、被跳过的 event 列表。

### 16.4 错误处理

必须明确报错：

- 素材无授权状态。
- segment wav 不存在。
- timeline event 时间非法。
- 输出路径不可写。
- 音频文件无法读取。
- MIDI 为空或无 note。

---

## 17. 验收标准

MVP 验收时使用一套 8 到 16 小节 demo。

必须通过：

1. `guichu ingest` 成功生成 segments。
2. `guichu analyze-song` 成功生成 slots。
3. `guichu plan` 成功生成至少 3 个 timeline。
4. `guichu render` 成功生成 final.wav 和 stems。
5. `guichu export-rpp` 成功生成 project.rpp。
6. REAPER 可打开工程。
7. final.wav 听感上具有：
   - 硬切采样感。
   - 梗词可识别。
   - 拍点基本准确。
   - 至少一个机关枪重复段。
   - 至少一个长音母音拉条。
8. 不得使用 license_status 为 `unknown` 的素材。

---

## 18. 后续增强方向

### 18.1 自动切片增强

- 接入 ASR 或强制对齐。
- 自动识别辅音、母音、尾音。
- 自动推荐可循环母音区域。

### 18.2 偏好排序

收集用户选择和人工修改记录：

- 哪个 timeline 被选中。
- 哪些 segment 被删除。
- 哪些 event 被手动前移/后移。
- 哪些长语料被保留。

训练排序器学习“像人剪”的特征。

### 18.3 更强工程导出

- 支持 EDL/XML。
- 支持 Audacity 工程。
- 支持 Ableton/FL Studio 可导入 MIDI + wav 包。

### 18.4 Web UI

功能：

- 上传歌曲。
- 上传梗音频包。
- 选择风格。
- 试听 Top 5。
- 下载 wav / stems / RPP。
- 手动调整某段使用的梗包。

---

## 19. 合规约束

系统必须只处理以下音频：

- 用户自有音频。
- 明确授权音频。
- 公版/可商用音频。
- 平台 API 或授权来源允许处理的音频。

默认禁止：

- 自动爬取短视频平台音频。
- 绕过平台限制下载音频。
- 将未授权用户原声批量入库。
- 在无授权情况下商用音乐或他人原声。

实现层面：

- `license_status` 是必填字段。
- 默认 `allow_unknown_license=false`。
- report 中输出所有使用过的 source_id 和 license_status。

---

## 20. 参考资料

以下资料用于实现方向参考：

- librosa beat tracking documentation: https://librosa.org/doc/latest/generated/librosa.beat.beat_track.html
- Rubber Band Library: https://breakfastquay.com/rubberband/
- python-soundfile documentation: https://python-soundfile.readthedocs.io/
- REAPER user guide: https://www.reaper.fm/userguide.php
- Cockos Wiki RPP project file note: https://wiki.cockos.com/wiki/index.php?title=Project_Settings

---

## 21. 最小实现任务清单

Coding Agent 可以按此顺序执行：

```text
[ ] 创建仓库结构和 pyproject
[ ] 实现 models.py
[ ] 实现 audio_io.py
[ ] 实现 ingest + lab.json 读取
[ ] 实现 segment wav 导出
[ ] 实现 MIDI to NoteSlot
[ ] 实现 PhraseSlot 分组
[ ] 实现基础 candidate generator
[ ] 实现 scoring
[ ] 实现 syllable_melody pattern
[ ] 实现 machine_gun pattern
[ ] 实现 long_chunk_fit pattern
[ ] 实现 beam search 或先用 greedy planner
[ ] 实现 renderer: crop/fade/playrate/loop_vowel/mix
[ ] 实现 stems 输出
[ ] 实现 report.json
[ ] 实现 RPP stem-level exporter
[ ] 实现 RPP item-level exporter
[ ] 添加 fixtures 和集成测试
[ ] 写 README 使用说明
```

第一版可以先用 greedy planner，不必一开始实现完整 beam search。只要 `timeline.json` 结构稳定，后续替换 planner 不会影响 renderer 和 exporter。

---

## 22. 最小伪代码主流程

```python
def make_project(song_path, midi_path, corpus_dir, style_name, out_dir):
    config = load_config()
    style = load_style(style_name)

    corpus = load_or_ingest_corpus(corpus_dir)
    song = analyze_song(song_path=song_path, midi_path=midi_path, config=config)

    candidate_plans = []
    for phrase in song.phrases:
        candidate_plans.extend(propose_syllable_melody(phrase, corpus, style))
        candidate_plans.extend(propose_machine_gun(phrase, corpus, style))
        candidate_plans.extend(propose_long_chunk_fit(phrase, corpus, style))
        candidate_plans.extend(propose_vowel_hold(phrase, corpus, style))

    timelines = plan_with_beam_search(song, candidate_plans, corpus.graph, style, top_k=5)

    for i, timeline in enumerate(timelines):
        project_out = f"{out_dir}/candidate_{i+1:02d}"
        render_timeline(timeline, project_out, stems=True)
        export_rpp(timeline, f"{project_out}/project.rpp", mode="items")
        write_report(timeline, f"{project_out}/report.json")
```

---

## 23. 最终判断标准

这个项目成功的标准不是“像真人唱歌”，而是：

```text
像一个懂梗的鬼畜剪辑师，在 DAW 里把一堆哈基米、叮咚鸡、胖宝宝、搞核酸素材按节奏一块一块剪出来。
```

如果输出太顺、太干净、太像 AI 翻唱，说明实现方向错了。  
如果输出有硬切、有重复、有母音拉条、有一点点粗糙，但拍点准、梗能听懂、工程可编辑，说明方向正确。
