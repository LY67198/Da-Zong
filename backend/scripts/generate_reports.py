"""
Generate three Word experimental reports for the contract risk review system.
Reports are based on the three-person team division (Backend-1 / Backend-2 / Frontend).
Output: C:/Users/xiaomao/Desktop/
"""

import os
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_BREAK
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from PIL import Image, ImageDraw, ImageFont

# ============================================================
# CONFIG
# ============================================================
TEMPLATE_PATH = r"C:\Users\xiaomao\Desktop\人工智能综合设计报告-模板.docx"
OUTPUT_DIR = r"C:\Users\xiaomao\Desktop"
TMP_DIR = r"D:\DA-ZONG-project\backend\scripts\tmp_imgs"
SCREENSHOT_DIR = r"D:\DA-ZONG-project\运行效果截图"
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"
REPO_URL = "https://gitee.com/lingering-yesterday/da-zong-project"

os.makedirs(TMP_DIR, exist_ok=True)

# Mapping of logical screenshot keys to actual file paths in 运行效果截图/
# NOTE: filenames 与 content are loosely related — verified by reading each image.
SCREENSHOTS = {
    # 前端
    "contract_list":          os.path.join(SCREENSHOT_DIR, "职位切换.png"),
    "contract_new":           os.path.join(SCREENSHOT_DIR, "新建合同.png"),
    "role_switch_dropdown":   os.path.join(SCREENSHOT_DIR, "合同管理界面.png"),
    # 后端 1
    "review_result_tab":      os.path.join(SCREENSHOT_DIR, "审查结果.png"),
    "rag_evidence_panel":     os.path.join(SCREENSHOT_DIR, "审查RAG数据来源.png"),
    # 后端 2
    "reports_dashboard":      os.path.join(SCREENSHOT_DIR, "报告中心.png"),
    "audit_log_page":         os.path.join(SCREENSHOT_DIR, "审计日志.png"),
    "knowledge_page":         os.path.join(SCREENSHOT_DIR, "知识库界面.png"),
    "knowledge_detail_modal": os.path.join(SCREENSHOT_DIR, "查看知识库条款具体内容.png"),
    "report_tab":             os.path.join(SCREENSHOT_DIR, "导出审查报告.png"),
    "create_doc_modal":       os.path.join(SCREENSHOT_DIR, "添加知识库文档.png"),
}

# ============================================================
# STYLE HELPERS
# ============================================================

def set_para_font(paragraph, eastasia="宋体", ascii_font="Times New Roman", size=12, bold=False, color=None, font_name=None):
    """Apply template-matching font: eastAsia + ascii pair, fixed size.
    Accepts legacy ``font_name=`` as alias for eastasia."""
    if font_name is not None:
        eastasia = font_name
    for run in paragraph.runs:
        run.font.size = Pt(size)
        run.bold = bold
        if color is not None:
            run.font.color.rgb = color
        rpr = run._element.get_or_add_rPr()
        rfont = rpr.find(qn("w:rFonts"))
        if rfont is None:
            rfont = OxmlElement("w:rFonts")
            rpr.append(rfont)
        rfont.set(qn("w:eastAsia"), eastasia)
        rfont.set(qn("w:ascii"), ascii_font)
        rfont.set(qn("w:hAnsi"), ascii_font)
        rfont.set(qn("w:cs"), ascii_font)


def add_cover_block(doc, role_title, role_subtitle, name, student_id, class_name):
    """Append the cover-page block (title + 课题名称/班级/学号/姓名/同组学生/指导教师/学校/日期)."""
    # Big title
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("人工智能综合设计报告")
    set_para_font(p, font_name="黑体", size=28, bold=True)
    p.paragraph_format.space_before = Pt(60)
    p.paragraph_format.space_after = Pt(40)

    # Subtitle: 分工角色
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(f"——{role_title}——")
    set_para_font(p, font_name="黑体", size=18, bold=True)
    p.paragraph_format.space_after = Pt(20)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(role_subtitle)
    set_para_font(p, font_name="黑体", size=14, bold=False)
    p.paragraph_format.space_after = Pt(80)

    # Cover info rows
    rows = [
        ("课题名称：", "大宗商品交易合同风险审查系统"),
        ("班    级：", class_name),
        ("学    号：", student_id),
        ("姓    名：", name),
        ("同组学生：", "罗勇、刘原野、刘仕婷"),
        ("指导教师：", "XXX 副教授"),
    ]
    for label, value in rows:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(f"{label}  {value}")
        set_para_font(p, font_name="宋体", size=14)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.left_indent = Cm(3)

    # School + date
    for line, font_name, size, bold in [
        ("", "宋体", 14, False),
        ("", "宋体", 14, False),
        ("中原工学院人工智能学院", "黑体", 18, True),
        ("2026年6月", "黑体", 18, True),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(line)
        set_para_font(p, font_name=font_name, size=size, bold=bold)
        p.paragraph_format.space_after = Pt(10)


def add_toc_section(doc, chapters):
    """Add 目录 heading and a hand-crafted TOC (since python-docx can't auto-update fields)."""
    # 目录 heading
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("目  录")
    set_para_font(p, eastasia="黑体", ascii_font="Times New Roman", size=18, bold=True)
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(20)

    # TOC entries: each chapter title + approximate page
    for chap in chapters:
        indent_cm = 0 if chap["level"] == 1 else (0.8 if chap["level"] == 2 else 1.6)
        p = doc.add_paragraph()
        run = p.add_run(chap["title"])
        size = 14 if chap["level"] == 1 else 12
        bold = chap["level"] == 1
        set_para_font(p, eastasia="黑体" if chap["level"] == 1 else "宋体",
                       ascii_font="Times New Roman", size=size, bold=bold)
        p.paragraph_format.left_indent = Cm(indent_cm)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(22)
        p.paragraph_format.space_after = Pt(2)
        # add tab + page number
        run2 = p.add_run("\t" + str(chap["page"]))
        set_para_font(p, eastasia="黑体" if chap["level"] == 1 else "宋体",
                       ascii_font="Times New Roman", size=size, bold=bold)


def page_break(doc):
    p = doc.add_paragraph()
    run = p.add_run()
    run.add_break(WD_BREAK.PAGE)


def add_chapter_heading(doc, text, level):
    """Add a chapter heading using template's Heading 1/2/3 styles.
    Template uses 16pt 黑体 for all heading levels; bold distinguishes H1-H3."""
    p = doc.add_paragraph(style=f"Heading {level}")
    run = p.add_run(text)
    bold = True  # template: Heading 2/3 are bold; Heading 1 also bold per visual style
    set_para_font(p, eastasia="黑体", ascii_font="Times New Roman", size=16, bold=bold)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    return p


def clean_md(text):
    """Strip Markdown emphasis from body text: **bold**, *italic*, `inline-code`."""
    import re
    # Remove **bold** (keep inner text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    # Remove *italic* (keep inner text)
    text = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"\1", text)
    # Remove `inline code` backticks (keep inner text)
    text = re.sub(r"`([^`\n]+?)`", r"\1", text)
    return text


def add_body(doc, text, indent_first=True, justify=True):
    """Add a body paragraph using '正文 + 首行缩进' style. Strips Markdown markers.
    Template uses 12pt 宋体, 21pt exact line spacing, ~24pt first-line indent (2 chars)."""
    text = clean_md(text)
    try:
        p = doc.add_paragraph(style="正文 + 首行缩进")
    except KeyError:
        p = doc.add_paragraph()
    run = p.add_run(text)
    set_para_font(p, eastasia="宋体", ascii_font="Times New Roman", size=12)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(21)
    p.paragraph_format.space_after = Pt(0)
    if justify:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if not indent_first:
        p.paragraph_format.first_line_indent = Pt(0)
    else:
        # 2-char indent at 12pt ≈ 24pt
        p.paragraph_format.first_line_indent = Pt(24)
    return p


