# 制作路径与命令

## 选择流程

1. 只做选题或脚本时直接交付。批次或需要字幕时，从 [跨品类示例](../assets/launch-value.json)、[自主定长示例](../assets/launch-auto.json)、[初见示例](../assets/launch.json) 或 [业务演示示例](../assets/example.json) 复制结构到新项目。示例纯属虚构。按真实资料重写并保留来源，禁止拿示例当客户实测。
2. 用户要求高品质动效时，在可用项目中按镜头实际制作。HyperFrames 适合 HTML 场景、大量变量和同时间点对比。先核对当前版本的本地命令与文档，用独立场景承载每个动作，明确变量和时间，检查布局、对比度和实际采样数。使用批量渲染前转换为该引擎所需的变量行，核对失败清单。不要把本工具 JSON 直接传成引擎参数。
3. 已有 React 组件或复杂数据动画可用 Remotion。按输入数据计算尺寸、时长和帧数，按帧驱动动画，核算转场重叠。复核对应版本的公司许可。未获授权不得使用收费、账户绑定、遥测或外传服务处理内部资料。
4. 若已有经核实的实拍、图片、录屏和外部混音，仅需基础拼接，可用随附脚本。它按镜头定点取景、等比留边、直切、烧录字幕，使用单条外部混音或静音。没有自动运镜、旁白生成、音乐制作和画面识别。高阶动效、生成场景和复杂声音设计由可用工具按分镜执行，禁止将基础剪辑说成定制成片。
5. **无 FFmpeg / 无本地渲染引擎时的动效预演路径**：当本机缺少 FFmpeg、Remotion 或 HyperFrames 时，可构建单文件自包含的 **1920×1080 60fps HTML5 Canvas 动效预演页（`preview.html`）**——用 Base64 内嵌 Web Audio 配音音轨（规避 `file://` 本地 CORS 限制，双击即可离线播）、配合自动闪避音效与大字字幕，通过 `canvas.captureStream(60)` + `AudioContext` + `MediaRecorder` 一键导出 1080p `.webm` 视频，并支持一键切换“内部品牌版 / 对外脱敏版”。交付时须明确标注为“动效预演版（含示意算例）”，不可冒充实录成片。
6. **神经网络中文配音工具（`scripts/voiceover.py`）**：需要自然、不卡顿的中文/中英混读旁白时，可将分段口播写为 JSON 数组（每项含 `id`、`text`，可选 `rate`、`pitch`），运行 `python3 -B scripts/voiceover.py lines.json --out ./audio --voice xiaoxiao`（支持 `xiaoxiao`、`xiaoyi`、`yunjian`、`yunxi`、`yunyang` 预设）。该脚本需联网访问公开 Gradio 语音服务，生成后须实测每段时长并反推各镜长度。

## 选用检查项

