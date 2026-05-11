from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any


BEIJING_API_BASE = "https://dashscope.aliyuncs.com/api/v1"
INTL_API_BASE = "https://dashscope-intl.aliyuncs.com/api/v1"


def read_api_key(path: str | Path | None) -> str:
    if path:
        key = Path(path).read_text(encoding="utf-8").strip()
    else:
        key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
    if not key:
        raise SystemExit("missing API key: pass --api-key-file or set DASHSCOPE_API_KEY")
    return key


def post_json(
    url: str,
    api_key: str,
    payload: dict[str, Any],
    *,
    async_header: bool = False,
    resolve_oss: bool = False,
) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if async_header:
        headers["X-DashScope-Async"] = "enable"
    if resolve_oss:
        headers["X-DashScope-OssResourceResolve"] = "enable"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    return load_json_response(request)


def get_json(url: str, api_key: str, *, async_header: bool = False) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {api_key}"}
    if async_header:
        headers["X-DashScope-Async"] = "enable"
    request = urllib.request.Request(url, headers=headers, method="GET")
    return load_json_response(request)


def get_upload_policy(api_key: str, model: str) -> dict[str, Any]:
    query = urllib.parse.urlencode({"action": "getPolicy", "model": model})
    request = urllib.request.Request(
        f"{BEIJING_API_BASE}/uploads?{query}",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="GET",
    )
    response = load_json_response(request)
    return response["data"]


def encode_multipart(fields: dict[str, str], file_field: str, file_path: Path) -> tuple[bytes, str]:
    boundary = f"----hajimi-{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode("utf-8"),
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"),
                str(value).encode("utf-8"),
                b"\r\n",
            ]
        )
    mime_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.extend(
        [
            f"--{boundary}\r\n".encode("utf-8"),
            f'Content-Disposition: form-data; name="{file_field}"; filename="{file_path.name}"\r\n'.encode("utf-8"),
            f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8"),
            file_path.read_bytes(),
            b"\r\n",
            f"--{boundary}--\r\n".encode("utf-8"),
        ]
    )
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def upload_to_dashscope_oss(api_key: str, model: str, file_path: str | Path) -> str:
    path = Path(file_path)
    policy = get_upload_policy(api_key, model)
    key = f"{policy['upload_dir']}/{path.name}"
    body, content_type = encode_multipart(
        {
            "OSSAccessKeyId": policy["oss_access_key_id"],
            "Signature": policy["signature"],
            "policy": policy["policy"],
            "x-oss-object-acl": policy["x_oss_object_acl"],
            "x-oss-forbid-overwrite": policy["x_oss_forbid_overwrite"],
            "key": key,
            "success_action_status": "200",
        },
        "file",
        path,
    )
    request = urllib.request.Request(
        policy["upload_host"],
        data=body,
        headers={"Content-Type": content_type},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            if response.status != 200:
                raise RuntimeError(f"upload failed: HTTP {response.status}")
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"upload failed: HTTP {exc.code}: {body_text}") from exc
    return f"oss://{key}"


def load_json_response(request: urllib.request.Request) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc


