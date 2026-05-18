# llm-wiki：学术论文知识库

AI 驱动的学术文献管理工作流：PDF 入库 → LLM 精读拆解 → 跨论文概念抽取 → 综述矩阵合成。

## 项目架构

```
llm-wiki/
├── 01_Literature/               # 论文主文件（Frontmatter + 摘要）
│   ├── .raw_mineru/             # MinerU 原始转换 Markdown（只读）
│   └── _index.md                # 文献总览索引
├── 02_Literature_Notes/         # 文献卡片（LLM 精读拆解）
├── 03_Wiki_Concepts/            # 原子概念笔记（跨论文抽取）
├── 04_Synthesis/                # 综述与写作产出
│   └── review_matrices/         # 综述矩阵
├── pdf/                         # 原始 PDF
├── scripts/                     # 自动化流水线
│   ├── add_paper.py             # 新增论文：PDF → 入库 → 文献卡片（一键全自动）
│   ├── deconstruct_paper.py     # 单篇精读 → 文献卡片
│   ├── extract_concepts.py      # 跨论文概念抽取
│   └── review_matrix.py         # 综述矩阵生成
├── _templates/                  # Obsidian 模板
├── llm.py                       # litellm 封装（同步/异步/结构化）
├── litellm_config.yaml          # 多模型配置
└── CLAUDE.md                    # LLM 工作指南（分级处理、学术语气等）
```

### 分级处理原则

| 层级 | 目录 | 用途 | LLM 读取策略 |
|------|------|------|-------------|
| 元数据 | `01_Literature/` | 论文 Frontmatter + 摘要 | 快速浏览 |
| 原始全文 | `01_Literature/raw_mineru/` | MinerU 转换结果 | 仅在查证原文细节时读取 |
| 精读卡片 | `02_Literature_Notes/` | 结构化拆解 | **跨论文分析的主输入源** |
| 原子概念 | `03_Wiki_Concepts/` | 跨论文共用概念 | 概念查询 |
| 综述产出 | `04_Synthesis/` | 矩阵/初稿 | 最终输出 |

## 论文清单

| Key | 标题 | 主题 |
|-----|------|------|
| [[zhangXinMiao2025]] | 人工智能时代的体育学习变革 | AI + 体育教育 |
| [[jiangJiaJun2025]] | 人工智能赋能体育与健康课程改革 | AI + 体育教育 |
| [[liuBin2025]] | 人工智能赋能体育教师专业发展 | AI + 体育教育 |
| [[guoJiangHao2025]] | 体育教育领域中的人工智能：内涵、伦理与纾解 | AI + 体育教育 |
| [[liuBo2025]] | 体育教育领域人工智能热的多维审思 | AI + 体育教育 |
| [[wangJunHan2025a]] | 数智技术嵌入学校体育教育数字化转型升级 | 数智技术 + 体育教育 |
| [[wangJunHan2025b]] | 生成式人工智能嵌入体育教育的技术隐忧 | 生成式 AI |
| [[zhouHuang2025]] | 生成式人工智能赋能体育教育发展 | 生成式 AI |
| [[caoDaWei2025]] | 我国学校体育教练员岗位设置政策评价 | 政策分析 |
| [[duanRui2025]] | 面向文化强国的理论跃升：中国体育学范式转型 | 学科范式 |

## 完整工作流

### 0. 环境准备

```bash
# 安装依赖
pip install litellm python-dotenv

# 配置 API 密钥（DeepSeek）
cp .env.example .env
# 编辑 .env 填入 DEEPSEEK_API_KEY

# MinerU（PDF → Markdown）
npm i -g mineru-open-api
```

### 0. 一键新增论文

```bash
# 自动检测 pdf/ 中未入库的 PDF → MinerU 转换 → 提取元数据 → 生成文献卡片
python scripts/add_paper.py

# 指定单篇
python scripts/add_paper.py --pdf "pdf/xxx.pdf"
```

### 1. PDF → Markdown

### 2. 精读 → 文献卡片

```bash
python scripts/deconstruct_paper.py zhangXinMiao2025
```

调用 DeepSeek 读取全文，生成结构化文献卡片（研究问题、理论框架、核心发现、关键概念、局限性），输出到 `02_Literature_Notes/`。

### 3. 跨论文概念抽取

```bash
python scripts/extract_concepts.py zhangXinMiao2025 jiangJiaJun2025 liuBin2025
```

读取文献卡片，识别共用概念（如"人机协同"、"伦理风险"），为每个概念生成原子笔记，输出到 `03_Wiki_Concepts/`。

### 4. 综述矩阵

```bash
python scripts/review_matrix.py
```

读取全部文献卡片，生成论文 × 维度的对比表格，附带共性议题、差异点、研究缺口和未来方向，输出到 `04_Synthesis/review_matrices/`。

## 技术栈

| 组件 | 用途 |
|------|------|
| [litellm](https://github.com/BerriAI/litellm) | 统一 LLM 调用接口（OpenAI 兼容格式） |
| DeepSeek Chat | 精读、概念抽取、矩阵生成的基座模型 |
| [MinerU](https://github.com/opendatalab/MinerU) | PDF → Markdown 版面还原 |
| Obsidian + `[[wikiLink]]` | 知识图谱可视化与双向链接 |
| Python 3.12 | 脚本运行时 |

## 文件命名规则

- 论文文件 / 文献卡片：`[作者拼音首字母][year].md`（例：`zhangXinMiao2025.md`）
- 同名作者加 a/b 后缀（`wangJunHan2025a.md`、`wangJunHan2025b.md`）
- 原子笔记：英文驼峰（`humanMachineCollaboration.md`）或 `concept_` 前缀（`concept_具身.md`）

## 当前状态

- 10 篇论文全部入库，文献卡片全部完成
- 3 个跨论文原子概念：人机协同、伦理风险、具身性
- 综述矩阵已生成（含 5 项共性议题、4 项差异点、5 项研究缺口、5 项未来方向）
- 支持 Obsidian Graph View 知识图谱浏览
