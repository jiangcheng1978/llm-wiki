"""
新增论文自动化流水线：检测 pdf/ 中的新文件 → MinerU 转换 → 元数据提取 → 主文件生成 → 文献卡片

用法:
  python scripts/add_paper.py                      # 处理全部未入库 PDF
  python scripts/add_paper.py --pdf "pdf/xxx.pdf"   # 处理指定 PDF
  python scripts/add_paper.py --skip-card           # 跳过文献卡片生成
"""
import sys, os, re, json, subprocess, argparse
from pathlib import Path

sys.path.insert(0, "C:/llm-wiki")
from dotenv import load_dotenv
load_dotenv("C:/llm-wiki/.env")
from llm import call

BASE = Path("C:/llm-wiki")
PDF_DIR = BASE / "pdf"
RAW_DIR = BASE / "01_Literature" / "raw_mineru"
LIT_DIR = BASE / "01_Literature"
NOTES_DIR = BASE / "02_Literature_Notes"
INDEX_FILE = LIT_DIR / "_index.md"

RAW_DIR.mkdir(parents=True, exist_ok=True)

# ── 已入库的 PDF 文件名 ──────────────────────────────────
def get_processed_pdfs() -> set:
    """返回已处理的 PDF 文件名集合"""
    processed = set()
    # 从 raw_mineru/ 反向查找
    if RAW_DIR.exists():
        for f in RAW_DIR.glob("*.md"):
            processed.add(f.name.replace(".md", ".pdf"))
    # 从 paper 文件的 raw_file 字段确认
    for f in LIT_DIR.glob("*.md"):
        if f.stem == "_index":
            continue
        content = f.read_text(encoding="utf-8")
        m = re.search(r'pdf_path:\s*"(.+?)"', content)
        if m:
            processed.add(m.group(1))
    return processed


# ── MinerU 转换 ─────────────────────────────────────────
def convert_pdf(pdf_path: Path) -> Path | None:
    """用 MinerU flash-extract 转换 PDF → Markdown"""
    out_name = pdf_path.name.replace(".pdf", ".md")
    out_path = RAW_DIR / out_name

    if out_path.exists():
        print(f"  MinerU 文件已存在，跳过转换: {out_name}")
        return out_path

    print(f"  正在转换 PDF → Markdown...")
    try:
        result = subprocess.run(
            ["mineru-open-api", "flash-extract", str(pdf_path),
             "-o", str(RAW_DIR), "--language", "ch"],
            capture_output=True, text=True, timeout=120
        )
        if result.returncode != 0:
            print(f"  MinerU 转换失败: {result.stderr[:300]}")
            return None
        if out_path.exists():
            print(f"  [OK] MinerU 转换完成: {out_name}")
            return out_path
        else:
            print(f"  MinerU 输出文件未找到: {out_name}")
            return None
    except subprocess.TimeoutExpired:
        print(f"  MinerU 转换超时")
        return None
    except FileNotFoundError:
        print(f"  mineru-open-api 未安装，执行: npm i -g mineru-open-api")
        return None


# ── 生成 citation key ───────────────────────────────────
def generate_citation_key(title: str, authors: list[str], year: int) -> str:
    """调用 DeepSeek 生成 citation key"""
    author_str = ", ".join(authors) if authors else "未知"
    prompt = f"""根据以下论文信息生成 citation key（英文驼峰格式）：

标题: {title}
作者: {author_str}
年份: {year}

规则：
- 取第一作者姓名的拼音首字母组合，首字母小写
- 例如 "张鑫淼" → "zhangXinMiao"
- 后面紧跟年份: "zhangXinMiao2025"
- 仅返回 key 本身，不要任何额外文字"""

    try:
        key = call("deepseek/deepseek-chat", prompt, temperature=0.1).strip()
        key = re.sub(r'[^a-zA-Z0-9]', '', key)
        if not key:
            raise ValueError("empty key")
        return key
    except Exception as e:
        print(f"    LLM 生成 key 失败: {e}，使用 fallback 名称")
        return f"paper{year}"


