# Metal Cinema Director

在 Mac 上用 Codex 制作和检查短片。v2 保留 Metal 连续镜头，加入一条从界面操作到三维产品展示的制作流程。可以复用已渲染的三维画面、查找光标卡顿、按意见时间点导出标注图。两套示例都在本地完成，无需视频生成 API 或云端订阅。

[下载 v2.0.0 安装包](https://github.com/yikuiyuan3-create/metal-cinema-director/releases/download/v2.0.0/metal-cinema-director-v2.0.0.zip) · [校验文件](https://github.com/yikuiyuan3-create/metal-cinema-director/releases/download/v2.0.0/metal-cinema-director-v2.0.0.zip.sha256) · [Skill 入口](skills/metal-cinema-director/SKILL.md) · [历次发布](https://github.com/yikuiyuan3-create/metal-cinema-director/releases)

## 两个可运行的场景

![Forma 概念片实帧，界面操作、蓝色三维阵列、标题落版](docs/forma.jpg)

**Forma · 从一片到一环**　虚构的编辑器把一片叶片排成圆环。Python 绘制界面，Blender 用 Cycles 和 Metal 渲染 120 张透明三维帧，再按 60 fps 合成 7.5 秒的 720p 短片，配原创双声道音乐和点击声。可改标题及叶片数量。改标题时可复用三维序列。[制作与返工手册](skills/metal-cinema-director/references/launch.md)

![潮汐之门。镜头在海上穿过发光圆环，远处是日出和带环行星](docs/tide-gates.jpg)

**潮汐之门**　Metal 逐帧计算天空、水面、反射和光环。相机路径和穿越音效使用同一条时间线。可选 720p、1080p 或 4K，1 至 60 整秒，24、25、30、48、50 或 60 fps。内置三种色调和三种运动曲线。[镜头与制作手册](skills/metal-cinema-director/references/direction.md)

两个模板均为横屏。其他产品、实拍厂区或竖屏交付需更换素材并调整工程。真实产品演示只展示已核实的功能。可选的 HyperFrames 界面需要在项目中单独适配。

## 安装到 Codex

将安装包和同名的 `.sha256` 放在同一个目录，执行下面的命令。先检查解压内容，再将其中的 `metal-cinema-director` 文件夹放入 `~/.codex/skills/`，或已配置的 `$CODEX_HOME/skills/`。升级前先把有改动的旧版移到技能目录之外备份。从源码安装时只复制仓库中的 `skills/metal-cinema-director`。

```sh
shasum -a 256 -c metal-cinema-director-v2.0.0.zip.sha256
unzip metal-cinema-director-v2.0.0.zip -d cinema-install
```

重新打开 Codex 后可以直接提出需求。

> 用 $metal-cinema-director 做一版 Forma 产品概念片。用 52 片叶片，检查光标是否卡顿，交付样片与带时间点的审片图。

> 用 $metal-cinema-director 检查这段录屏。保留原件，定位第 2 秒到第 3 秒之间的光标停顿，标明哪些是检测结果、哪些需要我复看。

## 在仓库里运行

| 模式 | 依赖 |
| --- | --- |
| `check` 基础检查、`--notes` 时间点审片 | Python 3.10+、FFmpeg、ffprobe |
| `render` 海上片头 | 基础环境加上支持 Metal 的 Mac、Apple 命令行开发工具、macOS SDK、libx264 和 AAC 编码器 |
| `check --track` 图标跟踪 | 基础环境加上 NumPy、Pillow |
| `launch` 发布片 | 基础环境、NumPy、Pillow、macOS 系统字体 Hiragino Sans GB 和 Arial、支持 Cycles Metal 的 Blender、libx264 和 AAC 编码器 |

```sh
SKILL="$PWD/skills/metal-cinema-director"
CINEMA="$SKILL/scripts/cinema.py"
PY=python3
"$PY" "$CINEMA" doctor
"$PY" "$CINEMA" render --out work/tide --seconds 6 --fps 24 --size 720p --look ice --motion rush
```

已有 NumPy 和 Pillow 时使用对应的 Python 环境。需要新环境时，在仓库根目录执行以下命令。

```sh
python3 -m venv .venv
PY=.venv/bin/python
"$PY" -m pip install -r "$SKILL/scripts/requirements-launch.txt"
"$PY" "$CINEMA" doctor
```

看到 `launch_tools` 为真后运行首版。每次输出到新目录。首版会启动独立的 Blender 工厂会话。先检查 `movie.mp4`、`review.png` 和 `report.json`，再按需运行后两条命令。

```sh
"$PY" "$CINEMA" launch --out work/forma-01
"$PY" "$CINEMA" check work/forma-01/movie.mp4 --out work/notes-01 \
  --fps 60 --seconds 7.5 --size 720p --track forma --notes work/forma-01/cues.json
"$PY" "$CINEMA" launch --out work/forma-02 --title "让叶片转起来" --reuse work/forma-01
```

`--blades` 接受 24 至 64，默认 52。调整数量后省略 `--reuse`，让三维模型随之更新。复用时请保留旧目录中的 `plates/` 和 `plates.json`。哈希不符或缺失的单帧会在新目录里补渲。两版的修改互不影响。

## 读懂报告

- 退出码 0 表示所选技术检查通过，1 表示规格不符，2 表示执行未完成，3 表示需要人工复核。大面积静止的界面可能触发整帧告警，包括 Forma 片头。脚本遇到 3 时先查看报告和标记画面。不要在自动化里无条件忽略非零退出码。
- `motion` 单独记录跟踪区域、时间范围、图标坐标、停留和失配。局部检查通过只适用于所测区间。局部停顿也可能是设计动作。用 `--track cursor.png --roi 320 100 480 300 --span 0.5 1.5` 检查自己的高对比图标，坐标需按原片调整。
- `--notes` 读取与成片 SHA-256 对应的意见，生成指定帧和可选的红框。给定 BPM 与节拍起点后可以算出标注与最近理论节拍的偏差。详细格式和限制见[验收说明](skills/metal-cinema-director/references/checks.md)。

## 实测与复现

在 Apple Silicon、Blender 5.2.5 LTS 上实测，Forma 成片为 450 帧、1280×720、60 fps、48 kHz 双声道。修改标题时 120 张三维帧全部复用。破坏其中一张的测试只补渲了损坏的帧。测试中使用两段同为 60 fps 的短片，分别测得一秒内的 24 个和 60 个光标位置。海上片头另完成过 60 秒、3840×2160、48 fps、2880 帧测试。不同工程需单独估时。

```sh
# 基础测试，按环境跳过未启用的渲染与可选依赖测试
"$PY" -B -m unittest discover -s tests -v
# 全量测试，包含实际 Metal 和 Blender 渲染、改标题和损坏帧修复
TEST_METAL=1 TEST_LAUNCH=1 "$PY" -B -m unittest discover -s tests -v
```

## 来源

制作思路参考 [Miller 的连续镜头与渲染选型讨论](https://x.com/tuyetloanp81840/status/2132445408731521029) 和 [Dominik Kundel 的发布片制作复盘](https://x.com/dkundel/status/2131522632688291959)。代码和示例画面为独立实现。仓库未收录原帖视频、外部提示词包、内部组件或客户资料。
