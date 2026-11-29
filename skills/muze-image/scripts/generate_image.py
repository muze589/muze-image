#!/usr/bin/env python3
"""调用 OpenAI 兼容的图片接口生成或编辑图片，把结果保存为本地文件。只依赖标准库。

生成：generate_image.py --prompt-file prompt.txt --size 1536x1024 --out assets/hero.png
改图：generate_image.py --prompt-file prompt.txt --image a.png --image b.jpg --out out/
配置：generate_image.py --save-config（由用户在自己的终端里运行，按提示输入接口地址和密钥）

配置读取顺序：环境变量 MUZE_IMAGE_BASE_URL / MUZE_IMAGE_API_KEY / MUZE_IMAGE_MODEL，
其次是 ~/.muze-image/config.json 里的 base_url / api_key / model。

退出码：
  0 成功，标准输出每行一个保存好的文件路径
  2 命令用法或本地文件有误，改正命令后再运行
  3 请求被接口拒绝（HTTP 400），不要原样重试，按错误信息改提示词或参数
  4 暂时性失败（网络、超时、限流、上游故障），可以重试一次
  5 没有配置，或密钥无效、额度不足（HTTP 401/403），需要用户处理
"""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

CONFIG_PATH = Path.home() / ".muze-image" / "config.json"
DEFAULT_MODEL = "gpt-image-2"
USER_AGENT = "muze-image-skill/1.0"
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
EXIT_USAGE, EXIT_REJECTED, EXIT_TEMPORARY, EXIT_CONFIG = 2, 3, 4, 5


def fail(code: int, message: str) -> None:
    print(message, file=sys.stderr)
    sys.exit(code)


def normalize_base_url(base_url: str) -> str:
    base_url = base_url.strip().rstrip("/")
    return base_url[:-3] if base_url.endswith("/v1") else base_url


def load_config() -> dict[str, str]:
    saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
    config = {
        "base_url": normalize_base_url(os.environ.get("MUZE_IMAGE_BASE_URL") or saved.get("base_url") or ""),
        "api_key": os.environ.get("MUZE_IMAGE_API_KEY") or saved.get("api_key") or "",
        "model": os.environ.get("MUZE_IMAGE_MODEL") or saved.get("model") or DEFAULT_MODEL,
    }
    if not config["base_url"] or not config["api_key"]:
        fail(EXIT_CONFIG, "还没有配置接口地址和密钥。请用户在自己的终端里运行下面这条命令，按提示输入"
                          f"（不要让用户把密钥发到对话里）：\npython3 \"{Path(__file__).resolve()}\" --save-config")
    return config


def call(config: dict[str, str], path: str, body: bytes | None, content_type: str, timeout: float) -> dict:
    headers = {"Authorization": f"Bearer {config['api_key']}", "User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = content_type
    request = urllib.request.Request(config["base_url"] + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", "replace")
        try:
            error = json.loads(text)["error"]
            text = f"{error.get('message') or text} (code={error.get('code')})"
        except (ValueError, KeyError, TypeError, AttributeError):
            text = text[:500]
        code = EXIT_REJECTED if exc.code == 400 else EXIT_CONFIG if exc.code in (401, 403) else EXIT_TEMPORARY
        fail(code, f"请求失败 HTTP {exc.code}：{text}")
    except (OSError, ValueError) as exc:  # 网络错误、超时、返回的不是 JSON
        fail(EXIT_TEMPORARY, f"请求失败：{exc}")


def save_config() -> None:
    # 密钥只从键盘输入，不走命令行参数和管道：这样它不会经过代用户操作的 AI。
    if not sys.stdin.isatty():
        fail(EXIT_CONFIG, "这条命令要由用户在自己的终端里运行、亲手输入密钥。把完整命令发给用户，不要替他运行。")
    config = {"base_url": normalize_base_url(input("接口地址：")), "api_key": getpass.getpass("密钥（输入时不显示）：").strip()}
    if not config["base_url"] or not config["api_key"]:
        fail(EXIT_USAGE, "接口地址和密钥都要填。")
    # 先测试连接，地址或密钥不对时不保存。
    models = call(config, "/v1/models", None, "", 30).get("data") or []
    names = sorted(str(item.get("id")) for item in models if "image" in str(item.get("id")))
    if names and DEFAULT_MODEL not in names:
        print("这个密钥能用的图片模型：" + "、".join(names))
        config["model"] = input("用哪一个：").strip()
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(CONFIG_PATH, 0o600)
    print(f"连接正常，配置已保存到 {CONFIG_PATH}，模型 {config.get('model', DEFAULT_MODEL)}")


def image_type(data: bytes) -> str | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:2] == b"\xff\xd8":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:4] == b"GIF8":
        return ".gif"
    return None