def resolve_key_conflict(key: str) -> str:
    """检查 citation key 冲突，自动加 a/b 后缀"""
    existing = set()
    for f in LIT_DIR.glob("*.md"):
        if f.stem != "_index":
            existing.add(f.stem)

    if key not in existing:
        return key

    # 加后缀 a, b, c...
    for suffix in "abcdefghij":
        candidate = f"{key}{suffix}"
        if candidate not in existing:
            return candidate
    # 极端情况：加数字
    for i in range(10, 100):
        candidate = f"{key}{i}"
        if candidate not in existing:
            return candidate
    return key


# ── 提取元数据 ──────────────────────────────────────────
def extract_metadata(pdf_path: Path, md_text: str) -> dict:
    """调用 DeepSeek 提取论文元信息"""
    text = md_text[:2500] if md_text else ""

    prompt = f"""从以下论文内容中提取元信息，返回严格 JSON（不要 markdown 代码块标记）：

{{
  "title": "完整标题",
  "authors": ["作者1", "作者2"],
  "journal": "期刊名称",
  "year": 2025,
  "doi": "DOI 号（无则留空）"
}}

文本：
{text}"""

    try:
        raw = call("deepseek/deepseek-chat", prompt, temperature=0.1)
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
            if raw.startswith("json"):
                raw = raw[4:].strip()
        return json.loads(raw)
    except Exception as e:
        print(f"    LLM 解析失败: {e}")
        return {"title": pdf_path.stem, "authors": [], "journal": "", "year": 2025, "doi": ""}


def extract_abstract(md_text: str) -> str:
    """从 MinerU 文本中提取摘要"""
    # 中文摘要
    m = re.search(r'摘\s*要[：:]\s*(.*?)(?=\n(?:关键词|Abstract|#{1,3}\s)|\Z)', md_text, re.DOTALL)
    if m:
        return m.group(1).strip()[:500]
    # English Abstract
    m = re.search(r'Abstract[：:]\s*(.*?)(?=\n(?:Keywords|#{1,3}\s)|\Z)', md_text, re.DOTALL)
    if m:
        return m.group(1).strip()[:500]
    # fallback: 前 500 字
    return md_text[:500].strip()


# ── 生成论文主文件 ──────────────────────────────────────
def generate_paper_file(citation_key: str, pdf_name: str, meta: dict, abstract: str):
    """创建 01_Literature/{key}.md"""
    title = meta.get("title", pdf_name.replace(".pdf", ""))
    authors = meta.get("authors", [])
    journal = meta.get("journal", "")
    year = meta.get("year", 2025)
    doi = meta.get("doi", "")
    raw_name = pdf_name.replace(".pdf", ".md")

    authors_yaml = "\n".join(f'  - "{a}"' for a in authors)

    content = f"""---
citation_key: "{citation_key}"
title: "{title}"
authors:
{authors_yaml}
journal: "{journal}"
year: {year}
doi: "{doi}"
tags:
  - "literature"
status: "unread"
date_added: "2026-05-18"
raw_file: "01_Literature/raw_mineru/{raw_name}"
pdf_path: "pdf/{pdf_name}"
---

# {title}

## 摘要

{abstract}

## 链接
- 原始 MinerU: [[raw_mineru/{raw_name.replace('.md', '')}]]
- 原始 PDF: [[pdf/{pdf_name}]]
- 文献卡片: [[02_Literature_Notes/{citation_key}|Literature Note]]
"""
    out_path = LIT_DIR / f"{citation_key}.md"
    out_path.write_text(content, encoding="utf-8")
    print(f"  [OK] 论文主文件: 01_Literature/{citation_key}.md")
    return citation_key


