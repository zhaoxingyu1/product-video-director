# 产品视频导演 · Product Video Director

用真实操作讲清产品解决了什么问题。适合中文 SaaS、ERP、CRM、AI 工具、业务流程和实体产品演示。

**[快速开始](#快速开始) · [安装到 Codex](#安装到-codex) · [批量制作](#批量制作) · [常见问题](#常见问题) · [维护指南](#维护指南)**

| 想完成的事 | 从哪里开始 | 能拿到什么 |
|---|---|---|
| 只有产品介绍，先找选题 | [需求模板](assets/brief.md) 与 [导演入口](SKILL.md) | 目标客户、开头备选、分镜和待补证据 |
| 已有截图或录屏，想先审方案 | [示例任务](assets/example.json) 与 `plan` | 逐镜清单、SRT 字幕、开头检查表 |
| 已有可用素材，想批量剪辑 | [制作指南](references/production.md) 与 `check`、`render` | 按版本输出的 MP4 粗剪和状态清单 |
| 想调整风格、排查失败或升级 | [维护指南](#维护指南) | 规则所在文件、验证步骤、更新方法 |

> **能力范围**　Skill 指导 AI 理解产品、构思开头、安排镜头和复核。随附 Python 工具负责读取已编排的 JSON、导出方案、预检本地媒体和基础剪辑。自动录屏、生成配音、高级动画与 AI 场景需要运行环境提供相应工具。本仓库不含客户素材、账号凭据或付费服务。

## 快速开始

用 Python 3.9+ 和 Git 即可试跑。以下命令在 macOS / Linux 终端执行。Windows 可把 `python3` 换成 `py -3`。若已下载并解压，直接在含 `SKILL.md` 的目录执行最后两行。

```sh
git clone https://github.com/zhaoxingyu1/product-video-director.git
cd product-video-director
python3 -B scripts/test_director.py
python3 -B scripts/director.py plan assets/example.json --out ./example-plan
```

示例用一笔虚构库存订单演示 **1 个选题 × 2 个画幅 = 2 个版本**。没有附带录屏，运行时不联网、不生成视频。预期结果为 11 项测试通过，两个版本均显示 `draft`。先打开 `review.md` 检查开头和证据，再看逐镜清单。

```text
example-plan/
├── manifest.json           全批次状态、提醒和阻断原因
├── stock-mobile/           9:16 视频号版
│   ├── review.md           黄金几秒与逐镜审核
│   ├── shots.csv           时间、取景、动作、字幕、旁白
│   └── captions.srt        字幕时间轴
└── stock-web/              16:9 官网版，同样三份文件
```

每次运行都使用新输出目录。再次试跑可将 `--out` 改为 `./example-plan-02`。

## 安装到 Codex

选择一种安装范围。当前项目使用时，在**业务项目根目录**运行以下命令。已克隆的仓库也可以直接复制到相同位置，保留目录内全部文件。

```sh
git clone https://github.com/zhaoxingyu1/product-video-director.git .agents/skills/product-video-director
```

个人跨项目使用时，改用下面的路径。

```sh
git clone https://github.com/zhaoxingyu1/product-video-director.git ~/.agents/skills/product-video-director
```

已有同名目录时请先检查本地改动。新建会话后在技能列表中查找“产品视频导演”，或直接输入 `$product-video-director`。手动解压时确保入口为 `product-video-director/SKILL.md`，不要多套一层目录。

### 三种调用方式

**只做选题**

> $product-video-director 根据产品说明，分别从销售、仓管和管理者的视角选题。每个选题给 3 个黄金开头、一个可验证结果和需要补拍的画面。只交方案。

**先看分镜**

> $product-video-director 用这段脱敏录屏设计一条 30 秒视频号演示。先给我首帧、关键操作、结果三处画面建议和逐镜分镜，等我确认再制作。

**批量出片**

> $product-video-director 用已获授权的录屏和品牌素材选择 5 个独立场景。每个做 9:16 视频号版和 16:9 官网版，共 10 个版本。按实际证据制作，导出字幕和审核表。缺素材的版本单列，不发布。

### 开头怎么审

| 时间点 | 静音播放时要看懂什么 | 假设的库存演示 |
|---|---|---|
| 1 秒 | 眼前是什么业务对象 | 同一笔订单，要发 20 件 |
| 3 秒 | 为什么值得继续看 | 可用只有 10 件 |
| 5 秒 | 去哪里查原因 | 打开该商品的占用明细 |
| 8 秒 | 产品能提供什么依据 | 账面 100 件，其中 90 件已锁定 |

这些是创作检查点。教程和长流程可以先给真实中间结果。最终用同一商品、订单或文件核对变化。完整方法见 [选题与黄金开头](references/story.md)。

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

1. 参考 [示例 JSON](assets/example.json) 新建 `jobs.json`。素材路径相对于该 JSON。按真实素材重写选题、时长、源起点和取景坐标。
2. 不同客户决策用不同选题。画幅、渠道、语言或开头变化放在该选题的 `versions`。版本 ID 全批次唯一。营销片准备 3–5 个开头，`hook` 从 1 起算。
3. 核对素材授权与脱敏、产品证据和实际动作。仅在真实项目中按核实结果填写 `demo_only`、`cleared` 和 `verified`。示例坐标基于假设的 1920×1080 素材，不能直接套用。
4. 先导出计划、再预检、最后按交付范围渲染。逐个查看输出目录中的 `manifest.json`。每次命令都需指定新目录。

```sh
python3 -B scripts/director.py plan ../video-project/jobs.json --out ../video-project/plan-01
python3 -B scripts/director.py check ../video-project/jobs.json --out ../video-project/check-01
python3 -B scripts/director.py render ../video-project/jobs.json --out ../video-project/cuts-01
```

| 命令 | 环境要求 | 成功或待处理状态 |
|---|---|---|
| `plan` | Python 标准库 | `planned` 方案就绪，`draft` 有待核实项 |
| `check` | 另需 ffprobe | `checked` 通过素材技术预检 |
| `render` | 另需 FFmpeg，支持 libx264、ass 和需要时的 AAC 编码，安装可用中文字体 | `needs_review` 已生成 `preview.mp4`，仍需审片 |

**声音提醒**　基础剪辑器只使用 `soundtrack` 指定的外部完整混音，或按 `silent` 输出静音。不会保留每段视频的原声。要保留解说或现场声，请先按最终时间线混音。每条粗剪按 30 fps 输出，直切、定点裁切或等比留边、烧录字幕。详细字段和格式见 [制作与命令](references/production.md)。

## 常见问题

| 现象 | 处理方式 |
|---|---|
| Skill 没出现 | 检查目录层级、`SKILL.md` 文件名、安装范围和会话是否已刷新 |
| 示例始终是 `draft` | 示例仅供学习。正式项目需要真实素材、公开权限和已核实的证据 |
| 出现 `blocked` 或 `error` | 查看清单中的 `blockers` 或 `message`。程序会继续处理其他有效版本，结束时返回非零状态。修复后只重跑受影响条目 |
| 提示输出路径已存在 | 换一个新的 `--out` 目录，避免覆盖上一版 |
| 画面越界、被裁掉或字太小 | 对照源分辨率逐镜检查 `framing`，使用偶数像素坐标。先用 `fit` 定位，再单独设计竖屏取景 |
| 字幕显示方框、遮挡关键数据 | 检查字体与 FFmpeg 的 ass 滤镜。脚本默认 Noto Sans CJK SC，缩到手机宽度复核 |
| 音轨缺失或长度不足 | 检查 `soundtrack` 与混音长度。只写 `voice` 旁白文案不会自动生成语音 |

## 维护指南

| 修改目标 | 建议先读 |
|---|---|
| 触发条件、默认交付方式、总流程 | [SKILL.md](SKILL.md) · [展示配置](agents/openai.yaml) |
| 业务取证、授权和隐私 | [evidence.md](references/evidence.md) |
| 选题、黄金开头、平台叙事 | [story.md](references/story.md) |
| 运镜、动效、中文排版、声音与转场 | [craft.md](references/craft.md) |
| JSON 字段、渲染依赖、命令行行为 | [production.md](references/production.md) · [director.py](scripts/director.py) |
| 审片、版本去重和数据复盘 | [quality.md](references/quality.md) · [运营记录](assets/metrics.csv) |
| 新增或修复自动化逻辑 | [测试](scripts/test_director.py) · [示例任务](assets/example.json) |

**更新已有 Git 安装**　在对应的 Skill 目录中先检查本地改动。工作区干净时可直接快进更新。若存在本地定制或分支分叉，先保留更改并比较差异。

```sh
git status --short
git pull --ff-only
python3 -B scripts/test_director.py
```

**提交前检查**

- [ ] 改动字段或命令时同步修改示例、制作指南和回归测试。
- [ ] 在新目录试跑示例，确认双画幅输出、字幕时间和阻断原因。
- [ ] 修改渲染逻辑后使用获授权的测试素材单独验证横竖屏、静音和混音。自动化测试使用模拟媒体信息，不能覆盖真实编码质量。
- [ ] 复核 `git diff --cached`，避免提交客户录屏、密钥、真实订单、运营数据和生成目录。
- [ ] 记录重要变化、兼容性影响和迁移方法。

## 版本记录

**v1.0**　首版提供中文导演工作流、黄金开头、证据核对、多画幅批次、字幕和审核表导出、本地素材预检、FFmpeg 基础剪辑及离线测试。
