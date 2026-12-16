# 产品视频导演 · 1.0

面向中文软件系统、AI 工具、实物与业务流程的 Agent Skill。输入可以是一个想法、文档、截图、录屏、产品源码、可操作的演示系统或实拍素材。可以先做选题、按分镜确认，也可以按要求直接批量制作。无需绑定特定模型。

## 在 Codex 使用

将压缩包解压，保留整个 product-video-director 目录。项目内使用时放到项目根目录下的 .agents/skills/，入口应为 .agents/skills/product-video-director/SKILL.md。个人跨项目使用可放入 ~/.agents/skills/。已有同名目录时先比较版本，保留自己的修改。重新打开项目或新建会话后，在技能列表查找“产品视频导演”。其他支持 Agent Skills 的工具按各自安装方式导入。

## 三种调用示例

**只策划**

> $product-video-director 看这份产品资料，给我 10 个不同业务问题的选题。每个选题给 3 个黄金开头和一处能在系统核实的结果。只输出方案。

**先看分镜**

> $product-video-director 根据这段脱敏录屏，做一条 30 秒的视频号功能演示。先给我首帧、关键操作、结果三处画面建议和逐秒分镜。我确认后再制作。

**批量制作**

> $product-video-director 使用项目里的已授权演示录屏和品牌素材，选 5 个不同场景，每个做 9:16 视频号版、16:9 官网版，共 10 个版本。先做黄金几秒检查，按实际证据直接制作，导出字幕和质检表。缺素材的版本单列，不发布。

## 离线检查

进入本目录，选择一个尚不存在的输出路径。示例为虚构数据，不附媒体，也不会出片。

```sh
python3 -B scripts/test_director.py
python3 -B scripts/director.py plan assets/example.json --out ./example-plan
```

使用自己的素材时参考 [制作与命令](references/production.md)。本包内置方案导出、素材预检与 FFmpeg 基础剪辑。复杂动画、AI 视频、TTS 和真实系统采集需要运行环境提供对应能力。没有附带收费服务、第三方引擎、字体、客户数据或登录凭据。
