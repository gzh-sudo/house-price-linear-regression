"""Generate the final Word report from the current code and experiment data."""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from regression import (  # noqa: E402
    build_training_response,
    load_house_records,
    regression_metrics,
    regression_step,
)


OUTPUT = ROOT / "docs" / "房价线性回归实验报告.docx"
SCREENSHOT = ROOT / "docs" / "screenshots" / "dashboard.png"
GITHUB_URL = "https://github.com/gzh-sudo/house-price-linear-regression"
BLUE = "1F5FDA"
INK = "142033"
MUTED = "657188"
LIGHT = "F3F5F8"
PALE_BLUE = "EAF1FF"


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def set_paragraph_shading(paragraph, fill: str) -> None:
    properties = paragraph._p.get_or_add_pPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def set_cell_margins(cell, top=90, start=120, bottom=90, end=120) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for name, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):
        node = margins.find(qn(f"w:{name}"))
        if node is None:
            node = OxmlElement(f"w:{name}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    properties = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    properties.append(repeat)


def prevent_row_split(row) -> None:
    properties = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    properties.append(cant_split)


def set_run_font(run, name: str, size: float, bold: bool = False, color: str | None = None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def add_hyperlink(paragraph, text: str, url: str):
    part = paragraph.part
    relationship_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    new_run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), BLUE)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(color)
    properties.append(underline)
    new_run.append(properties)
    text_node = OxmlElement("w:t")
    text_node.text = text
    new_run.append(text_node)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return hyperlink


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, "微软雅黑", 8.5, color=MUTED)
    field_begin = OxmlElement("w:fldChar")
    field_begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    field_end = OxmlElement("w:fldChar")
    field_end.set(qn("w:fldCharType"), "end")
    run._r.append(field_begin)
    run._r.append(instruction)
    run._r.append(field_end)
    suffix = paragraph.add_run(" 页")
    set_run_font(suffix, "微软雅黑", 8.5, color=MUTED)


def add_body_paragraph(document: Document, text: str, bold_prefix: str | None = None):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Cm(0.74)
    if bold_prefix and text.startswith(bold_prefix):
        prefix = paragraph.add_run(bold_prefix)
        prefix.bold = True
        paragraph.add_run(text[len(bold_prefix) :])
    else:
        paragraph.add_run(text)
    return paragraph


def add_bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.left_indent = Cm(0.74)
    paragraph.paragraph_format.first_line_indent = Cm(-0.35)
    paragraph.add_run(text)


def add_caption(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(3)
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run(text)
    set_run_font(run, "微软雅黑", 9, color=MUTED)


def add_table(
    document: Document,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float] | None = None,
) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = 1
    table.autofit = widths is None
    header = table.rows[0]
    set_repeat_table_header(header)
    for index, text in enumerate(headers):
        cell = header.cells[index]
        set_cell_shading(cell, BLUE)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(text)
        set_run_font(run, "微软雅黑", 9, bold=True, color="FFFFFF")

    for row_index, values in enumerate(rows):
        row = table.add_row()
        prevent_row_split(row)
        for column_index, text in enumerate(values):
            cell = row.cells[column_index]
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_index % 2 == 1:
                set_cell_shading(cell, "F8FAFD")
            paragraph = cell.paragraphs[0]
            paragraph.alignment = (
                WD_ALIGN_PARAGRAPH.LEFT if column_index == 0 else WD_ALIGN_PARAGRAPH.CENTER
            )
            run = paragraph.add_run(text)
            set_run_font(run, "微软雅黑", 9)

    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width)
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def add_code_block(document: Document, code: str) -> None:
    table = document.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.autofit = False
    cell = table.cell(0, 0)
    cell.width = Cm(16.8)
    set_cell_shading(cell, LIGHT)
    set_cell_margins(cell, top=120, start=180, bottom=120, end=180)
    cell.paragraphs[0].text = ""
    for index, line in enumerate(code.rstrip().splitlines()):
        paragraph = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        run = paragraph.add_run(line if line else " ")
        run.font.name = "Consolas"
        run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")
        run.font.size = Pt(8.2)
        run.font.color.rgb = RGBColor.from_string(INK)
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def configure_document(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.0)
    section.footer_distance = Cm(0.8)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "宋体"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.line_spacing = 1.55
    normal.paragraph_format.space_after = Pt(5)

    for style_name, size in (("Title", 24), ("Heading 1", 16), ("Heading 2", 13)):
        style = styles[style_name]
        style.font.name = "微软雅黑"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(INK)
        style.paragraph_format.space_before = Pt(12 if style_name != "Title" else 0)
        style.paragraph_format.space_after = Pt(8)
        style.paragraph_format.keep_with_next = True

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("HouseFit · 房价线性回归实验")
    set_run_font(run, "微软雅黑", 8.5, color=MUTED)
    add_page_number(section.footer.paragraphs[0])

    document.core_properties.title = "基于线性回归的房价预测实验报告"
    document.core_properties.subject = "机器学习课程实验"
    document.core_properties.author = "顾梓涵"
    document.core_properties.keywords = "线性回归, 梯度下降, 房价预测, Python"


