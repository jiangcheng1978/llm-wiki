"""阶段三：生成 10 篇论文主文件 (Frontmatter + 摘要)"""
import sys, json, re
from pathlib import Path

sys.path.insert(0, "C:/llm-wiki")
import fitz
from dotenv import load_dotenv
load_dotenv("C:/llm-wiki/.env")
from llm import call

BASE = Path("C:/llm-wiki")
RAW_DIR = BASE / "01_Literature" / ".raw_mineru"
OUT_DIR = BASE / "01_Literature"
PDF_DIR = BASE / "pdf"

# Citation key mapping
CITATION_KEYS = {
    "人工智能时代的体育学习变革：典型样态、现实挑战与突破路径_张鑫淼.pdf": "zhangXinMiao2025",
    "人工智能赋能体育与健康课程改革的内涵特征、逻辑理路与实践路径_降佳俊.pdf": "jiangJiaJun2025",
    "人工智能赋能体育教师专业发展的作用机制和优化策略——基于29名一线体育教师访谈资料的质性分析_刘宾.pdf": "liuBin2025",
    "体育教育领域中的人工智能：内涵阐释、伦理风险与纾解之策_郭江浩.pdf": "guoJiangHao2025",
    "体育教育领域人工智能热的多维审思：限度表征、学理渊源与消解策略_刘波.pdf": "liuBo2025",
    "我国学校体育教练员岗位设置政策评价——基于PMC指数模型分析_曹大伟.pdf": "caoDaWei2025",
    "数智技术嵌入学校体育教育数字化转型升级的机理与路径_王俊涵.pdf": "wangJunHan2025a",
    "生成式人工智能嵌入体育教育的技术隐忧与防范策略_王俊涵.pdf": "wangJunHan2025b",
    "生成式人工智能赋能体育教育发展的价值、风险及路径_周凰.pdf": "zhouHuang2025",
    "面向文化强国的理论跃升：人工智能时代中国体育学的范式转型与路径建构_段锐.pdf": "duanRui2025",
}

# Reverse: citation key -> pdf filename
KEY_TO_PDF = {v: k for k, v in CITATION_KEYS.items()}

def extract_abstract(md_text: str) -> str:
    """从 MinerU 输出中提取中文摘要"""
    # 找 "摘 要:" 到第一个一级标题之间的内容
    m = re.search(r'摘\s*要:\s*(.*?)(?=\n#{1,2}\s|\Z)', md_text, re.DOTALL)
    if m:
        return m.group(1).strip()[:500]
    # 后备: 找 Abstract: 或 摘要
    m = re.search(r'Abstract:\s*(.*?)(?=\n\w|\Z)', md_text, re.DOTALL)
    return m.group(1).strip()[:500] if m else ""

def extract_metadata_via_llm(pdf_path: Path, md_text: str) -> dict:
    """调用 DeepSeek 提取论文元信息"""
    first_page_text = md_text[:2000] if md_text else ""
    if not first_page_text and pdf_path.exists():
        doc = fitz.open(str(pdf_path))
        first_page_text = doc[0].get_text()[:1500]
        doc.close()

    prompt = f"""从以下论文开头提取元信息，返回严格的 JSON（不要 markdown 代码块标记）：
{{
  "title": "完整标题",
  "authors": ["作者1", "作者2"],
  "journal": "期刊名称",
  "year": 2025,
  "doi": "DOI 号"
}}

文本：{first_page_text}"""

    try:
        raw = call("deepseek/deepseek-chat", prompt, temperature=0.1)
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
            if raw.startswith("json"):
                raw = raw[4:].strip()
        return json.loads(raw)
    except Exception as e:
        print(f"    LLM 解析失败: {e}, 使用原始响应: {raw[:200]}")
        return {"title": pdf_path.stem, "authors": [], "journal": "", "year": 2025, "doi": ""}

def generate_paper_file(citation_key: str):
    """为单篇论文生成主文件"""
    pdf_name = KEY_TO_PDF[citation_key]
    pdf_path = PDF_DIR / pdf_name

    # 找到对应的 MinerU 原始文件
    raw_name = pdf_name.replace(".pdf", ".md")
    raw_path = RAW_DIR / raw_name

    if raw_path.exists():
        md_text = raw_path.read_text(encoding="utf-8")
    else:
        md_text = ""
        print(f"  [!] MinerU 文件不存在: {raw_path}")

    # 提取摘要
    abstract = extract_abstract(md_text)

    # 调用 LLM 提取元信息
    print(f"  正在调用 DeepSeek 提取元信息...")
    meta = extract_metadata_via_llm(pdf_path, md_text)

    title = meta.get("title", pdf_path.stem)
    authors = meta.get("authors", [])
    journal = meta.get("journal", "")
    year = meta.get("year", 2025)
    doi = meta.get("doi", "")

    # 构建 Frontmatter
    authors_yaml = "\n".join(f"  - \"{a}\"" for a in authors)
    tags = ["AI-in-PE", "literature"]

    fm = f"""---
citation_key: "{citation_key}"
title: "{title}"
authors:
{authors_yaml}
journal: "{journal}"
year: {year}
doi: "{doi}"
tags:
  - "AI-in-PE"
  - "literature"
status: "unread"
date_added: "2026-05-18"
raw_file: "01_Literature/.raw_mineru/{raw_name}"
pdf_path: "pdf/{pdf_name}"
---

# {title}

## 摘要

{abstract}

## 链接
- 原始 MinerU: ![[.raw_mineru/{raw_name}]]
- 原始 PDF: [[{pdf_name}]]
- 文献卡片: [[{citation_key}|Literature Note]]
"""
    out_path = OUT_DIR / f"{citation_key}.md"
    out_path.write_text(fm, encoding="utf-8")
    print(f"  [OK] 已生成: {citation_key}.md")
    return citation_key

def main():
    print("=" * 50)
    print("阶段三：生成论文主文件")
    print("=" * 50)

    generated = []
    for citation_key in CITATION_KEYS.values():
        print(f"\n[{citation_key}]")
        try:
            generate_paper_file(citation_key)
            generated.append(citation_key)
        except Exception as e:
            print(f"  [FAIL] {e}")

    print(f"\n{'='*50}")
    print(f"完成: {len(generated)}/{len(CITATION_KEYS)} 篇")
    print(f"{'='*50}")

if __name__ == "__main__":
    main()
