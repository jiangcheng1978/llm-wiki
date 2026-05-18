"""
单篇论文精读 → 文献卡片生成

用法: python scripts/deconstruct_paper.py <citationKey> [--model MODEL]
示例: python scripts/deconstruct_paper.py zhangXinMiao2025
"""
import sys, re, argparse
from pathlib import Path

sys.path.insert(0, "C:/llm-wiki")
from dotenv import load_dotenv
load_dotenv("C:/llm-wiki/.env")
from llm import call

BASE = Path("C:/llm-wiki")

# LaTeX 保护标记
LATEX_START = "---LATEX_PROTECT_START---"
LATEX_END = "---LATEX_PROTECT_END---"

def protect_latex(text: str) -> tuple[str, list[str]]:
    """用哨兵标记保护 LaTeX 公式"""
    blocks = []
    # 先保护 $$...$$
    text = re.sub(r'\$\$(.*?)\$\$', lambda m: _protect(m.group(0), blocks), text, flags=re.DOTALL)
    # 再保护 $...$
    text = re.sub(r'(?<!\$)\$(?!\$)(.+?)\$(?!\$)', lambda m: _protect(m.group(0), blocks), text)
    return text, blocks

def _protect(text: str, blocks: list) -> str:
    blocks.append(text)
    return f"{LATEX_START}{len(blocks)-1}{LATEX_END}"

def restore_latex(text: str, blocks: list[str]) -> str:
    """恢复被保护的 LaTeX 公式"""
    for i, b in enumerate(blocks):
        text = text.replace(f"{LATEX_START}{i}{LATEX_END}", b)
    return text

def deconstruct(citation_key: str, model: str = "deepseek/deepseek-chat"):
    paper_file = BASE / "01_Literature" / f"{citation_key}.md"
    if not paper_file.exists():
        print(f"Error: {paper_file} 不存在")
        return False

    # 读取论文主文件，获取 raw_file 路径
    content = paper_file.read_text(encoding="utf-8")
    fm_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not fm_match:
        print(f"Error: {paper_file} 缺少 frontmatter")
        return False

    # 提取 raw_file
    fm_text = fm_match.group(1)
    raw_match = re.search(r'raw_file:\s*"(.+?)"', fm_text)
    if not raw_match:
        print(f"Error: 找不到 raw_file 字段")
        return False

    raw_rel = raw_match.group(1)
    raw_path = BASE / raw_rel
    if not raw_path.exists():
        print(f"Error: raw 文件不存在: {raw_path}")
        return False

    # 读取 MinerU 原始全文
    raw_text = raw_path.read_text(encoding="utf-8")
    # 截取前 15000 字符避免超 token
    if len(raw_text) > 15000:
        raw_text = raw_text[:12000] + "\n\n...(中略)...\n\n" + raw_text[-3000:]

    # 保护 LaTeX
    protected_text, latex_blocks = protect_latex(raw_text)

    # 提取摘要（前 500 字）
    abstract_match = re.search(r"## 摘要\n\n(.*?)(?=\n##|\Z)", content, re.DOTALL)
    abstract = abstract_match.group(1).strip() if abstract_match else ""

    prompt = f"""你是一位学术分析助手。请精读以下论文，生成结构化的文献卡片。

论文: {citation_key}

## 摘要
{abstract}

## 全文（部分）
{protected_text}

请按以下 Markdown 格式输出（保持 LaTeX 标记原样，不要修改任何公式）：

## 研究问题
-

## 理论框架
-

## 研究方法
-

## 核心发现
1.
2.

## 关键概念
- [[]]: 定义

## 关联论文
- [[]] — 关联原因

## 局限性
-

## 一句话总结
>
"""

    print(f"调用 {model} 生成文献卡片...")
    result = call(model, prompt, temperature=0.3)

    # 恢复 LaTeX
    result = restore_latex(result, latex_blocks)

    # 添加 Frontmatter
    title_match = re.search(r'title:\s*"(.+?)"', fm_text)
    title = title_match.group(1) if title_match else citation_key

    frontmatter = f"""---
type: literature-note
citation_key: "{citation_key}"
title: "{title}"
tags:
  - "literature-note"
date_created: "2026-05-18"
model_used: "{model}"
---

"""
    output = frontmatter + result
    out_path = BASE / "02_Literature_Notes" / f"{citation_key}.md"
    out_path.write_text(output, encoding="utf-8")
    print(f"[OK] 文献卡片已生成: 02_Literature_Notes/{citation_key}.md")
    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="论文精读 → 文献卡片")
    parser.add_argument("citation_key", help="Citation key, e.g. zhangXinMiao2025")
    parser.add_argument("--model", default="deepseek/deepseek-chat", help="LLM model")
    args = parser.parse_args()
    deconstruct(args.citation_key, args.model)