def cover_page(document: Document, default_result: dict) -> None:
    for _ in range(4):
        document.add_paragraph()

    eyebrow = document.add_paragraph()
    eyebrow.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = eyebrow.add_run("机器学习课程实验报告")
    set_run_font(run, "微软雅黑", 11, bold=True, color=BLUE)

    title = document.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(12)
    title.add_run("基于线性回归的\n房价预测与交互式训练可视化")

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(32)
    run = subtitle.add_run(
        f"默认实验：η = {default_result['learning_rate']:.2f}，"
        f"更新 {default_result['updates']} 次，测试 R² = {default_result['test_r2']:.3f}"
    )
    set_run_font(run, "微软雅黑", 11, color=MUTED)

    info = document.add_table(rows=4, cols=2)
    info.alignment = 1
    info.autofit = False
    values = [
        ("姓名", "顾梓涵"),
        ("实验日期", "2026 年 12 月 8 日"),
        ("技术栈", "Python · 标准库 · HTML / CSS / JavaScript"),
        ("GitHub 仓库", GITHUB_URL),
    ]
    for row_index, (label, value) in enumerate(values):
        for column, cell in enumerate(info.rows[row_index].cells):
            cell.width = Cm(11 if column == 0 else 2.5)
            set_cell_margins(cell, top=100, start=120, bottom=100, end=120)
            paragraph = cell.paragraphs[0]
            if column == 0:
                run = paragraph.add_run(label)
                set_run_font(run, "微软雅黑", 10, bold=True, color=MUTED)
            elif label == "GitHub 仓库":
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                add_hyperlink(paragraph, GITHUB_URL, GITHUB_URL)
            else:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                run = paragraph.add_run(value)
                set_run_font(run, "微软雅黑", 10)

    for _ in range(5):
        document.add_paragraph()
    footer_note = document.add_paragraph()
    footer_note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_note.add_run("数据清洗 · 梯度下降 · 模型评估 · 可视化交互")
    set_run_font(run, "微软雅黑", 9, color=MUTED)
    document.add_page_break()


