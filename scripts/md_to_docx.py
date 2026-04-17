#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markdown 审核报告转 Word 文档转换脚本（政府公文规范版）

遵循《党政机关公文格式》（GB/T 9704-2012）标准

用法:
    python md_to_docx.py --input "审核报告.md" --output "审核报告.docx"
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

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


# 政府公文格式常量（符合 GB/T 9704-2012）
class DocumentStyle:
    """文档样式常量"""
    # 字号对应关系（磅值）
    FONT_SIZE_ER_HAO = Pt(22)      # 二号
    FONT_SIZE_SAN_HAO = Pt(16)     # 三号
    FONT_SIZE_SI_HAO = Pt(14)      # 四号
    FONT_SIZE_XIAO_SI = Pt(12)     # 小四
    FONT_SIZE_WU_HAO = Pt(10.5)    # 五号

    # 页边距（厘米）
    MARGIN_TOP = Cm(2.54)
    MARGIN_BOTTOM = Cm(2.54)
    MARGIN_LEFT = Cm(3.17)
    MARGIN_RIGHT = Cm(3.17)

    # 页眉页脚距边界（厘米）
    HEADER_DISTANCE = Cm(1.5)
    FOOTER_DISTANCE = Cm(1.5)

    # 行距
    LINE_SPACING = Pt(28)  # 固定值28磅

    # 颜色
    COLOR_BLACK = RGBColor(0, 0, 0)
    COLOR_DARK_GRAY = RGBColor(128, 128, 128)

    # 表格边框
    TABLE_BORDER_WIDTH = Pt(1)


def set_run_font(run, font_name: str, font_size: Pt, bold: bool = False, color: RGBColor = None):
    """
    设置文本字体（支持中英文字体）

    Args:
        run: docx.run 对象
        font_name: 字体名称（如"仿宋"、"黑体"）
        font_size: 字号（Pt对象）
        bold: 是否加粗
        color: 字体颜色（RGBColor对象）
    """
    font = run.font
    font.name = font_name
    font.size = font_size
    font.bold = bold

    # 设置中文字体（通过 eastAsia 属性）
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)

    # 设置颜色
    if color:
        font.color.rgb = color


def set_paragraph_format(paragraph, first_line_indent: Cm = None,
                        line_spacing: Pt = None,
                        space_before: Pt = None,
                        space_after: Pt = None,
                        alignment: WD_ALIGN_PARAGRAPH = None):
    """
    设置段落格式

    Args:
        paragraph: 段落对象
        first_line_indent: 首行缩进（厘米）
        line_spacing: 行距（磅）
        space_before: 段前间距（磅）
        space_after: 段后间距（磅）
        alignment: 对齐方式
    """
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
    """
    设置页面格式（符合政府公文规范）
    """
    section = doc.sections[0]

    # 设置纸张大小为A4
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)

    # 设置页边距
    section.top_margin = DocumentStyle.MARGIN_TOP
    section.bottom_margin = DocumentStyle.MARGIN_BOTTOM
    section.left_margin = DocumentStyle.MARGIN_LEFT
    section.right_margin = DocumentStyle.MARGIN_RIGHT

    # 设置页眉页脚距边界
    section.header_distance = DocumentStyle.HEADER_DISTANCE
    section.footer_distance = DocumentStyle.FOOTER_DISTANCE


def setup_header(doc: Document, title: str = "数据共享清单审核报告"):
    """
    设置页眉（政府公文风格）

    Args:
        doc: 文档对象
        title: 页眉标题
    """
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
    bottom.set(qn('w:sz'), '6')  # 0.5pt
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), '000000')
    pBdr.append(bottom)
    pPr.append(pBdr)


