#!/usr/bin/env python3
"""
ACE‑Music‑V1‑Flash YAML包装CLI，subprocess调用 acemusic.generate
放置于ACE‑Music‑V1‑Flash仓库根目录
运行示例：
  python mlx_ace_music_cli.py ./ace_song.yaml
  python mlx_ace_music_cli.py ./ace_song.yaml -M ~/my_model/ACE-Music-V1-Flash-8bit --quiet --whole-song
  DEBUG_FLAG=True 保留ace session目录；DEBUG_FLAG=False生成成功自动清理session
"""
import argparse
import yaml
import re
import shutil
import subprocess
import sys
from pathlib import Path
from pydub import AudioSegment

# ================= 硬编码静态常量（不从yaml/cli传入） =================
SEED = 7
BITS = 8
DEBUG_FLAG = False   # False:生成成功后删除session；True:保留调试日志

DUR_MIN = 10
DUR_MAX = 600
MP3_CBR_BITRATE = "320k"

DEFAULT_MODEL_PATH = "~/mlx/ACE-Music-V1-Flash-8bit"


def sanitize_filename(name: str) -> str:
    """清洗文件名/目录名，替换非法字符为下划线"""
    if not isinstance(name, str):
        name = ""
    bad_chars = r'[\/:*?"<>|]'
    clean = re.sub(bad_chars, "_", name.strip())
    if len(clean) == 0:
        clean = "untitled_ace_gen"
    return clean


def parse_yaml_file(yaml_path: Path):
    """解析输入yaml，提取 title / caption / lyrics / maxduration"""
    title_out = ""
    caption_out = ""
    lyric_out = ""
    maxdur_out = 30
    try:
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        if isinstance(data, dict):
            title_out = data.get("title", "").strip()
            caption_out = data.get("caption", "").strip()
            lyric_out = data.get("lyrics", "").strip()
            raw_dur = data.get("maxduration", 30)
            if isinstance(raw_dur, (int, float)):
                maxdur_out = float(raw_dur)
    except Exception as e:
        print(f"[WARN] YAML parse failed, use defaults. err: {str(e)}", file=sys.stderr)

    maxdur_out = max(DUR_MIN, min(DUR_MAX, maxdur_out))
    print(f"[YAML Parse] maxduration={maxdur_out}, title={repr(title_out)}")
    return title_out, caption_out, lyric_out, maxdur_out


def is_local_filesystem_path(s: str) -> bool:
    """简单判断本地磁盘路径：以 / ~ 开头"""
    return s.startswith("/") or s.startswith("~")


def wav_to_mp3_320k(src_wav: Path, dst_mp3: Path):
    """输出CBR‑320kbps mp3，与wav同目录"""
    seg = AudioSegment.from_wav(str(src_wav))
    seg.export(
        dst_mp3,
        format="mp3",
        bitrate=MP3_CBR_BITRATE
    )
    print(f"[AudioPost] MP3 320k CBR saved → {dst_mp3.resolve()}")


def run_ace_generate(
    model_dir: Path,
    caption: str,
    lyrics: str,
    duration: float,
    seed: int,
    out_base: Path,
    quiet: bool,
    abc: bool,
    score: Path | None,
    whole_song: bool
) -> tuple[int, Path | None]:
    """
    子进程调用 python -m acemusic.generate
    返回 (returncode, session_dir or None)
    """
    out_base.mkdir(exist_ok=True, parents=True)

    cmd = [
        sys.executable, "-m", "acemusic.generate",
        "--models", str(model_dir.expanduser()),
        "--bits", str(BITS),
        "--caption", caption,
        "--lyrics", lyrics,
        "--duration", str(duration),
        "--seed", str(seed),
        "--out", str(out_base)
    ]
    # 追加透传参数
    if quiet:
        cmd.append("--quiet")
    if abc:
        cmd.append("--abc")
    if score is not None:
        cmd.extend(["--score", str(score)])
    if whole_song:
        cmd.append("--whole-song")

    print(f"\n[Subprocess] call acemusic.generate:\n{' '.join(cmd)}\n")

    proc = subprocess.run(
        cmd,
        capture_output=False,
        stdout=sys.stdout,
        stderr=sys.stderr,
        cwd=Path(__file__).parent
    )
    ret_code = proc.returncode
    session_dir = None
    if ret_code == 0:
        session_candidates = [p for p in out_base.glob("*") if p.is_dir()]
        if session_candidates:
            session_dir = max(session_candidates, key=lambda p: p.stat().st_mtime)
            print(f"[ACE Session Dir] {session_dir.resolve()}")
    return ret_code, session_dir


