# mlx‑ace‑cli 包装工具 (基于 ACE‑Music‑V1‑Flash)
> 本仓库基于开源项目 **ACE‑Music‑V1‑Flash**，增加 `mlx_ace_music_cli.py` YAML驱动包装脚本；可读取YAML配置文件批量生成歌曲，输出 wav + 320kbps CBR mp3，适配Apple Silicon(M系列)本地推理。

## 项目说明
ACE‑Music‑V1‑Flash：本地端到端音乐生成，支持带歌词演唱 / 纯器乐，最高支持10分钟48kHz立体声输出，支持ABC乐谱生成、cover模式。
本项目新增包装CLI工具特性：
1. YAML配置驱动，把caption、lyrics、maxduration统一写在yaml，无需长命令行传参
2. 硬编码固定参数：`SEED=7`、`BITS=8`；不允许yaml/cli修改
3. 透传原生参数：`--quiet` / `--abc` / `--score` / `--whole‑song`
4. 自动备份元信息：原始yaml、caption文本、lyrics文本
5. 输出产物：原始wav + 同目录320kbps‑CBR mp3
6. `DEBUG_FLAG`调试开关：成功生成后自动清理session临时目录，调试模式保留完整session日志

> ⚠️ 本包装脚本**不修改ACE‑Music‑V1‑Flash底层源代码**，通过`subprocess`调用官方`python -m acemusic.generate`入口。

## 环境准备（Apple Silicon / Miniconda）
### 1. 创建conda环境
```bash
conda create -n acemusic python=3.12
conda activate acemusic
```

### 2. 安装acemusic项目依赖
参考官方源码安装流程：
```bash
# 进入仓库根目录
cd ACE‑Music‑V1‑Flash
pip install -e .
```

### 3. 本包装脚本额外依赖
```bash
pip install pyyaml pydub
brew install ffmpeg
```

### 4. 模型权重下载
从 HuggingFace 下载 `ACE‑Music‑V1‑Flash‑8bit` 模型，默认放置路径：`~/mlx/ACE‑Music‑V1‑Flash‑8bit`
> 可通过 `-M / --models` 参数指定其它本地模型目录。

## 文件结构
```
ACE‑Music‑V1‑Flash/
├── acemusic/                  # 官方原始源码包
│   └── generate.py
├── mlx_ace_music_cli.py       # ✨新增YAML包装CLI脚本
└── examples/
    └── demo_song.yaml         # yaml样例文件
```

## YAML配置文件格式示例 `demo_song.yaml`
```yaml
title: summer_harbor_pop
caption: |
  Upbeat indie pop song with bright guitars and a female vocal, lively summer vibe.
lyrics: |
  [verse]
  Sunlight on the harbor, waves are rolling in
  [chorus]
  Sing it loud tonight, let the summer begin
maxduration: 30
```
字段说明：
- `title`：输出文件夹与文件名，不要使用文件系统非法字符
- `caption`：英文音乐描述，不要混入歌词内容
- `lyrics`：带段落标签歌词；纯器乐填写空字符串 `""`
- `maxduration`：生成时长，单位秒，有效范围 `10‑600`

## 使用方法
### 基础调用（使用默认模型路径）
```bash
python mlx_ace_music_cli.py ./examples/demo_song.yaml
```

### 指定模型目录，开启whole‑song模式，生成ABC乐谱
```bash
python mlx_ace_music_cli.py ./examples/demo_song.yaml \
  -M ~/my_model/ACE‑Music‑V1‑Flash‑8bit \
  --abc --whole-song
```

### 参数说明
```
positional arguments:
  yaml                  输入yaml配置文件路径

options:
  -h, --help            show this help message and exit
  -M, --models          本地模型目录路径，默认: ~/mlx/ACE-Music-V1-Flash-8bit
  --quiet               仅写日志到文件，终端减少模型日志输出
  --abc                 开启ABC乐谱生成
  --score PATH          指定ABC乐谱文件，cover模式复用已有乐谱
  --whole-song          全部token生成完成后一次性渲染，关闭流式分块窗口
```

## 输出产物说明
执行完成后，yaml文件同级目录生成 `{sanitized_title}/` 任务输出目录：
- `{title}.wav`：ACE原始48kHz立体声wav音频
- `{title}.mp3`：320kbps CBR mp3成品
- `{title}.yaml`：输入yaml原始备份
- `{title}_caption.txt`：caption文本备份
- `{title}_lyric.txt`：lyrics歌词文本备份

> session临时会话目录：
> - `DEBUG_FLAG = False`（脚本默认）：生成成功自动删除session目录；失败会保留session用于排查报错。
> - `DEBUG_FLAG = True`：无论成功失败，都保留ACE原始session日志目录，适合调试prompt与生成问题。
> 修改脚本头部常量切换调试模式：`DEBUG_FLAG = True`

## 底层官方引用信息
本工具基于开源项目 **ACE‑Music‑V1‑Flash**
- Project Page: https://acemusic.ai/acemusic-v1-flash/
- HuggingFace: https://huggingface.co/ACE‑Music/ACE‑Music‑V1‑Flash
- Github: https://github.com/ACE‑Music/ACE‑Music‑V1‑Flash

> 模型权重使用 [ACE Music v1 Flash Community License Agreement](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE)。
> 源代码仓库使用 Apache‑2.0 License。

## 常见问题
1. **ffmpeg相关报错**：确认执行过 `brew install ffmpeg`；conda环境pydub依赖系统ffmpeg。
2. **模型找不到**：检查模型路径，或使用 `-M` 参数显式传入模型目录。
3. **生成失败**：设置脚本内 `DEBUG_FLAG=True`，保留session目录，查看session内部日志定位报错。
4. Apple Silicon内存不足：使用官方8bit权重，关闭其它大内存占用程序。

## Citation（保留官方引用）
```BibTeX
@misc{acemusic2026flash,
	title={ACE Music v1 Flash: Loop Is All You Need for SOTA Music Generation},
	author={Junmin Gong, Yulin Song, Wenxiao Zhao, Sen Wang, Shengyuan Xu, Jing Guo, Ruibin Yuan, Junyan Jiang},
	howpublished={\url{https://github.com/ACE-Music/ACE-Music-V1-Flash}},
	year={2026},
	note={GitHub repository}
}
```