def multipart(fields: dict[str, str], images: list[Path]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields.items()
    ]
    for index, path in enumerate(images, 1):
        data = path.read_bytes()
        suffix = image_type(data)
        if suffix is None:
            fail(EXIT_USAGE, f"不支持的图片格式：{path}。输入图片支持 PNG、JPG、WebP、GIF，其他格式（如 SVG）先转成 PNG")
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="image[]"; filename="image-{index}{suffix}"\r\n'
            f"Content-Type: {IMAGE_TYPES[suffix]}\r\n\r\n".encode() + data + b"\r\n"
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def free_path(base: Path, suffix: str) -> Path:
    """不覆盖已有文件：重名时依次尝试 -v2、-v3。"""
    path, version = base.with_name(base.name + suffix), 1
    while path.exists():
        version += 1
        path = base.with_name(f"{base.name}-v{version}{suffix}")
    return path


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="生成或编辑图片", epilog=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prompt", nargs="?", help="提示词；较长或含引号、换行时改用 --prompt-file")
    parser.add_argument("--prompt-file", help="从 UTF-8 文本文件读提示词，- 表示从标准输入读")
    parser.add_argument("--image", action="append", default=[], type=Path, help="输入图片路径，可重复；带上就是改图")
    parser.add_argument("--size", help="尺寸，如 1024x1024、1536x1024、1024x1536")
    parser.add_argument("--n", type=int, default=1, choices=range(1, 5), help="同一提示词出几张，1-4")
    parser.add_argument("--model", help="模型名，默认取配置")
    parser.add_argument("--out", type=Path, default=Path("."), help="保存到的文件路径（如 assets/hero.png）或目录")
    parser.add_argument("--timeout", type=float, default=480, help="最长等待秒数，默认 480")
    parser.add_argument("--save-config", action="store_true", help="由用户在终端里输入接口地址和密钥，测试连接后保存")
    args = parser.parse_args()

    if args.save_config:
        save_config()
        return
    if bool(args.prompt) == bool(args.prompt_file):
        fail(EXIT_USAGE, "提示词用第一个参数或 --prompt-file 给出，二选一")
    if args.prompt_file == "-":
        prompt = sys.stdin.buffer.read().decode("utf-8-sig")
    elif args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8-sig")
    else:
        prompt = args.prompt
    if not prompt.strip():
        fail(EXIT_USAGE, "提示词是空的")
    for path in args.image:
        if not path.is_file():
            fail(EXIT_USAGE, f"找不到输入图片：{path}")

    config = load_config()
    fields = {"prompt": prompt.strip(), "model": args.model or config["model"], "n": args.n,
              "response_format": "b64_json"}
    if args.size:
        fields["size"] = args.size
    if args.image:
        body, content_type = multipart({key: str(value) for key, value in fields.items()}, args.image)
        result = call(config, "/v1/images/edits", body, content_type, args.timeout)
    else:
        result = call(config, "/v1/images/generations", json.dumps(fields).encode(), "application/json", args.timeout)
    items = result.get("data") or []
    if not items:
        fail(EXIT_TEMPORARY, f"接口没有返回图片：{json.dumps(result, ensure_ascii=False)[:500]}")

    to_file = args.out.suffix.lower() in (*IMAGE_TYPES, ".jpeg")
    directory = args.out.parent if to_file else args.out
    directory.mkdir(parents=True, exist_ok=True)
    stem = args.out.stem if to_file else f"image-{time.strftime('%Y%m%d-%H%M%S')}"
    for index, item in enumerate(items, 1):
        if item.get("b64_json"):
            data = base64.b64decode(item["b64_json"])
        else:
            request = urllib.request.Request(item["url"], headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
        name = stem if len(items) == 1 else f"{stem}-{index}"
        path = free_path(directory / name, image_type(data) or ".png")
        path.write_bytes(data)
        print(path.resolve())
        if image_type(data) == ".png":
            width, height = struct.unpack(">II", data[16:24])
            alpha = "，带透明通道" if data[25] in (4, 6) else "，不带透明通道"
            print(f"  实际尺寸 {width}x{height}{alpha}", file=sys.stderr)
    print("用户对结果有反馈时，按 SKILL.md 的“积累经验”更新笔记。", file=sys.stderr)


if __name__ == "__main__":
    main()
