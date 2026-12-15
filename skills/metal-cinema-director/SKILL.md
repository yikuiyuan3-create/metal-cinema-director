---
name: metal-cinema-director
description: 在 Mac 上制作一镜到底片头、软件界面动效和三维产品发布片，规划分镜，使用 Metal 或 Blender 制作声画，按时间点改片。也适用于检查本地短片的帧率、音轨、黑帧和局部光标卡顿。
---

# Metal Cinema Director

先确定用户要的是制作方案、试光、预演、完整成片、修改旧片还是质检。只评估时不启动长时渲染。按当次要求锁定主体、可证明的动作、时长、画幅、帧率、声音和交付物。缺少规格时，用简短预演验证最难的镜头。要终版时，预演通过后继续做完。要求先看草稿时只交草稿。

把 `SKILL` 指向本文件所在目录，`PY` 指向可用的 Python 3.10+。在项目目录内给每一版使用新路径，保留原件。脚本本地执行。云端计费、外传素材、公开发布须有相应授权。

```sh
PY=python3
CINEMA="$SKILL/scripts/cinema.py"
"$PY" "$CINEMA" doctor
```

## 选择制作方式

- **软件演示或产品发布片**　先读[发布片制作与返工](references/launch.md)。从获准的产品画面和明确的功能出发，设计操作、反馈、结果与落版。UI、三维、声音分层制作。内置 `launch` 生成虚构的 Forma 环形阵列概念片，固定 7.5 秒、1280×720、60 fps。用于验证流程或制作该题材。实拍、其他产品、画幅或时长需要相应素材和工程改造。
- **连续运镜或抽象片头**　按[镜头与制作手册](references/direction.md)选择机位、路径和声音事件。内置 `render` 是《潮汐之门》，默认 6 秒、720p、24 fps。支持 1 至 60 整秒，横屏 720p、1080p、4k，24/25/30/48/50/60 fps，色调 dawn、ice、ember，运动 glide、rush、settle。其他题材在项目副本中建模或改着色器。竖屏重新构图。
- **已有短片或带时间点的反馈**　直接用 `check`。按[验收说明](references/checks.md)核对规格，用 `--notes` 按帧定位意见，用 `--track` 检查已知图标的连续动作。不要用模板替代客户素材。

```sh
# 按任务选用，两个场景分别运行
"$PY" "$CINEMA" launch --out work/forma-01
"$PY" "$CINEMA" render --out work/tide-01 --seconds 6 --fps 24 --size 720p --look dawn --motion glide
"$PY" "$CINEMA" check movie.mp4 --out work/check-01
```

## 验收与交付

检查 `report.json`、`review.png` 和标记区间。默认要求有音轨。允许无音轨用 `--allow-silent`，要求移除音轨用 `--no-audio`。逐帧看切点、遮挡、过曝、闪烁和文字，试听转场、点击、音乐与尾音。退出码 3 表示需要复核，保留原始提示并说明复核依据。局部运动正常只覆盖指定时间与区域。

只改有问题的层，再核对合成片。交付成片、审片图和质检摘要，标明实测规格、素材来源和未核实的画质或听感。区分渲染、合成、自动检查和人工创作耗时。没有试听条件时说明只检查了音频信号。
