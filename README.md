# Metal Cinema Director

用 Codex 在 Mac 上制作一镜到底短片。从 720p 预演到 4K 输出，内置场景、立体声合成、审片图和技术检查全部在本机运行。

[下载 Skill 安装包](https://github.com/yikuiyuan3-create/metal-cinema-director/releases/download/v1.0.0/metal-cinema-director.zip) · [阅读技能入口](skills/metal-cinema-director/SKILL.md) · [镜头设计](skills/metal-cinema-director/references/direction.md) · [验收标准](skills/metal-cinema-director/references/checks.md)

![内置场景《潮汐之门》预演实帧。镜头沿海面穿过发光圆环，远处是日出和带环行星。](docs/tide-gates.jpg)

**内置场景《潮汐之门》** 由 Metal 实时计算每一帧的行星、山脊、水面反射和光环。相机与声音共用一条时间线，先听到风声，再听到穿越时的低频。示例不需要外部模型、图片、配乐、云端账号或视频生成 API。

## 安装到 Codex

从上方下载独立 ZIP，检查文件后，将其中的 `metal-cinema-director` 文件夹放入 `~/.codex/skills/`。若设置了 `CODEX_HOME`，使用其下的 `skills/` 目录。保留已有同名技能，先比较版本。重新打开 Codex 后可用这句话试跑。

> 用 $metal-cinema-director 做一段 6 秒的海上光环片头。冰蓝色，中段加速，先出 720p 预演和审片图，列出需要我看的时间点。

使用源码时只需复制 `skills/metal-cinema-director`。也可以跳过安装，在仓库根目录直接执行下列命令。

## 运行一次预演

准备 Python 3.10 或更新版本、带 libx264 和 AAC 编码器的 FFmpeg 及 ffprobe。渲染使用支持 Metal 的 Mac、Apple 命令行开发工具和 macOS SDK，推荐使用本机 APFS 磁盘。Python 脚本只使用标准库。Blender 仅在可选试光时需要。

```sh
CINEMA=skills/metal-cinema-director/scripts/cinema.py
python3 "$CINEMA" doctor
python3 "$CINEMA" render --out work/draft --seconds 6 --fps 24 --size 720p --look ice --motion rush
```

`doctor` 检查工具是否可用，实际的 GPU 编译与渲染由预演验证。每次指定一个新的输出目录，旧文件会保留。

| 文件 | 用途 |
| --- | --- |
| `movie.mp4` | H.264 画面与 48 kHz AAC 双声道 |
| `review.png` | 从首帧到尾帧的 12 个审片位置 |
| `report.json` | 帧率、显示时间戳、响度、真峰值、异常区间、耗时和 SHA-256 |

看完预演，按相同场景与镜头参数输出 4K。也可以对已有的本地文件单独验收。

```sh
python3 "$CINEMA" render --out work/master --seconds 6 --fps 48 --size 4k --look ice --motion rush
python3 "$CINEMA" check work/master/movie.mp4 --out work/recheck --fps 48 --seconds 6 --size 4k
```

| 设置 | 可选值 |
| --- | --- |
| 时长 | 1 至 60 整秒。现有短片检查最长 600 秒 |
| 分辨率 | 720p、1080p、4k，均为 16∶9 横屏 |
| 每秒帧数 | 24、25、30、48、50、60 |
| 色调 | `dawn` 晨光、`ice` 冰蓝、`ember` 暮色 |
| 运镜 | `glide` 平滑推进、`rush` 中段加速、`settle` 逐渐减速 |
| 检查音轨 | 默认要求有音轨。`--allow-silent` 允许缺失，`--no-audio` 要求没有音轨 |

检查结果分为技术通过、规格不符、执行失败和待复核，退出码依次为 0、1、2 和 3。黑场、静止和静音是人工复看的提示。检查脚本不会上传影片。

## 适用范围

- 版本 1.0 内置一个可调节的程序化场景。更换成真实工厂、建筑或产品，需要补充对应的场景代码、模型或授权素材。拉长时长会减慢同一路径的飞行速度。
- 通过 [制作手册](skills/metal-cinema-director/references/direction.md) 可修改场景和动作音效，也可以在 Blender 的独立空白会话中测量 Cycles 单帧耗时。两套工具可分别使用。
- 使用内置晨光场景在 Apple Silicon 上完成过 60 秒、3840×2160、48 fps 的本地测试。共解码 2880 帧，自动检查通过。该记录只适用于这个示例，复杂场景需另做测试。
- 创作思路参考了 [Miller 对连续镜头与渲染选型的讨论](https://x.com/TuyetloanP81840/status/2132445408731521029)。仓库提供独立实现，不包含原文视频、图表、提示词包或云端脚本。

## 运行测试

```sh
python3 -B -m unittest discover -s tests -v
# 在支持 Metal 的 Mac 上，同时运行真实渲染测试
TEST_METAL=1 python3 -B -m unittest discover -s tests -v
```

测试使用临时合成素材，覆盖帧率、时长、音轨、冻结、黑帧、损坏输入、保留已有输出和运动曲线等情况。
