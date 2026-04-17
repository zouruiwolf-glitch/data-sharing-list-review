#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
在原文档中标注审核错误（11项版本）
"""

import sys
import io
from docx import Document
from docx.shared import RGBColor, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# 错误标记配置（11项）
ERRORS = {
    # 高优先级错误（9项）
    1: {"priority": "high", "desc": "系统上线时间格式错误，应为'2023年12月'", "suggest": "填写正确格式，如'2023年12月'"},
    2: {"priority": "high", "desc": "数据资源摘要缺失：水质自动监测数据表", "suggest": "补充数据资源摘要，描述数据应用场景"},
    3: {"priority": "high", "desc": "数据量为0但无备注说明：环境应急事件记录表", "suggest": "补充备注说明，或从清单中移除"},
    4: {"priority": "high", "desc": "'不予共享'但无法律依据：监测设备运行日志表", "suggest": "补充法律依据，或改为'有条件共享'"},
    5: {"priority": "high", "desc": "数据增量仅填纯数字", "suggest": "改为描述性说明，如'日均新增约XXX条'"},
    6: {"priority": "high", "desc": "数据项中文描述与英文名相同（13个字段）", "suggest": "补充中文业务含义描述，不能与英文名相同"},
    7: {"priority": "high", "desc": "大数据量数据增量问题：空气质量实时监测数据表528万条，数据增量'1440'格式不正确", "suggest": "改为'日均新增约1440条'，并明确更新方式"},
    8: {"priority": "high", "desc": "大数据量数据增量问题：污染源在线监控数据表1568万条，数据增量'28800'格式不正确", "suggest": "改为'日均新增约28800条'，并明确更新方式"},
    9: {"priority": "high", "desc": "大数据量数据增量问题：监测设备运行日志表892万条，虽标注'全量更新'但需确认", "suggest": "确认是否为全量更新，或补充增量说明"},
    # 中优先级错误（2项）
    10: {"priority": "medium", "desc": "业务无关表：监测设备运行日志表，系统日志类，不应纳入共享清单", "suggest": "系统日志类，不应纳入共享清单"},
    11: {"priority": "medium", "desc": "业务无关表：数据库系统配置表，系统配置类，非业务数据", "suggest": "系统配置类，非业务数据"},
}

# 颜色定义
RED_BG = RGBColor(255, 200, 200)      # 高优先级 - 浅红
YELLOW_BG = RGBColor(255, 255, 150)   # 中优先级 - 浅黄
RED_TEXT = RGBColor(200, 0, 0)        # 红色文字

def set_cell_background(cell, color):
    """设置单元格背景色"""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shading = OxmlElement('w:shd')
    shading.set(qn('w:fill'), f'{color[0]:02X}{color[1]:02X}{color[2]:02X}')
    tcPr.append(shading)

def add_error_comment(paragraph, error_num, error_info):
    """在段落后添加错误批注"""
    comment_text = f"【错误#{error_num} {'🔴高' if error_info['priority'] == 'high' else '🟡中'}】{error_info['desc']} | 修改建议：{error_info['suggest']}"
    run = paragraph.add_run(f" {comment_text}")
    run.font.size = Pt(9)
    run.font.color.rgb = RED_TEXT
    run.font.bold = True

def annotate_document(input_path, output_path):
    """在原文档中标注错误"""
    print(f"正在标注: {input_path}")

    doc = Document(input_path)
    tables = doc.tables

    # 表格1：系统基本信息 - 错误#1
    if len(tables) >= 1:
        table1 = tables[0]
        # 查找"系统上线时间"行并标注
        for row_idx, row in enumerate(table1.rows):
            for cell in row.cells:
                if "系统上线时间" in cell.text:
                    # 找到对应的值单元格（通常是同一行的下一个单元格）
                    for i, cell in enumerate(row.cells):
                        if "/" in cell.text and i > 0:
                            set_cell_background(cell, RED_BG)
                            add_error_comment(cell.paragraphs[0], 1, ERRORS[1])
                            break
                    break

    # 表格2：数据资源列表
    if len(tables) >= 2:
        table2 = tables[1]

        # 行2：空气质量实时监测数据表 - 错误#5、#7
        if len(table2.rows) > 2:
            row = table2.rows[2]
            for cell in row.cells:
                if "1440" in cell.text:
                    set_cell_background(cell, RED_BG)
                    add_error_comment(cell.paragraphs[0], 5, ERRORS[5])
                    add_error_comment(cell.paragraphs[0], 7, ERRORS[7])

        # 行3：水质自动监测数据表 - 错误#2
        if len(table2.rows) > 3:
            row = table2.rows[3]
            # 摘要为空需要标注
            for cell in row.cells:
                if cell.text.strip() == "" or "摘要" in cell.text:
                    # 检查是否为空摘要
                    cells = row.cells
                    for i, c in enumerate(cells):
                        if i == 2 and (c.text.strip() == "" or c.text.strip() == "水质自动监测数据表"):
                            set_cell_background(c, RED_BG)
                            add_error_comment(c.paragraphs[0], 2, ERRORS[2])
                            break

        # 行4：污染源在线监控数据表 - 错误#5、#8
        if len(table2.rows) > 4:
            row = table2.rows[4]
            for cell in row.cells:
                if "28800" in cell.text:
                    set_cell_background(cell, RED_BG)
                    add_error_comment(cell.paragraphs[0], 5, ERRORS[5])
                    add_error_comment(cell.paragraphs[0], 8, ERRORS[8])

        # 行8：监测设备运行日志表 - 错误#4、#9、#10
        if len(table2.rows) > 8:
            row = table2.rows[8]
            # 标注"不予共享"
            for cell in row.cells:
                if "不予共享" in cell.text:
                    set_cell_background(cell, RED_BG)
                    add_error_comment(cell.paragraphs[0], 4, ERRORS[4])
            # 标注"全量更新"
            for cell in row.cells:
                if "全量更新" in cell.text:
                    set_cell_background(cell, RED_BG)
                    add_error_comment(cell.paragraphs[0], 9, ERRORS[9])
            # 整行标注业务无关
            for cell in row.cells:
                set_cell_background(cell, YELLOW_BG)
                add_error_comment(cell.paragraphs[0], 10, ERRORS[10])

        # 行9：环境应急事件记录表 - 错误#3
        if len(table2.rows) > 9:
            row = table2.rows[9]
            for cell in row.cells:
                if "0" in cell.text and "更新频率" not in cell.text:
                    set_cell_background(cell, RED_BG)
                    add_error_comment(cell.paragraphs[0], 3, ERRORS[3])

        # 行11：数据库系统配置表 - 错误#11
        if len(table2.rows) > 11:
            row = table2.rows[11]
            for cell in row.cells:
                set_cell_background(cell, YELLOW_BG)
                add_error_comment(cell.paragraphs[0], 11, ERRORS[11])

    # 数据项表格：标注中文描述与英文名相同 - 错误#6
    if len(tables) >= 3:
        for table_idx in range(2, min(10, len(tables))):
            table = tables[table_idx]
            # 遍历行查找中英文相同的字段
            same_fields = ["PM25", "PM10", "SO2", "NO2", "CO", "O3", "AQI",
                          "MONITOR_DATE", "COD", "BOD5", "RUN_STATUS"]
            for row in table.rows:
                for cell in row.cells:
                    for field in same_fields:
                        if field in cell.text and cell.text.strip() == field:
                            set_cell_background(cell, RED_BG)
                            # 只添加一次错误标注
                            if "【错误#6" not in cell.text:
                                add_error_comment(cell.paragraphs[0], 6, ERRORS[6])

    # 保存标注后的文档
    doc.save(output_path)
    print(f"标注完成: {output_path}")

if __name__ == "__main__":
    input_file = r"C:\Users\Joe\Documents\WXWorkLocal\1688849875690754_1970325008038486\Cache\File\2026-04\数据清单审核skill\模拟文档-长篇幅-综合错误.docx"
    output_file = r"C:\Users\Joe\Documents\WXWorkLocal\1688849875690754_1970325008038486\Cache\File\2026-04\数据清单审核skill\模拟文档-长篇幅-综合错误-已标注-11项.docx"
    annotate_document(input_file, output_file)