def build_report() -> Path:
    houses = load_house_records(ROOT / "data.json")
    default = build_training_response(houses, 0.18, 25, True)
    final = default["history"][-1]
    dataset = default["dataset"]

    document = Document()
    configure_document(document)
    cover_page(
        document,
        {
            "learning_rate": default["settings"]["learning_rate"],
            "updates": default["settings"]["updates"],
            "test_r2": final["test_r2"],
        },
    )

    document.add_heading("1. 项目概述", level=1)
    add_body_paragraph(
        document,
        "本项目使用 Python 从零实现一元线性回归，以房屋面积为自变量预测房屋价格。"
        "项目不只给出最终模型，还把数据清洗、参数更新、误差下降和预测过程做成了可交互的实验界面，"
        "便于观察学习率、更新次数和异常值对拟合结果的影响。",
    )
    add_body_paragraph(
        document,
        "实验目标包括：掌握最小二乘思想与梯度下降之间的关系；理解特征缩放的必要性；"
        "学会使用训练集、测试集、MSE 和 R² 评价模型；并将算法结果组织成可解释、可操作的知识表达系统。",
    )

    document.add_heading("2. 数据与预处理", level=1)
    add_body_paragraph(
        document,
        f"原始数据文件为 data.json，共包含 {dataset['counts']['total']} 条房屋记录。"
        f"原始训练集 24 条、测试集 6 条。默认实验排除 1 条 typo=true 的异常价格，"
        f"因此实际参与训练的有 {dataset['counts']['train']} 条，测试集保持 "
        f"{dataset['counts']['test']} 条。",
    )
    add_bullet(document, "字段 area 表示建筑面积，单位为平方米；price 表示价格，单位为万元。")
    add_bullet(document, "split 字段固定训练集和测试集，避免重新随机划分导致结果不可复现。")
    add_bullet(
        document,
        f"训练集中有 1 条面积缺失，使用训练集有效面积中位数 "
        f"{dataset['median_area']:.1f} m² 补齐，再用补齐后的训练集计算标准化参数。",
    )
    add_bullet(
        document,
        "面积为 104.2 m²、价格为 610 万元的样本被原数据标记为录入错误。"
        "界面默认排除该样本，并允许关闭排除开关，对比异常值的影响。",
    )

    add_table(
        document,
        ["数据项", "数量 / 数值", "说明"],
        [
            ["原始记录", str(dataset["counts"]["total"]), "data.json 中的 houses 数组"],
            ["可用训练样本", str(dataset["counts"]["train"]), "已排除 1 条异常价格"],
            ["测试样本", str(dataset["counts"]["test"]), "不参与参数更新"],
            ["缺失面积", str(dataset["counts"]["imputed"]), "训练集中位数补齐"],
            ["面积中位数", f"{dataset['median_area']:.1f} m²", "用于缺失值填补"],
        ],
        widths=[4.2, 4.2, 8.0],
    )
    add_caption(document, "表 1  数据概况与清洗结果")

    document.add_heading("3. 模型、损失函数与评价指标", level=1)
    add_body_paragraph(
        document,
        "设原始面积为 x，房屋价格为 p。先对面积做标准化："
        "z = (x - μ) / σ，其中 μ 和 σ 是训练集面积的均值和总体标准差。"
        "价格先除以 100，记 y = p / 100。模型的缩放空间预测为 ŷ = wz + b，"
        "最终价格再乘以 100 还原为万元。",
    )
    add_body_paragraph(
        document,
        "训练损失采用 MSE / 2：L = (1 / 2n) Σ(wzᵢ + b - yᵢ)²。"
        "损失除以 2 后，对 w 和 b 求导时会与平方带来的 2 相消，使梯度公式更简洁。"
        "每个训练步骤先同时计算旧参数下的两个梯度，再沿负梯度方向更新。",
    )
    add_body_paragraph(
        document,
        "模型分别用 MSE 和 R² 评价。MSE 衡量预测误差的平方平均，"
        "测试 MSE 使用万元² 为原始单位；R² 表示模型相对于“始终预测均值”的改进程度，越接近 1 越好。"
        "训练 MSE 在该报告中使用缩放后的价格单位，因此数值较小。",
    )

    document.add_heading("4. 核心代码", level=1)
    add_body_paragraph(
        document,
        "下面的两个函数是本实验最核心的算法实现。代码直接使用 Python 列表和循环，"
        "不依赖 NumPy，以便清楚观察梯度计算和参数更新过程。",
    )
    core_code = "\n\n".join(
        [
            inspect.getsource(regression_step).strip(),
            inspect.getsource(regression_metrics).strip(),
        ]
    )
    add_code_block(document, core_code)
    add_caption(document, "代码 1  单步梯度下降与回归评价指标")

    document.add_heading("5. 默认实验与运行结果", level=1)
    add_body_paragraph(
        document,
        "默认设置学习率 η=0.18、更新 25 次、排除异常价格。训练后模型参数为 "
        f"w={final['w']:.4f}、b={final['b']:.4f}。在 98 m² 的输入下，"
        f"模型估计价格约为 {100 * (final['w'] * ((98 - dataset['mean_area']) / dataset['std_area']) + final['b']):.1f} 万元。",
    )
    add_table(
        document,
        ["指标 / 参数", "结果", "解释"],
        [
            ["训练 MSE（缩放后）", f"{final['train_mse_scaled']:.4f}", "训练集平均平方误差"],
            ["测试 MSE（万元²）", f"{final['test_mse']:.1f}", "测试集原始价格误差"],
            ["测试 R²", f"{final['test_r2']:.3f}", "测试集拟合优度"],
            ["参数 w", f"{final['w']:.4f}", "标准化面积对应的斜率"],
            ["参数 b", f"{final['b']:.4f}", "缩放价格空间的截距"],
        ],
        widths=[5.2, 4.0, 7.2],
    )
    add_caption(document, "表 2  默认参数下的训练与测试结果")

    if SCREENSHOT.exists():
        picture_paragraph = document.add_paragraph()
        picture_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        picture_paragraph.add_run().add_picture(str(SCREENSHOT), width=Cm(16.5))
        add_caption(document, "图 1  项目运行界面：散点、拟合直线、MSE 轨迹与实时估价")

    add_body_paragraph(
        document,
        "从结果看，测试 R² 为 0.991，说明面积可以解释绝大部分价格变化。"
        "图中蓝色实心点参与训练，橙色空心点是留出测试点，紫色点为中位数补齐样本；"
        "绿色直线和绿色虚线的交点给出当前面积对应的价格。右侧曲线显示了训练误差随更新次数快速下降。",
    )

    document.add_heading("6. 消融实验", level=1)
    add_body_paragraph(
        document,
        "为了判断参数和数据清洗是否真的影响结果，固定同一套训练/测试划分，"
        "分别改变学习率、更新次数和异常值开关。表 3 中所有指标均由当前代码重新计算。",
    )
    experiments = [
        ("默认设置", 0.18, 25, True),
        ("保留异常价格", 0.18, 25, False),
        ("较小学习率", 0.05, 25, True),
        ("较大学习率", 0.50, 25, True),
        ("仅更新 10 次", 0.18, 10, True),
        ("仅更新 1 次", 0.18, 1, True),
        ("更新 100 次", 0.18, 100, True),
    ]
    rows = []
    for label, rate, updates, drop_typo in experiments:
        result = build_training_response(houses, rate, updates, drop_typo)
        model = result["history"][-1]
        rows.append(
            [
                label,
                f"{rate:.2f}",
                str(updates),
                "是" if drop_typo else "否",
                f"{model['train_mse_scaled']:.4f}",
                f"{model['test_mse']:.1f}",
                f"{model['test_r2']:.3f}",
            ]
        )
    add_table(
        document,
        ["实验", "η", "次数", "排除异常", "训练 MSE", "测试 MSE", "测试 R²"],
        rows,
        widths=[3.6, 1.8, 1.8, 2.0, 2.5, 2.5, 2.2],
    )
    add_caption(document, "表 3  不同超参数与数据清洗策略的对比")
    add_bullet(
        document,
        "异常值会显著拉高误差并改变标准化参数。排除 1 条录入错误后，测试 MSE 从 139.9 降到 58.9。",
    )
    add_bullet(
        document,
        "学习率过小时 25 次更新尚未收敛；学习率 0.18 已能快速接近最优区域，"
        "增加到 0.50 后 25 次更新的结果更好，但继续调大时需要警惕震荡或发散。",
    )
    add_bullet(
        document,
        "更新 1 次时模型仍接近初始状态，R² 甚至为负；随着更新次数增加，误差快速下降，"
        "说明训练过程具有明确的优化轨迹。",
    )

    document.add_heading("7. 交互界面与运行方式", level=1)
    add_body_paragraph(
        document,
        "项目采用“Python 负责训练和指标计算、浏览器负责展示”的结构。"
        "app.py 只使用标准库启动本地 HTTP 服务，POST /api/model 接收学习率、更新次数和异常值开关，"
        "regression.py 返回每一步的参数与指标，前端再绘制散点、直线和误差曲线。",
    )
    add_bullet(document, "播放训练：从第 0 步逐步演示参数与拟合直线变化。")
    add_bullet(document, "单步 +1：逐次观察一次梯度更新带来的变化。")
    add_bullet(document, "异常价格开关：对比清洗前后的模型行为和评价指标。")
    add_bullet(document, "面积输入：根据当前参数即时计算预计房价，并在图中画出辅助虚线。")
    add_code_block(
        document,
        "python app.py\n\n"
        "# 浏览器打开\n"
        "http://127.0.0.1:8000\n\n"
        "# 运行自动化测试\n"
        "python -m unittest discover -s tests -v",
    )

    document.add_heading("8. 知识表达系统与 AI 使用", level=1)
    add_body_paragraph(
        document,
        "本项目的知识表达不是单独的公式或代码，而是把“原始数据、清洗规则、数学公式、训练状态、"
        "评价指标、图形反馈、最终报告”连接成一个可追溯的链条。每个界面元素都能回到具体的代码和数据。",
    )
    add_table(
        document,
        ["层次", "知识表达", "作用"],
        [
            ["数据层", "data.json、split、typo 标记", "保留原始事实，保证实验可复现"],
            ["规则层", "中位数填补、异常值开关", "明确说明缺失和错误如何处理"],
            ["模型层", "标准化面积、w、b、MSE / 2", "用可计算的形式表达线性关系"],
            ["训练层", "梯度下降轨迹与历史参数", "让优化过程可观察、可单步检查"],
            ["评价层", "MSE、R²、测试集", "区分训练效果与泛化效果"],
            ["交互层", "散点、拟合线、误差曲线、估价", "把抽象参数映射为直观反馈"],
        ],
        widths=[2.5, 6.2, 7.7],
    )
    add_caption(document, "表 4  项目的知识表达结构")
    add_body_paragraph(
        document,
        "AI 在本次项目中主要用于辅助梳理数据管线、检查梯度公式与界面交互，"
        "但最终结果通过独立运行单元测试、调用 API 和生成浏览器截图进行验证。"
        "这种方式强调“先让 AI 帮助解释，再自己用代码和实验检查”，避免把生成内容直接当作结论。",
    )

    document.add_heading("9. 项目总结与心得", level=1)
    add_body_paragraph(
        document,
        "本实验最重要的收获是看到线性回归从公式到可运行系统的完整过程。"
        "起初容易把“拟合直线”理解为一次计算，但通过播放训练和单步更新，可以清楚看到 w 与 b 如何逐步调整。"
        "当参数从 0 逐渐接近最优值时，散点和直线的距离缩小，MSE 曲线也随之下降，这种可视化让抽象梯度变得具体。",
    )
    add_body_paragraph(
        document,
        "第二个体会是数据清洗并不是模型之外的附属步骤。缺失面积会影响均值、标准差和训练样本，"
        "异常价格更会同时改变参数和评价指标。把补齐规则、异常值开关和原始标记都放进界面后，"
        "才能解释“为什么模型变好或变差”，而不是只报告一个看似漂亮的 R²。",
    )
    add_body_paragraph(
        document,
        "今后可以从三方面改进：引入更多特征和多元回归；使用交叉验证选择学习率与更新次数；"
        "增加残差图、置信区间和错误样本分析。当前项目保持了最小、透明、可复现的实现，"
        "适合作为进一步学习机器学习工程化的起点。",
    )

    document.add_heading("10. 交付文件与仓库", level=1)
    add_bullet(document, "源码：app.py、regression.py、static/。")
    add_bullet(document, "数据：data.json。")
    add_bullet(document, "测试：tests/test_regression.py。")
    add_bullet(document, "运行截图：docs/screenshots/dashboard.png。")
    add_bullet(document, "Word 报告：docs/房价线性回归实验报告.docx。")
    repository = document.add_paragraph()
    run = repository.add_run("GitHub 仓库：")
    set_run_font(run, "微软雅黑", 10.5, bold=True)
    add_hyperlink(repository, GITHUB_URL, GITHUB_URL)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    path = build_report()
    print(path)
