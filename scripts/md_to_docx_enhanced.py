#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markdown 审核报告转 Word 文档转换脚本（高可读性增强版）

特性：
- 颜色高亮（状态标签）
- 更好的表格样式
- Emoji 转视觉图标
- 政府公文规范兼容

用法:
    python md_to_docx_enhanced.py --input "审核报告.md" --output "审核报告.docx"
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple, Dict

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches, Cm, Twips
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_PARAGRAPH_ALIGNMENT, WD_LINE_SPACING
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn, nsmap
    from docx.oxml import OxmlElement
except ImportError:
    print("错误：缺少依赖库。请安装：pip install python-docx")
    sys.exit(1)


# 增强版样式常量（高可读性）
class DocumentStyle:
    """文档样式常量（增强版）"""
    # 字号对应关系（磅值）
    FONT_SIZE_ER_HAO = Pt(22)      # 二号
    FONT_SIZE_SAN_HAO = Pt(16)     # 三号
    FONT_SIZE_SI_HAO = Pt(14)      # 四号
    FONT_SIZE_XIAO_SI = Pt(12)     # 小四
    FONT_SIZE_WU_HAO = Pt(10.5)    # 五号

    # 页边距（厘米）- 保持政府公文规范
    MARGIN_TOP = Cm(2.54)
    MARGIN_BOTTOM = Cm(2.54)
    MARGIN_LEFT = Cm(3.17)
    MARGIN_RIGHT = Cm(3.17)

    # 页眉页脚距边界
    HEADER_DISTANCE = Cm(1.5)
    FOOTER_DISTANCE = Cm(1.5)

    # 行距
    LINE_SPACING = Pt(28)

    # 基础颜色
    COLOR_BLACK = RGBColor(0, 0, 0)
    COLOR_DARK_GRAY = RGBColor(128, 128, 128)
    COLOR_WHITE = RGBColor(255, 255, 255)

    # 状态颜色（高可读性）
    COLOR_SUCCESS = RGBColor(0, 150, 0)       # 绿色 - 通过
    COLOR_WARNING = RGBColor(255, 140, 0)     # 橙色 - 警告
    COLOR_DANGER = RGBColor(220, 20, 60)      # 红色 - 不通过
    COLOR_INFO = RGBColor(0, 100, 200)        # 蓝色 - 信息
    COLOR_HIGH = RGBColor(220, 20, 60)        # 高优先级 - 红色
    COLOR_MEDIUM = RGBColor(255, 140, 0)      # 中优先级 - 橙色
    COLOR_LOW = RGBColor(100, 180, 100)       # 低优先级 - 浅绿

    # 背景色
    BG_HIGH = RGBColor(255, 235, 235)         # 高优先级背景 - 浅红
    BG_MEDIUM = RGBColor(255, 245, 230)       # 中优先级背景 - 浅橙
    BG_SUCCESS = RGBColor(240, 255, 240)      # 成功背景 - 浅绿
    BG_INFO = RGBColor(240, 248, 255)         # 信息背景 - 浅蓝
    BG_GRAY = RGBColor(240, 240, 240)         # 灰色背景

    # 表格边框
    TABLE_BORDER_WIDTH = Pt(1)


def set_run_font(run, font_name: str, font_size: Pt, bold: bool = False, color: RGBColor = None):
    """设置文本字体（支持中英文字体）"""
    font = run.font
    font.name = font_name
    font.size = font_size
    font.bold = bold

    # 设置中文字体
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)

    # 设置颜色
    if color:
        font.color.rgb = color


def set_cell_background(cell, color: RGBColor):
    """设置单元格背景色"""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shading = OxmlElement('w:shd')
    # RGBColor 是 RGBColor(r, g, b) 格式
    shading.set(qn('w:fill'), f'{color[0]:02X}{color[1]:02X}{color[2]:02X}')
    tcPr.append(shading)