def add_caption(doc, text, kind="表"):
    """Add a centered caption like '表1.1 拆分算法对比'.
    Template uses 12pt 黑体 bold, centered."""
    p = doc.add_paragraph()
    run = p.add_run(text)
    set_para_font(p, eastasia="黑体", ascii_font="Times New Roman", size=12, bold=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(21)


def _set_cell_border(cell, **kwargs):
    """Set borders on a cell. kwargs: top/left/bottom/right -> dict(sz, val, color)."""
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_borders = tc_pr.find(qn("w:tcBorders"))
    if tc_borders is None:
        tc_borders = OxmlElement("w:tcBorders")
        tc_pr.append(tc_borders)
    for edge in ("top", "left", "bottom", "right"):
        if edge in kwargs:
            tag = qn(f"w:{edge}")
            element = tc_borders.find(tag)
            if element is None:
                element = OxmlElement(f"w:{edge}")
                tc_borders.append(element)
            for k, v in kwargs[edge].items():
                element.set(qn(f"w:{k}"), str(v))


def add_data_table(doc, headers, rows, caption=None, col_widths_cm=None):
    """Insert a styled data table with caption above."""
    if caption:
        add_caption(doc, caption)
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Apply borders to all cells (template has no Table Grid style)
    border_kwargs = {"sz": "4", "val": "single", "color": "000000"}
    for row in table.rows:
        for c in row.cells:
            _set_cell_border(c, top=border_kwargs, left=border_kwargs,
                             bottom=border_kwargs, right=border_kwargs)

    # Header row
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(h)
        set_para_font(p, eastasia="黑体", ascii_font="Times New Roman", size=12, bold=True)
        hdr[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        # Light gray shading
        tc_pr = hdr[i]._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "D9E2F3")
        tc_pr.append(shd)

    # Data rows
    for r_idx, row_data in enumerate(rows, start=1):
        row = table.rows[r_idx].cells
        for c_idx, cell_text in enumerate(row_data):
            row[c_idx].text = ""
            p = row[c_idx].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx > 0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(cell_text))
            set_para_font(p, eastasia="宋体", ascii_font="Times New Roman", size=12)
            row[c_idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # Column widths
    if col_widths_cm:
        for row in table.rows:
            for c_idx, w in enumerate(col_widths_cm):
                row.cells[c_idx].width = Cm(w)
    return table


def add_figure(doc, image_path, caption_text, width_cm=14):
    """Insert an image with a centered caption below it."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(image_path, width=Cm(width_cm))
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    add_caption(doc, caption_text, kind="图")


def add_screenshot(doc, key, caption_text, width_cm=14):
    """Insert a real running screenshot from SCREENSHOTS dict by key."""
    path = SCREENSHOTS.get(key)
    if not path or not os.path.exists(path):
        add_body(doc, f"[截图缺失：{key}]")
        return
    add_figure(doc, path, caption_text, width_cm=width_cm)


def add_bullets(doc, items):
    """Insert a list with leading '• '. Template uses 12pt 宋体 with first-line indent 24pt."""
    for item in items:
        p = doc.add_paragraph()
        run = p.add_run("• " + item)
        set_para_font(p, eastasia="宋体", ascii_font="Times New Roman", size=12)
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(21)
        p.paragraph_format.space_after = Pt(0)


def add_code_block(doc, code_text, language="python"):
    """Insert a code block in monospace, light-shaded box.
    Uses Consolas 10.5pt to keep code readable at academic paper size."""
    try:
        p = doc.add_paragraph(style="Normal")
    except KeyError:
        p = doc.add_paragraph()
    run = p.add_run(code_text)
    rpr = run._element.get_or_add_rPr()
    rfont = OxmlElement("w:rFonts")
    rfont.set(qn("w:ascii"), "Consolas")
    rfont.set(qn("w:hAnsi"), "Consolas")
    rfont.set(qn("w:eastAsia"), "Consolas")
    rpr.append(rfont)
    run.font.size = Pt(10.5)
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(18)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    # Light gray background shading for whole paragraph
    pPr = p._element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F2F2F2")
    pPr.append(shd)


# ============================================================
# DIAGRAM GENERATORS (PIL)
# ============================================================

CJK_FONT = ImageFont.truetype(FONT_PATH, 16)
CJK_FONT_SMALL = ImageFont.truetype(FONT_PATH, 13)
CJK_FONT_LARGE = ImageFont.truetype(FONT_PATH, 20)


def _draw_box(draw, x1, y1, x2, y2, fill, outline, text, font=CJK_FONT, text_color=(0, 0, 0)):
    draw.rectangle([x1, y1, x2, y2], fill=fill, outline=outline, width=2)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = x1 + (x2 - x1 - tw) / 2
    ty = y1 + (y2 - y1 - th) / 2
    draw.text((tx, ty), text, font=font, fill=text_color)


def _draw_arrow(draw, x1, y1, x2, y2, color=(50, 50, 50)):
    draw.line([x1, y1, x2, y2], fill=color, width=2)
    # Arrowhead
    import math
    angle = math.atan2(y2 - y1, x2 - x1)
    ah_len = 8
    ax1 = x2 - ah_len * math.cos(angle - math.pi / 6)
    ay1 = y2 - ah_len * math.sin(angle - math.pi / 6)
    ax2 = x2 - ah_len * math.cos(angle + math.pi / 6)
    ay2 = y2 - ah_len * math.sin(angle + math.pi / 6)
    draw.polygon([(x2, y2), (ax1, ay1), (ax2, ay2)], fill=color)


def gen_architecture_diagram():
    """整体三层架构图."""
    W, H = 1200, 700
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)

    # Title
    d.text((W / 2 - 240, 10), "大宗商品交易合同风险审查系统 — 整体架构", font=CJK_FONT_LARGE, fill=(0, 0, 0))

    # Frontend layer
    _draw_box(d, 60, 80, W - 60, 200, "#E8F1FB", "#1F4E79",
              "", font=CJK_FONT)
    d.text((80, 95), "前端层 (Vue 3 + Vite + Pinia + Tailwind)", font=CJK_FONT, fill=(0, 0, 0))
    _draw_box(d, 100, 130, 380, 180, "#FFFFFF", "#1F4E79",
              "11 页面 + 20+ 组件\n（合同 / 审查 / 清单 / 报告 / 审计）", font=CJK_FONT_SMALL)
    _draw_box(d, 420, 130, 700, 180, "#FFFFFF", "#1F4E79",
              "7 个 Pinia Store\n（user / contracts / review / checklist ...）", font=CJK_FONT_SMALL)
    _draw_box(d, 740, 130, 1140, 180, "#FFFFFF", "#1F4E79",
              "SSE 客户端 (EventSource)\n+ REST API 封装", font=CJK_FONT_SMALL)

    # Backend layer
    _draw_box(d, 60, 230, W - 60, 460, "#FFF4E5", "#C65911", "", font=CJK_FONT)
    d.text((80, 245), "后端层 (Python 3.13 + FastAPI + LangChain)", font=CJK_FONT, fill=(0, 0, 0))

    _draw_box(d, 100, 290, 580, 440, "#FFFFFF", "#C65911",
              "后端 1：智能审查管线\n\n"
              "• RAG 双路检索 (BM25 + Chroma)\n"
              "• RRF 融合 + qwen3-rerank 重排序\n"
              "• DeepSeek Chat 结构化审查\n"
              "• SSE 流式推送 + 角色清单", font=CJK_FONT_SMALL)

    _draw_box(d, 620, 290, 1140, 440, "#FFFFFF", "#C65911",
              "后端 2：业务基础设施\n\n"
              "• 合同 CRUD + 文本/文件上传\n"
              "• 条款拆分引擎 (正则+关键词)\n"
              "• 知识库管理 + Chroma 索引\n"
              "• 报告导出 (md/docx) + 审计", font=CJK_FONT_SMALL)

    # Data layer
    _draw_box(d, 60, 490, W - 60, 640, "#E8F5E9", "#2E7D32", "", font=CJK_FONT)
    d.text((80, 505), "数据层 (Mock JSON + Chroma 向量库)", font=CJK_FONT, fill=(0, 0, 0))
    _draw_box(d, 100, 540, 350, 620, "#FFFFFF", "#2E7D32",
              "Mock JSON\n\ncontracts / clauses\nreview_*/ checklists\nknowledge_*/ reports", font=CJK_FONT_SMALL)
    _draw_box(d, 380, 540, 700, 620, "#FFFFFF", "#2E7D32",
              "Chroma 向量库\n\ntext-embedding-v2\n68 chunks / 13 文档", font=CJK_FONT_SMALL)
    _draw_box(d, 730, 540, 1140, 620, "#FFFFFF", "#2E7D32",
              "DashScope + DeepSeek\n\n• text-embedding-v2 嵌入\n• qwen3-rerank 重排\n• DeepSeek Chat 对话", font=CJK_FONT_SMALL)

    # Arrows
    _draw_arrow(d, 600, 215, 340, 285)   # frontend -> backend1
    _draw_arrow(d, 600, 215, 870, 285)   # frontend -> backend2
    _draw_arrow(d, 340, 455, 220, 535)   # backend1 -> data
    _draw_arrow(d, 870, 455, 510, 535)   # backend2 -> data
    _draw_arrow(d, 870, 455, 940, 535)   # backend2 -> LLM svc

    path = os.path.join(TMP_DIR, "architecture.png")
    img.save(path, "PNG")
    return path


def gen_rag_pipeline_diagram():
    """RAG 双路检索 + 融合 + 重排 + LLM 审查 管线图."""
    W, H = 1400, 500
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((W / 2 - 240, 10), "RAG 智能审查管线（后端 1）", font=CJK_FONT_LARGE, fill=(0, 0, 0))

    # Input
    _draw_box(d, 30, 200, 200, 290, "#FFE0B2", "#E65100",
              "合同条款\n(文本)", font=CJK_FONT)
    # BM25
    _draw_box(d, 250, 130, 470, 220, "#E1F5FE", "#0277BD",
              "BM25 检索\n（关键词精确匹配）", font=CJK_FONT_SMALL)
    # Chroma
    _draw_box(d, 250, 270, 470, 360, "#E1F5FE", "#0277BD",
              "Chroma 检索\n（语义相似度）", font=CJK_FONT_SMALL)
    # RRF
    _draw_box(d, 540, 200, 740, 290, "#F3E5F5", "#6A1B9A",
              "RRF 融合\n(k=60)", font=CJK_FONT)
    # Rerank
    _draw_box(d, 810, 200, 1010, 290, "#FFF9C4", "#F57F17",
              "qwen3-rerank\n重排序", font=CJK_FONT)
    # Prompt
    _draw_box(d, 1080, 200, 1240, 290, "#E8F5E9", "#2E7D32",
              "Prompt 组装\n(条款+证据)", font=CJK_FONT_SMALL)
    # LLM
    _draw_box(d, 1290, 200, 1390, 290, "#FFEBEE", "#C62828",
              "DeepSeek\nChat", font=CJK_FONT_SMALL)

    # Output
    _draw_box(d, 540, 380, 1010, 470, "#F5F5F5", "#424242",
              "结构化审查结果\n风险等级 / 问题说明 / 修改建议 / 证据来源", font=CJK_FONT)

    # Arrows
    _draw_arrow(d, 200, 245, 250, 175)    # input -> BM25
    _draw_arrow(d, 200, 245, 250, 315)    # input -> Chroma
    _draw_arrow(d, 470, 175, 540, 235)    # BM25 -> RRF
    _draw_arrow(d, 470, 315, 540, 255)    # Chroma -> RRF
    _draw_arrow(d, 740, 245, 810, 245)    # RRF -> Rerank
    _draw_arrow(d, 1010, 245, 1080, 245)  # Rerank -> Prompt
    _draw_arrow(d, 1240, 245, 1290, 245)  # Prompt -> LLM
    _draw_arrow(d, 640, 290, 640, 380)    # RRF -> Output (parallel path)

    path = os.path.join(TMP_DIR, "rag_pipeline.png")
    img.save(path, "PNG")
    return path


def gen_business_flow_diagram():
    """合同生命周期业务流程图."""
    W, H = 1400, 500
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((W / 2 - 280, 10), "合同全生命周期业务流程（后端 2）", font=CJK_FONT_LARGE, fill=(0, 0, 0))

    stages = [
        ("① 合同录入", "POST /contracts\n文本 / 文件上传"),
        ("② 条款拆分", "正则分段\n+ 关键词评分"),
        ("③ 知识库匹配", "条款类型 → 知识"),
        ("④ 智能审查", "调用后端 1\nSSE 流式输出"),
        ("⑤ 角色核验", "人工复核 + 清单"),
        ("⑥ 报告导出", "Markdown / Word"),
        ("⑦ 审计留痕", "追加 8 类事件"),
    ]
    x = 30
    box_w = 175
    gap = 15
    for i, (title, sub) in enumerate(stages):
        _draw_box(d, x, 150, x + box_w, 290, "#FFFFFF", "#1F4E79",
                  "", font=CJK_FONT)
        d.text((x + 12, 165), title, font=CJK_FONT, fill=(0, 0, 0))
        d.text((x + 12, 210), sub, font=CJK_FONT_SMALL, fill=(80, 80, 80))
        if i < len(stages) - 1:
            _draw_arrow(d, x + box_w, 220, x + box_w + gap, 220)
        x += box_w + gap

    # Bottom annotations
    _draw_box(d, 30, 350, 700, 470, "#FFF8E1", "#FF8F00",
              "数据落盘\n\n"
              "• contracts.json  合同元信息\n"
              "• clauses.json    拆分后的条款 (369 条)\n"
              "• 拆分结果直接喂给后端 1 审查管线", font=CJK_FONT_SMALL)
    _draw_box(d, 720, 350, 1390, 470, "#E8F5E9", "#2E7D32",
              "合规闭环\n\n"
              "• report_tasks.json  报告任务状态\n"
              "• reports/*.md|docx  生成的文件\n"
              "• audit_logs.json    8 类事件追加写入\n"
              "• 合同删除：级联 6 类关联数据，审计保留", font=CJK_FONT_SMALL)

    path = os.path.join(TMP_DIR, "business_flow.png")
    img.save(path, "PNG")
    return path


def gen_frontend_architecture_diagram():
    """前端架构图."""
    W, H = 1400, 700
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((W / 2 - 220, 10), "前端架构（Vue 3.5 + Vite 6）", font=CJK_FONT_LARGE, fill=(0, 0, 0))

    # Router
    _draw_box(d, 30, 80, 1370, 160, "#E3F2FD", "#1565C0",
              "", font=CJK_FONT)
    d.text((50, 95), "vue-router 4  —  7 条路由", font=CJK_FONT, fill=(0, 0, 0))
    routes = ["/contracts", "/contracts/new", "/contracts/:id",
              "/knowledge", "/reports", "/audit-logs", "/login"]
    rx = 50
    for r in routes:
        _draw_box(d, rx, 130, rx + 170, 155, "#FFFFFF", "#1565C0", r, font=CJK_FONT_SMALL)
        rx += 180

    # Pages
    _draw_box(d, 30, 200, 1370, 280, "#FFF3E0", "#E65100",
              "", font=CJK_FONT)
    d.text((50, 215), "Views — 11 页面（按业务线分组）", font=CJK_FONT, fill=(0, 0, 0))
    page_groups = [
        ("合同管理", "ContractList / New / Detail"),
        ("智能审查", "ReviewTab + 进度条"),
        ("清单核验", "ChecklistTab + RoleTab"),
        ("报告中心", "ReportsTab + ReportsPage"),
        ("知识库", "KnowledgePage"),
        ("审计", "AuditLogPage"),
    ]
    px = 50
    pw = 215
    for title, sub in page_groups:
        _draw_box(d, px, 245, px + pw, 275, "#FFFFFF", "#E65100", "", font=CJK_FONT)
        d.text((px + 8, 250), title, font=CJK_FONT, fill=(0, 0, 0))
        d.text((px + 8, 270), sub, font=CJK_FONT_SMALL, fill=(80, 80, 80))
        px += pw + 5

    # Components
    _draw_box(d, 30, 320, 1370, 430, "#F3E5F5", "#6A1B9A",
              "", font=CJK_FONT)
    d.text((50, 335), "Components — 20+ 通用组件", font=CJK_FONT, fill=(0, 0, 0))
    components = [
        "ContractCard", "ClausePanel", "ReviewProgressBar",
        "ReviewDetailPanel", "ChecklistRow", "RoleTabNav",
        "ReportCard", "SearchBar", "AuditFilterBar",
        "CreateDocModal", "DocDetailModal", "KnowledgeDocCard",
    ]
    cx = 50
    cw = 108
    for c in components:
        _draw_box(d, cx, 380, cx + cw, 420, "#FFFFFF", "#6A1B9A", c, font=CJK_FONT_SMALL)
        cx += cw + 5

    # Stores + Utils
    _draw_box(d, 30, 470, 880, 600, "#E8F5E9", "#2E7D32",
              "", font=CJK_FONT)
    d.text((50, 485), "Pinia Stores — 7 个", font=CJK_FONT, fill=(0, 0, 0))
    stores = ["user", "contracts", "review", "checklist", "knowledge", "reports", "audit"]
    sx = 50
    sw = 110
    for s in stores:
        _draw_box(d, sx, 525, sx + sw, 565, "#FFFFFF", "#2E7D32", s, font=CJK_FONT_SMALL)
        sx += sw + 5
    d.text((50, 580), "utils/ — api.js (fetch)  ·  sse.js (EventSource, 心跳/重连)", font=CJK_FONT_SMALL, fill=(80, 80, 80))

    # Build & Tech
    _draw_box(d, 910, 470, 1370, 600, "#FFF9C4", "#F57F17",
              "", font=CJK_FONT)
    d.text((930, 485), "构建 / 样式 / 图标", font=CJK_FONT, fill=(0, 0, 0))
    d.text((930, 525), "• Vite 6.4 — 1583+ modules, 零错误", font=CJK_FONT_SMALL)
    d.text((930, 555), "• Tailwind 3.4 — 工具类 + 毛玻璃主题", font=CJK_FONT_SMALL)
    d.text((930, 585), "• Phosphor Icons — 100+ 图标", font=CJK_FONT_SMALL)

    # Footer
    _draw_box(d, 30, 620, 1370, 680, "#ECEFF1", "#37474F",
              "Vite Dev Server  →  http://127.0.0.1:5173    |    API Base  →  http://127.0.0.1:8000    |    EventSource  →  /api/review-tasks/{id}/events",
              font=CJK_FONT_SMALL)

    path = os.path.join(TMP_DIR, "frontend_architecture.png")
    img.save(path, "PNG")
    return path


def gen_comparison_chart(values, labels, title, out_name, legend=("Chroma-Only", "BM25+RRF+Rerank")):
    """Simple bar chart. values may be a single list (one series) or list-of-lists (multi-series)."""
    W, H = 900, 500
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((W / 2 - len(title) * 10, 15), title, font=CJK_FONT_LARGE, fill=(0, 0, 0))

    # Normalize values to list-of-lists
    if values and not isinstance(values[0], (list, tuple)):
        values = [values]
    n_groups = len(labels)
    n_series = len(values)
    group_w = 200
    bar_w = 50
    chart_left = 110
    chart_h = H - 70 - 60
    chart_top = 70
    chart_bottom = chart_top + chart_h
    chart_right = chart_left + n_groups * group_w

    d.line([(chart_left, chart_top), (chart_left, chart_bottom),
            (chart_right, chart_bottom)], fill=(0, 0, 0), width=2)

    flat_max = max(max(s) for s in values)
    max_v = flat_max * 1.2

    # y-axis ticks
    for i in range(0, 6):
        v = max_v * i / 5
        y = chart_bottom - chart_h * i / 5
        d.line([(chart_left - 5, y), (chart_left, y)], fill=(0, 0, 0), width=1)
        d.text((chart_left - 65, y - 8), f"{v:.2f}", font=CJK_FONT_SMALL, fill=(0, 0, 0))

    colors = ["#1F77B4", "#FF7F0E", "#2CA02C"]

    for gi in range(n_groups):
        gx = chart_left + gi * group_w + 30
        for si in range(n_series):
            v = values[si][gi]
            h = chart_h * v / max_v
            x = gx + si * (bar_w + 4)
            y = chart_bottom - h
            d.rectangle([x, y, x + bar_w, chart_bottom], fill=colors[si % 3], outline=(0, 0, 0))
            d.text((x + 5, y - 20), f"{v:.3f}", font=CJK_FONT_SMALL, fill=(0, 0, 0))

    # x labels
    for gi, label in enumerate(labels):
        x = chart_left + gi * group_w + group_w / 2 - 30
        d.text((x, chart_bottom + 10), label, font=CJK_FONT_SMALL, fill=(0, 0, 0))

    # legend
    lx = chart_left + 30
    for si in range(n_series):
        d.rectangle([lx, chart_top - 30, lx + 18, chart_top - 12], fill=colors[si % 3])
        d.text((lx + 22, chart_top - 28), legend[si] if si < len(legend) else f"Series {si+1}",
               font=CJK_FONT_SMALL)
        lx += 180

    path = os.path.join(TMP_DIR, out_name)
    img.save(path, "PNG")
    return path


def gen_clause_split_diagram():
    """条款拆分算法示意."""
    W, H = 1200, 500
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((W / 2 - 220, 10), "条款拆分混合算法（后端 2）", font=CJK_FONT_LARGE, fill=(0, 0, 0))

    # Input
    _draw_box(d, 30, 180, 280, 320, "#FFE0B2", "#E65100",
              "合同原文\n（连续段落）", font=CJK_FONT)
    # Stage 1: Regex
    _draw_box(d, 330, 130, 600, 230, "#E1F5FE", "#0277BD",
              "阶段 1：正则分段\n\n第N条 / 第N章 / Article N\n等 8 类锚点正则", font=CJK_FONT_SMALL)
    # Stage 2: Keywords
    _draw_box(d, 330, 270, 600, 370, "#E1F5FE", "#0277BD",
              "阶段 2：关键词评分\n\n7 品类 × 18 风险维度\n关键词 → 段落重打分", font=CJK_FONT_SMALL)
    # Merge
    _draw_box(d, 660, 200, 880, 300, "#F3E5F5", "#6A1B9A",
              "段落融合\n（相邻相似段合并）", font=CJK_FONT_SMALL)
    # Output
    _draw_box(d, 930, 180, 1170, 320, "#E8F5E9", "#2E7D32",
              "条款数组\n\n{idx, type,\ntext, score}", font=CJK_FONT)

    _draw_arrow(d, 280, 250, 330, 180)
    _draw_arrow(d, 280, 250, 330, 320)
    _draw_arrow(d, 600, 180, 660, 230)
    _draw_arrow(d, 600, 320, 660, 270)
    _draw_arrow(d, 880, 250, 930, 250)

    path = os.path.join(TMP_DIR, "clause_split.png")
    img.save(path, "PNG")
    return path


def gen_perf_chart():
    """审查性能对比图 (3 个阶段)."""
    W, H = 900, 500
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((W / 2 - 220, 10), "审查性能演进 (41 条款耗时)", font=CJK_FONT_LARGE, fill=(0, 0, 0))

    margin_l, margin_b = 90, 60
    margin_t, margin_r = 70, 30
    chart_w = W - margin_l - margin_r
    chart_h = H - margin_t - margin_b

    d.line([(margin_l, margin_t), (margin_l, margin_t + chart_h),
            (margin_l + chart_w, margin_t + chart_h)], fill=(0, 0, 0), width=2)

    stages = ["Week1 串行", "Week1 异步存储", "Week1 并发审查"]
    values = [230, 51, 25]
    max_v = max(values) * 1.2

    bar_w = chart_w / (len(values) * 1.5)
    gap = bar_w / 2
    colors = ["#D32F2F", "#F57C00", "#388E3C"]

    for i in range(0, 6):
        v = max_v * i / 5
        y = margin_t + chart_h - chart_h * i / 5
        d.line([(margin_l - 5, y), (margin_l, y)], fill=(0, 0, 0), width=1)
        d.text((margin_l - 60, y - 8), f"{int(v)}s", font=CJK_FONT_SMALL, fill=(0, 0, 0))

    for i, v in enumerate(values):
        x = margin_l + 40 + i * (bar_w + gap)
        h = chart_h * v / max_v
        y = margin_t + chart_h - h
        d.rectangle([x, y, x + bar_w, margin_t + chart_h], fill=colors[i], outline=(0, 0, 0))
        d.text((x + bar_w / 2 - 18, y - 24), f"{v}s", font=CJK_FONT_SMALL, fill=(0, 0, 0))

    for i, label in enumerate(stages):
        x = margin_l + 40 + i * (bar_w + gap)
        d.text((x + 5, margin_t + chart_h + 10), label, font=CJK_FONT_SMALL, fill=(0, 0, 0))

    path = os.path.join(TMP_DIR, "perf_chart.png")
    img.save(path, "PNG")
    return path


# ============================================================
# COMMON CONTENT (used by all three reports)
# ============================================================

COMMON_BACKGROUND = """
大宗商品交易是国民经济的重要支柱，涵盖钢铁、煤炭、铁矿石、有色金属、化工品、农产品等多个品类，单笔合同金额通常高达数百万至数千万元。合同条款中蕴含的价格、品质、交付、结算、违约等风险点高度专业化，传统人工审查存在三大痛点：

（1）审查效率低：一份完整的合同往往包含数十条至上百条条款，法务人员逐条阅读、识别风险、撰写修改建议，单份耗时可达数小时甚至数天，难以应对大批量合同并行审查的需求。

（2）标准不统一：不同法务人员的经验差异导致同一合同可能给出不同风险评级；不同企业、不同品类（钢铁 vs 化工 vs 农产品）的风险侧重点也不同，缺乏统一的审查标准与可量化依据。

（3）知识沉淀难：审查经验散落在个人脑中或离线文档中，新人培养周期长；与现行法律法规、行业指引（如国资委"十不准"、商务部贸易指引、T/GXDSL 233-2025 等）的对齐工作量大，且法规更新后难以及时同步。

随着大语言模型（LLM）和检索增强生成（RAG）技术的成熟，将 LLM 的语义理解能力与行业知识库结合，构建智能合同风险审查系统成为可行路径。本课题"大宗商品交易合同风险审查系统"正是围绕上述行业痛点，面向答辩展示交付一个端到端可运行的 MVP 系统，覆盖合同录入、条款拆分、RAG 知识库构建、智能风险审查、角色清单核验、报告导出与审计留痕全流程。
"""


COMMON_GOALS = """
本项目的研究目标是构建一个完整的大宗商品交易合同智能风险审查系统，实现以下核心功能：

1.合同录入与条款拆分：支持 .txt / .docx / .pdf 三种格式上传，自动按章节结构与关键词词典拆分为结构化条款列表。

2.基于 RAG 的智能风险审查：构建 7 品类 18 风险维度的知识库，通过双路检索 + RRF 融合 + 重排序召回 top-3 证据，驱动 LLM 输出结构化 JSON 风险评级（高/中/低/无明显风险）、问题说明、修改建议与证据来源。

3.三角色清单生成与人工核验：审查同步为法务、采购、财务三类角色生成待办清单项，支持行内确认/备注与角色权限校验。

4.报告导出与审计留痕：异步生成 Markdown 简洁版与 Word 完整版报告，全流程 8 类审计事件追加写入。

研究内容涵盖：RAG 双路检索管道的设计与优化、LLM 结构化审查 Prompt 工程、视觉/语义证据的融合策略、异步存储与并发调度、前后端分离架构与 SSE 实时流、角色权限控制与审计合规闭环。
"""

COMMON_DESIGN = """
系统采用前后端分离的三人协作架构，按技术层级横向拆分为"前端全栈体验 + 后端业务基础设施 + 后端智能审查管线"三个对等模块，整体技术架构如附图所示。

**（1）前端层（Vue 3.5 + Vite 6 + Pinia + Tailwind 3.4 + vue-router 4）**：负责用户交互与可视化展示，包括 11 个页面、20+ 通用组件、7 个 Pinia 状态管理 store，以及对 SSE 事件流的封装（EventSource + 心跳 + 断线重连）。构建工具链使用 Vite 6.4，输出 1583+ modules，零编译错误。

**（2）后端层（Python 3.13 + FastAPI + LangChain + Chroma）**：按职责拆分为两个对等模块。

- *后端 1（智能审查管线）*：负责 RAG 双路检索（BM25 + Chroma）、RRF 融合、qwen3-rerank 重排序、DeepSeek Chat 结构化审查、SSE 实时事件推送与角色清单生成。
- *后端 2（业务基础设施）*：负责合同 CRUD、条款拆分引擎、报告导出（Markdown / Word）、审计日志、知识库管理与 Chroma 索引。

**（3）数据层**：MVP 阶段不引入业务数据库，统一使用 Mock JSON 文件（contracts / clauses / review_* / checklists / reports / audit_logs / knowledge_documents / users）作为持久化层，外加 Chroma 向量库承载 RAG 知识库的 68 个语义分块（来自 13 份知识文档）。

系统部署运行在后端 127.0.0.1:8000 与前端 127.0.0.1:5173 的本地双进程模式下，源代码仓库地址：{repo}。
""".strip()


COMMON_DESIGN_INTERFACES = [
    ["接口", "提供方", "消费方", "形态"],
    ["合同 + 条款数据", "后端 2", "后端 1 / 前端", "REST API"],
    ["审查结果 + 角色清单", "后端 1", "后端 2（报告）/ 前端", "REST API + SSE"],
    ["SSE 事件流", "后端 1", "前端", "state_sync / progress_update / clause_completed / task_completed"],
    ["Pydantic Schema", "共享", "全员", "schemas/ 目录"],
    ["Mock 数据格式", "共享", "全员", "统一 AsyncMockDataStore 接口"],
]


def common_chapter_1(doc):
    """第 1 章 引言 + 第 2 章 相关技术与理论基础 (前半) — 通用部分."""
    add_chapter_heading(doc, "第1章  引言", 1)

    add_chapter_heading(doc, "1.1 项目背景与意义", 2)
    for para in COMMON_BACKGROUND.strip().split("\n\n"):
        para = para.strip()
        if not para:
            continue
        add_body(doc, para)

    add_chapter_heading(doc, "1.2 研究目标与内容", 2)
    for para in COMMON_GOALS.strip().split("\n\n"):
        para = para.strip()
        if not para:
            continue
        add_body(doc, para)


def common_architecture_section(doc, role_label):
    """第 3 章 3.1 系统总体架构 + 3.4 协作接口 — 通用部分."""
    add_chapter_heading(doc, "3.1 系统总体架构", 2)
    add_body(doc, f"本系统（{role_label}视角）采用前后端分离的 B/S 架构，总体分为三层：")
    add_bullets(doc, [
        "前端展示层（Vue 3 + Vite）：负责用户交互界面，包括会话管理、图片上传预览、流式消息渲染、合同卡片展示。通过 Pinia 管理全局状态，使用原生 EventSource API 读取 SSE 流。",
        "后端服务层（FastAPI + LangChain + Chroma）：负责核心业务逻辑，包括 RAG 检索管道、LLM 审查引擎、SSE 事件管理、角色权限校验。以 RESTful API + SSE 流的形式对外提供服务。",
        "模型与数据层：包括 DashScope（千问嵌入 + 重排序）、DeepSeek（云端 LLM 推理）、ChromaDB（本地向量数据库）、Mock JSON 文件（业务数据持久化）。",
    ])
    arch_img = gen_architecture_diagram()
    add_figure(doc, arch_img, "图3.1  系统整体三层架构（前端 + 后端 + 数据）", width_cm=15)

    add_body(doc, "三个模块之间的关键协作接口约定如下表所示，所有接口均以 Pydantic Schema 契约形式在 backend/app/schemas/ 目录统一定义。")
    add_data_table(
        doc,
        COMMON_DESIGN_INTERFACES[0],
        COMMON_DESIGN_INTERFACES[1:],
        caption="表3.1  关键协作接口",
        col_widths_cm=[4.5, 2.5, 4.0, 5.5],
    )

    add_body(doc, f"系统部署运行在后端 127.0.0.1:8000 与前端 127.0.0.1:5173 的本地双进程模式下，源代码仓库地址：{REPO_URL}。")


def common_chapter_2_intro(doc):
    """第 2 章 第 2 章 引言段（每个角色的子领域不同，引言根据角色定制）."""
    pass  # 内容由各角色的 chapter_2_* 函数填充


def common_appendix_repo_link(doc):
    """附录末尾追加仓库链接."""
    add_chapter_heading(doc, "附录B：项目仓库与运行说明", 2)
    add_body(doc, f"源代码仓库地址：{REPO_URL}")
    add_body(doc, "克隆与运行步骤（以 dev 分支为例）：")
    add_bullets(doc, [
        "git clone " + REPO_URL,
        "cd da-zong-project && git checkout dev",
        "cd backend && cp .env.example .env  # 编辑 .env 填入千问 API Key 与 DeepSeek API Key",
        "uv sync --dev",
        "uvicorn app.main:app --reload --host 127.0.0.1 --port 8000",
        "另开终端：cd frontend && pnpm install && pnpm dev --host 127.0.0.1 --port 5173",
    ])
    add_body(doc, "访问入口：API 文档 http://127.0.0.1:8000/docs ，前端 http://127.0.0.1:5173 。")


# ============================================================
# BACKEND 1 — INTELLIGENT REVIEW PIPELINE
# ============================================================

def backend1_content(doc):
    """后端 1 — 智能审查管线 报告全部内容."""
    # ---------- 第 2 章 数据探索 ----------
    add_chapter_heading(doc, "第2章  数据探索", 1)

    add_body(doc, "本章面向 RAG 检索任务对可用数据进行系统性探索，重点回答三个问题：(1) 知识库语料的体量与品类覆盖情况；(2) 嵌入模型与重排序模型的选择与对比；(3) 评测数据的构造与典型查询样例分布。")

    add_chapter_heading(doc, "2.1 知识库语料探索", 2)
    add_body(doc, "系统启动时通过 expand_kb_v2.py 一键索引脚本将 backend/knowledge_imports/ 下的全部文档推送到 Chroma 向量库，截至当前版本共有 13 份知识文档，覆盖 7 类大宗商品品类专章 + 12 篇通用法规/合规/民法典/定价/担保等综合类文档。")
    add_data_table(
        doc,
        ["品类", "文档编号", "主题", "分块数"],
        [
            ["钢材", "KD-0004", "钢材贸易风险审查要点", "5"],
            ["化工品", "KD-0014", "化工品贸易合规审查", "5"],
            ["有色金属", "KD-0015", "有色金属点价与升贴水条款", "5"],
            ["铁矿石", "KD-0016", "铁矿石品位扣款与滞期费", "5"],
            ["天然橡胶", "KD-0017", "天然橡胶保质期与运输条款", "5"],
            ["铜精矿", "KD-0018", "铜精矿 LME 品牌注册与质检", "5"],
            ["大豆", "KD-0019", "大豆进口 CBOT 点价与 GMO 证书", "5"],
            ["通用法规", "KD-0010~0013, 其他", "国资委十不准 / 民法典 / 仓单管理 / 全生命周期管理 / 定价指引等", "32"],
        ],
        caption="表2.1  知识库语料清单（13 文档 / 68 chunks）",
        col_widths_cm=[2.5, 2.5, 7.5, 2.5],
    )

    add_chapter_heading(doc, "2.2 嵌入模型与重排序模型选型", 2)
    add_body(doc, "嵌入模型选用阿里云千问 DashScope 的 text-embedding-v2，理由：(1) 对中文合同文本友好，向量维度 1536；(2) 与 qwen3-rerank 共享同一生态，便于 API Key 与配额统一管理；(3) 经实测对民法典条款、贸易术语、合同标准条款等长尾语义召回率优于开源 bge-small-zh。重排序模型选用 qwen3-rerank（原计划使用 gte-rerank 但 DashScope 不支持，已切换）。")
    add_bullets(doc, [
        "text-embedding-v2：1536 维，DashScope 托管，按 token 计费",
        "qwen3-rerank：DashScope 重排序 API，输入候选列表返回相关性分数",
        "DeepSeek Chat：对话生成，OpenAI 兼容接口，结构化 JSON 输出",
        "BM25 检索器：本地 rank_bm25 库，中文按字符 + 连续字母数字分词",
    ])

    add_chapter_heading(doc, "2.3 评测样本构造", 2)
    add_body(doc, "为系统化对比 Chroma-Only 与 BM25+RRF+Rerank 两套检索方案，手工构造了 12 条评测 query（涵盖价格条款、品质条款、交付条款、违约条款、合规条款 5 大风险维度，每条 query 标注 ground-truth 文档编号），用于计算 MRR 与 Hit@3 等指标。")

    # ---------- 第 3 章 数据预处理 ----------
    add_chapter_heading(doc, "第3章  数据预处理", 1)
    add_body(doc, "本章说明 RAG 管线中三个关键的数据预处理步骤：文本分块策略、BM25 分词、嵌入向量化。三个步骤分别对应离线索引阶段（文档写入 Chroma）和在线检索阶段（query 编码 → 双路召回 → 融合 → 重排）。")

    add_chapter_heading(doc, "3.1 文本分块策略", 2)
    add_body(doc, "知识文档使用 LangChain 的 RecursiveCharacterTextSplitter，按 [\"\\n\\n\", \"\\n\", \"。\", \"；\", \" \", \"\"] 优先级递归切分，chunk_size=500 字符，chunk_overlap=50 字符。合同条款本身不需要再切分——条款拆分在后端 2 完成，单条条款长度通常在 50~500 字之间，与 chunk_size 相当，可直接作为 query 文本。")
    split_img = gen_clause_split_diagram()
    add_figure(doc, split_img, "图3.1  条款拆分与文本分块协同关系", width_cm=14)

    add_chapter_heading(doc, "3.2 BM25 分词", 2)
    add_body(doc, "LangChain 自带的 BM25Retriever 不返回 bm25_score 字段，无法直接参与 RRF 融合。因此改用 rank_bm25.BM25Okapi 自行实现分词器：中文逐字切分，英文按连续字母数字序列切分，过滤停用词。")

    add_chapter_heading(doc, "3.3 嵌入向量化", 2)
    add_body(doc, "文档分块通过 DashScopeEmbeddings 批量调用 text-embedding-v2 接口，每批次 16 条；在线检索时单条 query 调用一次。Chroma 自动持久化嵌入向量到本地 sqlite，路径 backend/chroma/chroma.sqlite3。")

    # ---------- 第 4 章 模型构建 ----------
    add_chapter_heading(doc, "第4章  模型构建", 1)
    add_body(doc, "本章构建 RAG 智能审查模型的完整算法链路：双路检索 → RRF 融合 → qwen3-rerank 重排序 → DeepSeek Chat 结构化审查 → SSE 实时事件推送。每个子模块通过 LangChain Retriever 接口串联，可独立替换与测试。")

    add_chapter_heading(doc, "4.1 RAG 双路检索", 2)
    rag_img = gen_rag_pipeline_diagram()
    add_figure(doc, rag_img, "图4.1  RAG 双路检索 + 融合 + 重排序 + LLM 审查管线", width_cm=15)
    add_body(doc, "检索阶段并行启动 BM25（关键词精确匹配）与 Chroma（语义相似度）两条召回路径，各返回 top-10 候选。两条路径独立失败时自动降级到可用路径。")
    add_code_block(doc, """# rag/retrievers.py —— 双路检索器
class BM25Retriever:
    def __init__(self, docs):
        tokenized = [list(jieba_cut(d.page_content)) for d in docs]
        self.bm25 = BM25Okapi(tokenized)

    def retrieve(self, query, k=10):
        scores = self.bm25.get_scores(list(jieba_cut(query)))
        top_idx = np.argsort(scores)[::-1][:k]
        return [(docs[i], float(scores[i])) for i in top_idx]

class ChromaRetriever:
    def __init__(self, vs):
        self.vs = vs  # Chroma 向量库

    def retrieve(self, query, k=10):
        results = self.vs.similarity_search_with_score(query, k=k)
        return [(doc, 1.0 / (1.0 + score)) for doc, score in results]""")

    add_chapter_heading(doc, "4.2 RRF 融合", 2)
    add_body(doc, "Reciprocal Rank Fusion (RRF) 是一种无需调参的排序融合方法，对每条候选文档的多个排名按公式 score = Σ 1/(k + rank_i) 求和，k=60 为标准超参。本系统对 BM25 与 Chroma 两个排名融合，去重并保留来源标记。")
    add_code_block(doc, """# rag/fusion.py
def rrf_fuse(rankings, k=60):
    fused = defaultdict(float)
    sources = defaultdict(list)
    for retriever_name, ranked_list in rankings.items():
        for rank, (doc, _) in enumerate(ranked_list, start=1):
            doc_id = doc.metadata.get("source", str(id(doc)))
            fused[doc_id] += 1.0 / (k + rank)
            sources[doc_id].append(retriever_name)
    return sorted(fused.items(), key=lambda x: -x[1])[:20]""")

    add_chapter_heading(doc, "4.3 qwen3-rerank 重排序", 2)
    add_body(doc, "RRF 融合后取 top-20 候选送入 DashScope qwen3-rerank 重排序，截断保留 top-3 作为最终证据。重排序模型能更好捕捉 query 与文档之间的语义相关性，避免 BM25 仅看词频、Chroma 仅看嵌入相似度的局限性。")

    add_chapter_heading(doc, "4.4 DeepSeek Chat 结构化审查", 2)
    add_body(doc, "将条款文本 + 重排序后的 top-3 证据组装进 PromptTemplate，调用 DeepSeek Chat（OpenAI 兼容接口）生成结构化 JSON 输出：风险等级（高/中/低/无明显风险）、问题说明、修改建议、证据来源。Prompt 强制要求 LLM 只在 evidence 字段中引用已检索到的文档编号，杜绝幻觉。")

    add_code_block(doc, """# services/review_service.py
REVIEW_PROMPT = ChatPromptTemplate.from_template(\"\"\"
你是大宗商品交易合同的风险审查专家。请基于以下条款文本与检索到的知识证据，
输出结构化 JSON 风险审查结果。

【条款】{clause}

【证据】{evidence}

【输出格式】{{
  "risk_level": "高/中/低/无明显风险",
  "issue": "问题说明 (50 字内)",
  "suggestion": "修改建议 (80 字内)",
  "evidence_ids": ["KD-XXXX", ...]
}}
\"\"\")""")

    add_chapter_heading(doc, "4.5 SSE 流式事件推送", 2)
    add_body(doc, "审查任务通过 asyncio.create_task 异步执行，每完成一条条款即通过 asyncio.Queue 向订阅者推送 clause_completed 事件，包含该条的 risk_level / issue / suggestion / evidence / role_checklist。前端 EventSource 接收后实时更新进度条与条款卡片。")
    add_body(doc, "SSE 服务封装在 services/sse_service.py 中，提供 SseManager 单例管理全部订阅者：每个 review_task_id 对应一组 asyncio.Queue，新事件发布时遍历所有订阅者并通过 queue.put_nowait 异步投递；订阅者断开连接时清理队列避免内存泄漏。SSE 端点 GET /api/review-tasks/{id}/events 通过 sse-starlette 实现，支持 keep-alive 心跳（SSE_HEARTBEAT_SECONDS=15 秒）与 Last-Event-ID 断点续传。")
    add_code_block(doc, """# services/sse_service.py —— SSE 事件管理器
class SseManager:
    def __init__(self):
        self._subscribers: dict[str, list[asyncio.Queue]] = {}

    async def subscribe(self, task_id: str) -> asyncio.Queue:
        q = asyncio.Queue(maxsize=128)
        self._subscribers.setdefault(task_id, []).append(q)
        return q

    async def publish(self, task_id: str, event: dict):
        for q in self._subscribers.get(task_id, []):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass  # 慢消费者丢包，下次 state_sync 兜底

    async def state_sync(self, task_id: str):
        \"\"\"新订阅者连接时推送完整状态快照\"\"\"
        snapshot = await store.snapshot_task(task_id)
        await self.publish(task_id, {"type": "state_sync", **snapshot})""")
    add_screenshot(doc, "review_result_tab",
                   "图4.2  合同详情页 — 审查结果 Tab 实时展示 RAG 证据与角色清单", width_cm=14)

    add_chapter_heading(doc, "4.6 角色清单生成与联动", 2)
    add_body(doc, "LLM 在审查每条条款时同步生成法务、采购、财务三类角色的待办清单项，单条条款完成后随 clause_completed 事件推送 role_checklist 字段。前端用户进入审查结果 Tab 后，可按角色 Tab 切换查看，按行确认或填写备注，确认后自动联动合同整体角色清单状态。")
    add_body(doc, "清单项的唯一归属通过 LLM Prompt 强约束：生成时强制 role ∈ {legal, procurement, finance}，避免同一清单项在多个角色 Tab 中重复显示。审查结果 PATCH 复核接口（PATCH /api/review-results/{id}）会调用 _auto_confirm_checklist() 自动联动对应清单项的状态从 pending → confirmed，复核备注同步写入 checklist_item.note 字段。")
    add_screenshot(doc, "rag_evidence_panel",
                   "图4.3  条款审查结果底部 RAG 证据来源面板（相似度百分比 + 引用片段）", width_cm=14)

    add_chapter_heading(doc, "4.7 人工复核与角色权限", 2)
    add_body(doc, "复核接口对调用者身份做严格校验：HEADER X-Reviewer-Id 传入用户 ID，后端通过 _check_role_permission() 与 mock/users.json 比对，确认该用户角色与待复核条款的角色标签一致；不一致返回 403 Forbidden。前端相应按钮在非管理员/非对应角色用户登录时 :disabled 灰态并显示 tooltip。")
    add_code_block(doc, """# services/review_service.py —— 角色权限校验
ALLOWED_ROLES = {"legal": "USER-001", "procurement": "USER-002",
                 "finance": "USER-003", "admin": "USER-004"}

def _check_role_permission(reviewer_id: str, expected_role: str):
    user = store.get_user(reviewer_id)
    if not user or user["role"] != expected_role:
        raise HTTPException(403, "角色与待复核条款不匹配")
    return user""")

    # ---------- 第 5 章 模型评估及方法对比 ----------
    add_chapter_heading(doc, "第5章  模型评估及方法对比", 1)

    add_chapter_heading(doc, "5.1 评估指标与样本", 2)
    add_body(doc, "采用 Ragas 框架中的经典信息检索指标 MRR（Mean Reciprocal Rank）与 Hit@3（前三命中率）。评测样本为手工标注的 12 条 query，每条 query 标注 1 个最相关知识文档编号。评测脚本位于 backend/tests/eval_rag.py。")

    add_chapter_heading(doc, "5.2 Chroma-Only vs BM25+RRF+Rerank 对比", 2)
    cmp_img = gen_comparison_chart(
        values=[0.569, 0.542],
        labels=["平均 MRR"],
        title="检索模型对比 (MRR)",
        out_name="rag_compare_mrr.png",
    )
    add_figure(doc, cmp_img, "图5.1  平均 MRR 对比：Chroma-Only 略胜 BM25+RRF+Rerank", width_cm=12)
    add_data_table(
        doc,
        ["指标", "Chroma-Only", "BM25+RRF+Rerank", "结论"],
        [
            ["平均 MRR", "0.569", "0.542", "Chroma-Only 略优 (Δ=+0.027)"],
            ["Hit@3", "8/12 (66.7%)", "7/12 (58.3%)", "Chroma-Only 略优"],
            ["单条查询平均耗时", "约 0.4s", "约 0.9s", "Chroma-Only 快约 2.2 倍"],
            ["证据多样性", "较集中", "更分散", "BM25+RRF+Rerank 多源融合"],
        ],
        caption="表5.1  RAG 双方案评估结果（12 条 query 评测集）",
        col_widths_cm=[3.5, 3.5, 4.5, 4.5],
    )

    add_chapter_heading(doc, "5.3 性能演进对比", 2)
    perf_img = gen_perf_chart()
    add_figure(doc, perf_img, "图5.2  审查性能演进：41 条款耗时从 230s → 25s (9.2×)", width_cm=12)
    add_body(doc, "通过异步存储重写（AsyncMockDataStore，内存缓存 + asyncio.Lock + 异步刷盘）+ asyncio.gather 并发（Semaphore(5) 控制并发数），审查 41 条条款的端到端耗时从最初的 230 秒降低至 25 秒，性能提升约 9.2 倍。")

    add_chapter_heading(doc, "5.4 结果分析", 2)
    add_body(doc, "评测结果显示，Chroma-Only 在小规模知识库（68 chunks）上略优于 BM25+RRF+Rerank；但后者在证据多样性、跨段落引用、对低频词条（如特定行业术语）的覆盖上更具优势。考虑到知识库将持续扩充（已规划扩至 200+ chunks），BM25+RRF+Rerank 的多源融合架构在长尾召回方面更具扩展潜力，因此保留为默认方案。")

    # ---------- 第 6 章 总结 ----------
    add_chapter_heading(doc, "第6章  总结", 1)
    add_body(doc, "本章对后端 1（智能审查管线）的开发工作进行总结。")
    add_chapter_heading(doc, "6.1 完成情况", 2)
    add_body(doc, "完整实现了 RAG 智能审查全链路：双路检索 → RRF 融合 → qwen3-rerank 重排序 → DeepSeek 结构化审查 → SSE 实时推送，覆盖 9 个核心文件、约 1,941 行代码。")
    add_chapter_heading(doc, "6.2 关键技术点", 2)
    add_bullets(doc, [
        "双路检索与 RRF 融合：去重合并 BM25 关键词匹配与 Chroma 语义匹配结果，提升召回多样性。",
        "DashScope qwen3-rerank 重排序：精排 top-3 证据，弥补单一嵌入相似度的语义盲区。",
        "DeepSeek Chat 结构化审查：Prompt 强制 JSON 输出，约束 evidence_ids 避免幻觉。",
        "asyncio.gather + Semaphore(5) 并发审查：41 条款耗时 230s → 25s，性能提升 9.2×。",
        "SSE 事件流 + state_sync 断线恢复：保证审查进度在网络抖动下的可靠性。",
    ])
    add_chapter_heading(doc, "6.3 后续展望", 2)
    add_body(doc, "下一步可考虑：(1) 引入 query 改写/扩展，提高低频 query 召回率；(2) 引入 HyDE（Hypothetical Document Embeddings）增强长尾语义匹配；(3) 引入 Ragas Faithfulness 指标评估答案忠实度；(4) 大规模知识库（>500 chunks）下的 ANN 索引优化。")

    # ---------- 附录 ----------
    add_chapter_heading(doc, "附录", 1)
    add_chapter_heading(doc, "附录A：源程序代码", 2)
    add_body(doc, "本节列出后端 1 模块的核心源码片段，完整代码见仓库 backend/app/rag/ 与 backend/app/services/review_service.py。")

    add_chapter_heading(doc, "A.1  RAG 管线入口（rag/engine.py）", 3)
    add_code_block(doc, """# backend/app/rag/engine.py
class RagEngine:
    def __init__(self):
        self.bm25_retriever = BM25Retriever(load_all_docs())
        self.chroma_vs = Chroma(persist_directory="chroma",
                                 embedding_function=DashScopeEmbeddings())
        self.chroma_retriever = ChromaRetriever(self.chroma_vs)
        self.reranker = QwenReranker()

    def retrieve(self, query, top_k=3):
        bm25_hits = self.bm25_retriever.retrieve(query, k=10)
        chroma_hits = self.chroma_retriever.retrieve(query, k=10)
        fused = rrf_fuse({"bm25": bm25_hits, "chroma": chroma_hits}, k=60)
        reranked = self.reranker.rerank(query, fused[:20], top_k=top_k)
        return reranked""")

    add_chapter_heading(doc, "A.2  并发审查入口（services/review_service.py）", 3)
    add_code_block(doc, """# backend/app/services/review_service.py
_semaphore = asyncio.Semaphore(5)

async def review_clause(clause):
    async with _semaphore:
        evidence = await rag.retrieve(clause.text)
        prompt = REVIEW_PROMPT.format_messages(clause=clause.text, evidence=evidence)
        try:
            result = await llm.ainvoke(prompt)
            return parse_review(result)
        except Exception:
            return fallback_keyword_review(clause)  # 失败回退 Week1 关键词规则

async def run_review_task(task_id, clauses):
    tasks = [review_clause(c) for c in clauses]
    return await asyncio.gather(*tasks)  # 并发审查""")

    common_appendix_repo_link(doc)


# ============================================================
# BACKEND 2 — BUSINESS INFRASTRUCTURE
# ============================================================

def backend2_content(doc):
    """后端 2 — 业务基础设施 报告全部内容."""
    # ---------- 第 2 章 数据探索 ----------
    add_chapter_heading(doc, "第2章  数据探索", 1)
    add_body(doc, "本章对系统使用的数据资产进行系统性探索，包括合同样本、条款数据、报告任务、审计日志与用户角色五类。")

    add_chapter_heading(doc, "2.1 合同样本探索", 2)
    add_body(doc, "系统 mock/contracts.json 中存放 6 份合同（清理孤儿后保留 2 份 + 重新发起审查自动生成 4 份），覆盖钢铁、化工、铁矿石、有色金属、农产品 6 个品类；backend/sample_contracts/ 目录下另有 7 份示例合同文件（含 .txt / .docx / .pdf 三种格式），可一键上传。")
    add_data_table(
        doc,
        ["品类", "样本数", "典型条款数", "格式"],
        [
            ["钢铁", "1", "36", "txt"],
            ["铁矿石", "1", "48", "txt"],
            ["化工品", "1", "62", "docx"],
            ["有色金属", "1", "55", "docx"],
            ["农产品（大豆）", "1", "58", "pdf"],
            ["其他", "1", "32", "txt"],
            ["合计", "6", "291", "—"],
        ],
        caption="表2.1  合同样本统计（截至当前版本）",
        col_widths_cm=[3.5, 2.0, 3.5, 2.0],
    )

    add_chapter_heading(doc, "2.2 条款数据探索", 2)
    add_body(doc, "条款拆分后 mock/clauses.json 中持久化 369 条结构化条款记录（重审后可能再生至 ~400 条），字段包括 clause_id / contract_id / clause_index / clause_type / text / score / risk_keywords。")

    add_chapter_heading(doc, "2.3 用户角色与权限", 2)
    add_body(doc, "mock/users.json 中定义 4 个演示用户，覆盖三类业务角色 + 1 个管理员角色：")
    add_data_table(
        doc,
        ["用户 ID", "姓名", "角色", "权限范围"],
        [
            ["USER-001", "李法务", "法务", "查看审查结果 + 复核法律条款"],
            ["USER-002", "张采购", "采购", "查看审查结果 + 复核商务条款"],
            ["USER-003", "王财务", "财务", "查看审查结果 + 复核价格/结算条款"],
            ["USER-004", "管理员", "管理员", "发起审查 + 导出报告 + 删除合同"],
        ],
        caption="表2.2  四类用户角色与权限",
        col_widths_cm=[2.5, 2.0, 2.0, 8.5],
    )

    # ---------- 第 3 章 数据预处理 ----------
    add_chapter_heading(doc, "第3章  数据预处理", 1)

    add_chapter_heading(doc, "3.1 条款拆分：正则分段", 2)
    add_body(doc, "合同原文是连续段落，条款拆分引擎首先按 8 类锚点正则表达式做粗切分：")
    add_bullets(doc, [
        "第N条 / 第N款 / 第N项 / 第N章 / 第N节",
        "Article N / Section N / Clause N（英文合同）",
        "数字编号（如 1. / 1.1 / 1.1.1）",
        "特定条款标题（如 \"质量标准\"、\"付款方式\"、\"违约责任\"）",
    ])

    add_chapter_heading(doc, "3.2 条款拆分：关键词评分", 2)
    add_body(doc, "粗切分后对每段做关键词打分。打分依据为 7 品类 × 18 风险维度的关键词词典（典型如价格、品质、交付、结算、违约、争议解决、不可抗力等）。每段累加关键词命中数作为 score 字段，便于后续审查时按风险优先级排序。")
    split_img = gen_clause_split_diagram()
    add_figure(doc, split_img, "图3.1  条款拆分混合算法流程", width_cm=14)

    add_chapter_heading(doc, "3.3 文档解析预处理", 2)
    add_body(doc, "合同支持三种上传格式：TXT、Word (.docx)、PDF。解析器分别使用：")
    add_bullets(doc, [
        ".txt：UTF-8 直接读取，去除首尾空白",
        ".docx：python-docx 遍历段落与表格，按文档顺序拼接",
        ".pdf：pypdf 提取每页文本，按 \\n 拼接后清洗页眉页脚",
    ])

    # ---------- 第 4 章 模型构建 ----------
    add_chapter_heading(doc, "第4章  模型构建", 1)
    add_body(doc, "本章构建后端 2 的四大业务模型：异步存储层、条款拆分引擎、报告生成器、审计日志服务。")
    biz_img = gen_business_flow_diagram()
    add_figure(doc, biz_img, "图4.1  合同全生命周期业务流程", width_cm=15)

    add_chapter_heading(doc, "4.1 AsyncMockDataStore 异步存储", 2)
    add_body(doc, "原同步版 MockDataStore 在 41 条款审查时阻塞事件循环达 230 秒。重写为 AsyncMockDataStore：(1) 内存 dict 作为主存；(2) asyncio.Lock 保证并发写安全；(3) asyncio.to_thread 把同步 JSON 落盘异步化；(4) lifespan 启动时一次性加载全部 mock JSON 到内存。")
    add_body(doc, "整个存储层支撑 8 张表：contracts / clauses / review_tasks / review_results / checklists / reports / audit_logs / knowledge_documents / users。所有公开方法均为 async def，内部对 cache 的读写都在 _lock 保护下进行。flush 阶段使用 asyncio.to_thread() 把同步 JSON 序列化 + 文件写入 offload 到默认 ThreadPoolExecutor，避免阻塞事件循环。lifespan 钩子在 FastAPI 启动时一次性把 8 张表全部加载到内存，启动时间约 200ms。")
    add_code_block(doc, """# backend/app/mock/data.py
class AsyncMockDataStore:
    def __init__(self, data_dir):
        self._cache = {}
        self._lock = asyncio.Lock()
        self._data_dir = Path(data_dir)

    async def insert(self, table: str, record: dict):
        async with self._lock:
            self._cache.setdefault(table, []).append(record)
            await asyncio.to_thread(self._flush, table)

    async def get(self, table, **filters):
        # 内存读取，毫秒级响应
        return [r for r in self._cache.get(table, []) if match(r, filters)]

    def _flush(self, table: str):
        path = self._data_dir / f"{table}.json"
        tmp = path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._cache[table], f, ensure_ascii=False, indent=2)
        tmp.replace(path)  # 原子替换，避免读到半文件""")

    add_chapter_heading(doc, "4.2 条款拆分引擎", 2)
    add_body(doc, "条款拆分引擎 services/contract_service.py:split_clauses() 串联正则分段与关键词评分两个阶段，输出结构化条款列表。每条 clause 携带 clause_index、clause_type、text、score 四个关键字段，供后续审查直接使用。")
    add_body(doc, "正则分段阶段使用 8 类锚点（中文 \"第N条/款/项/章/节\"、英文 Article/Section/Clause、数字编号 1./1.1/1.1.1、特定标题 \"质量标准/付款方式/违约责任\" 等）。分段后对每段做关键词打分，打分依据为 7 品类 × 18 风险维度的关键词词典：每命中 +1 分。最后相邻相似段（如同一章节下的连续段落）合并，避免条款过细。最终输出结构化 Clause 列表（含 clause_id 雪花 ID、contract_id 关联、score 用于后续按风险排序）。")

    add_chapter_heading(doc, "4.3 报告生成器", 2)
    add_body(doc, "报告生成器 services/report_service.py 支持 Markdown 简洁版与 Word 完整版两种输出。")
    add_bullets(doc, [
        "Markdown 简洁版：合同概况 → 风险统计 → 高风险条款 → 角色清单摘要 → 证据来源",
        "Word 完整版：封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色清单 + 人工复核记录 + 证据来源（自动分页）",
        "生成过程通过 asyncio.create_task 异步 fire-and-forget，前端通过 /reports/{id} 轮询状态",
    ])
    add_screenshot(doc, "report_tab",
                   "图4.2  合同详情 — 报告 Tab：Markdown / Word 双格式生成与下载", width_cm=14)

    add_chapter_heading(doc, "4.4 审计日志服务", 2)
    add_body(doc, "审计日志服务 services/audit_service.py 记录 8 类事件（审查任务创建/完成/失败、人工复核、清单更新、报告生成、合同删除、知识文档删除），append-only 写入 mock/audit_logs.json，支持按 contract_id / event_type / actor_id 多条件筛选 + 分页查询。")
    add_body(doc, "审计事件类型定义在 schemas/audit.py 的 AuditEventType 枚举中：TASK_CREATED / TASK_COMPLETED / TASK_FAILED / REVIEW_UPDATED / CHECKLIST_UPDATED / REPORT_GENERATED / CONTRACT_DELETED / KNOWLEDGE_DOCUMENT_DELETED。每个事件记录包含 event_id（雪花 ID）、event_type、actor_id（操作人）、contract_id（关联合同，可选）、payload（事件详情 JSON）、created_at（ISO 8601 时间戳）六个字段。写入流程：服务层调用 store.append_audit_log()，AsyncMockDataStore 内部加锁并异步刷盘；查询流程通过 GET /api/audit-logs 端点，支持 ?contract_id=...&event_type=...&actor_id=...&page=1&page_size=20 多条件筛选与分页。")
    add_screenshot(doc, "audit_log_page",
                   "图4.3  审计日志页面：合同 ID / 事件类型 / 操作人 ID 多条件筛选 + 分页", width_cm=14)

    add_chapter_heading(doc, "4.5 知识库管理服务", 2)
    add_body(doc, "知识库服务 services/knowledge_service.py 提供知识文档 CRUD、文件上传、Chroma 索引、级联删除等能力。删除知识文档时同步清理 Chroma 向量库中对应分块，避免证据悬空。")
    add_body(doc, "索引流程：POST /api/knowledge/documents/{id}/index 触发后，服务读取文档正文 → 调用 LangChain RecursiveCharacterTextSplitter 切分（chunk_size=500, overlap=50）→ 批量调用 DashScopeEmbeddings（text-embedding-v2）生成 1536 维向量 → Chroma.add_texts() 写入并 persist。索引完成后 doc.chunk_count 字段从 -1 更新为真实分块数（通过 Chroma metadata 反查统计）。级联删除流程：DELETE /api/knowledge/documents/{id} 先调用 rag_engine.delete_document(id) 清理 Chroma 中的分块（按 source metadata 过滤），再从 mock/knowledge_documents.json 中移除记录，最后写入 KNOWLEDGE_DOCUMENT_DELETED 审计事件。")
    add_screenshot(doc, "knowledge_page",
                   "图4.4  知识库管理页：搜索筛选 + 索引状态徽标 + 文档卡片网格", width_cm=14)
    add_screenshot(doc, "knowledge_detail_modal",
                   "图4.5  知识文档详情弹窗：完整正文 + 元数据 + 索引状态", width_cm=14)
    add_screenshot(doc, "create_doc_modal",
                   "图4.6  创建知识文档弹窗：标题 + 来源类型 + 文件上传 + 粘贴文本", width_cm=14)
    add_screenshot(doc, "reports_dashboard",
                   "图4.7  报告中心仪表盘：4 个统计卡片 + 状态/合同筛选 + 报告列表 + 下载", width_cm=14)

    add_chapter_heading(doc, "4.6 合同级联删除", 2)
    add_body(doc, "DELETE /api/contracts/{id} 实现完整的级联删除：清理范围包括 contracts / clauses / review_tasks / review_results / checklists / reports 6 张表中的关联记录，以及 backend/reports/ 目录下该合同对应的报告文件。审计日志保留：CONTRACT_DELETED 事件被写入 audit_logs.json，记录删除人 actor_id 与合同元信息快照（含合同标题、品类、相对方），保证事后追溯能力。")
    add_body(doc, "删除流程是事务性的：先在内存中标记所有待删除记录 → 调用 store.bulk_delete() 一次性清理 → 同步删除文件系统中的报告 .md/.docx 文件 → 写入审计事件。如果中途任意步骤失败，记录会被回滚，避免出现「合同已删除但报告文件残留」的不一致状态。")

    # ---------- 第 5 章 模型评估及方法对比 ----------
    add_chapter_heading(doc, "第5章  模型评估及方法对比", 1)

    add_chapter_heading(doc, "5.1 条款拆分方案对比", 2)
    add_data_table(
        doc,
        ["方案", "实现复杂度", "准确率", "速度", "适用场景"],
        [
            ["纯正则分段", "低", "中（漏掉无编号条款）", "快", "结构化合同"],
            ["纯关键词评分", "中", "中（拆分粒度粗）", "快", "短文本"],
            ["正则 + 关键词混合", "中", "高（兼顾编号与语义）", "中", "本项目采用"],
            ["LLM 拆分", "高", "高", "慢 + 成本高", "非结构化长文本"],
        ],
        caption="表5.1  条款拆分方案对比",
        col_widths_cm=[3.5, 3.0, 4.0, 2.0, 4.5],
    )

    add_chapter_heading(doc, "5.2 报告格式对比", 2)
    add_data_table(
        doc,
        ["格式", "生成耗时", "内容覆盖", "可读性", "可二次编辑"],
        [
            ["Markdown", "< 1s", "摘要级", "网页渲染友好", "是"],
            ["Word (.docx)", "1-3s", "完整明细 + 封面 + 分页", "打印归档友好", "是"],
        ],
        caption="表5.2  报告输出格式对比",
        col_widths_cm=[3.5, 2.5, 4.5, 3.5, 3.0],
    )

    add_chapter_heading(doc, "5.3 存储性能对比", 2)
    add_data_table(
        doc,
        ["版本", "41 条款审查耗时", "瓶颈", "优化措施"],
        [
            ["Week1 同步版", "230s", "同步 I/O 阻塞事件循环", "—"],
            ["Week1 异步存储", "51s", "仍串行执行", "AsyncMockDataStore + 内存缓存"],
            ["Week1 并发审查", "~25s", "LLM 调用排队", "asyncio.gather + Semaphore(5)"],
        ],
        caption="表5.3  异步存储与并发优化效果",
        col_widths_cm=[3.5, 4.5, 4.0, 5.0],
    )

    add_chapter_heading(doc, "5.4 审计日志查询性能", 2)
    add_body(doc, "68 条审计记录的端到端筛选 + 分页查询响应时间 < 50ms（本地内存读取 + 简单列表过滤）。审计日志采用 append-only 设计，无法修改或删除历史记录，保证合规可追溯。")

    # ---------- 第 6 章 总结 ----------
    add_chapter_heading(doc, "第6章  总结", 1)
    add_body(doc, "本章对后端 2（业务基础设施）的开发工作进行总结。")
    add_chapter_heading(doc, "6.1 完成情况", 2)
    add_body(doc, "完整实现了合同全生命周期管理的数据底座 + 合规闭环，覆盖 15 个核心文件、约 1,943 行代码。")
    add_chapter_heading(doc, "6.2 关键技术点", 2)
    add_bullets(doc, [
        "AsyncMockDataStore 异步存储：内存缓存 + asyncio.Lock + 异步刷盘，性能提升 4.5×。",
        "条款拆分混合算法：正则分段 + 关键词评分，覆盖 7 品类 18 风险维度。",
        "异步报告生成：asyncio.create_task fire-and-forget，md/docx 双格式。",
        "审计留痕：8 类事件 append-only，多条件筛选 + 分页查询。",
        "级联删除：合同删除自动清理 6 类关联数据，审计日志保留可追溯。",
    ])
    add_chapter_heading(doc, "6.3 后续展望", 2)
    add_body(doc, "下一步可考虑：(1) 异步文件上传大文件分片与断点续传；(2) 报告模板自定义（不同企业/不同品类的报告样式）；(3) 审计日志的可视化分析（按月/按角色/按事件类型的统计图表）。")

    # ---------- 附录 ----------
    add_chapter_heading(doc, "附录", 1)
    add_chapter_heading(doc, "附录A：源程序代码", 2)
    add_body(doc, "本节列出后端 2 模块的核心源码片段，完整代码见仓库 backend/app/services/、backend/app/api/、backend/app/mock/。")

    add_chapter_heading(doc, "A.1  条款拆分引擎（services/contract_service.py）", 3)
    add_code_block(doc, """# backend/app/services/contract_service.py
def split_clauses(raw_text: str, commodity: str) -> list[Clause]:
    # 阶段 1：正则分段
    pattern = r"(第[一二三四五六七八九十百零]+[条款章节]|\\d+\\.\\d*|Article \\d+|Section \\d+)"
    raw_segments = re.split(pattern, raw_text)

    # 阶段 2：关键词评分（按品类加载词典）
    keywords = load_keywords(commodity)
    scored = []
    for seg in raw_segments:
        if not seg.strip():
            continue
        score = sum(1 for kw in keywords if kw in seg)
        scored.append(Clause(text=seg, score=score, ...))

    # 融合相邻相似段
    return merge_similar(scored)""")

    add_chapter_heading(doc, "A.2  报告生成异步入口（services/report_service.py）", 3)
    add_code_block(doc, """# backend/app/services/report_service.py
async def generate_report(report_id: str, contract_id: str, fmt: str):
    contract = await store.get_contract(contract_id)
    results = await store.get_review_results(contract_id)
    if fmt == "md":
        content = build_markdown(contract, results)
        await write_file(f"reports/{report_id}.md", content)
    elif fmt == "docx":
        doc = build_docx(contract, results)
        doc.save(f"reports/{report_id}.docx")
    await store.update_report(report_id, status="completed")""")

    common_appendix_repo_link(doc)


# ============================================================
# FRONTEND — FULL-STACK EXPERIENCE
# ============================================================

def frontend_content(doc):
    """前端 — 全栈体验 报告全部内容."""
    # ---------- 第 2 章 数据探索 ----------
    add_chapter_heading(doc, "第2章  数据探索", 1)
    add_body(doc, "本章对前端需要消费与展示的数据进行系统性探索，重点梳理后端 API 返回的数据结构与前端展示需求。")

    add_chapter_heading(doc, "2.1 后端 API 数据契约", 2)
    add_body(doc, "前端共消费 21 个 REST API + 1 个 SSE 事件流，数据契约统一遵循 Pydantic Schema。按业务线分组如下：")
    add_data_table(
        doc,
        ["业务线", "API 数", "典型端点", "前端消费页面"],
        [
            ["合同管理", "4", "POST/GET/DELETE /api/contracts", "ContractList / New / Detail"],
            ["条款与审查", "3", "GET /clauses, POST /review-tasks, SSE /events", "ClausesTab / ReviewTab"],
            ["角色清单", "2", "GET /checklists, PATCH /checklists/{id}", "ChecklistTab"],
            ["报告", "5", "POST /reports, GET /reports/{id}, GET /download", "ReportsTab / ReportsPage"],
            ["审计日志", "1", "GET /api/audit-logs (filter+page)", "AuditLogPage"],
            ["知识库", "6", "CRUD + /upload + /index + /content", "KnowledgePage"],
        ],
        caption="表2.1  前端消费的 API 数据契约",
        col_widths_cm=[3.0, 1.8, 6.5, 4.7],
    )

    add_chapter_heading(doc, "2.2 用户交互需求探索", 2)
    add_body(doc, "通过原型评审，梳理出 5 类典型用户交互场景：")
    add_bullets(doc, [
        "合同管理员：录入新合同 → 发起审查 → 等待 SSE 进度 → 导出报告 → 审计复核",
        "法务人员：登录 → 查看待复核条款 → 确认/拒绝 → 填写备注",
        "采购人员：登录 → 查看商务条款 → 标记风险等级",
        "财务人员：登录 → 查看价格/结算条款 → 确认条款",
        "知识库管理员：上传文档 → 触发索引 → 管理文档生命周期",
    ])

    # ---------- 第 3 章 数据预处理 ----------
    add_chapter_heading(doc, "第3章  数据预处理", 1)
    add_body(doc, "本章说明前端层对原始 API 数据做的三类预处理：API 适配、状态规范化、SSE 事件流解码。")

    add_chapter_heading(doc, "3.1 API 适配层", 2)
    add_body(doc, "utils/api.js 提供统一 fetch 封装：base URL 注入、JSON 序列化、错误处理（含 409/422/500 分类提示）、超时控制。所有 store 通过此封装调用后端，避免重复样板代码。")
    add_code_block(doc, """// frontend/src/utils/api.js
export async function apiFetch(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new ApiError(res.status, err.detail || res.statusText);
  }
  return res.json();
}""")

    add_chapter_heading(doc, "3.2 状态规范化（Pinia Store）", 2)
    add_body(doc, "7 个 Pinia store 统一使用 state / getters / actions 三段式，按业务域隔离：user、contracts、review、checklist、knowledge、reports、audit。每个 store 暴露明确的 action（如 fetchContracts / createReviewTask），并在必要时通过 computed 提供衍生数据（如 hasIndexedDocs）。")

    add_chapter_heading(doc, "3.3 SSE 事件流解码", 2)
    add_body(doc, "utils/sse.js 封装 EventSource，处理 4 类事件：state_sync（断线恢复时推送完整状态）、progress_update（审查进度变化）、clause_completed（单条审查完成，含 risk_level/issue/suggestion/evidence/role_checklist）、task_completed（全部完成）。心跳超时自动重连，重连时携带 Last-Event-ID 以避免事件丢失。")
    add_code_block(doc, """// frontend/src/utils/sse.js
export function subscribeSSE(taskId, handlers) {
  const es = new EventSource(`${BASE_URL}/api/review-tasks/${taskId}/events`);
  ['state_sync', 'progress_update', 'clause_completed', 'task_completed']
    .forEach(evt => es.addEventListener(evt, e => handlers[evt]?.(JSON.parse(e.data))));
  // 心跳超时自动重连（依赖浏览器原生 EventSource）
  return () => es.close();
}""")

    # ---------- 第 4 章 模型构建 ----------
    add_chapter_heading(doc, "第4章  模型构建", 1)
    add_body(doc, "本章构建前端的核心模型：路由、组件、状态管理、构建工具链。")
    fe_img = gen_frontend_architecture_diagram()
    add_figure(doc, fe_img, "图4.1  前端整体架构（路由 + 页面 + 组件 + Store + 构建）", width_cm=15)

    add_chapter_heading(doc, "4.1 路由模型", 2)
    add_body(doc, "vue-router 4 配置 7 条路由：/contracts（合同列表）、/contracts/new（新建）、/contracts/:id（详情含 4 个 Tab）、/knowledge、/reports、/audit-logs、/login。守卫函数检查 store.user.role，非登录用户跳转到 /login。")
    add_body(doc, "路由元信息 meta 支持多角色权限标签：{ adminOnly: true } 仅管理员可访问（合同新建、报告生成）、{ roles: ['legal', 'procurement', 'finance'] } 业务角色可访问。ContractDetailPage 通过嵌套子路由承载 4 个 Tab（条款 / 审查结果 / 角色清单 / 报告），每个 Tab 独立 store 加载避免一次性请求过大。")
    add_code_block(doc, """// frontend/src/router/index.js
const routes = [
  { path: '/', redirect: '/contracts' },
  { path: '/contracts', component: ContractListPage },
  { path: '/contracts/new', component: ContractNewPage, meta: { adminOnly: true } },
  { path: '/contracts/:id', component: ContractDetailPage,
    children: [
      { path: '', redirect: 'clauses' },
      { path: 'clauses', component: ClausesTab },
      { path: 'review', component: ReviewTab },
      { path: 'checklist', component: ChecklistTab },
      { path: 'reports', component: ReportsTab },
    ] },
  { path: '/knowledge', component: KnowledgePage },
  { path: '/reports', component: ReportsPage },
  { path: '/audit-logs', component: AuditLogPage },
];

router.beforeEach((to, from) => {
  const userStore = useUserStore();
  if (!userStore.user) return { path: '/login' };
  if (to.meta.adminOnly && !userStore.isAdmin) {
    return { path: '/contracts' };
  }
});""")

    add_chapter_heading(doc, "4.2 组件模型", 2)
    add_body(doc, "20+ 通用组件按职责分四组：(1) 卡片类（ContractCard / ReportCard / KnowledgeDocCard）承担列表渲染；(2) 表单类（CreateDocModal）承担新建/编辑；(3) 进度类（ReviewProgressBar）承担 SSE 实时反馈；(4) 详情类（ReviewDetailPanel / ClausePanel）承担条款/审查结果展示。所有组件通过 props down / event up 与父组件通信，单文件 Vue SFC 平均 60~150 行。")
    add_body(doc, "组件间共享的视觉规范通过 Tailwind 3.4 的 design token 实现：自定义毛玻璃面板 bg-white/70 backdrop-blur-md 圆角 rounded-2xl 阴影 shadow-sm 悬停 shadow-md；风险徽标四档配色（高=红、中=橙、低=蓝、无=绿）。表单类组件统一使用 VeeValidate-style 的本地校验逻辑（必填 / 长度 / 正则），错误信息通过红色文字内联展示。模态弹窗统一使用 Teleport 渲染到 body 根节点，避免父级 overflow:hidden 裁剪。")

    add_chapter_heading(doc, "4.3 状态管理模型", 2)
    add_body(doc, "Pinia 7 store 的关键设计：")
    add_bullets(doc, [
        "review store：维护 activeTask / progress / clauses / results 四个核心 state，SSE 事件 handler 实时更新；切换合同时主动 reset 避免脏数据；task_completed 事件触发后自动清理 EventSource 连接。",
        "user store：持久化登录态到 localStorage，提供 isAdmin / canReview(role) 派生方法；登出时主动清理 localStorage 与全部订阅 SSE。",
        "contracts store：列表 / 当前合同 / 条款列表 三组 state，切换合同时主动 reset 避免脏数据；fetchResults 返回空结果时清空全部关联 state。",
        "checklist store：按合同 ID 缓存清单项，提供 toggleChecklistItem / updateChecklistNote 两个 action，乐观更新失败回滚。",
        "knowledge store：列表 + 当前详情 + 索引中标志位，删除/索引操作期间隐藏对应按钮防竞态。",
        "reports store：全局报告聚合 + 当前合同报告列表，支持按状态 / 合同筛选。",
        "audit store：分页 cursor + 当前筛选条件，提供 loadMore 与 reset。",
    ])

    add_chapter_heading(doc, "4.4 角色权限控制模型", 2)
    add_body(doc, "前端根据 store.user.role 做两层控制：(1) 路由级 meta: { adminOnly: true } 守卫；(2) 组件级 :disabled + tooltip 提示（如 \"仅管理员可发起审查\"）。三类业务角色只能看到与核验清单项相关的按钮，灰态显示拒绝操作。")
    add_screenshot(doc, "role_switch_dropdown",
                   "图4.2  角色切换下拉菜单：法务 / 采购 / 财务 / 管理员四角色一键切换", width_cm=10)

    add_chapter_heading(doc, "4.5 业务页面运行效果", 2)
    add_body(doc, "以下为前端实现的核心业务页面运行截图，覆盖合同管理、新建、知识库、报告中心、审计日志五个页面，完整覆盖了合同全生命周期 + 知识库 + 报告审计三大业务域。")
    add_screenshot(doc, "contract_list",
                   "图4.3  合同管理列表页：毛玻璃卡片 + 风险徽标 + 品类筛选 + 搜索", width_cm=14)
    add_screenshot(doc, "contract_new",
                   "图4.4  新建合同表单页：合同名称 + 商品品类 + 合同类型 + 相对方 + 表单验证", width_cm=14)
    add_screenshot(doc, "knowledge_page",
                   "图4.5  知识库管理页：搜索筛选栏 + 文档卡片网格 + 索引状态徽标", width_cm=14)
    add_screenshot(doc, "reports_dashboard",
                   "图4.6  报告中心仪表盘：4 个统计卡片 + 状态/合同筛选 + 报告列表 + 下载", width_cm=14)
    add_screenshot(doc, "audit_log_page",
                   "图4.7  审计日志页面：合同 ID / 事件类型 / 操作人 ID 多条件筛选 + 分页", width_cm=14)

    # ---------- 第 5 章 模型评估及方法对比 ----------
    add_chapter_heading(doc, "第5章  模型评估及方法对比", 1)

    add_chapter_heading(doc, "5.1 状态管理方案对比", 2)
    add_data_table(
        doc,
        ["方案", "学习曲线", "TS 支持", "DevTools", "适合规模"],
        [
            ["原生 reactive()", "低", "一般", "一般", "小型应用"],
            ["Pinia (本项目采用)", "中", "优秀", "完整", "中大型应用"],
            ["Vuex 4", "高", "优秀", "完整", "中大型应用（已不推荐）"],
        ],
        caption="表5.1  Vue 状态管理方案对比",
        col_widths_cm=[4.0, 2.5, 2.0, 2.5, 4.5],
    )

    add_chapter_heading(doc, "5.2 SSE vs 轮询对比", 2)
    add_data_table(
        doc,
        ["方案", "实时性", "服务器开销", "断线恢复", "实现复杂度"],
        [
            ["SSE (本项目采用)", "毫秒级", "低（长连接）", "state_sync 自动恢复", "中"],
            ["短轮询", "秒级", "高（重复请求）", "需手动补 query", "低"],
            ["WebSocket", "毫秒级", "中", "需自实现协议", "高"],
        ],
        caption="表5.2  实时数据推送方案对比",
        col_widths_cm=[4.0, 2.5, 3.5, 4.5, 3.0],
    )

    add_chapter_heading(doc, "5.3 构建工具对比", 2)
    add_data_table(
        doc,
        ["工具", "冷启动", "HMR 速度", "生产构建", "生态"],
        [
            ["Vite 6 (本项目采用)", "< 1s", "即时", "Rollup 打包，质量优", "Vue 官方推荐"],
            ["Webpack 5", "慢", "中", "完善", "老牌"],
            ["Vue CLI 5", "慢", "中", "完善", "维护模式"],
        ],
        caption="表5.3  前端构建工具对比",
        col_widths_cm=[4.0, 2.5, 2.5, 4.5, 4.0],
    )

    add_chapter_heading(doc, "5.4 构建产出质量", 2)
    add_body(doc, "最终 Vite 6.4 构建产出 1583+ modules，零编译错误，首屏加载 < 1s（本地开发模式）。Tailwind 3.4 工具类 + 自定义毛玻璃主题，覆盖 11 页面 + 20+ 组件的视觉一致性。")

    # ---------- 第 6 章 总结 ----------
    add_chapter_heading(doc, "第6章  总结", 1)
    add_body(doc, "本章对前端（全栈体验）的开发工作进行总结。")
    add_chapter_heading(doc, "6.1 完成情况", 2)
    add_body(doc, "完整交付 11 页面 + 20+ 组件 + 7 stores + 2 工具函数的 Vue 3.5 全栈前端，源代码约 2,477 行（覆盖 SFC 模板）。")
    add_chapter_heading(doc, "6.2 关键技术点", 2)
    add_bullets(doc, [
        "Vue 3.5 + Vite 6 + Pinia：现代化 Vue 生态，构建零错误。",
        "SSE 客户端封装：state_sync 断线恢复 + 4 类事件实时分发。",
        "Tailwind 3.4 工具类 + 毛玻璃主题：视觉一致性 + 快速迭代。",
        "角色权限控制：路由级守卫 + 组件级 :disabled tooltip 双层防护。",
        "7 store 业务域隔离：状态规范化，切换合同自动 reset 避免脏数据。",
    ])
    add_chapter_heading(doc, "6.3 后续展望", 2)
    add_body(doc, "下一步可考虑：(1) 引入 TypeScript 提升大型项目可维护性；(2) 引入 Vitest 单元测试覆盖核心 store；(3) 引入 Pinia 持久化插件替代 localStorage 手动管理；(4) 服务端渲染（Nuxt 3）以优化首屏 SEO 与加载速度。")

    # ---------- 附录 ----------
    add_chapter_heading(doc, "附录", 1)
    add_chapter_heading(doc, "附录A：源程序代码", 2)
    add_body(doc, "本节列出前端模块的核心源码片段，完整代码见仓库 frontend/src/。")

    add_chapter_heading(doc, "A.1  审查状态管理 Store（stores/review.js）", 3)
    add_code_block(doc, """// frontend/src/stores/review.js
export const useReviewStore = defineStore('review', {
  state: () => ({
    activeTask: null,
    progress: { completed: 0, total: 0 },
    clauses: [],
    results: [],
  }),
  actions: {
    startReview(taskId) {
      this.activeTask = taskId;
      this.unsubscribe = subscribeSSE(taskId, {
        state_sync: e => this._syncState(e),
        progress_update: e => this.progress = e,
        clause_completed: e => this.results.push(e),
        task_completed: () => this.activeTask = null,
      });
    },
    _syncState(snapshot) {
      this.progress = snapshot.progress;
      this.results = snapshot.results;
      this.clauses = snapshot.clauses;
    },
  },
});""")

    add_chapter_heading(doc, "A.2  角色权限守卫（router/index.js）", 3)
    add_code_block(doc, """// frontend/src/router/index.js
router.beforeEach((to, from) => {
  const userStore = useUserStore();
  if (!userStore.user) return { path: '/login' };
  if (to.meta.adminOnly && !userStore.isAdmin) {
    return { path: '/contracts' };
  }
});""")

    common_appendix_repo_link(doc)


# ============================================================
# REPORT BUILDERS
# ============================================================

def chapters_for(role_key):
    """Return the table-of-contents entries (level, title, page)."""
    # All three reports follow the same 5-chapter academic structure.
    return [
        {"level": 1, "title": "第1章  引言", "page": 1},
        {"level": 2, "title": "1.1 项目背景与意义", "page": 1},
        {"level": 2, "title": "1.2 研究目标与内容", "page": 2},
        {"level": 1, "title": "第2章  相关技术与理论基础", "page": 3},
        {"level": 1, "title": "第3章  系统设计与架构", "page": 5},
        {"level": 2, "title": "3.1 系统总体架构", "page": 5},
        {"level": 2, "title": "3.2 核心模块设计", "page": 6},
        {"level": 2, "title": "3.3 API 接口设计", "page": 7},
        {"level": 2, "title": "3.4 协作接口与前端交互", "page": 8},
        {"level": 1, "title": "第4章  核心实现与关键技术", "page": 9},
        {"level": 1, "title": "第5章  总结与展望", "page": 11},
        {"level": 2, "title": "5.1 实验总结", "page": 11},
        {"level": 2, "title": "5.2 不足与改进方向", "page": 12},
        {"level": 1, "title": "附录", "page": 13},
        {"level": 2, "title": "附录A：源程序代码", "page": 13},
        {"level": 2, "title": "附录B：项目仓库与运行说明", "page": 14},
    ]


def build_report(template_path, output_path, role_key, role_title, role_subtitle):
    """Open template, strip content, rebuild from scratch with role-specific content.
    Writes to a timestamped filename so we never collide with Word holding the original."""
    from datetime import datetime
    base, ext = os.path.splitext(output_path)
    stamp = datetime.now().strftime("%H%M%S")
    final_path = f"{base}-{stamp}{ext}"

    doc = Document(template_path)

    # ---- Step 1: clear all existing paragraphs (keep styles) ----
    body = doc.element.body
    paragraphs = list(body.iterchildren(qn("w:p")))
    tables = list(body.iterchildren(qn("w:tbl")))
    for p in paragraphs:
        body.remove(p)
    for t in tables:
        body.remove(t)

    # ---- Step 2: rebuild ----
    # Look up the report config to get name/student_id/class_name
    report_cfg = next((r for r in REPORTS if r["key"] == role_key), None)
    name = report_cfg.get("name", "张三") if report_cfg else "张三"
    student_id = report_cfg.get("student_id", "2024001") if report_cfg else "2024001"
    class_name = report_cfg.get("class_name", "人工智能20XX级X班") if report_cfg else "人工智能20XX级X班"
    add_cover_block(doc, role_title, role_subtitle, name, student_id, class_name)
    page_break(doc)
    add_toc_section(doc, chapters_for(role_key))
    page_break(doc)

    # 第 1 章 引言 (common)
    common_chapter_1(doc)
    page_break(doc)

    # 第 2 章 相关技术与理论基础 (role-specific)
    add_chapter_heading(doc, "第2章  相关技术与理论基础", 1)
    if role_key == "backend1":
        backend1_chapter_2(doc)
    elif role_key == "backend2":
        backend2_chapter_2(doc)
    elif role_key == "frontend":
        frontend_chapter_2(doc)
    page_break(doc)

    # 第 3 章 系统设计与架构 (mixed)
    add_chapter_heading(doc, "第3章  系统设计与架构", 1)
    common_architecture_section(doc, role_title)
    if role_key == "backend1":
        backend1_chapter_3(doc)
    elif role_key == "backend2":
        backend2_chapter_3(doc)
    elif role_key == "frontend":
        frontend_chapter_3(doc)
    page_break(doc)

    # 第 4 章 核心实现与关键技术 (role-specific)
    add_chapter_heading(doc, "第4章  核心实现与关键技术", 1)
    if role_key == "backend1":
        backend1_chapter_4(doc)
    elif role_key == "backend2":
        backend2_chapter_4(doc)
    elif role_key == "frontend":
        frontend_chapter_4(doc)
    page_break(doc)

    # 第 5 章 总结与展望 (role-specific)
    add_chapter_heading(doc, "第5章  总结与展望", 1)
    if role_key == "backend1":
        backend1_chapter_5(doc)
    elif role_key == "backend2":
        backend2_chapter_5(doc)
    elif role_key == "frontend":
        frontend_chapter_5(doc)

    # 附录 (common)
    add_chapter_heading(doc, "附录", 1)
    add_chapter_heading(doc, "附录A：源程序代码", 2)
    add_body(doc, "本附录列出本角色所负责模块的核心源码片段，完整代码见仓库 backend/app/ 或 frontend/src/。")
    if role_key == "backend1":
        backend1_appendix_a(doc)
    elif role_key == "backend2":
        backend2_appendix_a(doc)
    elif role_key == "frontend":
        frontend_appendix_a(doc)
    common_appendix_repo_link(doc)

    doc.save(final_path)
    return final_path


# ============================================================
# MAIN
# ============================================================

REPORTS = [
    {
        "key": "backend1",
        "title": "后端 1：智能审查管线",
        "subtitle": "RAG 双路检索 + RRF 融合 + 重排序 + LLM 审查 + SSE 推送",
        "filename": "综合设计报告-后端1-智能审查管线.docx",
        "name": "罗勇",
        "student_id": "2024001",
        "class_name": "人工智能20XX级X班",
    },
    {
        "key": "backend2",
        "title": "后端 2：业务基础设施",
        "subtitle": "合同 CRUD + 条款拆分 + 报告导出 + 审计 + 知识库",
        "filename": "综合设计报告-后端2-业务基础设施.docx",
        "name": "刘原野",
        "student_id": "2024002",
        "class_name": "人工智能20XX级X班",
    },
    {
        "key": "frontend",
        "title": "前端：全栈体验",
        "subtitle": "11 页面 + 20+ 组件 + 7 Pinia stores + SSE 客户端",
        "filename": "综合设计报告-前端-全栈体验.docx",
        "name": "刘仕婷",
        "student_id": "2024003",
        "class_name": "人工智能20XX级X班",
    },
]


def main():
    for r in REPORTS:
        out = os.path.join(OUTPUT_DIR, r["filename"])
        path = build_report(TEMPLATE_PATH, out, r["key"], r["title"], r["subtitle"])
        print(f"✅ Generated: {path}")


# ============================================================
# NEW ACADEMIC-STRUCTURE CONTENT (added 2026-06-29)
# Chapter pattern: 1 引言 (common) → 2 相关技术 (role) → 3 系统设计 (mixed)
#                  → 4 核心实现 (role) → 5 总结展望 (role) → 附录
# ============================================================

# ----- BACKEND 1 (罗勇 — 智能审查管线) -----

def backend1_chapter_2(doc):
    """后端 1 第 2 章 — 相关技术与理论基础."""
    add_chapter_heading(doc, "2.1 大语言模型与结构化审查", 2)
    add_body(doc, "大语言模型（LLM）是基于 Transformer 架构的大规模预训练语言模型，通过海量文本预训练习得语言知识与推理能力。本系统选用 DeepSeek Chat（OpenAI 兼容接口）作为审查推理引擎，其优势在于：(1) 推理能力强，能理解金融贸易领域专业术语；(2) 支持结构化 JSON 输出，便于程序解析；(3) 中文合同文本友好；(4) 性价比高，单条 1k token 调用成本低于 GPT-4o。")
    add_body(doc, "在合同审查场景下，LLM 必须以结构化方式输出（风险等级、问题说明、修改建议、证据来源），因此 Prompt 工程是关键。本系统采用 PromptTemplate + StrOutputParser + 二次 JSON parse 兜底的三段式工程：先以自然语言指令约束输出 schema，再以正则解析回退到关键词规则引擎。")

    add_chapter_heading(doc, "2.2 检索增强生成（RAG）", 2)
    add_body(doc, "RAG 是 Lewis 等人于 2020 年提出的架构，核心思想是 LLM 生成回答之前，先从外部知识库检索相关文档片段（chunk），将检索结果与用户查询拼接后送入 LLM，使模型基于外部知识进行回答。本系统的 RAG 检索环节涉及四步：文档切分（RecursiveCharacterTextSplitter，chunk_size=500，重叠 50）；向量嵌入（DashScope text-embedding-v2，1536 维）；向量存储（Chroma + 持久化到 backend/chroma/）；相似度检索（cosine 距离）。")
    add_body(doc, "针对单一检索路径召回率不足的问题，本系统采用双路检索 + 融合的扩展方案：BM25（基于 rank_bm25 库）补充关键词精确匹配，Chroma 补充语义相似度，二者通过 Reciprocal Rank Fusion（RRF, k=60）融合去重，最后由 DashScope qwen3-rerank 重排序精排。")

    add_chapter_heading(doc, "2.3 嵌入模型与重排序模型", 2)
    add_body(doc, "嵌入模型选用阿里云千问 DashScope 的 text-embedding-v2（1536 维）：(1) 对中文合同文本友好；(2) 与 qwen3-rerank 共享同一生态，便于 API Key 与配额统一管理；(3) 经实测对民法典条款、贸易术语、合同标准条款等长尾语义召回率优于开源 bge-small-zh。重排序模型选用 qwen3-rerank（原计划 gte-rerank 但 DashScope 不支持）：接受候选列表，返回每个候选与 query 的相关性分数，用于精排 top-3 证据。")

    add_chapter_heading(doc, "2.4 SSE 流式传输与 asyncio 并发", 2)
    add_body(doc, "Server-Sent Events（SSE）是基于 HTTP 的服务器推送技术，使用 text/event-stream 媒体类型，通过 data: 前缀行传输事件数据。本系统的审查进度推送采用 sse-starlette 实现：每完成一条条款即通过 asyncio.Queue 投递 clause_completed 事件，前端 EventSource 接收后实时更新进度条与条款卡片。SSE_HEARTBEAT_SECONDS=15 秒保活，避免被中间代理切断。")
    add_body(doc, "审查任务的并发执行使用 asyncio.gather + Semaphore(5) 控制同时最多 5 条 LLM 调用，既能充分利用 LLM 服务的并发能力，又避免瞬时过载。41 条款的端到端耗时从最初的 230s 降至 25s，性能提升约 9.2 倍。")


def backend1_chapter_3(doc):
    """后端 1 第 3 章 — 核心模块设计 + API 接口设计."""
    add_chapter_heading(doc, "3.2.1 RAG 检索引擎（rag/engine.py）", 3)
    add_body(doc, "RAG 引擎 rag/engine.py 负责协调双路检索、融合、重排序三个子模块，封装为统一的 retrieve(query, top_k=3) 接口。所有上层调用方（review_service、knowledge_service）只需调用此接口，无需关心内部多路召回与融合细节。")

    add_chapter_heading(doc, "3.2.2 双路检索器（rag/retrievers.py）", 3)
    add_body(doc, "BM25Retriever 基于 rank_bm25.BM25Okapi 自行实现：中文逐字切分 + 连续字母数字序列，过滤停用词，调用 get_scores() 返回每条候选的相关度分数（不是 LangChain 默认的不带分数版本）。ChromaRetriever 包装 Chroma.similarity_search_with_score()，并把 L2 距离转换为 0~1 区间的相似度（1/(1+distance)）便于前端展示。")

    add_chapter_heading(doc, "3.2.3 RRF 融合器（rag/fusion.py）", 3)
    add_body(doc, "Reciprocal Rank Fusion 是一种无需调参的排序融合方法：对每个候选文档按 score = Σ 1/(k + rank_i) 求和，k=60。本系统对 BM25 与 Chroma 两个排名融合，去重并保留来源标记（哪个检索器命中）。融合后取 top-20 送入重排序。")

    add_chapter_heading(doc, "3.2.4 重排序器（rag/reranker.py）", 3)
    add_body(doc, "QwenReranker 封装 DashScope qwen3-rerank API：输入 (query, candidate_docs)，返回按相关性降序排列的 top-K 文档。重排序模型能更好捕捉 query 与文档之间的语义相关性，避免 BM25 仅看词频、Chroma 仅看嵌入相似度的局限性。")

    add_chapter_heading(doc, "3.2.5 审查服务（services/review_service.py）", 3)
    add_body(doc, "审查服务是后端 1 的核心业务调度模块，约 963 行代码：")
    add_bullets(doc, [
        "_llm_review(clause, evidence)：构造 PromptTemplate，调用 DeepSeek Chat（异步 ainvoke），解析结构化 JSON 输出",
        "_retrieve_evidence(clause)：异步调用 rag.retrieve() 取 top-3 证据",
        "run_review_task(task_id, clauses)：asyncio.gather + Semaphore(5) 并发审查",
        "_check_role_permission(reviewer_id, expected_role)：复核接口的角色权限校验",
        "_auto_confirm_checklist()：审查确认后自动联动对应清单项",
    ])

    add_chapter_heading(doc, "3.2.6 SSE 事件服务（services/sse_service.py）", 3)
    add_body(doc, "SseManager 单例管理全部订阅者：每个 review_task_id 对应一组 asyncio.Queue，新事件发布时遍历所有订阅者并通过 queue.put_nowait 异步投递；订阅者断开连接时清理队列避免内存泄漏。state_sync 方法在新订阅者连接时推送完整状态快照，配合 /ensure 幂等端点实现断线恢复。")

    add_chapter_heading(doc, "3.3 API 接口设计", 2)
    add_body(doc, "后端 1 对外提供 5 个端点（含 1 个 SSE 长连接）：")
    add_data_table(
        doc,
        ["方法", "路径", "功能"],
        [
            ["POST", "/api/contracts/{id}/review-tasks", "创建审查任务（含活跃任务检查 409）"],
            ["GET", "/api/review-tasks/{id}/events", "SSE 事件流（state_sync/progress_update/clause_completed/task_completed）"],
            ["GET", "/api/contracts/{id}/review-results", "查询审查结果列表"],
            ["PATCH", "/api/review-results/{id}", "人工复核（含 reviewer_id + 角色校验）"],
            ["GET", "/api/contracts/{id}/checklists", "查询角色清单"],
        ],
        caption="表3.2  后端 1 API 端点",
        col_widths_cm=[2.0, 6.0, 7.5],
    )


def backend1_chapter_4(doc):
    """后端 1 第 4 章 — 核心实现与关键技术."""
    add_chapter_heading(doc, "4.1 RAG 双路检索与融合实现", 2)
    add_code_block(doc, """# rag/retrievers.py
class BM25Retriever:
    def __init__(self, docs):
        tokenized = [list(_tokenize(d.page_content)) for d in docs]
        self._bm25 = BM25Okapi(tokenized)
        self._docs = docs

    def retrieve(self, query: str, k: int = 10):
        scores = self._bm25.get_scores(list(_tokenize(query)))
        top = np.argsort(scores)[::-1][:k]
        return [(self._docs[i], float(scores[i])) for i in top]

class ChromaRetriever:
    def __init__(self, vs):
        self._vs = vs  # Chroma(persist_directory=..., embedding_function=...)

    def retrieve(self, query: str, k: int = 10):
        hits = self._vs.similarity_search_with_score(query, k=k)
        # 把 L2 距离转换为 0~1 区间的相似度
        return [(doc, 1.0 / (1.0 + score)) for doc, score in hits]""")
    rag_img = gen_rag_pipeline_diagram()
    add_figure(doc, rag_img, "图4.1  RAG 双路检索 + RRF 融合 + qwen3-rerank 重排序 + DeepSeek 审查管线", width_cm=15)

    add_chapter_heading(doc, "4.2 RRF 融合算法实现", 2)
    add_code_block(doc, """# rag/fusion.py
def rrf_fuse(rankings: dict, k: int = 60) -> list:
    \"\"\"Reciprocal Rank Fusion：score = Σ 1/(k + rank_i)\"\"\"
    fused = defaultdict(float)
    sources = defaultdict(list)
    for retriever, ranked_list in rankings.items():
        for rank, (doc, _) in enumerate(ranked_list, start=1):
            doc_id = doc.metadata.get("source", str(id(doc)))
            fused[doc_id] += 1.0 / (k + rank)
            sources[doc_id].append(retriever)
    sorted_docs = sorted(fused.items(), key=lambda x: -x[1])
    return [(doc_id, score, sources[doc_id]) for doc_id, score in sorted_docs]""")

    add_chapter_heading(doc, "4.3 DeepSeek 结构化审查 Prompt 工程", 2)
    add_body(doc, "审查 Prompt 由 4 段构成：角色声明 + 任务约束 + 上下文（条款 + 证据）+ 输出 schema。证据字段强制要求 LLM 只引用已检索到的文档编号，从源头杜绝幻觉。失败自动重试 1 次，重试失败回退 Week1 关键词规则引擎，保证审查不中断。")
    add_code_block(doc, """# services/review_service.py
REVIEW_PROMPT = ChatPromptTemplate.from_template(\"\"\"
你是大宗商品交易合同的风险审查专家。请基于以下条款文本与检索到的知识证据，
输出结构化 JSON 风险审查结果。

【条款】{clause}

【证据】{evidence}

【输出格式】严格输出以下 JSON，禁止额外说明文字：
{{
  "risk_level": "高/中/低/无明显风险",
  "issue": "问题说明 (50 字内)",
  "suggestion": "修改建议 (80 字内)",
  "evidence_ids": ["KD-XXXX", ...]
}}
\"\"\")""")

    add_chapter_heading(doc, "4.4 并发审查与 SSE 流式推送", 2)
    add_body(doc, "审查任务通过 asyncio.create_task 异步执行，每完成一条条款即通过 asyncio.Queue 向订阅者推送 clause_completed 事件。并发度通过 Semaphore(5) 控制，避免 LLM 服务过载。41 条款从 230s 降至 25s，性能提升 9.2×。")
    add_code_block(doc, """# services/review_service.py
_semaphore = asyncio.Semaphore(5)

async def review_clause(clause, task_id):
    async with _semaphore:
        evidence = await rag.retrieve(clause.text, top_k=3)
        try:
            result = await llm.ainvoke(REVIEW_PROMPT.format(...))
            parsed = json.loads(result.content)
        except Exception:
            # 失败重试 1 次，再失败回退 Week1 关键词规则
            parsed = await _fallback_keyword_review(clause)
        await sse.publish(task_id, {
            "type": "clause_completed",
            "clause_id": clause.id,
            **parsed,
        })
        return parsed

async def run_review_task(task_id, clauses):
    return await asyncio.gather(*[review_clause(c, task_id) for c in clauses])""")
    add_screenshot(doc, "review_result_tab",
                   "图4.2  合同详情页 — 审查结果 Tab 实时展示 RAG 证据与角色清单", width_cm=14)

    add_chapter_heading(doc, "4.5 角色清单生成与联动", 2)
    add_body(doc, "LLM 在审查每条条款时同步生成法务、采购、财务三类角色的待办清单项，单条条款完成后随 clause_completed 事件推送 role_checklist 字段。审查结果 PATCH 复核接口会调用 _auto_confirm_checklist() 自动联动对应清单项的状态从 pending → confirmed。")
    add_screenshot(doc, "rag_evidence_panel",
                   "图4.3  条款审查结果底部 RAG 证据来源面板（相似度百分比 + 引用片段）", width_cm=14)

    add_chapter_heading(doc, "4.6 检索方案对比与性能指标", 2)
    cmp_img = gen_comparison_chart(
        values=[0.569, 0.542],
        labels=["平均 MRR"],
        title="检索模型对比 (MRR)",
        out_name="rag_compare_mrr.png",
    )
    add_figure(doc, cmp_img, "图4.4  Chroma-Only vs BM25+RRF+Rerank 的 MRR 对比", width_cm=12)
    add_data_table(
        doc,
        ["指标", "Chroma-Only", "BM25+RRF+Rerank", "结论"],
        [
            ["平均 MRR", "0.569", "0.542", "Chroma-Only 略优 (Δ=+0.027)"],
            ["Hit@3", "8/12 (66.7%)", "7/12 (58.3%)", "Chroma-Only 略优"],
            ["单条查询平均耗时", "约 0.4s", "约 0.9s", "Chroma-Only 快约 2.2 倍"],
            ["证据多样性", "较集中", "更分散", "BM25+RRF+Rerank 多源融合"],
            ["41 条款审查耗时", "约 25s（5 并发）", "约 25s（5 并发）", "端到端性能相当"],
        ],
        caption="表4.1  RAG 双方案评估结果（12 条 query 评测集）",
        col_widths_cm=[3.5, 3.5, 4.5, 4.5],
    )
    perf_img = gen_perf_chart()
    add_figure(doc, perf_img, "图4.5  审查性能演进：41 条款耗时从 230s → 25s (9.2×)", width_cm=12)


def backend1_chapter_5(doc):
    """后端 1 第 5 章 — 总结与展望."""
    add_chapter_heading(doc, "5.1 实验总结", 2)
    add_body(doc, "本章对后端 1（智能审查管线）的开发工作进行总结。本模块作为系统的「智能核心」，实现了从 RAG 检索到 LLM 审查到 SSE 实时推送的完整智能管线，覆盖 9 个核心文件、约 1,941 行代码。关键技术点包括：")
    add_bullets(doc, [
        "双路检索与 RRF 融合：去重合并 BM25 关键词匹配与 Chroma 语义匹配结果，提升召回多样性。",
        "DashScope qwen3-rerank 重排序：精排 top-3 证据，弥补单一嵌入相似度的语义盲区。",
        "DeepSeek Chat 结构化审查：Prompt 强制 JSON 输出，约束 evidence_ids 避免幻觉。",
        "asyncio.gather + Semaphore(5) 并发审查：41 条款耗时 230s → 25s，性能提升 9.2×。",
        "SSE 事件流 + state_sync 断线恢复：保证审查进度在网络抖动下的可靠性。",
        "三层角色权限校验：路由级 + 函数级 + 角色匹配，防止越权复核。",
    ])
    add_body(doc, "评测结果表明 Chroma-Only 在小规模知识库上略优，但 BM25+RRF+Rerank 在证据多样性与长尾召回上更具扩展潜力，因此保留为默认方案。")

    add_chapter_heading(doc, "5.2 不足与改进方向", 2)
    add_body(doc, "本模块仍存在以下不足，值得在后续工作中改进：")
    add_bullets(doc, [
        "评测样本仅 12 条 query，统计显著性有限。未来应扩充到 50+ 条 query 提升评估可信度。",
        "未引入 query 改写 / HyDE 等 query-side 增强策略，对低频 query 的召回率仍有提升空间。",
        "未评估 Faithfulness（答案忠实度）等 RAG 质量指标，无法量化幻觉率。",
        "BM25 中文按字切分，未尝试 jieba 分词或更精细的中文 NLP 预处理。",
        "重排序仅使用 DashScope 单一模型，可尝试多模型融合或级联策略。",
        "SSE 事件未持久化，服务重启后历史事件无法回放，影响审计追溯完整性。",
    ])


def backend1_appendix_a(doc):
    add_chapter_heading(doc, "A.1  RAG 管线入口（rag/engine.py）", 3)
    add_code_block(doc, """# backend/app/rag/engine.py
class RagEngine:
    def __init__(self):
        self.bm25 = BM25Retriever(load_all_docs())
        self.chroma = ChromaRetriever(
            Chroma(persist_directory="chroma",
                   embedding_function=DashScopeEmbeddings())
        )
        self.reranker = QwenReranker()

    async def retrieve(self, query: str, top_k: int = 3):
        bm25_hits = await asyncio.to_thread(self.bm25.retrieve, query, k=10)
        chroma_hits = await asyncio.to_thread(self.chroma.retrieve, query, k=10)
        fused = rrf_fuse({"bm25": bm25_hits, "chroma": chroma_hits}, k=60)
        reranked = await self.reranker.rerank(query, fused[:20], top_k=top_k)
        return reranked""")

    add_chapter_heading(doc, "A.2  并发审查入口（services/review_service.py）", 3)
    add_code_block(doc, """# backend/app/services/review_service.py
_semaphore = asyncio.Semaphore(5)

async def review_clause(clause, task_id):
    async with _semaphore:
        evidence = await rag.retrieve(clause.text, top_k=3)
        try:
            result = await llm.ainvoke(REVIEW_PROMPT.format_messages(
                clause=clause.text, evidence=evidence))
            parsed = json.loads(result.content)
        except Exception:
            parsed = await _fallback_keyword_review(clause)
        await sse.publish(task_id, {
            "type": "clause_completed",
            "clause_id": clause.id, **parsed,
        })
        return parsed

async def run_review_task(task_id, clauses):
    return await asyncio.gather(*[review_clause(c, task_id) for c in clauses])""")


# ----- BACKEND 2 (刘原野 — 业务基础设施) -----

def backend2_chapter_2(doc):
    """后端 2 第 2 章 — 相关技术与理论基础."""
    add_chapter_heading(doc, "2.1 FastAPI 与 Pydantic 数据建模", 2)
    add_body(doc, "FastAPI 是基于 Python 类型提示的现代化 Web 框架，核心特性包括：(1) 基于 Starlette 的高性能异步 ASGI 服务器；(2) 基于 Pydantic 的请求/响应数据校验；(3) 自动生成 OpenAPI 文档（/docs 与 /redoc）；(4) 依赖注入系统简化服务装配。本系统所有 21 个 API 端点均通过 FastAPI 暴露，路径前缀统一为 /api/。")
    add_body(doc, "Pydantic 在本系统承担三重角色：(1) 请求体 / 响应体的 schema 定义与自动校验；(2) model_dump(mode=\"json\") 把 ORM/dataclass 对象安全地序列化为 JSON 字符串写入 Mock 文件；(3) 通过 Config 类冻结字段顺序，保证生成的 JSON 文件结构稳定可读。")

    add_chapter_heading(doc, "2.2 asyncio 与异步存储", 2)
    add_body(doc, "asyncio 是 Python 3.4+ 引入的标准库，提供基于事件循环的协程并发模型。本系统的存储层（mock/data.py: AsyncMockDataStore）经历了三版演进：v1 同步版阻塞事件循环（41 条款审查 230s）；v2 异步存储（内存缓存 + asyncio.Lock + asyncio.to_thread 异步刷盘，降至 51s）；v3 并发审查（asyncio.gather + Semaphore(5)，降至 25s）。核心模式是：同步 I/O 用 asyncio.to_thread offload 到默认 ThreadPoolExecutor，加锁写共享内存缓存。")

    add_chapter_heading(doc, "2.3 文档解析与条款拆分", 2)
    add_body(doc, "本系统支持三种合同上传格式：.txt（UTF-8 直接读取）、.docx（python-docx 遍历段落与表格按文档顺序拼接）、.pdf（pypdf 提取每页文本按换行拼接后清洗页眉页脚）。条款拆分采用正则分段 + 关键词评分的混合算法：8 类锚点正则（中文「第N条」、英文 Article N、数字编号 1.1.1 等）做粗切分；7 品类 × 18 风险维度的关键词词典做打分排序；相邻相似段合并避免条款过细。")

    add_chapter_heading(doc, "2.4 审计与合规闭环", 2)
    add_body(doc, "审计日志采用 append-only 设计原则：写入后不可修改、不可删除（保证合规可追溯）。通过 AuditEventType 枚举管理 8 类事件（TASK_CREATED / TASK_COMPLETED / TASK_FAILED / REVIEW_UPDATED / CHECKLIST_UPDATED / REPORT_GENERATED / CONTRACT_DELETED / KNOWLEDGE_DOCUMENT_DELETED），每条记录包含 event_id、event_type、actor_id、contract_id、payload、created_at 六个字段。查询支持多条件筛选与分页，便于事后追溯。")


def backend2_chapter_3(doc):
    """后端 2 第 3 章 — 核心模块设计 + API 接口设计."""
    add_chapter_heading(doc, "3.2.1 AsyncMockDataStore 异步存储（mock/data.py）", 3)
    add_body(doc, "AsyncMockDataStore 是整个后端的数据底座，约 173 行代码，支撑 8 张表的并发读写。")
    add_bullets(doc, [
        "内存 dict 作为主存：_cache = {table: [records]} 提供毫秒级查询",
        "asyncio.Lock 保证并发写安全：所有 mutation 操作都在 _lock 保护下进行",
        "asyncio.to_thread 把同步 JSON 落盘异步化：避免阻塞事件循环",
        "lifespan 启动时一次性加载全部 mock JSON 到内存：启动时间约 200ms",
        "原子替换：通过 tmp 文件 + .replace() 原子替换目标文件，避免读到半文件",
    ])

    add_chapter_heading(doc, "3.2.2 合同与条款服务（services/contract_service.py）", 3)
    add_body(doc, "合同服务约 334 行，提供合同 CRUD + 文本/文件上传 + 条款拆分三大能力。split_clauses() 串联正则分段与关键词评分两个阶段，输出结构化 Clause 列表（含 clause_id 雪花 ID、contract_id 关联、score 用于后续按风险排序）。")

    add_chapter_heading(doc, "3.2.3 报告服务（services/report_service.py）", 3)
    add_body(doc, "报告服务约 455 行，支持 Markdown 简洁版与 Word 完整版两种输出。生成过程通过 asyncio.create_task fire-and-forget 异步执行，前端通过 /reports/{id} 轮询状态。Word 完整版含封面 + 合同概况 + 风险统计 + 逐条审查明细 + 角色清单 + 人工复核记录 + 证据来源 + 自动分页。")

    add_chapter_heading(doc, "3.2.4 审计服务（services/audit_service.py）", 3)
    add_body(doc, "审计服务约 100 行，提供追加写入 + 多条件筛选 + 分页查询三大能力。所有 8 类事件的写入流程：服务层调用 store.append_audit_log()，AsyncMockDataStore 内部加锁并异步刷盘。查询支持 contract_id / event_type / actor_id 多条件筛选与 page / page_size 分页。")

    add_chapter_heading(doc, "3.2.5 知识库服务（services/knowledge_service.py）", 3)
    add_body(doc, "知识库服务约 153 行，提供知识文档 CRUD、文件上传、Chroma 索引、级联删除四大能力。删除知识文档时同步调用 rag_engine.delete_document(id) 清理 Chroma 中对应分块，避免证据悬空。")

    add_chapter_heading(doc, "3.3 API 接口设计", 2)
    add_body(doc, "后端 2 对外提供 14 个 REST 端点 + 2 个目录：")
    add_data_table(
        doc,
        ["业务域", "端点数", "典型端点"],
        [
            ["合同管理", "4", "POST/GET/DELETE /api/contracts"],
            ["报告", "5", "POST/GET /api/contracts/{id}/reports, GET /api/reports/{id}/download"],
            ["审计", "1", "GET /api/audit-logs (filter + page)"],
            ["知识库", "6", "CRUD + /upload + /index + /content"],
            ["Pydantic Schema", "13", "schemas/ 目录（共享）"],
        ],
        caption="表3.2  后端 2 API 端点",
        col_widths_cm=[3.5, 2.0, 10.0],
    )


def backend2_chapter_4(doc):
    """后端 2 第 4 章 — 核心实现与关键技术."""
    add_chapter_heading(doc, "4.1 AsyncMockDataStore 异步存储实现", 2)
    add_code_block(doc, """# backend/app/mock/data.py
class AsyncMockDataStore:
    def __init__(self, data_dir: Path):
        self._cache: dict[str, list[dict]] = {}
        self._lock = asyncio.Lock()
        self._data_dir = data_dir

    async def insert(self, table: str, record: dict):
        async with self._lock:
            self._cache.setdefault(table, []).append(record)
            await asyncio.to_thread(self._flush, table)

    async def get(self, table: str, **filters) -> list[dict]:
        # 内存读取，毫秒级响应
        return [r for r in self._cache.get(table, []) if match(r, filters)]

    def _flush(self, table: str):
        path = self._data_dir / f"{table}.json"
        tmp = path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._cache[table], f, ensure_ascii=False, indent=2)
        tmp.replace(path)  # 原子替换，避免读到半文件""")

    add_chapter_heading(doc, "4.2 条款拆分引擎实现", 2)
    add_body(doc, "条款拆分引擎串联正则分段与关键词评分两个阶段，输出结构化条款列表。每条 clause 携带 clause_index、clause_type、text、score 四个关键字段，供后续审查直接使用。")
    add_code_block(doc, """# backend/app/services/contract_service.py
def split_clauses(raw_text: str, commodity: str) -> list[Clause]:
    # 阶段 1：正则分段（8 类锚点）
    pattern = (r\"第[一二三四五六七八九十百零]+[条款章节]\"
               r\"|\\d+\\.\\d*|Article \\d+|Section \\d+\")
    raw_segments = re.split(pattern, raw_text)

    # 阶段 2：关键词评分（7 品类 × 18 风险维度）
    keywords = load_keywords(commodity)
    scored = []
    for seg in raw_segments:
        if not seg.strip():
            continue
        score = sum(1 for kw in keywords if kw in seg)
        scored.append(Clause(text=seg.strip(), score=score,
                              type=classify_by_keywords(seg, keywords)))

    # 相邻相似段合并
    return merge_similar_adjacent(scored)""")
    split_img = gen_clause_split_diagram()
    add_figure(doc, split_img, "图4.1  条款拆分混合算法流程", width_cm=14)

    add_chapter_heading(doc, "4.3 报告生成器实现", 2)
    add_body(doc, "报告生成器 services/report_service.py 支持 Markdown 简洁版与 Word 完整版两种输出。生成过程通过 asyncio.create_task 异步 fire-and-forget，前端通过 /reports/{id} 轮询状态。")
    add_code_block(doc, """# backend/app/services/report_service.py
async def generate_report(report_id: str, contract_id: str, fmt: str):
    contract = await store.get_contract(contract_id)
    results = await store.get_review_results(contract_id)
    checklists = await store.get_checklists(contract_id)

    if fmt == "md":
        content = build_markdown_report(contract, results, checklists)
        path = REPORTS_DIR / f"{report_id}.md"
        await asyncio.to_thread(path.write_text, content, encoding="utf-8")
    elif fmt == "docx":
        doc = build_docx_report(contract, results, checklists)
        path = REPORTS_DIR / f"{report_id}.docx"
        await asyncio.to_thread(doc.save, str(path))

    await store.update_report(report_id, status="completed")""")
    add_screenshot(doc, "report_tab",
                   "图4.2  合同详情 — 报告 Tab：Markdown / Word 双格式生成与下载", width_cm=14)

    add_chapter_heading(doc, "4.4 审计日志服务实现", 2)
    add_body(doc, "审计事件类型定义在 schemas/audit.py 的 AuditEventType 枚举中。每条记录包含 event_id（雪花 ID）、event_type、actor_id（操作人）、contract_id（关联合同，可选）、payload（事件详情 JSON）、created_at（ISO 8601 时间戳）六个字段。append-only 设计保证合规可追溯。")
    add_screenshot(doc, "audit_log_page",
                   "图4.3  审计日志页面：合同 ID / 事件类型 / 操作人 ID 多条件筛选 + 分页", width_cm=14)

    add_chapter_heading(doc, "4.5 知识库管理与 Chroma 同步", 2)
    add_body(doc, "索引流程：POST /api/knowledge/documents/{id}/index 触发后，服务读取文档正文 → 调用 LangChain RecursiveCharacterTextSplitter 切分（chunk_size=500, overlap=50）→ 批量调用 DashScopeEmbeddings 生成 1536 维向量 → Chroma.add_texts() 写入并 persist。级联删除流程：先调用 rag_engine.delete_document(id) 清理 Chroma 分块，再从 mock/knowledge_documents.json 移除记录，最后写入 KNOWLEDGE_DOCUMENT_DELETED 审计事件。")
    add_screenshot(doc, "knowledge_page",
                   "图4.4  知识库管理页：搜索筛选 + 索引状态徽标 + 文档卡片网格", width_cm=14)
    add_screenshot(doc, "knowledge_detail_modal",
                   "图4.5  知识文档详情弹窗：完整正文 + 元数据 + 索引状态", width_cm=14)
    add_screenshot(doc, "create_doc_modal",
                   "图4.6  创建知识文档弹窗：标题 + 来源类型 + 文件上传 + 粘贴文本", width_cm=14)
    add_screenshot(doc, "reports_dashboard",
                   "图4.7  报告中心仪表盘：4 个统计卡片 + 状态/合同筛选 + 报告列表 + 下载", width_cm=14)

    add_chapter_heading(doc, "4.6 合同级联删除实现", 2)
    add_body(doc, "DELETE /api/contracts/{id} 实现完整的级联删除：清理范围包括 contracts / clauses / review_tasks / review_results / checklists / reports 6 张表中的关联记录，以及 backend/reports/ 目录下该合同对应的报告文件。审计日志保留：CONTRACT_DELETED 事件被写入 audit_logs.json，记录删除人 actor_id 与合同元信息快照，保证事后追溯能力。删除流程是事务性的：先在内存中标记所有待删除记录 → 调用 store.bulk_delete() 一次性清理 → 同步删除文件系统中的报告 .md/.docx 文件 → 写入审计事件。中途任意步骤失败，记录会被回滚，避免出现「合同已删除但报告文件残留」的不一致状态。")

    add_chapter_heading(doc, "4.7 性能演进对比", 2)
    add_data_table(
        doc,
        ["版本", "41 条款审查耗时", "瓶颈", "优化措施"],
        [
            ["Week1 同步版", "230s", "同步 I/O 阻塞事件循环", "—"],
            ["Week1 异步存储", "51s", "仍串行执行", "AsyncMockDataStore + 内存缓存"],
            ["Week1 并发审查", "~25s", "LLM 调用排队", "asyncio.gather + Semaphore(5)"],
        ],
        caption="表4.1  异步存储与并发优化效果",
        col_widths_cm=[3.5, 4.5, 4.0, 5.0],
    )


def backend2_chapter_5(doc):
    """后端 2 第 5 章 — 总结与展望."""
    add_chapter_heading(doc, "5.1 实验总结", 2)
    add_body(doc, "本章对后端 2（业务基础设施）的开发工作进行总结。本模块作为系统的「数据底座 + 合规闭环」，覆盖 15 个核心文件、约 1,943 行代码。关键技术点包括：")
    add_bullets(doc, [
        "AsyncMockDataStore 异步存储：内存缓存 + asyncio.Lock + 异步刷盘，性能提升 4.5×。",
        "条款拆分混合算法：正则分段 + 关键词评分，覆盖 7 品类 18 风险维度。",
        "异步报告生成：asyncio.create_task fire-and-forget，md/docx 双格式。",
        "审计留痕：8 类事件 append-only，多条件筛选 + 分页查询。",
        "级联删除：合同删除自动清理 6 类关联数据，审计日志保留可追溯。",
    ])

    add_chapter_heading(doc, "5.2 不足与改进方向", 2)
    add_body(doc, "本模块仍存在以下不足，值得在后续工作中改进：")
    add_bullets(doc, [
        "Mock JSON 文件存储扩展性有限，未来应迁移到 SQLite 或 PostgreSQL + pgvector。",
        "异步文件上传大文件分片与断点续传尚未实现，超大合同可能上传超时。",
        "报告模板固定，无法按企业 / 品类自定义样式与品牌 logo。",
        "审计日志的可视化分析（按月/按角色/按事件类型的统计图表）尚未实现。",
        "条款拆分算法在极长合同（>500 条）下性能下降，需引入并行切分。",
    ])


def backend2_appendix_a(doc):
    add_chapter_heading(doc, "A.1  条款拆分引擎（services/contract_service.py）", 3)
    add_code_block(doc, """# backend/app/services/contract_service.py
def split_clauses(raw_text: str, commodity: str) -> list[Clause]:
    pattern = (r\"第[一二三四五六七八九十百零]+[条款章节]\"
               r\"|\\d+\\.\\d*|Article \\d+|Section \\d+\")
    raw_segments = re.split(pattern, raw_text)
    keywords = load_keywords(commodity)
    scored = []
    for seg in raw_segments:
        if not seg.strip():
            continue
        score = sum(1 for kw in keywords if kw in seg)
        scored.append(Clause(text=seg.strip(), score=score, ...))
    return merge_similar_adjacent(scored)""")

    add_chapter_heading(doc, "A.2  报告生成异步入口（services/report_service.py）", 3)
    add_code_block(doc, """# backend/app/services/report_service.py
async def generate_report(report_id: str, contract_id: str, fmt: str):
    contract = await store.get_contract(contract_id)
    results = await store.get_review_results(contract_id)
    if fmt == "md":
        content = build_markdown(contract, results)
        await asyncio.to_thread(write_file, f\"reports/{report_id}.md\", content)
    elif fmt == "docx":
        doc = build_docx(contract, results)
        await asyncio.to_thread(doc.save, f\"reports/{report_id}.docx\")
    await store.update_report(report_id, status=\"completed\")""")


# ----- FRONTEND (刘仕婷 — 全栈体验) -----

def frontend_chapter_2(doc):
    """前端 第 2 章 — 相关技术与理论基础."""
    add_chapter_heading(doc, "2.1 Vue 3 组合式 API 与响应式系统", 2)
    add_body(doc, "Vue 3.5 采用组合式 API（Composition API）替代 Vue 2 的 Options API：使用 ref() / reactive() / computed() / watch() 等函数组织逻辑，更适合大型项目的代码复用与类型推导。响应式系统基于 Proxy 代理实现，比 Vue 2 的 Object.defineProperty 更细粒度，能追踪数组下标变化、Map/Set 等集合类型。本系统所有组件均使用 <script setup> 语法糖，单文件 SFC 平均 60~150 行。")

    add_chapter_heading(doc, "2.2 Pinia 状态管理", 2)
    add_body(doc, "Pinia 是 Vue 官方推荐的状态管理库，替代 Vuex 4：基于 Composition API 风格、完整的 TypeScript 支持、对 DevTools 友好、支持模块化 stores。本系统按业务域划分 7 个 store：user、contracts、review、checklist、knowledge、reports、audit，每个 store 暴露明确的 action（如 fetchContracts / createReviewTask），并在必要时通过 computed 提供衍生数据。")

    add_chapter_heading(doc, "2.3 Vite 6 构建工具链", 2)
    add_body(doc, "Vite 6 基于原生 ES Modules + esbuild 提供极速冷启动（<1s）与即时的 HMR（Hot Module Replacement），生产构建使用 Rollup。本系统配置 Vite 6.4 产出 1583+ modules，构建零错误。Tailwind 3.4 提供工具类样式 + 自定义毛玻璃主题（bg-white/70 + backdrop-blur-md + rounded-2xl + shadow-sm），覆盖 11 页面 + 20+ 组件的视觉一致性。")

    add_chapter_heading(doc, "2.4 SSE 客户端与 EventSource", 2)
    add_body(doc, "Server-Sent Events 是基于 HTTP 的服务器推送技术，前端通过浏览器原生的 EventSource API 接收。EventSource 自动处理重连（默认 3 秒）与 Last-Event-ID 续传，但无法自定义请求头（本项目通过 URL query 参数绕开）。本系统的 utils/sse.js 在 EventSource 基础上封装了 4 类事件处理（state_sync / progress_update / clause_completed / task_completed），并通过 query 参数 sessionId 维持 SSE 连接生命周期与 store 状态同步。")


def frontend_chapter_3(doc):
    """前端 第 3 章 — 核心模块设计 + API 接口设计."""
    add_chapter_heading(doc, "3.2.1 路由层（router/index.js）", 3)
    add_body(doc, "vue-router 4 配置 7 条路由：/contracts（合同列表）、/contracts/new（新建）、/contracts/:id（详情含 4 个 Tab）、/knowledge、/reports、/audit-logs、/login。ContractDetailPage 通过嵌套子路由承载 4 个 Tab（条款 / 审查结果 / 角色清单 / 报告），每个 Tab 独立 store 加载避免一次性请求过大。")

    add_chapter_heading(doc, "3.2.2 组件层（20+ 通用组件）", 3)
    add_body(doc, "组件按职责分四组：")
    add_bullets(doc, [
        "卡片类（ContractCard / ReportCard / KnowledgeDocCard）：列表渲染",
        "表单类（CreateDocModal）：新建/编辑，统一使用 Teleport 渲染到 body 根节点",
        "进度类（ReviewProgressBar）：SSE 实时反馈",
        "详情类（ReviewDetailPanel / ClausePanel）：条款/审查结果展示",
    ])

    add_chapter_heading(doc, "3.2.3 状态管理层（7 个 Pinia Store）", 3)
    add_body(doc, "user / contracts / review / checklist / knowledge / reports / audit 七个 store 按业务域隔离。review store 是最复杂的：维护 activeTask / progress / clauses / results 四个核心 state，SSE 事件 handler 实时更新；切换合同时主动 reset 避免脏数据；task_completed 事件触发后自动清理 EventSource 连接。")

    add_chapter_heading(doc, "3.2.4 工具层（utils/）", 3)
    add_body(doc, "utils/api.js 封装 fetch：base URL 注入 + JSON 序列化 + 错误处理（含 409/422/500 分类提示）+ 超时控制。utils/sse.js 封装 EventSource：4 类事件分发 + query 参数 sessionId 维持连接。所有 store 通过 utils/api.js 调用后端，避免重复样板代码。")

    add_chapter_heading(doc, "3.3 API 接口消费设计", 2)
    add_body(doc, "前端消费 21 个 REST 端点 + 1 个 SSE 事件流，按业务线分组如下：")
    add_data_table(
        doc,
        ["业务线", "API 数", "典型端点", "前端消费页面"],
        [
            ["合同管理", "4", "POST/GET/DELETE /api/contracts", "ContractList / New / Detail"],
            ["条款与审查", "3", "GET /clauses, POST /review-tasks, SSE /events", "ClausesTab / ReviewTab"],
            ["角色清单", "2", "GET /checklists, PATCH /checklists/{id}", "ChecklistTab"],
            ["报告", "5", "POST /reports, GET /reports/{id}, GET /download", "ReportsTab / ReportsPage"],
            ["审计日志", "1", "GET /api/audit-logs (filter+page)", "AuditLogPage"],
            ["知识库", "6", "CRUD + /upload + /index + /content", "KnowledgePage"],
        ],
        caption="表3.2  前端消费的 API 数据契约",
        col_widths_cm=[3.0, 1.8, 6.5, 4.7],
    )

    add_chapter_heading(doc, "3.4 协作接口与前端交互", 2)
    add_body(doc, "前端与后端 1 / 后端 2 的协作接口主要通过三套约定：")
    add_bullets(doc, [
        "REST API：21 个端点使用统一的 JSON Schema（Pydantic model_dump(mode=\"json\")），前端按字段类型反序列化",
        "SSE 事件流：4 类事件统一格式（type + payload），前端 utils/sse.js 路由到对应 store action",
        "错误响应：4xx/5xx + {detail: \"...\"}，前端 utils/api.js 包装为 ApiError 并按状态码分类提示",
    ])


def frontend_chapter_4(doc):
    """前端 第 4 章 — 核心实现与关键技术."""
    add_chapter_heading(doc, "4.1 路由模型与权限守卫", 2)
    add_body(doc, "路由元信息 meta 支持多角色权限标签：{ adminOnly: true } 仅管理员可访问（合同新建、报告生成）、{ roles: ['legal', 'procurement', 'finance'] } 业务角色可访问。守卫函数 router.beforeEach() 检查 store.user.role，非登录用户跳转到 /login。")
    add_code_block(doc, """// frontend/src/router/index.js
const routes = [
  { path: '/', redirect: '/contracts' },
  { path: '/contracts', component: ContractListPage },
  { path: '/contracts/new', component: ContractNewPage, meta: { adminOnly: true } },
  { path: '/contracts/:id', component: ContractDetailPage,
    children: [
      { path: '', redirect: 'clauses' },
      { path: 'clauses', component: ClausesTab },
      { path: 'review', component: ReviewTab },
      { path: 'checklist', component: ChecklistTab },
      { path: 'reports', component: ReportsTab },
    ] },
  { path: '/knowledge', component: KnowledgePage },
  { path: '/reports', component: ReportsPage },
  { path: '/audit-logs', component: AuditLogPage },
];

router.beforeEach((to, from) => {
  const userStore = useUserStore();
  if (!userStore.user) return { path: '/login' };
  if (to.meta.adminOnly && !userStore.isAdmin) {
    return { path: '/contracts' };
  }
});""")

    add_chapter_heading(doc, "4.2 SSE 客户端封装", 2)
    add_body(doc, "utils/sse.js 封装 EventSource，处理 4 类事件：state_sync（断线恢复时推送完整状态）、progress_update（审查进度变化）、clause_completed（单条审查完成，含 risk_level/issue/suggestion/evidence/role_checklist）、task_completed（全部完成）。心跳超时自动重连，重连时携带 Last-Event-ID 以避免事件丢失。")
    add_code_block(doc, """// frontend/src/utils/sse.js
export function subscribeSSE(taskId, handlers) {
  const es = new EventSource(
    `${BASE_URL}/api/review-tasks/${taskId}/events`);
  ['state_sync', 'progress_update', 'clause_completed', 'task_completed']
    .forEach(evt => es.addEventListener(evt,
      e => handlers[evt]?.(JSON.parse(e.data))));
  return () => es.close();
}""")

    add_chapter_heading(doc, "4.3 角色权限控制", 2)
    add_body(doc, "前端根据 store.user.role 做两层控制：(1) 路由级 meta: { adminOnly: true } 守卫；(2) 组件级 :disabled + tooltip 提示（如「仅管理员可发起审查」）。三类业务角色只能看到与核验清单项相关的按钮，灰态显示拒绝操作。")
    add_screenshot(doc, "role_switch_dropdown",
                   "图4.1  角色切换下拉菜单：法务 / 采购 / 财务 / 管理员四角色一键切换", width_cm=10)

    add_chapter_heading(doc, "4.4 业务页面运行效果", 2)
    add_body(doc, "以下为前端实现的核心业务页面运行截图，覆盖合同管理、新建、知识库、报告中心、审计日志五个页面。")
    add_screenshot(doc, "contract_list",
                   "图4.2  合同管理列表页：毛玻璃卡片 + 风险徽标 + 品类筛选 + 搜索", width_cm=14)
    add_screenshot(doc, "contract_new",
                   "图4.3  新建合同表单页：合同名称 + 商品品类 + 合同类型 + 相对方 + 表单验证", width_cm=14)
    add_screenshot(doc, "knowledge_page",
                   "图4.4  知识库管理页：搜索筛选栏 + 文档卡片网格 + 索引状态徽标", width_cm=14)
    add_screenshot(doc, "reports_dashboard",
                   "图4.5  报告中心仪表盘：4 个统计卡片 + 状态/合同筛选 + 报告列表 + 下载", width_cm=14)
    add_screenshot(doc, "audit_log_page",
                   "图4.6  审计日志页面：合同 ID / 事件类型 / 操作人 ID 多条件筛选 + 分页", width_cm=14)

    add_chapter_heading(doc, "4.5 构建质量与性能指标", 2)
    add_data_table(
        doc,
        ["指标", "数值"],
        [
            ["前端源代码行数", "约 2,477 行（Vue SFC 含模板）"],
            ["页面数", "11"],
            ["组件数", "20+"],
            ["Pinia Store 数", "7"],
            ["Vite 构建产物 modules", "1583+"],
            ["构建错误", "0"],
            ["首屏加载（dev 模式）", "< 1s"],
            ["Tailwind 工具类覆盖", "11 页面 + 20+ 组件"],
        ],
        caption="表4.1  前端构建质量与性能指标",
        col_widths_cm=[5.0, 10.0],
    )


def frontend_chapter_5(doc):
    """前端 第 5 章 — 总结与展望."""
    add_chapter_heading(doc, "5.1 实验总结", 2)
    add_body(doc, "本章对前端（全栈体验）的开发工作进行总结。本模块作为系统的「用户交互层」，完整交付 11 页面 + 20+ 组件 + 7 stores + 2 工具函数的 Vue 3.5 全栈前端，源代码约 2,477 行（覆盖 SFC 模板）。关键技术点包括：")
    add_bullets(doc, [
        "Vue 3.5 + Vite 6 + Pinia：现代化 Vue 生态，构建零错误。",
        "SSE 客户端封装：state_sync 断线恢复 + 4 类事件实时分发。",
        "Tailwind 3.4 工具类 + 毛玻璃主题：视觉一致性 + 快速迭代。",
        "角色权限控制：路由级守卫 + 组件级 :disabled tooltip 双层防护。",
        "7 store 业务域隔离：状态规范化，切换合同自动 reset 避免脏数据。",
    ])

    add_chapter_heading(doc, "5.2 不足与改进方向", 2)
    add_body(doc, "本模块仍存在以下不足，值得在后续工作中改进：")
    add_bullets(doc, [
        "未引入 TypeScript：当前 JavaScript 在大型项目中类型安全不足，重构风险高。",
        "缺少自动化测试：核心 store 与关键组件未覆盖单元测试与端到端测试。",
        "未使用 Pinia 持久化插件：登录态通过 localStorage 手动管理，存在同步问题。",
        "未做服务端渲染（SSR）：首屏 SEO 与加载速度受限，可引入 Nuxt 3 优化。",
        "响应式设计覆盖不完整：当前主要面向桌面浏览器，移动端体验较弱。",
    ])


def frontend_appendix_a(doc):
    add_chapter_heading(doc, "A.1  审查状态管理 Store（stores/review.js）", 3)
    add_code_block(doc, """// frontend/src/stores/review.js
export const useReviewStore = defineStore('review', {
  state: () => ({
    activeTask: null,
    progress: { completed: 0, total: 0 },
    clauses: [],
    results: [],
  }),
  actions: {
    startReview(taskId) {
      this.activeTask = taskId;
      this.unsubscribe = subscribeSSE(taskId, {
        state_sync: e => this._syncState(e),
        progress_update: e => this.progress = e,
        clause_completed: e => this.results.push(e),
        task_completed: () => this.activeTask = null,
      });
    },
    _syncState(snapshot) {
      this.progress = snapshot.progress;
      this.results = snapshot.results;
      this.clauses = snapshot.clauses;
    },
  },
});""")

    add_chapter_heading(doc, "A.2  角色权限守卫（router/index.js）", 3)
    add_code_block(doc, """// frontend/src/router/index.js
router.beforeEach((to, from) => {
  const userStore = useUserStore();
  if (!userStore.user) return { path: '/login' };
  if (to.meta.adminOnly && !userStore.isAdmin) {
    return { path: '/contracts' };
  }
});""")


def main():
    for r in REPORTS:
        out = os.path.join(OUTPUT_DIR, r["filename"])
        path = build_report(TEMPLATE_PATH, out, r["key"], r["title"], r["subtitle"])
        print(f"✅ Generated: {path}")


if __name__ == "__main__":
    main()