def main():
    parser = argparse.ArgumentParser(description="ACE‑Music‑V1‑Flash yaml wrapper cli")
    parser.add_argument("yaml", type=Path, help="输入yaml配置文件路径")
    parser.add_argument("-M", "--models", default=DEFAULT_MODEL_PATH, help=f"模型目录路径, 默认:{DEFAULT_MODEL_PATH}")
    # 透传原acemusic.generate参数
    parser.add_argument("--quiet", action="store_true", help="仅写日志到文件，终端不输出模型日志")
    parser.add_argument("--abc", action="store_true", help="生成ABC乐谱")
    parser.add_argument("--score", type=Path, default=None, help="ABC乐谱文件路径，用于cover模式")
    parser.add_argument("--whole-song", action="store_true", help="全部token生成完成后一次性渲染，不流式窗口")

    args = parser.parse_args()

    yaml_in: Path = args.yaml
    model_arg: str = args.models

    if not yaml_in.exists():
        raise FileNotFoundError(f"Input yaml not found: {yaml_in.resolve()}")

    model_p = Path(model_arg).expanduser()
    if is_local_filesystem_path(model_arg) and not model_p.exists():
        raise FileNotFoundError(f"Model directory not found: {model_p.resolve()}")

    # 解析yaml
    title_raw, caption, lyrics, maxduration = parse_yaml_file(yaml_in)
    sanitized_title = sanitize_filename(title_raw)

    task_out_root = yaml_in.parent / sanitized_title
    task_out_root.mkdir(exist_ok=True)
    dst_mp3 = yaml_in.parent / f"{sanitized_title}.mp3"
    print(f"\n[Task Output Dir] {task_out_root.resolve()}")

    # 备份元数据
    yaml_copy = task_out_root / f"{sanitized_title}.yaml"
    caption_txt = task_out_root / f"{sanitized_title}_caption.txt"
    lyric_txt = task_out_root / f"{sanitized_title}_lyric.txt"
    with open(yaml_in, "rb") as src, open(yaml_copy, "wb") as dst:
        dst.write(src.read())
    with open(caption_txt, "w", encoding="utf-8") as f:
        f.write(caption)
    with open(lyric_txt, "w", encoding="utf-8") as f:
        f.write(lyrics)
    print(f"[Meta Files] Saved yaml/caption/lyric → {task_out_root.resolve()}")

    # 子进程执行
    ret_code, session_dir = run_ace_generate(
        model_dir=model_p,
        caption=caption,
        lyrics=lyrics,
        duration=maxduration,
        seed=SEED,
        out_base=task_out_root,
        quiet=args.quiet,
        abc=args.abc,
        score=args.score,
        whole_song=args.whole_song
    )

    if ret_code != 0 or session_dir is None:
        raise RuntimeError(f"acemusic.generate failed, returncode={ret_code}")

    src_wav = session_dir / "music.wav"
    dst_wav = task_out_root / f"{sanitized_title}.wav"
    if not src_wav.exists():
        raise FileNotFoundError(f"ACE output wav missing: {src_wav.resolve()}")
    shutil.copy2(src_wav, dst_wav)

    # wav同目录输出320k mp3
    wav_to_mp3_320k(dst_wav, dst_mp3)

    # DEBUG_FLAG控制：只有成功才删除session
    if not args.abc:
        if not DEBUG_FLAG :
            print(f"[Cleanup] removing session dir: {session_dir.resolve()}")
            shutil.rmtree(session_dir)
    else:
        print(f"[Debug‑Keep] keep session dir: {session_dir.resolve()}")

    print("\n==== All task output files ====")
    output_list = [dst_wav, dst_mp3, yaml_copy, caption_txt, lyric_txt]
    for fobj in output_list:
        print(f"  → {fobj.resolve()}")
    if DEBUG_FLAG:
        print(f"\nNote: raw ace session logs located at: {session_dir.resolve()}")


if __name__ == "__main__":
    main()