def set_paragraph_format(paragraph, first_line_indent: Cm = None,
                        line_spacing: Pt = None,
                        space_before: Pt = None,
                        space_after: Pt = None,
                        alignment: WD_ALIGN_PARAGRAPH = None):
    """设置段落格式"""
    pf = paragraph.paragraph_format

    if first_line_indent is not None:
        pf.first_line_indent = first_line_indent

    if line_spacing is not None:
        pf.line_spacing = line_spacing
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY

    if space_before is not None:
        pf.space_before = space_before

    if space_after is not None:
        pf.space_after = space_after

    if alignment is not None:
        pf.alignment = alignment


def setup_page_settings(doc: Document):
    """设置页面格式"""
    section = doc.sections[0]

    # A4纸张
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)

    # 页边距
    section.top_margin = DocumentStyle.MARGIN_TOP
    section.bottom_margin = DocumentStyle.MARGIN_BOTTOM
    section.left_margin = DocumentStyle.MARGIN_LEFT
    section.right_margin = DocumentStyle.MARGIN_RIGHT

    # 页眉页脚距边界
    section.header_distance = DocumentStyle.HEADER_DISTANCE
    section.footer_distance = DocumentStyle.FOOTER_DISTANCE


def setup_header(doc: Document, title: str = "数据共享清单审核报告"):
    """设置页眉"""
    section = doc.sections[0]
    header = section.header

    # 清空默认段落
    header_para = header.paragraphs[0]
    header_para.clear()

    # 添加页眉文本
    run = header_para.add_run(title)
    set_run_font(run, "楷体", DocumentStyle.FONT_SIZE_WU_HAO, color=DocumentStyle.COLOR_DARK_GRAY)

    # 居中对齐
    header_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 添加页眉下划线
    pPr = header_para._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), '000000')
    pBdr.append(bottom)
    pPr.append(pBdr)


