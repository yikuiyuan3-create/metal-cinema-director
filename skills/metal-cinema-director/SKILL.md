---
name: metal-cinema-director
description: 在 Mac 上编排一镜到底、程序化三维片头与产品镜头，使用 Apple Metal 渲染原创海上光环场景或定制场景，生成同步立体声、抽帧审片，也可单独检查已有短片的帧率、音轨和黑帧。适用于明确要求制作、预演或验收短片的任务。
---

# Metal Cinema Director

先识别用户要的是创作方案、实际成片、静帧试光，还是已有视频质检。只评估时不启动长时渲染。把下文的 `$SKILL` 替换成这个 SKILL.md 所在目录，工作文件放在当前项目内。使用新的输出目录，保留已有版本。

## 确定交付

- 在开拍前写清主体、画面变化、时长、画幅、帧率和声音。逐项沿用用户规格，只对缺项默认采用 6 秒、720p 横屏、24 fps。预演可降低分辨率，保留指定的时长和画幅。竖屏须适配工程和构图，不直接拉伸横屏。若已明确要终版，在技术检查和审片通过后继续完成。用户要求先看草稿时只交草稿。
- 根据 [镜头与制作手册](references/direction.md) 设计路径和声画事件。海上光环模板可直接运行。换场景需要在项目副本中建模或改着色器。不能用改名、改色的示例冒充用户要求的其他题材。
- 硬表面产品可用 Blender 小样估时。真实厂区、包装或标识应基于用户认可的素材。现成视频直接进入验收。脚本只在本地工作，云端计费、素材上传和公开发布需要另有授权。

## 本地执行

```sh
python3 "$SKILL/scripts/cinema.py" doctor
python3 "$SKILL/scripts/cinema.py" render --out work/preview-01 --seconds 6 --fps 24 --size 720p --look dawn --motion glide
```

检查 `review.png` 的 12 个时间点，并在 `report.json` 标记的位置逐帧复看遮挡、闪烁、过曝、构图及运动。试听穿越前的风压、穿越时的低频与尾音。没有试听条件时说明仅做了信号检查。先改具体问题并留存前一版，再用相同构图与时长渲染目标规格。下面是 4K 示例，帧率按用户交付要求选择。

```sh
python3 "$SKILL/scripts/cinema.py" render --out work/final-01 --seconds 6 --fps 48 --size 4k --look dawn --motion glide
```

支持 1 至 60 整秒、24/25/30/48/50/60 fps、720p/1080p/4k 横屏。色调为 dawn、ice、ember。运动为 glide、rush、settle。预演与终版可指定相同帧率。超出范围时说明需改工程。用 [镜头与制作手册](references/direction.md) 的成本方法评估长片。不要把模板时长扩展当成新分镜。

## 验收与交付

```sh
python3 "$SKILL/scripts/cinema.py" check movie.mp4 --out work/check-01
```

已有短片若有交付标准，再加 `--size 4k --fps 48 --seconds 6` 等对应参数。区分总帧数与每秒帧数。默认要求有音轨。允许无音轨时加 `--allow-silent`，明确要求移除音轨时加 `--no-audio`。若要求保留静音音轨，另查音轨与整段信号。按 [验收说明](references/checks.md) 解读报告。失败时定位具体问题，保留证据。不要把时间戳正常当成无视觉瑕疵。

交付可播放文件、审片图和质检摘要。列出实测规格、未确认的画质或听感、使用的素材来源。区分渲染编码时间、整次作业时间和人工创作时间。
