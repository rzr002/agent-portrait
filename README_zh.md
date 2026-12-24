<div align="center">

# ✒️ Agent Portrait Atelier

### **你和 AI 聊过的几千条历史记录，比 100 道心理问卷更懂真实的你。**
### *拒绝“写代码 = 全员 INTJ”的廉价模板，打造全离线、手绘工坊级前端、双层反证校验、可选拉康精神分析的多端 Agent 个人画像 Skill。*

[![在线交互演示](https://img.shields.io/badge/🎨_在线交互演示-立即体验手绘工坊-B23A2A?style=for-the-badge)](https://rzr002.github.io/agent-portrait/)
[![CI](https://img.shields.io/github/actions/workflow/status/rzr002/agent-portrait/ci.yml?style=for-the-badge&label=测试与审计)](https://github.com/rzr002/agent-portrait/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-2E5A88?style=for-the-badge)](LICENSE)
[![100% 本地离线](https://img.shields.io/badge/100%25_本地离线-零外网_%C2%B7_零上传-2F6B4F?style=for-the-badge)](#三层隐私与密钥脱敏)

[English](README.md) · **简体中文** · [打开在线交互 Demo →](https://rzr002.github.io/agent-portrait/)

<br/>

<a href="https://rzr002.github.io/agent-portrait/">
  <img src="docs/previews/hero-blueprint.jpg" alt="Agent Portrait Atelier — 蓝晒图纸主题" width="100%" />
</a>

*「蓝晒图纸（Cyanotype Blueprint）」主题实拍：达芬奇风格 **HEXACO × 24H 昼夜星盘**、实时可拖动的 **工笔 ↔ 狂草** 笔触滑杆、4 种手绘排线切换与中心博罗米结。*

</div>

---

## 🎨 杰作级手绘交互前端一览（单文件纯离线 HTML）

本地内嵌三大 MIT 开源手绘引擎 [**Rough.js**](https://roughjs.com/)、[**Rough Notation**](https://roughnotation.com/) 与 [**Perfect Freehand**](https://github.com/steveruizok/perfect-freehand)，**0 条外部 CDN 链接**，直接双击本地 HTML 即可完整体验：

| 宣纸活页档案（`宣纸`） | 暗房碳笔手稿（`碳笔`） |
| :---: | :---: |
| <img src="docs/previews/hero-archival.jpg" alt="宣纸主题" width="100%" /> | <img src="docs/previews/hero-charcoal.jpg" alt="碳笔主题" width="100%" /> |
| **HEXACO-6 手绘雷达 + 原始/收缩叠层 + Big Five 标尺** | **拉康三界博罗米结（支持「✂ 剪断一环」与「∞ 织入圣状」演示）** |
| <img src="docs/previews/psychometrics-hexaco.jpg" alt="HEXACO 与 Big Five 面板" width="100%" /> | <img src="docs/previews/lacan-borromean.jpg" alt="拉康博罗米结" width="100%" /> |

> 💡 **3 秒免安装直接把玩**：点开 [**在线交互 Demo（100% 合成虚拟档案）**](https://rzr002.github.io/agent-portrait/)，立刻体验：
> - 右上角切换 **宣纸 / 碳笔 / 蓝晒 / 古籍** 四套纸张媒介主题；
> - 拖动星盘下的 **工笔 ↔ 狂草** 滑杆，或切换 **斜纹 / 交叉 / 锯齿 / 点彩** 4 种手绘排线；
> - 打开 **批注画笔** 直接在报告空白处压感手写圈画，并导出为 `.svg`；
> - 切到 `iv. 拉康精神分析` 点击 **✂ 剪断一环演示**（一环断、三环散）与 **∞ 织入第四环·圣状**，旋转第十七研讨班四话语轮盘！

---

## 🧠 为什么现有「读聊天测 MBTI」工具大多不靠谱？

我们在开源前深度拆解了社区主流工具，集中攻克了四大顽疾：

1. **编程语料偏置 → “全员 INTJ / INTP”**
   - 写代码时大家天然理性、短促、结构化，普通 Prompt 极易把**工作语域**误判成**真实人格**。
   - **本 Skill 解法**：将每条发言自动归入 **7 大语域并差异化赋权**（元反思 `1.5×`、生活规划 `1.4×`、协作博弈 `1.3×`、创意审美 `1.2×`、深度调研 `1.1×`、架构排障 `0.7×`、纯编码指令 `0.3×`）；当非编程信号稀疏时，强制触发**中性收缩**（HEXACO 锁在 `[2.2, 3.8]`，MBTI 锁在 `[38, 62]`），绝不瞎猜。
2. **大模型谄媚彩虹屁 & 编造原话**
   - 直接把聊天记录丢给 LLM，模型会习惯性用巴纳姆话术夸你“独立清醒战略家”，甚至捏造没说过的话。
   - **本 Skill 解法**：强制拆分为「确定性提取 `corpus_extract.json` → 证据池策展 `evidence_pool.json` → 综合画像 `profile_analysis.json`」三层，并由硬核校验脚本 [`scripts/validate_profile.py`](scripts/validate_profile.py) **机械把关**：逐字原话溯源、每维必含反证、荣格功能栈一致性校验，不达标直接 exit 1 禁止渲染。
3. **多端割裂 & 子 Agent / 定时任务噪声污染**
   - 你的对话分散在 Claude Code、Codex、Antigravity 与 Orca 里，且日志夹杂大量 `AGENTS.md`、子 Agent、`codex exec` 无头脚本、Cron 定时首轮和记忆整理系统消息。
   - **本 Skill 解法**：[`scripts/collect_history.py`](scripts/collect_history.py) 一次性打通 **Claude Code + Codex + Antigravity + Orca Desktop + ChatGPT/Claude.ai 导出**，自动剔除系统噪声与分叉重复，只留纯粹的人类真实发言。
4. **本地日志密钥与隐私裸奔**
   - 编程 Agent 日志里往往裸存 API Key、JWT、内网域名、邮箱和用户名路径。
   - **本 Skill 解法**：**3 层隐私脱敏 + 一键隐私分享模式**（详见下文），全链路纯 Python 标准库本地运行，绝不上传任何数据。

---

## ⚖️ 与现有主流开源项目对比

| 核心能力 | **Agent Portrait** | VibePortrait | KnowMe | collab-audit | gsd-profile-user | Claude `/insights` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Claude Code + Codex + Antigravity + Orca** | ✅ 四端 + 导出 | Claude + Codex | 导出 + 飞书 | Claude + Codex | 仅 Claude | 仅 Claude |
| **HEXACO-6 + Big Five + MBTI + 荣格校验** | ✅ 双框架全覆盖 | 仅 MBTI | 仅 MBTI（正则） | 多框架 | 仅 8 维协作 | 仅摩擦统计 |
| **防编程偏置语域加权 + 强制中性收缩** | ✅ 机械强制 | ❌ | ❌ | 部分 | 部分 | N/A |
| **逐字原话溯源 + 强制反证机械校验器** | ✅ `validate_profile.py` | ❌ | 正则摘录 | Prompt 软约束 | Prompt 软约束 | ❌ |
| **可选拉康精神分析（三界 / $S_1$ / 大他者 / 四话语）** | ✅ 含拓扑交互 | ❌ | ❌ | ❌ | ❌ | ❌ |
| **手绘工坊离线前端（Rough.js + 画笔 + 4 主题）** | ✅ 杰作级交互 | 普通 HTML | Markdown | Markdown | Markdown | 普通 HTML |
| **3 层密钥脱敏 + 一键隐私分享模式** | ✅ 全链路审计 | 基础 | 本地正则 | 基础 | 2 层 | 本地只读 |

---

## ⚡ 30 秒快速安装

### 方式一：通用 Skills CLI（一键适配 Claude Code / Codex / Cursor / Antigravity / OpenClaw）

```bash
npx skills add rzr002/agent-portrait
```

### 方式二：Claude Code 插件市场

```text
/plugin marketplace add rzr002/agent-portrait
/plugin install agent-portrait@agent-portrait
```

### 方式三：手动克隆软链（零外部依赖，仅需 Python 3.9+）

```bash
git clone https://github.com/rzr002/agent-portrait.git ~/.agents/skills/agent-portrait

# 按需链接到你使用的 Agent 目录：
ln -s ~/.agents/skills/agent-portrait ~/.claude/skills/agent-portrait
ln -s ~/.agents/skills/agent-portrait ~/.codex/skills/agent-portrait
ln -s ~/.agents/skills/agent-portrait ~/.gemini/config/skills/agent-portrait
```

### 在对话框里直接触发

安装完成后，直接跟你的 Agent 说：
- `「根据我的多端对话历史，给我生成一份带拉康精神分析视角的个人手绘画像」`
- `「测测我的 HEXACO、大五和 MBTI，要求反谄媚给反证，不要拉康模块」`

---

## 🪞 特色模块：拉康精神分析视角（可选 / 严格非临床）

开启拉康透镜后，Skill 将严格依据雅克·拉康《文集》及研讨班（II / VII / XI / XVII / XX / XXIII）的概念装置，对你的人机对话文本进行深层话语与移情结构阅读：

1. **三界拓扑（博罗米结 R–S–I）与圣状 (*Sinthome*)**：量化象征界、想象界与实在界的语篇显著度，并提炼你在冲突中独创的第四环“系结动作”。
2. **主能指链 ($S_1 \to S_2$) 与切分 (*Scansion*)**：提取反复出现的核心主能指、它所调动的知识/工作链条与所缝合的隐秘匮乏。
3. **大他者 ($A \to \not{A}$) 与人机移情**：剖析你如何对待“被预设知晓的 AI”，以及大他者露馅瞬间的反应结构。
4. **对象 $a$ (*Objet petit a*) 与享乐经济 (*Jouissance*)**：辨析驱动你不断开启新对话的“欲望之因”与过剩驱力循环。
5. **第十七研讨班四话语迁移**：描绘你在主人、大学、歇斯底里（探索质询引擎）与分析家四种话语间的切换轨迹。
6. **强制反证与开放追问**：必须附带 ≥3 条**非精神分析的理性工程反证解读**与 ≥3 个留给你的开放式自省问题，且校验器**机械封禁任何临床病理学诊断标签**。

---

## 🔒 三层隐私与密钥脱敏

- **100% 本地离线**：全链路纯 Python 标准库 + 本地内嵌 MIT 开源前端，**零外网请求、零远程 API、零数据上传**。
- **Layer 0 文件隔离**：采集阶段硬性排除 `.env*`、`auth.json`、`*oauth*`、`*.pem`、`*.key`、`credentials*`、`Cookies`。
- **Layer 1 进模型前强制脱敏**：在 LLM 看到任何文本之前，自动清洗各类 API Key、JWT、Bearer/Basic 凭证、URL Query Token（含 `orca://pair?code=...`）、`KEY=VALUE` 密钥、高熵随机串、邮箱、手机号、IP、内网主机名与本机用户名路径。
- **Layer 2 & 3 渲染前审计 + 隐私分享模式**：`validate_profile.py` 递归复检全量产物；网页右上角内置一键 **🔒 隐私分享模式**，一键打码所有原话引用、项目名与时间戳（且屏蔽隐藏文本搜索），放心截图分享朋友圈/X/小红书。

---

## 🧪 本地 2 秒试跑（内置 100% 合成演示数据）

```bash
python3 scripts/validate_profile.py \
  --corpus examples/demo/corpus_extract.json \
  --evidence examples/demo/evidence_pool.json \
  --profile examples/demo/profile_analysis.json \
  --telemetry examples/demo/telemetry.json

python3 scripts/render_portrait.py \
  --telemetry examples/demo/telemetry.json \
  --evidence examples/demo/evidence_pool.json \
  --profile examples/demo/profile_analysis.json \
  --output-dir ./demo-out

open ./demo-out/portrait.html
```

## 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。欢迎 Star、Fork 与提交新 Agent 历史适配器 PR！