def write_json(path: str | Path, data: Any) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def audio_to_data_uri(path: str | Path) -> str:
    audio_path = Path(path)
    mime_type = mimetypes.guess_type(audio_path.name)[0] or "application/octet-stream"
    encoded = base64.b64encode(audio_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def extract_sync_text(response: dict[str, Any]) -> str:
    choices = response.get("output", {}).get("choices", [])
    if not choices:
        return ""
    content = choices[0].get("message", {}).get("content", [])
    pieces = [str(item.get("text", "")) for item in content if isinstance(item, dict)]
    return "".join(pieces).strip()


def sync_local(args: argparse.Namespace) -> int:
    api_key = read_api_key(args.api_key_file)
    api_base = INTL_API_BASE if args.region == "intl" else BEIJING_API_BASE
    payload = {
        "model": args.model,
        "input": {
            "messages": [
                {"role": "system", "content": [{"text": args.context or ""}]},
                {"role": "user", "content": [{"audio": audio_to_data_uri(args.audio)}]},
            ]
        },
        "parameters": {
            "asr_options": {
                "enable_itn": args.enable_itn,
            }
        },
    }
    if args.language:
        payload["parameters"]["asr_options"]["language"] = args.language
    response = post_json(f"{api_base}/services/aigc/multimodal-generation/generation", api_key, payload)
    write_json(args.out, response)
    text = extract_sync_text(response)
    if args.text_out:
        Path(args.text_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.text_out).write_text(text + "\n", encoding="utf-8")
    print(f"text_chars={len(text)}")
    print(f"raw={args.out}")
    if args.text_out:
        print(f"text={args.text_out}")
    return 0


def submit_filetrans(args: argparse.Namespace) -> int:
    api_key = read_api_key(args.api_key_file)
    api_base = INTL_API_BASE if args.region == "intl" else BEIJING_API_BASE
    payload: dict[str, Any] = {
        "model": args.model,
        "input": {"file_url": args.file_url},
        "parameters": {
            "channel_id": args.channel_id,
            "enable_itn": args.enable_itn,
            "enable_words": args.enable_words,
        },
    }
    if args.language:
        payload["parameters"]["language"] = args.language
    if args.context:
        payload["parameters"]["text"] = args.context
    response = post_json(
        f"{api_base}/services/audio/asr/transcription",
        api_key,
        payload,
        async_header=True,
        resolve_oss=args.file_url.startswith("oss://"),
    )
    write_json(args.out, response)
    task_id = response.get("output", {}).get("task_id") or response.get("task_id")
    print(f"task_id={task_id}")
    print(f"submit_response={args.out}")
    return 0


def upload(args: argparse.Namespace) -> int:
    api_key = read_api_key(args.api_key_file)
    oss_url = upload_to_dashscope_oss(api_key, args.model, args.file)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(oss_url + "\n", encoding="utf-8")
    print(f"oss_url_file={args.out}")
    return 0


def poll_filetrans(args: argparse.Namespace) -> int:
    api_key = read_api_key(args.api_key_file)
    api_base = INTL_API_BASE if args.region == "intl" else BEIJING_API_BASE
    deadline = time.time() + args.timeout_sec
    last_response: dict[str, Any] = {}
    while time.time() < deadline:
        response = get_json(f"{api_base}/tasks/{args.task_id}", api_key, async_header=True)
        last_response = response
        status = response.get("output", {}).get("task_status")
        print(f"status={status}")
        if status in {"SUCCEEDED", "FAILED", "CANCELED"}:
            break
        time.sleep(args.interval_sec)
    write_json(args.out, last_response)
    if last_response.get("output", {}).get("task_status") == "SUCCEEDED":
        url = last_response.get("output", {}).get("results", [{}])[0].get("transcription_url")
        if not url:
            url = last_response.get("output", {}).get("result", {}).get("transcription_url")
        if url and args.transcription_out:
            with urllib.request.urlopen(url, timeout=180) as response:
                data = json.loads(response.read().decode("utf-8"))
            write_json(args.transcription_out, data)
            if args.asr_out:
                write_json(args.asr_out, transcription_to_asr_segments(data, use_words=args.asr_from_words))
            print(f"transcription={args.transcription_out}")
            if args.asr_out:
                print(f"asr_segments={args.asr_out}")
    print(f"task_response={args.out}")
    return 0


def transcription_to_asr_segments(data: dict[str, Any], *, use_words: bool = False) -> dict[str, Any]:
    segments: list[dict[str, Any]] = []
    transcripts = data.get("transcripts", [])
    for transcript in transcripts:
        for sentence in transcript.get("sentences", []):
            units = sentence.get("words", []) if use_words and sentence.get("words") else [sentence]
            for unit in units:
                text = str(unit.get("text", "")).strip()
                if not text:
                    continue
                segments.append(
                    {
                        "start": round(float(unit["begin_time"]) / 1000.0, 6),
                        "end": round(float(unit["end_time"]) / 1000.0, 6),
                        "text": text,
                    }
                )
    return {"segments": segments}


def convert_transcription(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    write_json(args.out, transcription_to_asr_segments(data, use_words=args.words))
    print(f"asr_segments={args.out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Qwen3 ASR helper for Hajimi corpus building.")
    sub = parser.add_subparsers(dest="command", required=True)

    upload_parser = sub.add_parser("upload", help="Upload a local file to DashScope temporary OSS.")
    upload_parser.add_argument("--file", required=True)
    upload_parser.add_argument("--out", required=True)
    upload_parser.add_argument("--api-key-file", default=None)
    upload_parser.add_argument("--model", default="qwen3-asr-flash-filetrans")
    upload_parser.set_defaults(func=upload)

    sync = sub.add_parser("sync-local", help="Transcribe a local short audio file. No timestamps.")
    sync.add_argument("--audio", required=True)
    sync.add_argument("--out", required=True)
    sync.add_argument("--text-out", default=None)
    sync.add_argument("--api-key-file", default=None)
    sync.add_argument("--region", choices=["beijing", "intl"], default="beijing")
    sync.add_argument("--model", default="qwen3-asr-flash")
    sync.add_argument("--language", default="zh")
    sync.add_argument("--context", default="哈基米 叮咚鸡 胖宝宝 搞核酸 鬼畜 素材")
    sync.add_argument("--enable-itn", action="store_true")
    sync.set_defaults(func=sync_local)

    submit = sub.add_parser("submit-filetrans", help="Submit a public URL to async Qwen3 ASR.")
    submit.add_argument("--file-url", required=True)
    submit.add_argument("--out", required=True)
    submit.add_argument("--api-key-file", default=None)
    submit.add_argument("--region", choices=["beijing", "intl"], default="beijing")
    submit.add_argument("--model", default="qwen3-asr-flash-filetrans")
    submit.add_argument("--language", default="zh")
    submit.add_argument("--context", default="哈基米 叮咚鸡 胖宝宝 搞核酸 鬼畜 素材")
    submit.add_argument("--channel-id", type=int, nargs="+", default=[0])
    submit.add_argument("--enable-itn", action="store_true")
    submit.add_argument("--enable-words", action="store_true")
    submit.set_defaults(func=submit_filetrans)

    poll = sub.add_parser("poll-filetrans", help="Poll async task and optionally download/convert result.")
    poll.add_argument("--task-id", required=True)
    poll.add_argument("--out", required=True)
    poll.add_argument("--transcription-out", default=None)
    poll.add_argument("--asr-out", default=None)
    poll.add_argument("--asr-from-words", action="store_true")
    poll.add_argument("--api-key-file", default=None)
    poll.add_argument("--region", choices=["beijing", "intl"], default="beijing")
    poll.add_argument("--interval-sec", type=float, default=5.0)
    poll.add_argument("--timeout-sec", type=float, default=900.0)
    poll.set_defaults(func=poll_filetrans)

    convert = sub.add_parser("convert", help="Convert downloaded filetrans JSON to tools/asr_segment_bv.py format.")
    convert.add_argument("--input", required=True)
    convert.add_argument("--out", required=True)
    convert.add_argument("--words", action="store_true")
    convert.set_defaults(func=convert_transcription)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
