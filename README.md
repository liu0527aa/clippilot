# ClipPilot

ClipPilot 是一个 **视频智能剪辑 Agent**：输入长视频（产品讲解、口播、采访），输出可 review 的高光切片、字幕、标题建议和导出包。它不是“视频摘要 Demo”，而是一套围绕 **上传 -> 转写 -> 分段 -> 亮点排序 -> 粗剪 -> 字幕 -> 人工 review -> 导出** 的完整工程化项目。

## 为什么适合面试

- **强贴视频业务**：非常适合产品讲解、电商视频和内容运营团队
- **技术栈完整**：FastAPI + React + SSE + 多阶段 Agent workflow + 媒体处理工具链
- **原理易讲**：LLM 负责“决策与解释”，ffmpeg / ASR / frame tools 负责“精确执行”
- **可演示闭环**：前端可直接展示时间线、候选 clip、字幕和导出结果

## 默认第一版范围

- 素材类型：产品讲解视频
- 输出重点：高光切片
- 导出方向：竖屏优先
- 语言范围：中文优先

## 核心能力

- 视频上传与元数据解析
- transcript 生成（mock ASR / 可替换真实 ASR）
- transcript + visual cue 分段
- highlight ranking
- 粗剪 timeline 与 clip 导出
- 字幕资产生成
- 标题 / 包装文案建议
- 人工 review 与导出包下载

## 项目结构

```text
clippilot/
├── app/
│   ├── api/
│   ├── agents/
│   ├── core/
│   ├── infrastructure/
│   ├── services/
│   ├── data/
│   └── exports/
├── frontend/
├── scripts/
└── tests/
```

## 快速开始

```bash
cd /Users/bytedance/bytedance/clippilot
cp .env.example .env
bash scripts/bootstrap.sh
PYTHONPATH=$(pwd) bash scripts/run_dev.sh
```

前端默认：`http://localhost:5175`

后端默认：`http://localhost:8100`

## demo 问题建议

- “请为这段产品讲解视频挑出 3 个最适合做短视频高光切片的片段。”
- “优先保留前 3 秒 hook 强、卖点清晰、转化意图强的片段。”
- “给我 15 秒、30 秒两个版本，并生成字幕和标题建议。”

## 如何讲项目原理

1. **这不是聊天机器人**
   - 它是一个视频生产工作流：LLM 参与“选片”和“解释”，而不是直接代替 ffmpeg。
2. **为什么分阶段**
   - 上传、转写、分段、排序、粗剪、字幕、导出，每个阶段都有不同的输入输出和失败模式。
3. **为什么结构化输出**
   - highlight 候选、timeline、subtitle 和 export manifest 都是结构化对象，便于回放和 review。
4. **为什么要 human-in-the-loop**
   - 视频剪辑最终是内容交付，系统提供建议和粗剪，人负责最终接受或再生成。