def add_document_title(doc: Document, title: str):
    """添加文档大标题"""
    para = doc.add_paragraph()
    run = para.add_run(title)
    set_run_font(run, "黑体", DocumentStyle.FONT_SIZE_ER_HAO, bold=False)
    set_paragraph_format(
        para,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=Pt(12),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_heading_level_1(doc: Document, text: str):
    """添加一级标题"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    set_run_font(run, "黑体", DocumentStyle.FONT_SIZE_SAN_HAO, bold=False)
    set_paragraph_format(
        para,
        space_before=Pt(12),
        space_after=Pt(6),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_heading_level_2(doc: Document, text: str):
    """添加二级标题"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    set_run_font(run, "楷体", DocumentStyle.FONT_SIZE_SI_HAO, bold=True)
    set_paragraph_format(
        para,
        space_before=Pt(8),
        space_after=Pt(4),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_heading_level_3(doc: Document, text: str):
    """添加三级标题"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=True)
    set_paragraph_format(
        para,
        space_before=Pt(4),
        space_after=Pt(4),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_normal_paragraph(doc: Document, text: str, first_line_indent: bool = True, color: RGBColor = None):
    """添加正文段落"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=False, color=color)

    indent = Cm(0.85) if first_line_indent else None
    set_paragraph_format(
        para,
        first_line_indent=indent,
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_highlight_box(doc: Document, text: str, level: str = "info"):
    """添加高亮提示框"""
    para = doc.add_paragraph()

    # 根据级别设置颜色
    color_map = {
        "high": (DocumentStyle.COLOR_DANGER, DocumentStyle.BG_HIGH),
        "medium": (DocumentStyle.COLOR_WARNING, DocumentStyle.BG_MEDIUM),
        "success": (DocumentStyle.COLOR_SUCCESS, DocumentStyle.BG_SUCCESS),
        "info": (DocumentStyle.COLOR_INFO, DocumentStyle.BG_INFO),
    }

    color, bg_color = color_map.get(level, color_map["info"])

    run = para.add_run(text)
    set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=True, color=color)

    set_paragraph_format(
        para,
        first_line_indent=None,
        space_before=Pt(6),
        space_after=Pt(6),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def process_status_tags(text: str) -> Tuple[str, Optional[RGBColor], Optional[RGBColor]]:
    """
    处理状态标签，返回处理后的文本和颜色

    支持的标签：
    - <red>text</red> / 🔴 / ❌ / **不通过**
    - <yellow>text</yellow> / 🟡 / ⚠️
    - <green>text</green> / 🟢 / ✅ / **通过**
    - <blue>text</blue> / 🔵 / 💡
    """
    # 检测高优先级关键词
    if any(kw in text for kw in ['🔴', '❌', '不通过', '高优先级', '立即整改']):
        # 移除emoji
        clean_text = re.sub(r'[🔴❌🟡🟢🔵✅⚠️💡⭐]', '', text).strip()
        return clean_text, DocumentStyle.COLOR_DANGER, DocumentStyle.BG_HIGH

    # 检测中优先级关键词
    if any(kw in text for kw in ['🟡', '⚠️', '中优先级', '建议优化']):
        clean_text = re.sub(r'[🔴❌🟡🟢🔵✅⚠️💡⭐]', '', text).strip()
        return clean_text, DocumentStyle.COLOR_WARNING, DocumentStyle.BG_MEDIUM

    # 检测成功关键词
    if any(kw in text for kw in ['🟢', '✅', '通过', '优秀', '合理']):
        clean_text = re.sub(r'[🔴❌🟡🟢🔵✅⚠️💡⭐]', '', text).strip()
        return clean_text, DocumentStyle.COLOR_SUCCESS, None

    # 默认情况，只移除emoji
    clean_text = re.sub(r'[🔴❌🟡🟢🔵✅⚠️💡⭐📊📋📌📍📝📄📦📈📉🎯🔍🛡️🔒🔑⚡💾🖥️📱🔸🔹]', '', text).strip()
    return clean_text, None, None


def add_table_with_style_enhanced(doc: Document, table_data: List[List[str]], has_header: bool = True):
    """添加表格（增强版，支持颜色高亮和行内格式）"""
    if not table_data or len(table_data) < 1:
        return

    rows = len(table_data)
    cols = max(len(row) for row in table_data)

    # 创建表格
    table = doc.add_table(rows=rows, cols=cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # 设置表格样式
    table.style = 'Table Grid'

    # 设置列宽
    table_width = Cm(14.66)
    col_width = table_width / cols

    for col in table.columns:
        col.width = int(col_width)

    # 填充表格内容
    for i, row_data in enumerate(table_data):
        row = table.rows[i]

        for j, cell_text in enumerate(row_data):
            if j >= cols:
                break

            cell = row.cells[j]
            cell_text = cell_text.strip()

            # 清空单元格默认内容
            cell.text = ""

            # 设置单元格垂直居中
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

            # 设置背景色
            tc = cell._tc
            tcPr = tc.get_or_add_tcPr()

            # 设置单元格内边距
            tcMar = OxmlElement('w:tcMar')
            for margin_name in ['top', 'left', 'bottom', 'right']:
                margin = OxmlElement(f'w:{margin_name}')
                margin.set(qn('w:w'), '56')
                margin.set(qn('w:type'), 'dxa')
                tcMar.append(margin)
            tcPr.append(tcMar)

            # 处理行内格式（加粗、颜色等）
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT

            # 表头居中
            if i == 0 and has_header:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

            # 解析并添加带格式的文本
            fragments = process_inline_formatting(cell_text)

            for frag_text, is_bold, is_italic, frag_color in fragments:
                # 处理状态标签
                clean_frag, status_color, bg_color = process_status_tags(frag_text)

                # 合并颜色
                final_color = frag_color or status_color

                # 表头行特殊处理
                if i == 0 and has_header:
                    run = paragraph.add_run(clean_frag)
                    set_run_font(run, "黑体", DocumentStyle.FONT_SIZE_XIAO_SI, bold=True)
                    # 表头背景
                    shading = OxmlElement('w:shd')
                    shading.set(qn('w:fill'), 'E8E8E8')
                    tcPr.append(shading)
                else:
                    # 内容行
                    if final_color or is_bold:
                        run = paragraph.add_run(clean_frag)
                        set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_XIAO_SI, bold=True, color=final_color)
                    else:
                        run = paragraph.add_run(clean_frag)
                        set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_XIAO_SI, bold=False)

                    # 设置背景色（如果需要）
                    if bg_color and i > 0:
                        set_cell_background(cell, bg_color)

    # 添加表格后的空行
    doc.add_paragraph()


def parse_markdown_table(lines: List[str], start_idx: int) -> Tuple[Optional[List[List[str]]], int]:
    """解析 Markdown 表格"""
    if start_idx >= len(lines) or not lines[start_idx].strip().startswith('|'):
        return None, start_idx

    table_data = []
    i = start_idx

    while i < len(lines) and lines[i].strip().startswith('|'):
        line = lines[i].strip()

        # 跳过分隔符行
        if re.match(r'^\|[-\s|:]+\|$', line):
            i += 1
            continue

        # 解析单元格
        cells = [cell.strip() for cell in line.split('|')[1:-1]]
        if cells:
            table_data.append(cells)
        i += 1

    return table_data if table_data else None, i


def process_inline_formatting(text: str) -> List[Tuple[str, bool, bool, Optional[RGBColor]]]:
    """
    处理行内格式标记，返回片段列表

    返回: [(文本, 是否加粗, 是否斜体, 颜色), ...]
    """
    fragments = []

    # 处理 **加粗** 和 *斜体*
    pattern = r'(\*\*[^*]+\*\*|\*[^*]+\*|\[.+?\]|`.+?`)'
    parts = re.split(pattern, text)

    for part in parts:
        if not part:
            continue

        is_bold = False
        is_italic = False
        color = None
        clean_text = part

        # 处理 **加粗**
        if part.startswith('**') and part.endswith('**'):
            is_bold = True
            clean_text = part[2:-2]

            # 检测特殊标记
            if any(kw in clean_text for kw in ['不通过', '必填', '缺失', '高优先级', '立即整改', '❌']):
                color = DocumentStyle.COLOR_DANGER
            elif any(kw in clean_text for kw in ['建议', '优化', '中优先级', '警告', '⚠️']):
                color = DocumentStyle.COLOR_WARNING
            elif any(kw in clean_text for kw in ['通过', '完成', '优秀', '合理', '已填写', '低优先级', '✅']):
                color = DocumentStyle.COLOR_SUCCESS

        # 处理 *斜体*
        elif part.startswith('*') and part.endswith('*'):
            is_italic = True
            clean_text = part[1:-1]

        # 处理代码标记 `text`
        elif part.startswith('`') and part.endswith('`'):
            clean_text = part[1:-1]
            is_bold = True

        fragments.append((clean_text, is_bold, is_italic, color))

    if not fragments:
        fragments.append((text, False, False, None))

    return fragments


def add_formatted_paragraph(doc: Document, text: str, first_line_indent: bool = True):
    """添加带格式的段落（支持加粗、颜色等）"""
    para = doc.add_paragraph()

    fragments = process_inline_formatting(text)

    for frag_text, is_bold, is_italic, color in fragments:
        run = para.add_run(frag_text)
        set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=is_bold, color=color)

    indent = Cm(0.85) if first_line_indent else None
    set_paragraph_format(
        para,
        first_line_indent=indent,
        line_spacing=DocumentStyle.LINE_SPACING
    )


def parse_markdown_content(md_path: str) -> str:
    """读取 Markdown 文件内容"""
    with open(md_path, 'r', encoding='utf-8') as f:
        return f.read()


def markdown_to_docx_enhanced(md_path: str, docx_path: str):
    """将 Markdown 文件转换为 Word 文档（增强版）"""
    print(f"正在转换: {md_path} -> {docx_path}")

    md_content = parse_markdown_content(md_path)
    lines = md_content.split('\n')

    # 创建Word文档
    doc = Document()

    # 设置页面格式
    setup_page_settings(doc)

    # 设置页眉
    setup_header(doc)

    # 解析并转换内容
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 跳过空行和HTML标签
        if not stripped or stripped.startswith('<div') or stripped.startswith('</div>'):
            i += 1
            continue

        # 跳过分隔线
        if stripped == '---':
            i += 1
            continue

        # 处理一级标题
        if stripped.startswith('# ') and not stripped.startswith('## '):
            title = stripped[2:].strip()
            add_document_title(doc, title)
            i += 1
            continue

        # 处理二级标题
        if stripped.startswith('## ') and not stripped.startswith('### '):
            title = stripped[3:].strip()
            # 移除emoji
            title = re.sub(r'[🔴🟡🟢🔵✅❌⚠️💡⭐📊📋📌📍📝📄📦📈📉🎯🔍🛡️🔒🔑⚡💾🖥️📱🔸🔹1️⃣2️⃣3️⃣]', '', title).strip()
            add_heading_level_1(doc, title)
            i += 1
            continue

        # 处理三级标题
        if stripped.startswith('### ') and not stripped.startswith('#### '):
            title = stripped[4:].strip()
            title = re.sub(r'[🔴🟡🟢🔵✅❌⚠️💡⭐📊📋📌📍📝📄📦📈📉🎯🔍🛡️🔒🔑⚡💾🖥️📱🔸🔹1️⃣2️⃣3️⃣]', '', title).strip()
            add_heading_level_2(doc, title)
            i += 1
            continue

        # 处理四级标题
        if stripped.startswith('#### ') and not stripped.startswith('#####'):
            title = stripped[5:].strip()
            title = re.sub(r'[🔴🟡🟢🔵✅❌⚠️💡⭐📊📋📌📍📝📄📦📈📉🎯🔍🛡️🔒🔑⚡💾🖥️📱🔸🔹1️⃣2️⃣3️⃣]', '', title).strip()
            add_heading_level_3(doc, title)
            i += 1
            continue

        # 处理表格
        if stripped.startswith('|'):
            table_data, end_idx = parse_markdown_table(lines, i)
            if table_data:
                add_table_with_style_enhanced(doc, table_data, has_header=True)
                i = end_idx
                continue

        # 处理代码块
        if stripped.startswith('```'):
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1

            if code_lines:
                code_text = '\n'.join(code_lines)
                para = doc.add_paragraph()
                run = para.add_run(code_text)
                set_run_font(run, "Courier New", DocumentStyle.FONT_SIZE_XIAO_SI)
                set_paragraph_format(para, line_spacing=Pt(20))

            i += 1
            continue

        # 处理引用块
        if stripped.startswith('>'):
            quote_text = stripped[1:].strip()
            if '为什么' in quote_text or '如何' in quote_text:
                add_heading_level_3(doc, quote_text)
            else:
                add_highlight_box(doc, quote_text, level="info")
            i += 1
            continue

        # 处理列表项
        list_match = re.match(r'^(\s*)[-\*\+]\s+(.+)', line)
        if list_match:
            text = list_match.group(2).strip()
            add_formatted_paragraph(doc, '• ' + text, first_line_indent=False)
            i += 1
            continue

        # 处理有序列表
        ordered_list_match = re.match(r'^(\s*)\d+[\.\)]\s+(.+)', line)
        if ordered_list_match:
            text = ordered_list_match.group(2).strip()
            add_formatted_paragraph(doc, text, first_line_indent=False)
            i += 1
            continue

        # 处理普通段落
        text = stripped
        # 清理HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        # 处理行内代码
        text = re.sub(r'`([^`]+)`', r'\1', text)

        if text:
            add_formatted_paragraph(doc, text, first_line_indent=True)

        i += 1

    # 保存文档
    doc.save(docx_path)
    print(f"转换完成: {docx_path}")


def main():
    parser = argparse.ArgumentParser(
        description='将 Markdown 审核报告转换为 Word 文档（高可读性增强版）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
    python md_to_docx_enhanced.py --input "审核报告.md" --output "审核报告.docx"
    python md_to_docx_enhanced.py -i "批量审核总览报告.md" -o "批量审核总览报告.docx"

特性:
    - 自动识别状态标签（通过/不通过/警告）并应用颜色高亮
    - 表格单元格根据内容自动着色
    - 支持加粗、斜体等行内格式
    - 政府公文格式兼容
        '''
    )

    parser.add_argument('--input', '-i', required=True, help='输入的 Markdown 文件路径')
    parser.add_argument('--output', '-o', required=True, help='输出的 Word 文档路径')

    args = parser.parse_args()

    # 检查输入文件
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在: {args.input}")
        sys.exit(1)

    # 确保输出目录存在
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 执行转换
    try:
        markdown_to_docx_enhanced(args.input, args.output)
    except Exception as e:
        print(f"转换失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
