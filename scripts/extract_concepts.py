"""
跨论文概念抽取与原子笔记生成

用法: python scripts/extract_concepts.py <key1> <key2> ... [--model MODEL]
示例: python scripts/extract_concepts.py zhangXinMiao2025 jiangJiaJun2025
"""
import sys, re, json, argparse
from pathlib import Path

sys.path.insert(0, "C:/llm-wiki")
from dotenv import load_dotenv
load_dotenv("C:/llm-wiki/.env")
from llm import call

BASE = Path("C:/llm-wiki")
NOTES_DIR = BASE / "02_Literature_Notes"
CONCEPTS_DIR = BASE / "03_Wiki_Concepts"

def extract_concepts(citation_keys: list[str], model: str = "deepseek/deepseek-chat"):
    # 读取文献卡片（只读 02_Literature_Notes，符合分级处理原则）
    notes_text = ""
    paper_list = []
    for key in citation_keys:
        path = NOTES_DIR / f"{key}.md"
        if not path.exists():
            print(f"  [!] 文献卡片不存在: {key}.md，跳过")
            continue
        text = path.read_text(encoding="utf-8")
        # 提取标题
        title_match = re.search(r'title:\s*"(.+?)"', text)
        title = title_match.group(1) if title_match else key
        # 提取核心发现部分
        findings_match = re.search(r"## 核心发现\n(.+?)(?=\n##|\Z)", text, re.DOTALL)
        findings = findings_match.group(1).strip() if findings_match else ""
        notes_text += f"\n---\n## {key}: {title}\n{findings}\n"
        paper_list.append(key)

    if not paper_list:
        print("没有找到有效的文献卡片")
        return

    prompt = f"""你是一位学术概念分析专家。以下是 {len(paper_list)} 篇论文的文献卡片核心发现：

{notes_text}

请做两件事：
1. 识别这些论文中共同提及的核心概念（至少 2 个，至多 5 个）
2. 对每个概念，说明各论文分别如何论述

按 JSON 数组格式返回（不要 markdown 代码块标记）：
[
  {{
    "concept_name": "概念名称（中文）",
    "aliases": ["别名1", "别名2"],
    "definition": "核心定义（50字内）",
    "papers": {{
      "{paper_list[0]}": "该论文如何论述此概念",
      "{paper_list[1] if len(paper_list) > 1 else ''}": "该论文如何论述此概念"
    }},
    "synthesis": "综合评述（80字内）"
  }}
]"""

    print(f"调用 {model} 识别跨论文概念...")
    result = call(model, prompt, temperature=0.2)
    result = result.strip()
    if result.startswith("```"):
        result = result.split("\n", 1)[1].rsplit("```", 1)[0]
        if result.startswith("json"):
            result = result[4:].strip()

    try:
        concepts = json.loads(result)
    except Exception as e:
        print(f"JSON 解析失败: {e}")
        print(f"原始响应: {result[:500]}")
        return

    for concept in concepts:
        name = concept.get("concept_name", "unknown")
        aliases = concept.get("aliases", [])
        definition = concept.get("definition", "")
        synthesis = concept.get("synthesis", "")
        papers_data = concept.get("papers", {})

        # 生成文件名（英文驼峰或拼音）
        safe_name = name
        # 如果全中文，转为英文
        if re.match(r'^[一-鿿]+$', name):
            # 使用拼音简化：取前两个字的拼音首字母
            safe_name = f"concept_{name[:2]}"

        papers_yaml = "\n".join(f'  - "{k}"' for k in paper_list)
        papers_section = ""
        for pid, desc in papers_data.items():
            papers_section += f"### [[{pid}]]\n- {desc}\n\n"

        md = f"""---
type: concept
name: "{name}"
aliases:{chr(10) + chr(10).join(['  - "' + a + '"' for a in aliases]) if aliases else ' []'}
source_papers:
{papers_yaml}
tags:
  - "core-concept"
date_created: "2026-05-18"
---

# {name}

## 定义

{definition}

## 在各论文中的论述

{papers_section}
## 综合评述

{synthesis}

## 关联概念
- [[]]
---
**来源文献**: {', '.join(f'[[{k}]]' for k in paper_list)}
"""
        out_path = CONCEPTS_DIR / f"{safe_name}.md"
        out_path.write_text(md, encoding="utf-8")
        print(f"  [OK] 原子笔记已生成: {safe_name}.md")

    print(f"\n共生成 {len(concepts)} 个原子概念")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="跨论文概念抽取")
    parser.add_argument("citation_keys", nargs="+", help="Citation keys")
    parser.add_argument("--model", default="deepseek/deepseek-chat")
    args = parser.parse_args()
    extract_concepts(args.citation_keys, args.model)