# ── 更新索引 ────────────────────────────────────────────
def update_index(citation_key: str, title: str, topic: str = "其他"):
    """将新论文追加到 _index.md"""
    if not INDEX_FILE.exists():
        return

    content = INDEX_FILE.read_text(encoding="utf-8")

    # 检查是否已存在
    if citation_key in content:
        return

    # 在文件索引表格中追加一行
    year_match = re.search(r"20\d{2}", citation_key)
    year = year_match.group(0) if year_match else "2025"

    new_line = f"| [[{citation_key}]] | {title} | {year} |\n"

    # 找到表格末尾插入
    table_end = content.rfind("|-----")
    if table_end > 0:
        # 找到表格最后一个数据行
        lines = content.split("\n")
        insert_pos = len(lines)
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].strip().startswith("|") and "-----" not in lines[i]:
                insert_pos = i + 1
                break
        lines.insert(insert_pos, new_line.rstrip())
        INDEX_FILE.write_text("\n".join(lines), encoding="utf-8")
        print(f"  [OK] 索引已更新: _index.md")


# ── 主流程 ──────────────────────────────────────────────
def add_paper(pdf_path: Path, skip_card: bool = False):
    """处理单篇 PDF 的完整流程"""
    pdf_name = pdf_path.name
    print(f"\n{'='*50}")
    print(f"处理: {pdf_name}")
    print(f"{'='*50}")

    # 1. MinerU 转换
    raw_path = convert_pdf(pdf_path)
    if raw_path is None:
        print("  [FAIL] MinerU 转换失败，跳过")
        return

    md_text = raw_path.read_text(encoding="utf-8")

    # 2. 提取元数据
    print(f"  调用 DeepSeek 提取元数据...")
    meta = extract_metadata(pdf_path, md_text)
    title = meta.get("title", pdf_name.replace(".pdf", ""))
    authors = meta.get("authors", [])
    year = meta.get("year", 2025)
    print(f"  标题: {title}")
    print(f"  作者: {', '.join(authors) if authors else '未知'}")

    # 3. 生成 citation key
    key = generate_citation_key(title, authors, year)
    key = resolve_key_conflict(key)
    print(f"  Citation Key: {key}")

    # 4. 提取摘要
    abstract = extract_abstract(md_text)
    if abstract:
        print(f"  摘要: {abstract[:80]}...")

    # 5. 生成论文主文件
    generate_paper_file(key, pdf_name, meta, abstract)

    # 6. 更新索引
    topic = "AI-in-PE" if "人工智能" in title or "数智" in title else "其他"
    update_index(key, title, topic)

    # 7. 生成文献卡片
    if not skip_card:
        print(f"  执行 deconstruct_paper.py...")
        result = subprocess.run(
            [sys.executable, str(BASE / "scripts" / "deconstruct_paper.py"), key],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode == 0:
            print(f"  [OK] 文献卡片: 02_Literature_Notes/{key}.md")
        else:
            print(f"  [FAIL] 文献卡片生成失败: {result.stderr[:300]}")

    print(f"\n  ✓ {pdf_name} 处理完成 [key={key}]")


def main():
    parser = argparse.ArgumentParser(description="新增论文自动化流水线")
    parser.add_argument("--pdf", help="指定单个 PDF 文件路径")
    parser.add_argument("--skip-card", action="store_true", help="跳过文献卡片生成")
    args = parser.parse_args()

    if args.pdf:
        pdf_path = Path(args.pdf)
        if not pdf_path.exists():
            print(f"文件不存在: {pdf_path}")
            sys.exit(1)
        add_paper(pdf_path, args.skip_card)
        return

    # 批量处理未入库 PDF
    processed = get_processed_pdfs()
    all_pdfs = sorted(PDF_DIR.glob("*.pdf"))
    new_pdfs = [p for p in all_pdfs if p.name not in processed]

    if not new_pdfs:
        print(f"所有 {len(all_pdfs)} 篇 PDF 均已入库，无需处理。")
        return

    print(f"发现 {len(new_pdfs)} 篇未入库 PDF:")
    for p in new_pdfs:
        print(f"  - {p.name}")

    for pdf_path in new_pdfs:
        add_paper(pdf_path, args.skip_card)

    print(f"\n{'='*50}")
    print(f"完成: 新增 {len(new_pdfs)} 篇论文")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
