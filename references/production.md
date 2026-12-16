# 制作路径与命令

## 选择流程

1. 只做选题或脚本时直接交付。批次或需要字幕时，从 assets/example.json 复制结构到新项目。示例纯属虚构。按真实资料重写并保留来源，禁止拿示例当客户实测。
2. 用户要求高品质动效时，在可用项目中按镜头实际制作。HyperFrames 适合 HTML 场景、大量变量和同时间点对比。先核对当前版本的本地命令与文档，用独立场景承载每个动作，明确变量和时间，检查布局、对比度和实际采样数。使用批量渲染前转换为该引擎所需的变量行，核对失败清单。不要把本工具 JSON 直接传成引擎参数。
3. 已有 React 组件或复杂数据动画可用 Remotion。按输入数据计算尺寸、时长和帧数，按帧驱动动画，核算转场重叠。复核对应版本的公司许可。未获授权不得使用收费、账户绑定、遥测或外传服务处理内部资料。
4. 若已有经核实的实拍、图片、录屏和外部混音，仅需基础拼接，可用随附脚本。它按镜头定点取景、等比留边、直切、烧录字幕，使用单条外部混音或静音。没有自动运镜、旁白生成、音乐制作和画面识别。高阶动效、生成场景和复杂声音设计由可用工具按分镜执行，禁止将基础剪辑说成定制成片。

## 使用方法

以 Skill 目录为当前目录，或把脚本与示例路径改为实际绝对路径。每次指定新的项目输出文件夹。项目文件及素材留在项目中，避免改动 Skill 原件。

```sh
python3 scripts/director.py plan assets/example.json --out /path/to/project/plan-01
python3 scripts/director.py check /path/to/project/jobs.json --out /path/to/project/check-01
python3 scripts/director.py render /path/to/project/jobs.json --out /path/to/project/cuts-01
```

- 需要 Python 3.9 或更高版本。plan 只用标准库，无联网、无媒体生成。按版本导出 shots.csv、captions.srt、review.md，根目录有 manifest.json。检查点按该秒之前的最后一帧抽取预计画面。计划不代表已验证。
- check 使用 ffprobe 读取本地素材，检查时长、裁切范围、媒体轨与外部混音长度。render 会再次检查，另需 FFmpeg 的 libx264、ass、AAC 及可用中文字体。默认字体 Noto Sans CJK SC，检查实际字体回退。输出 preview.mp4 是待审粗剪。
- 默认丢弃输入原声。需要原声、配音、音乐或音效时先按最终剪辑时间线另做全长混音，并在 soundtrack 指定文件。片尾超出画面的混音会被截短，不足则报错。不能为了通过检查擅自改成静音。
- plan 中 draft 表示仍有阻断项，planned 表示结构就绪。check 的 checked 表示通过工具预检。render 的 needs_review 表示产物仍需审片。blocked、error 导致非零退出，其他有效版本继续。修复后用新目录运行。不要覆盖已有目录。
- 仅读取自己确认可信的本地项目。输入媒体应是普通本地独立文件，禁止播放列表、外部引用或网络媒体。所有媒体路径在 JSON 所在项目内。只把授权的脱敏素材写入本地清单。

## 数据约定

参照 assets/example.json。文件为 UTF-8 JSON。字段秒数为数字，按 30 fps 四舍五入到帧。总时长允许 1 帧误差。

| 对象 | 字段与含义 |
|---|---|
| 根对象 | demo_only 缺省视为示例。完成独立项目、核实来源后正式项目设 false。assets 为素材字典，topics 为选题数组 |
| 每条素材 | file 项目相对路径，description 来源、版本和可证明内容，cleared 确认脱敏和可用权后为 true。kind 可为 capture 实拍或录屏、screen 截图、photo 照片、scene 情境、illustration 示意 |
| 每条选题 | id、title、goal、audience、decision、object、evidence、next_step、seconds、marketing、verified、hooks、shots、versions。evidence 记录事实、素材编号与时间码。证据核实后 verified 才为 true |
| 开头 | hooks 数组每项为 visual、line、asset。营销 3–5 项，非营销 1–5 项。选中后会替换首镜画面说明和字幕。不同输入、取景和起始秒要另配版本，不会自动改动源视频 |
| 镜头 | role 为 scene、before、action、result、explain 或 cta。asset 对应素材键，in 为源起点秒数，静态图用 0。duration 为持续秒数。visual、direction 写画面和导演备注，voice 为旁白文案，caption 为单段字幕。每个镜头最多一条字幕，需要多条时切分镜头。显式断行。备注不会自动生成动效 |
| 版本 | 全局唯一 id、platform、ratio、hook（从 1 起算）、soundtrack（silent 或全长音轨路径）、framing。可另设 shots、seconds 覆写公共分镜和时长。ID 使用 ASCII 字母数字开头，可加短横线、下划线 |
| 取景 | 9:16、16:9、3:4、1:1。framing 为逐镜数组，每项为 fit 等比完整显示或 [左,上,宽,高] 的源像素偶数数组。取景按素材坐标单独测量。镜头要保留真实对象与单位。竖屏勿照抄示例坐标 |
| 文件 | 视频 mp4 / mov / webm / mkv / m4v，静态 png / jpg / jpeg / webp，混音 wav / aac / m4a / mp3 / flac / ogg。图片可承载已验证状态，动作镜头要求真实动态素材。请勿把动图当静态图 |

脚本只识别规范化后完全相同的岗位、决策和证据组合。改写同义句、真假判断、字幕遮挡与品牌合规由导演复核。示例假定 1920×1080 源片，只有计划文件，没有素材。