def add_document_title(doc: Document, title: str):
    """
    添加文档大标题（二号方正小标宋简体，居中）

    Args:
        doc: 文档对象
        title: 标题文本
    """
    para = doc.add_paragraph()
    run = para.add_run(title)

    # 使用黑体代替方正小标宋简体（大多数系统未安装方正字体）
    set_run_font(run, "黑体", DocumentStyle.FONT_SIZE_ER_HAO, bold=False)

    # 居中对齐，段后间距
    set_paragraph_format(
        para,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=Pt(12),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_heading_level_1(doc: Document, text: str):
    """
    添加一级标题（黑体，三号，无标点）

    Args:
        doc: 文档对象
        text: 标题文本
    """
    para = doc.add_paragraph()
    run = para.add_run(text)

    set_run_font(run, "黑体", DocumentStyle.FONT_SIZE_SAN_HAO, bold=False)

    # 段前段后间距
    set_paragraph_format(
        para,
        space_before=Pt(12),
        space_after=Pt(6),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_heading_level_2(doc: Document, text: str):
    """
    添加二级标题（楷体，四号，加粗）

    Args:
        doc: 文档对象
        text: 标题文本
    """
    para = doc.add_paragraph()
    run = para.add_run(text)

    set_run_font(run, "楷体", DocumentStyle.FONT_SIZE_SI_HAO, bold=True)

    # 段前段后间距
    set_paragraph_format(
        para,
        space_before=Pt(6),
        space_after=Pt(3),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_heading_level_3(doc: Document, text: str):
    """
    添加三级标题（仿宋，四号，加粗）

    Args:
        doc: 文档对象
        text: 标题文本
    """
    para = doc.add_paragraph()
    run = para.add_run(text)

    set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=True)

    # 段前段后间距
    set_paragraph_format(
        para,
        space_before=Pt(3),
        space_after=Pt(3),
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_normal_paragraph(doc: Document, text: str, first_line_indent: bool = True):
    """
    添加正文段落（仿宋，四号）

    Args:
        doc: 文档对象
        text: 段落文本
        first_line_indent: 是否首行缩进
    """
    para = doc.add_paragraph()
    run = para.add_run(text)

    set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=False)

    # 设置段落格式
    indent = Cm(0.85) if first_line_indent else None  # 2字符约0.85cm
    set_paragraph_format(
        para,
        first_line_indent=indent,
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_list_item(doc: Document, text: str, level: int = 0, ordered: bool = False):
    """
    添加列表项

    Args:
        doc: 文档对象
        text: 列表项文本
        level: 缩进层级
        ordered: 是否有序列表
    """
    para = doc.add_paragraph()

    # 添加项目符号或编号
    if ordered:
        # 有序列表：1. 2. 3. ...
        prefix = f"{level + 1}. "
    else:
        # 无序列表：•
        prefix = "• "

    run = para.add_run(prefix + text)
    set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_SI_HAO, bold=False)

    # 设置段落格式（带缩进）
    set_paragraph_format(
        para,
        first_line_indent=Cm(0.85 + level * 0.75),  # 每级缩进增加0.75cm
        line_spacing=DocumentStyle.LINE_SPACING
    )


def add_table_with_style(doc: Document, table_data: List[List[str]], has_header: bool = True):
    """
    添加表格（政府公文风格）

    Args:
        doc: 文档对象
        table_data: 表格数据 [[单元格...], ...]
        has_header: 是否有表头（第一行为表头）
    """
    if not table_data or len(table_data) < 1:
        return

    rows = len(table_data)
    cols = max(len(row) for row in table_data)

    # 创建表格
    table = doc.add_table(rows=rows, cols=cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # 设置表格样式（单线边框）
    table.style = 'Table Grid'

    # 设置列宽（平均分配）
    table_width = Cm(14.66)  # A4纸宽度减去左右边距
    col_width = table_width / cols

    for col in table.columns:
        # 使用 int() 转换宽度值，避免类型错误
        col.width = int(col_width)

    # 填充表格内容
    for i, row_data in enumerate(table_data):
        row = table.rows[i]

        for j, cell_text in enumerate(row_data):
            if j >= cols:
                break

            cell = row.cells[j]
            cell.text = cell_text.strip()

            # 设置单元格垂直居中
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

            # 设置单元格内边距
            tc = cell._tc
            tcPr = tc.get_or_add_tcPr()
            tcMar = OxmlElement('w:tcMar')

            for margin_name in ['top', 'left', 'bottom', 'right']:
                margin = OxmlElement(f'w:{margin_name}')
                margin.set(qn('w:w'), '56')  # 2.8pt
                margin.set(qn('w:type'), 'dxa')
                tcMar.append(margin)

            tcPr.append(tcMar)

            # 设置单元格文本格式
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT

                for run in paragraph.runs:
                    if i == 0 and has_header:
                        # 表头：黑体，小四号，加粗，居中
                        set_run_font(run, "黑体", DocumentStyle.FONT_SIZE_XIAO_SI, bold=True)
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

                        # 设置表头背景色（浅灰色）
                        shading = OxmlElement('w:shd')
                        shading.set(qn('w:fill'), 'E8E8E8')
                        tcPr.append(shading)
                    else:
                        # 表格内容：仿宋，小四号
                        set_run_font(run, "仿宋", DocumentStyle.FONT_SIZE_XIAO_SI, bold=False)

    # 添加表格后的空行
    doc.add_paragraph()


def parse_markdown_table(lines: List[str], start_idx: int) -> Tuple[Optional[List[List[str]]], int]:
    """
    解析 Markdown 表格

    Returns:
        (表格数据[[单元格...], ...], 结束行索引)
    """
    if start_idx >= len(lines) or not lines[start_idx].strip().startswith('|'):
        return None, start_idx

    table_data = []
    i = start_idx

    while i < len(lines) and lines[i].strip().startswith('|'):
        line = lines[i].strip()

        # 跳过分隔符行 (|---|---|)
        if re.match(r'^\|[-\s|:]+\|$', line):
            i += 1
            continue

        # 解析单元格
        cells = [cell.strip() for cell in line.split('|')[1:-1]]
        if cells:
            table_data.append(cells)
        i += 1

    return table_data if table_data else None, i


def parse_markdown_content(md_path: str) -> str:
    """读取Markdown文件内容"""
    with open(md_path, 'r', encoding='utf-8') as f:
        return f.read()


def markdown_to_docx(md_path: str, docx_path: str):
    """
    将 Markdown 文件转换为 Word 文档（政府公文规范）

    Args:
        md_path: Markdown文件路径
        docx_path: 输出Word文档路径
    """
    print(f"正在转换: {md_path} -> {docx_path}")

    # 读取Markdown内容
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

        # 跳过空行
        if not stripped:
            i += 1
            continue

        # 处理一级标题 (# 文档标题)
        if stripped.startswith('# ') and not stripped.startswith('## '):
            title = stripped[2:].strip()
            add_document_title(doc, title)
            i += 1
            continue

        # 处理二级标题 (## 标题)
        if stripped.startswith('## ') and not stripped.startswith('### '):
            title = stripped[3:].strip()
            add_heading_level_1(doc, title)
            i += 1
            continue

        # 处理三级标题 (### 标题)
        if stripped.startswith('### ') and not stripped.startswith('#### '):
            title = stripped[4:].strip()
            add_heading_level_2(doc, title)
            i += 1
            continue

        # 处理四级标题 (#### 标题)
        if stripped.startswith('#### ') and not stripped.startswith('##### '):
            title = stripped[5:].strip()
            add_heading_level_3(doc, title)
            i += 1
            continue

        # 处理表格
        if stripped.startswith('|'):
            table_data, end_idx = parse_markdown_table(lines, i)
            if table_data:
                add_table_with_style(doc, table_data, has_header=True)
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

        # 处理列表项
        list_match = re.match(r'^(\s*)[-\*\+]\s+(.+)', line)
        if list_match:
            text = list_match.group(2).strip()
            add_list_item(doc, text, level=0, ordered=False)
            i += 1
            continue

        # 处理有序列表
        ordered_list_match = re.match(r'^(\s*)\d+\.\s+(.+)', line)
        if ordered_list_match:
            text = ordered_list_match.group(2).strip()
            add_list_item(doc, text, level=0, ordered=True)
            i += 1
            continue

        # 处理普通段落
        # 清理Markdown标记
        text = stripped
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)  # 移除加粗标记
        text = re.sub(r'\*(.+?)\*', r'\1', text)      # 移除斜体标记
        text = re.sub(r'__(.+?)__', r'\1', text)      # 移除加粗标记
        text = re.sub(r'_(.+?)_', r'\1', text)        # 移除斜体标记

        add_normal_paragraph(doc, text, first_line_indent=True)
        i += 1

    # 保存文档
    doc.save(docx_path)
    print(f"转换完成: {docx_path}")


def main():
    parser = argparse.ArgumentParser(
        description='将 Markdown 审核报告转换为 Word 文档（政府公文规范版）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
    python md_to_docx.py --input "审核报告.md" --output "审核报告.docx"
    python md_to_docx.py -i "批量审核总览报告.md" -o "批量审核总览报告.docx"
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
        markdown_to_docx(args.input, args.output)
    except Exception as e:
        print(f"转换失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()