发布片和单点亮相可以按选题或版本提供 [value](value.md#计划字段)，记录购买理由和对应的原始镜号。仅在需要成对数字时填写 comparison（不需要时可省略或设 `null`）。填写 [pace.reading](pace.md#逐项检查观看时间) 可按最终画幅逐项检查稳定观看时间。版本提供的对象整体替换选题对象（版本设 `null` 可跳过继承）。旧项目均可省略。两组数据只影响审片记录、提醒及相应阻断，不会自动添加文字、改写原片或改变混音。

## 使用方法

以 Skill 目录为当前目录，或把脚本与示例路径改为实际绝对路径。每次指定新的项目输出文件夹。项目文件及素材留在项目中，避免改动 Skill 原件。

```sh
python3 -B scripts/director.py plan assets/launch.json --out /path/to/project/plan-01
python3 -B scripts/director.py check /path/to/project/jobs.json --out /path/to/project/check-01
python3 -B scripts/director.py render /path/to/project/jobs.json --out /path/to/project/cuts-01
# 修复单个或多个版本后，仅重跑受影响版本（--only 可重复）
python3 -B scripts/director.py check /path/to/project/jobs.json --out /path/to/project/check-02 --only launch-mobile
```

- 需要 Python 3.9 或更高版本。plan 只用标准库，无联网、无媒体生成。按版本导出 shots.csv、direction.json、review.md 及适用的 captions.srt，根目录有 manifest.json。检查点保留该秒之前的最后一帧与当帧所在的镜头号，片尾当帧为空。计划不代表已验证。
- check 使用 ffprobe 读取本地素材，检查时长、裁切范围、旋转标记（`side_data_list` 与 `tags.rotate`）、媒体轨与外部混音长度。render 会再次检查，另需 FFmpeg 的 libx264。混音版要有 AAC，有字幕时要有 ass 及可用中文字体。默认字体 `Noto Sans CJK SC`、默认留边底色 `#111111`，均可在选题或版本通过 `subtitle_font`、`pad_color` 覆盖。检查实际字体回退。输出 preview.mp4 是待审粗剪。
- 默认丢弃输入原声。需要原声、配音、音乐或音效时先按最终剪辑时间线另做全长混音，并在 soundtrack 指定文件。普通项目片尾超长的混音会截短，不足则报错。自动删镜后混音须与精剪长度相符，再听检所有落点。不能为了通过检查擅自改成静音。
- plan 中 draft 表示仍有阻断项，planned 表示结构就绪。check 的 checked 表示通过工具预检。render 的 needs_review 表示产物仍需审片。blocked、error 导致非零退出，其他有效版本继续。修复后用新目录（可配合 `--only`）运行，不要覆盖已有目录。
- 仅读取自己确认可信的本地项目。输入媒体应是普通本地独立文件，禁止播放列表、外部引用或网络媒体。所有媒体路径在 JSON 所在项目内。只把授权的脱敏素材写入本地清单。

## 数据约定

参照 assets/launch-value.json、assets/launch-auto.json、assets/launch.json 和 assets/example.json。文件为 UTF-8 JSON。字段秒数为数字，按 30 fps 四舍五入到帧。指定总时长允许 1 帧误差。launch 与 spotlight 的 seconds 可填 `"auto"`，按各镜实际帧数累计并执行明确授权的精简。字段、限制和复测命令见[定长、卡点与精剪](pace.md)。

| 对象 | 字段与含义 |
|---|---|
| 根对象 | `demo_only` 缺省视为示例。完成独立项目、核实来源后正式项目设 `false`。`assets` 为素材字典，`topics` 为选题数组。不要在根对象写 `mode` |
| 每条素材 | `file` 项目相对路径，`description` 来源、版本和可证明内容，`cleared` 确认脱敏和可用权后为 `true`。`kind` 可为 `capture` 实拍或录屏、`screen` 截图、`photo` 照片、`scene` 情境、`illustration` 示意。可选 `supports` 声明该素材可证明的主张代号（供 `pace` 和 `value` 核对） |
| 每条选题 | `id`、`mode`、`title`、`goal`、`audience`、`object`、`evidence`、`seconds`、`marketing`（布尔值）、`verified`、`hooks`、`shots`、`versions`。可选 `pace`、`value`、`pad_color`（6 位十六进制颜色，默认 `#111111`）、`subtitle_font`（默认 `Noto Sans CJK SC`）。模式专用字段见下文。`evidence` 记录事实、素材编号与时间码。证据核实后 `verified` 才为 `true` |
| 开头 | `hooks` 每项含 `visual`，建议填 `asset`。`line` 取决于模式。选中的 `visual` 替换首镜说明。不同素材、取景和起始秒要另配版本，不会自动改动源视频 |
| 镜头 | `role` 为 `scene`、`before`、`action`、`result`、`explain` 或 `cta`，发布片另可用 `reveal`、`proof`、`brand`。`asset` 对应素材键，`in` 为源起点秒数（静态图用 0），`duration` 为持续秒数。`visual`、`direction` 写画面和导演备注，`voice` 为旁白文案，`caption` 为单段字幕（每镜最多一条，需多条时切分镜头并显式断行）。发布片另可用 `copy`（广告短句）、`cue`（声音事件）、`idea`（本镜新增信息）、`optional_repeat`（布尔，允许 auto 下删除的重复镜）、`protect`（布尔，禁止自动删镜）。备注不会自动生成动效 |
| 版本 | 全局唯一 `id`、`platform`、`ratio`、`hook`（从 1 起算）、`soundtrack`（`silent` 或全长音轨路径）、`framing`。可另设 `shots`、`seconds`、`opening_copy`、`pace`、`value`、`voiceover`、`subtitles`、`music`、`sound_design`、`pad_color`、`subtitle_font` 覆写选题设置。ID 使用 ASCII 字母数字开头，可加短横线、下划线。不要在版本对象写 `mode` |
| 取景 | `9:16`、`16:9`、`3:4`、`1:1`。`framing` 为逐镜数组，每项为 `fit` 等比完整显示或 `[左,上,宽,高]` 的源像素偶数数组。取景按素材坐标单独测量。镜头要保留真实对象与单位。竖屏勿照抄示例坐标 |
| 文件 | 视频 `mp4` / `mov` / `webm` / `mkv` / `m4v`，静态 `png` / `jpg` / `jpeg` / `webp`，混音 `wav` / `aac` / `m4a` / `mp3` / `flac` / `ogg`。图片可承载已验证状态，动作镜头要求真实动态素材。请勿把动图当静态图 |

## 模式与迁移

新项目在 topic 上设 `mode`。允许 `launch`、`spotlight`、`demo`、`solution`、`tutorial`。未知模式或误写在根对象/版本上均报错。缺省时，保留 `decision` 且没有 `desired_recall` 的旧任务使用 `demo`，其余使用 `launch`。

### launch 与 spotlight

- 用 `desired_recall` 写希望客户记住的特点，`visual_change` 写能看见的变化，`art_direction` 写构图与视觉语言，`sound_plan` 写节奏与声音。四项均为非空内部说明，不会上屏。无需 `decision` 或 `next_step`。
- `creative_mode` 可选 `hybrid`（默认，混合）、`motion`（动态设计）、`product`（真实产品主导）。`must_keep`、`must_not_imply`、`omit` 为字符串数组，记录必须保留、不能暗示和省略的内容。
- `hooks` 允许 1–5 个。营销片不足三个只提示。规范化后相同的 `visual` 判重复，修改 `line` 不会产生新创意。相同开场测试文案时新建版本并设 `opening_copy`。短句优先级为版本 `opening_copy`、候选 `line`、首镜 `copy`。`null` 或空串清空短句。首镜素材冲突会报错。
- 每镜的 `copy` 是广告短句，`cue` 是声音事件。都可省略。`copy` 不进入 SRT，也不会被基础剪辑器烧录。保留必要披露时应直接使用含标识的原始画面，或在定制工程中单独制作并审查。
- `voiceover`、`subtitles`、`music`、`sound_design` 为布尔值，版本优先于选题。前两项默认关闭。需要逐句字幕时显式开启 `subtitles` 并填写 `caption`。需要解说时开启 `voiceover` 并提供完整混音，可用 `voice` 记录脚本。开关与非空台词或字幕冲突会报错；已开启但所有镜头均无对应内容时会发出提醒。
- 外部音轨默认规划音乐和音效。只有音乐时设 `sound_design` 为 `false`。纯旁白时设 `voiceover` 为 `true`，`music` 与 `sound_design` 为 `false`。若 `soundtrack` 为 `silent`，默认三项全关，并清除本版声音事件。继承到显式开启的声音项时请在无声版本覆写为 `false`。若同时填写 `pace.silent`，须与 `soundtrack` 一致。开关仅约束制作计划，无法从已混合的音轨中分离人声或验证其内容。
- `reveal` 用于揭晓，`brand` 用于品牌落点，`proof` 或 `result` 至少一镜用于可核实的真实产品依据。验证素材的方式与业务结果相同。演示交互的 `action` 仍需真实动态素材。
- 脚本提示证据太迟、字幕或广告短句（或其合计）覆盖超过半片、四镜及以上全部/近似等长、全静态素材和跨选题重复的首镜／核心变化／末镜。提醒帮助审片，不代表真实受众评价。

### demo、solution 与 tutorial

填写 `decision` 与 `next_step`，保留 `result` 镜头。候选开头需要非空 `line`，选中后会替换首镜字幕。`marketing` 为 `true` 时要求 3–5 个候选，否则 1–5 个。`tutorial` 的 `marketing` 默认 `false`，其他模式默认 `true`。沿用 v1 的 `voice`、`caption` 与 `soundtrack` 处理方式。

## 交给独立制作工程

每版 `direction.json` 的 `fps` 为 30。`rows` 中 `start` 是起帧、`end` 为不含在内的终帧，`source` 是素材起点秒数，`crop` 是源像素取景，`pad_color` 与 `subtitle_font` 记录版本视觉基础设定。`file` 和 `audio` 基于输入任务 JSON 所在目录解析。`brief` 记录发布片的最终创意与声音决定。逐项读取版本比例、声音开关、`copy`、`caption` 和 `cue`，原样保留 `must_keep` 与 `must_not_imply` 的限制。在修改裁切、节奏或版式后重新核对黄金几秒。不要把方向文件直接传给第三方引擎。

先检查 `manifest.json` 的状态和证据。`direction.json` 即使在 `draft` 时也会导出，不能据此认定素材已获授权或完成预检。素材许可、语义近似、误导、配乐内容和视觉品质仍须复核。仓库内所有计划示例均假设 1920×1080 源片，不附媒体。
