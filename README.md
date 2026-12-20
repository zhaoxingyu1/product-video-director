# 产品视频导演 · Product Video Director 3.6

只给产品链接或素材，就可以由导演挑选购买理由、决定片长、设计音乐落点和完成二次精剪。陌生客户先看懂产品用途，再看清变化和证据。默认使用有授权的音乐、动作音和极简文字，允许纯视觉开场。旁白和逐句字幕默认关闭。适用于企业软件、AI 工具、实体产品与多渠道批量生产。

**[快速开始](#快速开始) · [安装到 AI 代理](#安装到-ai-代理) · [初见导演手册](references/launch.md) · [批量制作](#批量制作) · [维护指南](#维护指南)**

| 你对导演说 | 模式 | 优先呈现 |
|---|---|---|
| 给新客户介绍一下这个系统 | launch 默认 | 有记忆点的产品变化与可信依据 |
| 只展示这次更新最吸引人的功能 | spotlight | 一次亮相与兑现 |
| 演示这一笔订单如何处理 | demo | 同一个对象的操作与结果 |
| 展示销售到仓库如何协作 | solution | 跨岗位的交接和判断 |
| 一步步教会新同事 | tutorial | 条件、步骤、复现和自查 |

Skill 指导 AI 选卖点、设计画面和声音、组织制作与审片。Python 工具能导出导演方案、预检素材和生成基础粗剪。复杂动效、音乐、配音和精剪要在具体项目里制作。仓库没有账号、客户录屏、付费服务或预装渲染引擎。

## 如何选卖点

先确定谁在看、什么会让他想试，再选一个产品本身能证明的瞬间。创作工具可以直接展示成品如何修改，实物可以靠一个连续动作说清用途，复杂系统可以让人看懂一个决定。保留黄金几秒、音乐与精剪，按每个产品重新决定表达方式。

- [卖点选择与验证](references/value.md) 介绍选题、取舍、真实性边界和可选的指标检查。
- [跨品类批次](assets/launch-value.json) 包含两个无数字卖点和一个有数字的比较。三条都是虚构的单点草案，展示字段用法。无需套用它们的片长或节奏。
- [逐项检查观看时间](references/pace.md#逐项检查观看时间) 按动作、阅读、理解等任务核算最长连续窗口，提示缺少的帧数。
- 保持旧项目兼容。已有任务可直接运行，逐条添加选题或版本级 `value` 和 `pace.reading`。数字比较为 `value.comparison` 子项，其他类型无需填写。

## 怎样决定片长

客户初见默认由导演定长。先判断观众会不会把软件误认成服务，再安排真实画面、音乐和视觉高潮。交付前在草稿上做一次删减试验，复查小屏、静音和有声版。明确指定片长、约数或上限时保留约束。具体标准见[定长、卡点与精剪](references/pace.md)。

| 经常遇到的问题 | 导演的处理 |
|---|---|
| 一分钟太慢 | 每镜写出新增信息，留下最短且完整的因果链。批次逐条计算 |
| 画面漂亮，看不出卖什么 | 前 3 秒检查品类，前 5 秒检查价值，前 8 秒检查对应证据能否稳定读完 |
| 有音乐却没卡点 | 分别记录动作落稳帧和声音起点，按帧计算偏差，回听最终混音 |
| 已经展示结果，观众没看清 | 检查关键字段同时可读的连续区间，换画幅后重新标注 |
| 同一件事来回说 | 先试删，保留新增的依据、真实操作、必要披露和有意呼应 |

这些观察点用来发现问题。只有真实客户反馈能支持理解度和购买意愿的判断。

## 快速开始

Python 3.9+ 即可离线试跑测试和计划。在 macOS 或 Linux 执行以下命令。Windows 可将 `python3` 替换为 `py -3`。已解压用户进入含 `SKILL.md` 的目录，从测试命令开始。

```sh
git clone https://github.com/zhaoxingyu1/product-video-director.git
cd product-video-director
python3 -B -m unittest discover -s scripts
python3 -B scripts/director.py plan assets/launch-value.json --out ./example-plan-value
python3 -B scripts/director.py plan assets/launch-auto.json --out ./example-plan-auto
python3 -B scripts/pace.py assets/observed.json
python3 -B scripts/director.py plan assets/launch.json --out ./example-plan
python3 -B scripts/director.py plan assets/example.json --out ./example-plan-demo
```

先打开 `example-plan-value/type-phone/review.md` 看购买理由与观看时间，再看 `review-room/review.md` 的指标与单位复核。

[自主定长示例](assets/launch-auto.json) 演示自动精简。打开 `example-plan-auto/pack-meeting/review.md` 可看到初排 30 秒、精剪 26 秒、预计第 6 秒满足证据阅读窗口，以及声画落点。这里的 26 秒只适用于该例。[观测样例](assets/observed.json) 刻意设有 8 帧偏差，用于验证提醒。

[固定片长初见示例](assets/launch.json) 为一款虚构排班产品设计 16 秒双版本计划。[业务演示示例](assets/example.json) 延续 v1 的库存订单。这两份固定时长任务各输出两个 `draft`。所有计划示例均不含媒体，计划命令不联网、不生成视频。下次运行请更换输出目录。

```text
example-plan/
├── manifest.json              批次状态、模式、提醒、阻断原因
├── launch-meeting/            16:9 售前会，音乐与音效，无旁白
│   ├── review.md              黄金几秒、取舍、误解风险与商业审片
│   ├── direction.json         自定义制作所需的导演决定与帧时间线
│   └── shots.csv              逐镜取景、声音事件、短句与字幕
└── launch-mobile/             9:16 无声版，单独取景
```

先读 `review.md`。确认想留下的印象与核心动作相配，再核对证据。初见示例不输出空字幕文件。业务演示示例另有 `captions.srt`。广告短句由创意制作工程排版，基础剪辑器只烧录明确的字幕。

## 安装到 AI 代理

根据你使用的工具选择项目级或个人全局安装目录。已克隆的仓库也可直接复制到相同位置，保留目录内全部文件，确保入口为 `product-video-director/SKILL.md`（不要多套一层目录）。

| 工具 | 项目级（业务项目根目录） | 个人全局 |
|---|---|---|
| **Codex / Antigravity** | `.agents/skills/product-video-director` | Codex: `~/.agents/skills/product-video-director`<br>Antigravity: `~/.gemini/config/skills/product-video-director` |
| **Claude Code** | `.claude/skills/product-video-director` | `~/.claude/skills/product-video-director` |

以项目级安装为例：

```sh
git clone https://github.com/zhaoxingyu1/product-video-director.git .agents/skills/product-video-director
```

已有同名目录时请先检查本地改动。新建会话后即可在技能列表中启用“产品视频导演”，或在 Codex 中直接输入 `$product-video-director`。

### 调用示例

**由导演定长**

> $product-video-director 根据这个产品链接为新客户做一条展示片。你掌握时长，先让观众看出这是做什么的，默认无旁白。请完成制作和精剪。

**客户初见**

> $product-video-director 根据这个系统的产品资料，给第一次见面的客户做一条 40 秒发布片，用于会议投屏。只留下一个值得记住的产品变化，先给我创意和分镜。

**单点亮相**

> $product-video-director 用这次上线的新功能做一条手机短片。开头不要加字，音乐和动作配合，保留实际结果。

**批量生产**

> $product-video-director 按授权素材为三个产品分别选取独立创意，每个做会议版和手机无声版。缺证据的单列，不发布。

**操作教学**

> $product-video-director 根据录屏一步步教新同事查库存。保留完整操作、中文讲解和字幕。

### 审核初见片

首帧和第 1 秒找视觉中心，前 3 秒辨认产品或业务用途，前 5 秒看出客户价值，前 8 秒检查真实依据能否读完。时点是创意检查提示。遮住宣传字，静音观看，判断能否复述最打动人的产品变化。操作类另见 [业务演示与教学](references/story.md)。

## 批量制作

把每个客户的项目放在仓库外独立目录。下例使用与仓库并列的 `video-project`，命令从 Skill 仓库根目录执行。

```text
video-project/
├── jobs.json
└── media/
    ├── order.mp4
    ├── stock.mp4
    └── mix.wav             需要声音时提供已对齐的完整混音
```

1. 参考 [跨品类 JSON](assets/launch-value.json)、[自主定长 JSON](assets/launch-auto.json)、[固定时长 JSON](assets/launch.json) 或 [操作演示 JSON](assets/example.json) 新建 `jobs.json`。素材路径相对于该 JSON。按真实素材重写选题、时长、源起点和取景坐标。
2. 不同购买理由或业务决策用不同选题。画幅、渠道、语言或开头变化放在该选题的 `versions`。版本 ID 全批次唯一。发布片优先构思三个不同视觉开头，已定创意可只留一个，`hook` 从 1 起算。
3. 核对素材授权与脱敏、产品证据和实际动作。仅在真实项目中按核实结果填写 `demo_only`、`cleared` 和 `verified`。示例坐标基于假设的 1920×1080 素材，不能直接套用。
4. 先导出计划、再预检、最后按交付范围渲染。逐个查看输出目录中的 `manifest.json`。每次命令都需指定新目录；修复单个版本后可用 `--only <version_id>` 只重跑受影响条目。

```sh
python3 -B scripts/director.py plan ../video-project/jobs.json --out ../video-project/plan-01
python3 -B scripts/director.py check ../video-project/jobs.json --out ../video-project/check-01
python3 -B scripts/director.py render ../video-project/jobs.json --out ../video-project/cuts-01
# 仅重跑受影响版本（可重复指定 --only）
python3 -B scripts/director.py render ../video-project/jobs.json --out ../video-project/cuts-02 --only launch-mobile
```

| 命令 | 环境要求 | 成功或待处理状态 |
|---|---|---|
| `plan` | Python 标准库 | `planned` 方案就绪，`draft` 有待核实项 |
| `check` | 另需 ffprobe | `checked` 通过素材技术预检 |
| `render` | 另需 FFmpeg，支持 libx264，有字幕时需要 ass 与中文字体，有声音时需要 AAC | `needs_review` 已生成 `preview.mp4`，仍需审片 |

**声音与画面提醒**　基础剪辑器只使用 `soundtrack` 指定的外部完整混音，或按 `silent` 输出静音。不会保留每段视频的原声。要保留解说或现场声，请先按最终时间线混音。每条粗剪按 30 fps 输出，直切、定点裁切或等比留边、烧录字幕。默认留边底色 `#111111`、默认字幕字体 `Noto Sans CJK SC`，均可在选题或版本通过 `pad_color` 与 `subtitle_font` 定制。详细字段和格式见 [制作与命令](references/production.md)。

### 升级说明

- **从 3.5 升级**：完全向后兼容。新增 `--only` 按版本重跑、`pad_color` / `subtitle_font` 定制、`ffprobe` `"N/A"` 时长与 `tags.rotate` 兼容，以及更严格的 `pace` / `value` 校验。`review.md` 现区分 `[阻断]` 与 `[提醒]` 并在精剪后标注原镜号。
- **从 3.0 升级**：完整更新目录，保留旧选题、时间线和素材，无需批量改写 JSON。需要记录购买理由的 `launch` / `spotlight` 可按 [跨品类样例](assets/launch-value.json) 增加 `value`、`value.comparison` 和 `pace.reading`。
- **从 2.0 升级**：一并更新入口、`references`、`assets` 和 `scripts`（`director.py` 依赖同目录 `pace.py` 与 `value.py`）。新发布片可设 `"seconds":"auto"` 并在重复镜标记 `optional_repeat`（受保护镜设 `protect`）。
- **从 1.0 升级**：沿用原 Skill 名和目录。含 `decision`、无 `desired_recall` 且无 `mode` 的旧任务自动按 `demo` 读取。新项目建议显式填写 `mode`。

## 常见问题

| 现象 | 处理方式 |
|---|---|
| 为什么开场没有字 | 初见片允许零文字。内部 `visual` 不上屏。广告短句 `copy` 交给制作工程，逐句字幕需显式开启 `subtitles` 并填 `caption` |
| 如何只要音乐和音效 | 保持 `voiceover` 与 `subtitles` 关闭，`soundtrack` 填完整音乐音效混音文件，音轨内容另行听检 |
| Skill 没出现 | 检查目录层级、`SKILL.md` 文件名、安装范围和会话是否已刷新 |
| 示例始终是 `draft` | 示例仅供学习。正式项目需要真实素材、公开权限和已核实的证据 |
| 出现 `blocked` 或 `error` | 查看终端摘要或清单中的 `blockers` / `message`。程序会继续处理其他有效版本，结束时返回非零状态。修复后用 `--only` 只重跑受影响条目 |
| 提示输出路径已存在 | 换一个新的 `--out` 目录，避免覆盖上一版 |
| 画面越界、被裁掉或字太小 | 对照源分辨率逐镜检查 `framing`，使用偶数像素坐标。先用 `fit` 定位，再单独设计竖屏取景 |
| 字幕显示方框、遮挡关键数据 | 检查字体（可通过 `subtitle_font` 指定）与 FFmpeg 的 `ass` 滤镜。脚本默认 `Noto Sans CJK SC`，缩到手机宽度复核 |
| 音轨缺失或长度不足 | 检查 `soundtrack` 与混音长度。只写 `voice` 旁白文案不会自动生成语音 |

## 维护指南

| 修改目标 | 建议先读 |
|---|---|
| 触发条件、默认交付方式、总流程 | [SKILL.md](SKILL.md) · [展示配置](agents/openai.yaml) |
| 时长、精剪、可读窗口、音乐卡点 | [精剪指南](references/pace.md) · [检查器](scripts/pace.py) · [测试](scripts/test_pace.py) |
| 客户动机、卖点、证据、比较 | [选择手册](references/value.md) · [检查器](scripts/value.py) · [回归测试](scripts/test_value.py) |
| 发布片的创意、留白与商业审片 | [初见手册](references/launch.md) · [初见示例](assets/launch.json) |
| 业务取证、授权和隐私 | [evidence.md](references/evidence.md) |
| 选题、黄金开头、平台叙事 | [story.md](references/story.md) |
| 运镜、动效、中文排版、声音与转场 | [craft.md](references/craft.md) · [配音脚本](scripts/voiceover.py) · [配音测试](scripts/test_voiceover.py) |
| JSON 字段、渲染依赖、命令行行为 | [production.md](references/production.md) · [director.py](scripts/director.py) |
| 审片、版本去重和数据复盘 | [quality.md](references/quality.md) · [运营记录](assets/metrics.csv) |
| 新增或修复自动化逻辑 | [测试](scripts/test_director.py) · [示例任务](assets/example.json) |

**更新已有 Git 安装**　在对应的 Skill 目录中先检查本地改动。工作区干净时可直接快进更新。若存在本地定制或分支分叉，先保留更改并比较差异。

```sh
git status --short
git pull --ff-only
python3 -B -m unittest discover -s scripts
```

**提交前检查**

- [ ] 改动字段或命令时同步修改示例、制作指南和回归测试。
- [ ] 在新目录试跑示例，确认双画幅输出、字幕时间和阻断原因。
- [ ] 修改渲染逻辑后使用获授权的测试素材单独验证横竖屏、静音和混音。自动化测试使用模拟媒体信息，不能覆盖真实编码质量。
- [ ] 复核 `git diff --cached`，避免提交客户录屏、密钥、真实订单、运营数据和生成目录。
- [ ] 记录重要变化、兼容性影响和迁移方法。

## 版本记录

**v3.6**　重构 `SKILL.md` 为代理友好的结构化导演手册（补齐模式路由、按需阅读表与红线护栏）；修复 `hold_s` 浮点进位、`ffprobe` `"N/A"` 时长与 `tags.rotate` 旋转检测、`pace.silent` 冲突静默覆盖、`readable` 孤立镜号与重复文字告警；新增 `--only` 单版本重跑、`pad_color` / `subtitle_font` 定制、免费中英混读神经网络配音脚本 `scripts/voiceover.py`（支持晓晓女声/云健男声等预设）、无 FFmpeg 环境下的 1080p HTML5 动效预演与一键导出 `.webm` 工作流，以及只读采集与先测时长再定镜的配音规范。

**v3.5**　新增跨品类选题和四种审片视角。支持将购买理由绑定到证明镜头，检查可选比较数据和逐项连续观看时间。旧版任务无需迁移。

**v3.0**　客户初见自主定长，品类与价值分开检查。增加有条件的重复镜头精简、声画帧偏差、证据可读交集、文字合计覆盖率、切点前后复核和离线观测示例。原有教学和固定时长批次保持兼容。

**v2.0**　初次展示默认发布片。加入艺术指导、黄金几秒检查、音乐与音效规划、纯视觉开场、误解检查、按画面去重、导演方案导出和新旧两套示例。原有功能演示任务继续兼容。

**v1.0**　首版提供中文导演工作流、黄金开头、证据核对、多画幅批次、字幕和审核表导出、本地素材预检、FFmpeg 基础剪辑及离线测试。
