"""
文献综述矩阵生成

用法: python scripts/review_matrix.py [--output PATH] [--model MODEL]
示例: python scripts/review_matrix.py --output 04_Synthesis/review_matrices/AI_in_PE_matrix.md
"""
import sys, re, argparse
from pathlib import Path

sys.path.insert(0, "C:/llm-wiki")
from dotenv import load_dotenv
load_dotenv("C:/llm-wiki/.env")
from llm import call

BASE = Path("C:/llm-wiki")
NOTES_DIR = BASE / "02_Literature_Notes"
DEFAULT_OUTPUT = BASE / "04_Synthesis" / "review_matrices" / "literature_matrix.md"

def generate_matrix(output_path: str, model: str = "deepseek/deepseek-chat"):
    # 读取全部文献卡片（分级处理：只读 Notes，不读原始全文）
    notes = []
    for f in sorted(NOTES_DIR.glob("*.md")):
        text = f.read_text(encoding="utf-8")
        title_match = re.search(r'title:\s*"(.+?)"', text)
        title = title_match.group(1) if title_match else f.stem
        key = f.stem

        # 提取各章节
        sections = {}
        for section_name in ["研究问题", "理论框架", "研究方法", "核心发现", "局限性"]:
            m = re.search(rf"## {section_name}\n(.+?)(?=\n##|\Z)", text, re.DOTALL)
            if m:
                sections[section_name] = m.group(1).strip()[:300]
            else:
                sections[section_name] = ""

        notes.append({
            "key": key,
            "title": title,
            "sections": sections,
        })

    if not notes:
        print("没有找到文献卡片。请先生成文献卡片。")
        return

    # 构建对比 prompt
    papers_section = ""
    for n in notes:
        papers_section += f"\n### {n['key']}: {n['title']}\n"
        for s_name, s_content in n["sections"].items():
            if s_content:
                papers_section += f"- {s_name}: {s_content[:200]}\n"

    prompt = f"""你是一位学术文献综述专家。以下是 {len(notes)} 篇论文的文献卡片内容：

{papers_section}

请生成一个 Markdown 文献综述矩阵表格，格式如下：

## 文献综述矩阵

| 维度 | paper1 | paper2 | ... |
|------|--------|--------|-----|
| 研究问题 | ... | ... | ... |
| 理论框架 | ... | ... | ... |
| 研究方法 | ... | ... | ... |
| 核心发现 | ... | ... | ... |
| 局限性 | ... | ... | ... |

然后提供：
## 共性议题
- ...

## 差异点
- ...

## 研究缺口
- ...

## 未来方向
- ...
"""

    print(f"调用 {model} 生成综述矩阵 ({len(notes)} 篇论文)...")
    result = call(model, prompt, temperature=0.2)

    # 添加元信息头
    header = f"""# 文献综述矩阵

> 生成日期: 2026-05-18
> 涵盖论文: {', '.join(f'[[{n["key"]}]]' for n in notes)}
> 生成模型: {model}

"""
    full_output = header + result

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(full_output, encoding="utf-8")
    print(f"[OK] 综述矩阵已生成: {out_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="文献综述矩阵生成")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--model", default="deepseek/deepseek-chat")
    args = parser.parse_args()
    generate_matrix(args.output, args.model)
