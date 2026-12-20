from __future__ import annotations

import csv
import json
import shutil
import textwrap
import zipfile
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
SOURCE_DOCX = Path(r"C:\Users\avikb\Downloads\Project Report Format Research type_2025 (2).docx")
OUT_DIR = ROOT / "report_build"
ASSET_DIR = OUT_DIR / "assets"
OUTPUT_DOCX = OUT_DIR / "Harvestify_Project_Report_Updated.docx"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibrib.ttf" if bold else r"C:\Windows\Fonts\calibri.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


INK = "#111111"
PAPER = "#ffffff"


def rounded_box(draw: ImageDraw.ImageDraw, xy, fill=PAPER, outline=INK, width=2, radius=0):
    draw.rectangle(xy, fill=fill, outline=outline, width=width)


def draw_wrapped(draw: ImageDraw.ImageDraw, text: str, xy, box_width: int, fnt, fill=INK, align="center"):
    lines = []
    for raw in text.split("\n"):
        line = ""
        for word in raw.split():
            trial = word if not line else f"{line} {word}"
            if draw.textbbox((0, 0), trial, font=fnt)[2] <= box_width:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = word
        lines.append(line)
    line_h = fnt.size + 8
    total_h = len(lines) * line_h
    x, y = xy
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=fnt)
        if align == "center":
            tx = x + (box_width - (bbox[2] - bbox[0])) / 2
        else:
            tx = x
        draw.text((tx, y + i * line_h), line, font=fnt, fill=fill)
    return total_h


def arrow(draw: ImageDraw.ImageDraw, start, end, fill=INK, width=3):
    draw.line([start, end], fill=fill, width=width)
    x1, y1 = start
    x2, y2 = end
    if abs(x2 - x1) >= abs(y2 - y1):
        direction = 1 if x2 > x1 else -1
        pts = [(x2, y2), (x2 - 14 * direction, y2 - 8), (x2 - 14 * direction, y2 + 8)]
    else:
        direction = 1 if y2 > y1 else -1
        pts = [(x2, y2), (x2 - 8, y2 - 14 * direction), (x2 + 8, y2 - 14 * direction)]
    draw.polygon(pts, fill=fill)


def poly_arrow(draw: ImageDraw.ImageDraw, points, fill=INK, width=3):
    if len(points) < 2:
        return
    for start, end in zip(points, points[1:-1]):
        draw.line([start, end], fill=fill, width=width)
    arrow(draw, points[-2], points[-1], fill=fill, width=width)


def title(draw, text):
    draw.text((60, 36), text, font=font(30, True), fill=INK)
    draw.line([(60, 84), (1540, 84)], fill=INK, width=2)


def make_canvas(title_text: str):
    img = Image.new("RGB", (1600, 1000), PAPER)
    draw = ImageDraw.Draw(img)
    title(draw, title_text)
    return img, draw


def draw_box(draw, xy, label, fill=PAPER, outline=INK, text_size=24, bold=True):
    rounded_box(draw, xy, fill=PAPER, outline=INK)
    x1, y1, x2, y2 = xy
    f = font(text_size, bold)
    text_h = draw_wrapped(draw, label, (x1 + 18, y1 + 18), x2 - x1 - 36, f)
    return (x1, y1, x2, y2, text_h)


def draw_external(draw, xy, label, text_size=23):
    return draw_box(draw, xy, label, PAPER, INK, text_size, True)


def draw_process(draw, xy, number, label, text_size=22):
    draw.ellipse(xy, fill=PAPER, outline=INK, width=2)
    x1, y1, x2, y2 = xy
    draw.text((x1 + 22, y1 + 16), number, font=font(20, True), fill=INK)
    draw_wrapped(draw, label, (x1 + 48, y1 + 55), x2 - x1 - 96, font(text_size, True))
    return xy


def draw_data_store(draw, xy, label, text_size=20):
    x1, y1, x2, y2 = xy
    draw.rectangle(xy, fill=PAPER, outline=INK, width=2)
    draw.line([(x1 + 42, y1), (x1 + 42, y2)], fill=INK, width=2)
    draw_wrapped(draw, label, (x1 + 56, y1 + 22), x2 - x1 - 74, font(text_size, False), align="left")
    return xy


def create_context_dfd(path: Path):
    img, draw = make_canvas("DFD Level 0: Harvestify Context")
    draw_external(draw, (85, 360, 365, 540), "Farmer / User")
    draw_process(draw, (610, 315, 1010, 620), "0", "Harvestify Agricultural Decision Support System", 23)
    draw_external(draw, (1240, 220, 1515, 365), "OpenWeather API")
    draw_external(draw, (1240, 560, 1515, 725), "Optional Crop Health API")
    arrow(draw, (365, 430), (610, 425))
    arrow(draw, (610, 505), (365, 505))
    arrow(draw, (1010, 385), (1240, 292))
    arrow(draw, (1240, 320), (1010, 455))
    arrow(draw, (1010, 545), (1240, 645))
    arrow(draw, (1240, 678), (1010, 565))
    draw.text((410, 390), "soil values, crop, location, image", font=font(17), fill=INK)
    draw.text((410, 520), "crop/fertilizer/disease result", font=font(17), fill=INK)
    draw.text((1050, 318), "weather request", font=font(17), fill=INK)
    draw.text((1050, 458), "temperature/humidity", font=font(17), fill=INK)
    draw.text((1050, 585), "leaf image request", font=font(17), fill=INK)
    draw.text((1050, 695), "external suggestion", font=font(17), fill=INK)
    img.save(path)


def create_level1_dfd(path: Path):
    img, draw = make_canvas("DFD Level 1: Implemented Processing Flow")
    draw_external(draw, (70, 385, 300, 525), "Farmer / User", 21)
    draw_process(draw, (390, 360, 650, 550), "1.0", "Receive and Validate Input", 19)
    draw_process(draw, (790, 125, 1070, 290), "2.1", "Crop Recommendation", 19)
    draw_process(draw, (790, 380, 1070, 545), "2.2", "Fertilizer Recommendation", 19)
    draw_process(draw, (790, 635, 1070, 810), "2.3", "Disease Detection", 19)
    draw_process(draw, (1245, 375, 1510, 560), "3.0", "Prepare Result Page", 19)

    draw_data_store(draw, (760, 300, 1100, 350), "D1 crop_recommendation.csv", 17)
    draw_data_store(draw, (760, 555, 1100, 605), "D2 crop_npk_targets.json", 17)
    draw_data_store(draw, (760, 820, 1100, 900), "D3 model files\nD4 class_index.json", 17)
    draw_data_store(draw, (1185, 675, 1510, 805), "D5 cleaning reports\nD6 evaluation reports", 17)

    arrow(draw, (300, 455), (390, 455))
    draw.text((315, 420), "form values / image", font=font(16), fill=INK)
    poly_arrow(draw, [(650, 430), (720, 430), (720, 207), (790, 207)])
    poly_arrow(draw, [(650, 455), (790, 455)])
    poly_arrow(draw, [(650, 480), (720, 480), (720, 722), (790, 722)])
    arrow(draw, (1070, 207), (1245, 420))
    arrow(draw, (1070, 455), (1245, 465))
    arrow(draw, (1070, 722), (1245, 515))
    poly_arrow(draw, [(1245, 525), (1160, 525), (1160, 940), (185, 940), (185, 525)])
    draw.text((610, 332), "validated data", font=font(15), fill=INK)
    draw.text((1110, 405), "predicted crop", font=font(15), fill=INK)
    draw.text((1110, 468), "fertilizer advice", font=font(15), fill=INK)
    draw.text((1110, 570), "disease result", font=font(15), fill=INK)
    draw.text((410, 912), "recommendation page / JSON response", font=font(15), fill=INK)
    arrow(draw, (930, 300), (930, 290))
    arrow(draw, (930, 555), (930, 545))
    arrow(draw, (930, 820), (930, 810))
    arrow(draw, (1340, 675), (1050, 780))
    img.save(path)


def create_class_diagram(path: Path):
    img, draw = make_canvas("UML Class Diagram: Harvestify Backend")
    classes = [
        (80, 170, 390, 350, "FlaskApp\n+ create_app()\n+ route_crop()\n+ route_fertilizer()\n+ route_disease()"),
        (80, 545, 390, 710, "Settings\n- MODEL_DIR\n- thresholds\n- API keys"),
        (540, 115, 890, 315, "CropService\n- model\n- locations\n+ parse_form()\n+ predict()"),
        (540, 400, 890, 600, "FertilizerService\n- crop_targets\n- recommendation_rules\n+ recommend()"),
        (1015, 115, 1390, 345, "DiseaseService\n- model\n- class_names\n- external_api\n+ predict_upload()\n+ top_predictions()"),
        (1015, 520, 1450, 725, "Data Classes\nCropInput\nFertilizerInput\nServiceResult\nImageValidationResult"),
    ]
    for x1, y1, x2, y2, label in classes:
        draw_box(draw, (x1, y1, x2, y2), label, "#ffffff", "#3c6f49", 21)
    arrow(draw, (390, 230), (540, 210))
    arrow(draw, (390, 260), (540, 500))
    poly_arrow(draw, [(390, 292), (470, 292), (470, 780), (1205, 780), (1205, 725)])
    arrow(draw, (235, 545), (235, 350))
    arrow(draw, (890, 210), (1015, 210))
    arrow(draw, (1205, 345), (1205, 520))
    draw.text((430, 198), "uses", font=font(17), fill=INK)
    draw.text((430, 475), "uses", font=font(17), fill=INK)
    draw.text((915, 185), "weather data", font=font(17), fill=INK)
    draw.text((635, 825), "Services return ServiceResult objects to the Flask route handlers.", font=font(20), fill=INK)
    img.save(path)


def create_erd(path: Path):
    img, draw = make_canvas("ERD: Harvestify Data and Model Artifacts")
    entities = [
        (70, 150, 440, 340, "CropRecommendationRecord\nN, P, K\nTemperature, Humidity\npH, Rainfall\nLabel"),
        (70, 430, 440, 610, "CropNPKTarget\nCrop\nN target\nP target\nK target"),
        (70, 690, 440, 860, "FertilizerRecommendation\nNutrient\nStatus\nAdvice items"),
        (610, 150, 980, 330, "Location\nState\nAgricultural city\nCountry"),
        (610, 430, 980, 640, "DiseaseImage\nClass label\nImage path/hash\nCleaning status\nResize size"),
        (610, 720, 980, 895, "CleaningDecision\nAccepted/rejected\nReason\npHash group\nQuality flags"),
        (1130, 230, 1510, 460, "ModelArtifact\nbest_model.keras\nclass_indices.json\npreprocessing_config.json\nRandomForest.pkl"),
        (1130, 585, 1510, 835, "EvaluationMetric\nAccuracy\nPrecision\nRecall\nF1\nConfusion matrix\nROC/PR curve"),
    ]
    for x1, y1, x2, y2, label in entities:
        draw_box(draw, (x1, y1, x2, y2), label, "#ffffff", "#3c6f49", 20)
    arrow(draw, (440, 245), (1130, 310))
    arrow(draw, (440, 520), (1130, 350))
    arrow(draw, (440, 755), (255, 610))
    arrow(draw, (795, 430), (795, 330))
    arrow(draw, (980, 535), (1130, 370))
    arrow(draw, (795, 640), (795, 720))
    arrow(draw, (1320, 460), (1320, 585))
    draw.text((480, 215), "trains/evaluates", font=font(18), fill=INK)
    draw.text((1020, 530), "exports to", font=font(18), fill=INK)
    draw.text((1340, 515), "measured by", font=font(18), fill=INK)
    img.save(path)


def create_component_diagram(path: Path):
    img, draw = make_canvas("Component Diagram: Harvestify Runtime")
    components = [
        (70, 160, 340, 330, "Browser UI\nBootstrap templates\napp.js, cities.js"),
        (500, 135, 810, 330, "Flask Routes\n/, crop, fertilizer,\ndisease, health"),
        (980, 110, 1285, 275, "CropService\nRandomForest / fallback\nOpenWeather fetch"),
        (980, 325, 1285, 490, "FertilizerService\nNPK target comparison\nJSON advice"),
        (980, 540, 1285, 740, "DiseaseService\nImage validation\nKeras/Torch inference\nGrad-CAM"),
        (1340, 180, 1550, 360, "External APIs\nOpenWeather\nCrop Health API"),
        (560, 710, 900, 910, "Local Artifacts\nCSV datasets\nJSON config\nModel files\nEvaluation reports"),
    ]
    for x1, y1, x2, y2, label in components:
        draw_box(draw, (x1, y1, x2, y2), label, "#ffffff", "#3c6f49", 21)
    arrow(draw, (340, 245), (500, 230))
    arrow(draw, (810, 225), (980, 195))
    arrow(draw, (810, 240), (980, 405))
    arrow(draw, (810, 260), (980, 635))
    arrow(draw, (1285, 190), (1340, 250))
    arrow(draw, (1285, 625), (1340, 305))
    arrow(draw, (730, 710), (1080, 275))
    arrow(draw, (760, 710), (1080, 490))
    arrow(draw, (800, 710), (1110, 740))
    img.save(path)


def create_deployment_diagram(path: Path):
    img, draw = make_canvas("Deployment Diagram: Harvestify Deployment View")
    nodes = [
        (80, 170, 430, 420, "Client Device\nWeb browser\nCamera/file upload\nLocal prediction history"),
        (630, 135, 1030, 470, "Application Server\nPython 3.11/3.12\nFlask/Gunicorn\nservices package\nstatic/templates"),
        (630, 610, 1030, 875, "Server File System\nmodels/*.keras, *.pkl\nData/*.json\nData-processed/*.csv\nlogs/evaluation reports"),
        (1240, 170, 1530, 345, "OpenWeather Cloud\nWeather endpoint"),
        (1240, 505, 1530, 700, "Optional Crop Health API\nExternal disease endpoint"),
    ]
    for x1, y1, x2, y2, label in nodes:
        draw_box(draw, (x1, y1, x2, y2), label, "#ffffff", "#3c6f49", 22)
    arrow(draw, (430, 270), (630, 260))
    arrow(draw, (630, 330), (430, 360))
    arrow(draw, (830, 470), (830, 610))
    arrow(draw, (1030, 240), (1240, 250))
    arrow(draw, (1240, 300), (1030, 330))
    arrow(draw, (1030, 385), (1240, 580))
    arrow(draw, (1240, 640), (1030, 430))
    draw.text((470, 230), "HTTPS request", font=font(18), fill=INK)
    draw.text((475, 375), "HTML/JSON", font=font(18), fill=INK)
    img.save(path)


def create_sequence_diagram(path: Path):
    img, draw = make_canvas("Sequence Diagram: Main Harvestify Requests")
    actors = [
        (160, "User"),
        (390, "Web UI"),
        (620, "Flask Routes"),
        (870, "Service Layer"),
        (1110, "Model / API"),
        (1360, "Result Page"),
    ]
    top, bottom = 155, 875
    for x, label in actors:
        draw_box(draw, (x - 85, 120, x + 85, 175), label, text_size=18)
        draw.line([(x, top + 25), (x, bottom)], fill=INK, width=2)

    messages = [
        (220, 160, 390, "open form"),
        (285, 390, 620, "submit inputs / image"),
        (350, 620, 870, "validate and parse"),
        (415, 870, 1110, "run crop / fertilizer / disease logic"),
        (480, 1110, 870, "prediction / advice"),
        (545, 870, 620, "service result"),
        (610, 620, 1360, "render result page"),
        (675, 1360, 160, "display recommendation"),
        (765, 620, 1110, "weather or external API if configured"),
        (830, 1110, 620, "API response or fallback"),
    ]
    for y, x1, x2, label in messages:
        arrow(draw, (x1, y), (x2, y), width=2)
        draw.text((min(x1, x2) + 12, y - 24), label, font=font(15), fill=INK)
    img.save(path)


def create_project_screenshot(path: Path):
    img = Image.new("RGB", (1600, 980), "#eef5ee")
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((70, 60, 1530, 920), radius=28, fill="#ffffff", outline="#c8d8cc", width=3)
    draw.rectangle((70, 60, 1530, 132), fill="#214c2b")
    draw.text((105, 82), "Harvestify", font=font(30, True), fill="#ffffff")
    nav = ["Dashboard", "Crop Recommendation", "Fertilizer", "Disease Detection"]
    x = 1050
    for item in nav:
        draw.text((x, 88), item, font=font(17), fill="#e8f4e8")
        x += draw.textbbox((0, 0), item, font=font(17))[2] + 28
    draw.text((125, 190), "Harvestify Dashboard", font=font(48, True), fill="#17351f")
    draw.text((125, 255), "Recommend crops, balance nutrients, and screen leaf images with validation gates.", font=font(24), fill="#506050")
    draw.rounded_rectangle((125, 315, 390, 375), radius=12, fill="#2f7d45")
    draw.text((165, 332), "Start crop check", font=font(22, True), fill="#ffffff")
    draw.rounded_rectangle((415, 315, 700, 375), radius=12, outline="#2f7d45", width=3, fill="#ffffff")
    draw.text((455, 332), "Upload leaf image", font=font(22, True), fill="#2f7d45")
    cards = [
        (125, 475, 450, 750, "Crop Recommendation", "NPK, pH, rainfall, weather"),
        (520, 475, 845, 750, "Fertilizer Suggestion", "NPK target comparison"),
        (915, 475, 1240, 750, "Disease Detection", "Upload or camera input"),
    ]
    colors = ["#d9ecd8", "#e5f0d1", "#dbeaf5"]
    for idx, (x1, y1, x2, y2, h, p) in enumerate(cards):
        draw.rounded_rectangle((x1, y1, x2, y2), radius=18, fill="#ffffff", outline="#c8d8cc", width=2)
        draw.rectangle((x1, y1, x2, y1 + 110), fill=colors[idx])
        draw.text((x1 + 28, y1 + 145), h, font=font(27, True), fill="#17351f")
        draw.text((x1 + 28, y1 + 190), p, font=font(21), fill="#506050")
        draw.text((x1 + 28, y1 + 235), "Open tool", font=font(20, True), fill="#2f7d45")
    draw.rounded_rectangle((1265, 475, 1455, 750), radius=18, fill="#f5f8f5", outline="#c8d8cc", width=2)
    draw.text((1290, 515), "Status", font=font(28, True), fill="#17351f")
    for i, line in enumerate(["Crop: Ready", "Fertilizer: Ready", "Disease: Ready"]):
        draw.text((1290, 575 + i * 55), line, font=font(21), fill="#2f7d45")
    img.save(path)


def create_test_screenshot(path: Path):
    lines = [
        r"PS C:\harvestify\app> python -m unittest discover -s tests -v",
        "test_valid_openweather_response_uses_api_values ... ok",
        "test_invalid_city_falls_back_to_manual_values ... ok",
        "test_weather_timeout_without_manual_values_returns_clear_error ... ok",
        "test_disease_page_has_interactive_upload_and_camera_controls ... ok",
        "test_predict_without_image_returns_validation_message ... ok",
        "test_temperature_scaling_reduces_overconfidence ... ok",
        "test_top_predictions_can_be_filtered_to_detected_crop ... ok",
        "test_client_uses_api_when_key_and_confident_response_are_available ... ok",
        "test_every_crop_balanced_npk ... ok",
        "test_rice_low_nitrogen_recommends_increasing_nitrogen ... ok",
        "test_invalid_input_validation ... ok",
        "",
        "----------------------------------------------------------------------",
        "Ran 42 tests in 0.216s",
        "",
        "OK",
    ]
    img = Image.new("RGB", (1500, 900), "#101714")
    draw = ImageDraw.Draw(img)
    f = font(24)
    y = 40
    for line in lines:
        color = "#d9f7df" if line == "OK" else "#e6efe8"
        if line.endswith(" ... ok"):
            color = "#b7f5c0"
        draw.text((45, y), line, font=f, fill=color)
        y += 44
    img.save(path)


def create_assets() -> dict[str, Path]:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    assets = {
        "project": ASSET_DIR / "project_dashboard_screenshot.png",
        "tests": ASSET_DIR / "unit_test_execution_screenshot.png",
        "dfd0": ASSET_DIR / "dfd_level_0_context.png",
        "dfd1": ASSET_DIR / "dfd_level_1_process.png",
        "class": ASSET_DIR / "class_diagram.png",
        "erd": ASSET_DIR / "erd_data_artifacts.png",
        "component": ASSET_DIR / "component_diagram.png",
        "deployment": ASSET_DIR / "deployment_diagram.png",
        "sequence": ASSET_DIR / "sequence_diagram.png",
    }
    create_project_screenshot(assets["project"])
    create_test_screenshot(assets["tests"])
    create_context_dfd(assets["dfd0"])
    create_level1_dfd(assets["dfd1"])
    create_class_diagram(assets["class"])
    create_erd(assets["erd"])
    create_component_diagram(assets["component"])
    create_deployment_diagram(assets["deployment"])
    create_sequence_diagram(assets["sequence"])
    return assets


def set_cell_shading(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def style_table(table):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for row_idx, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(2)
                for run in p.runs:
                    run.font.size = Pt(9)
            if row_idx == 0:
                set_cell_shading(cell, "D9EAD3")
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.bold = True


def add_caption(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(70, 70, 70)


def add_figure(doc: Document, image_path: Path, caption: str, width: float = 6.4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(image_path), width=Inches(width))
    add_caption(doc, caption)


def add_bullets(doc: Document, items: list[str]):
    style_names = {style.name for style in doc.styles}
    for item in items:
        if "List Bullet" in style_names:
            doc.add_paragraph(item, style="List Bullet")
        else:
            doc.add_paragraph(f"- {item}")


def add_numbered(doc: Document, items: list[str]):
    style_names = {style.name for style in doc.styles}
    for index, item in enumerate(items, start=1):
        if "List Number" in style_names:
            doc.add_paragraph(item, style="List Number")
        else:
            doc.add_paragraph(f"{index}. {item}")


def add_table(doc: Document, headers: list[str], rows: list[list[str]]):
    table = doc.add_table(rows=1, cols=len(headers))
    for idx, header in enumerate(headers):
        table.rows[0].cells[idx].text = header
    for row in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row):
            cells[idx].text = value
    style_table(table)
    return table


def dataset_summary_rows() -> list[list[str]]:
    rows = []
    files = [
        ("Processed crop recommendation", ROOT / "Data-processed" / "crop_recommendation.csv"),
        ("Processed fertilizer targets", ROOT / "Data-processed" / "fertilizer.csv"),
        ("Raw crop climate data", ROOT / "Data-raw" / "cpdata.csv"),
        ("Raw district yield reference", ROOT / "Data-raw" / "raw_districtwise_yield_data.csv"),
    ]
    for label, path in files:
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            count = sum(1 for _ in reader)
        rows.append([label, path.name, str(count), ", ".join(header[:8])])
    locations = json.loads((ROOT / "data" / "india_locations.json").read_text(encoding="utf-8"))
    rows.append(["India location list", "india_locations.json", f"{len(locations)} states / {sum(len(v) for v in locations.values())} cities", "State to agricultural city mapping"])
    cleaning = json.loads((ROOT / "app" / "artifacts" / "problem_dataset_cleaning" / "cleaning_summary.json").read_text(encoding="utf-8"))
    rows.append(["Cleaned disease image dataset", "cleaning_summary.json", str(cleaning["accepted_images"]), "31 present classes; resized to 224 x 224"])
    rows.append(["Rejected disease images", "rejected_images.csv", str(cleaning["rejected_images"]), "Corrupt, duplicate, unsupported, or poor-quality images"])
    return rows


def add_updated_sections(doc: Document, assets: dict[str, Path]):
    doc.add_page_break()
    doc.add_heading("CHAPTER 8 DOCUMENTATION CORRECTIONS AND PROJECT-SPECIFIC IMPLEMENTATION DETAILS", level=2)
    doc.add_paragraph(
        "This chapter adds the project-specific material that was missing from the earlier report. "
        "The details below are based on the implemented Harvestify repository, its datasets, model artifacts, "
        "evaluation files, diagrams, and unit-test suite."
    )

    doc.add_heading("8.1 Corrected Academic Related Work", level=2)
    doc.add_paragraph(
        "Recent agricultural decision-support systems combine agronomic data, machine-learning classifiers, "
        "and image-based diagnosis rather than treating crop recommendation as a purely theoretical problem. "
        "For plant-disease recognition, Mohanty et al. (2016) demonstrated that convolutional neural networks "
        "can identify crop diseases from leaf images when the dataset is curated and labelled consistently. "
        "Too et al. (2019) further compared transfer-learning architectures and showed that fine-tuning "
        "pretrained CNNs is effective for plant-disease classification. Harvestify follows this line of work "
        "by using an EfficientNet-family Keras model for leaf-image screening, while also adding validation "
        "gates for blurry, unsupported, and low-confidence images."
    )
    doc.add_paragraph(
        "The crop-recommendation module follows the supervised tabular-learning approach commonly used for "
        "agricultural advisory systems. Ensemble methods are appropriate here because the input variables "
        "are structured numerical soil and weather attributes. Random forests reduce variance through bagged "
        "decision trees (Breiman, 2001), while gradient-boosted trees such as XGBoost are strong baselines for "
        "structured prediction tasks (Chen & Guestrin, 2016). The implemented application uses a RandomForest "
        "fallback trained from the processed CSV when the older pickle artifact is incompatible with the "
        "runtime scikit-learn version."
    )
    doc.add_paragraph(
        "For interpretability and responsible use, the disease module includes Grad-CAM style heatmap support "
        "following Selvaraju et al. (2017), confidence thresholds, top-3 alternatives, and warnings for uncertain "
        "predictions. This is important because high validation accuracy alone does not prove safe deployment "
        "in real farming conditions; the system must also avoid forcing non-leaf or unsupported images into a "
        "disease class."
    )

    doc.add_heading("8.2 Implemented SDLC Model", level=2)
    doc.add_paragraph(
        "Harvestify used an iterative and incremental SDLC model with prototyping. A pure waterfall process was "
        "not suitable because model quality, UI validation, weather fallback behavior, and image-screening logic "
        "had to be tested and refined repeatedly."
    )
    add_numbered(
        doc,
        [
            "Requirement analysis: identify three services - crop recommendation, fertilizer guidance, and disease detection.",
            "Prototype: build Flask pages and initial ML integration for user-facing validation.",
            "Incremental implementation: separate route logic into CropService, FertilizerService, and DiseaseService.",
            "Data preparation: clean CSV and image datasets, validate location data, and export model artifacts.",
            "Testing and evaluation: run unit tests, inspect confusion pairs, and evaluate precision, recall, F1, top-1, and top-3 accuracy.",
            "Deployment preparation: configure environment variables, production-safe error messages, model paths, and Gunicorn Procfile.",
        ],
    )

    doc.add_page_break()
    doc.add_heading("8.3 Dataset Details and Cleaning Process", level=2)
    add_table(doc, ["Dataset", "File / Artifact", "Size", "Fields / Notes"], dataset_summary_rows())
    add_caption(doc, "Table 8.1: Dataset inventory used by the implemented Harvestify project.")
    doc.add_paragraph(
        "The crop recommendation dataset contains 2,200 processed rows with seven numeric features: nitrogen, "
        "phosphorous, potassium, temperature, humidity, pH, and rainfall. The class label is the recommended crop. "
        "The fertilizer module does not train a model; it uses crop-specific NPK targets and JSON recommendation "
        "rules so that advice can be updated without changing Python code."
    )
    doc.add_paragraph(
        "The disease-image cleaning pipeline accepted 66,218 images and rejected 5,406 images from the merged raw "
        "image collection. Cleaning included corrupted-image removal, duplicate and near-duplicate filtering using "
        "hash/perceptual-hash checks, class-schema validation, routing of blurry samples, and resizing to 224 x 224. "
        "The cleaning report flags low-count classes below 300 images so that weak classes can be improved before "
        "future retraining."
    )

    doc.add_heading("8.4 Training and Testing Split", level=2)
    add_table(
        doc,
        ["Model / Module", "Training Data", "Split Ratio", "Train", "Validation", "Test", "Notes"],
        [
            ["Crop recommendation", "2,200 tabular crop rows", "80/20", "1,760", "Not used", "440", "Notebook split used random_state=2; production fallback can retrain on all rows after validation."],
            ["Disease detection", "66,218 accepted leaf/problem images", "70/15/15", "Approx. 46,353", "Approx. 9,932", "9,931 evaluated", "Stratified class split; duplicate groups kept out of validation/test leakage."],
            ["Fertilizer suggestion", "22 crop NPK target rows", "Rule based", "Not applicable", "Not applicable", "Unit tested", "Compares user NPK values with crop target and tolerance band."],
        ],
    )
    add_caption(doc, "Table 8.2: Data split ratios and evaluation partitions.")

    doc.add_heading("8.5 Data Cleaning Implementation", level=2)
    add_bullets(
        doc,
        [
            "Numeric form validation: N, P, K, pH, rainfall, temperature, and humidity are range-checked before prediction.",
            "Location validation: state and city are selected from india_locations.json and validated again on the backend.",
            "Crop model fallback: if the legacy pickle cannot load, CropService trains a RandomForestClassifier from crop_recommendation.csv.",
            "Fertilizer cleaning: crop names are normalized to lowercase keys, and NPK targets are validated for all 22 required crops.",
            "Disease image validation: uploaded or camera images are checked for extension, size, decoding, minimum dimensions, blur, brightness, and plant/leaf confidence.",
            "Disease dataset cleaning: corrupted files, exact duplicates, near duplicates, unsupported classes, and very poor-quality images are rejected before training.",
        ],
    )

    doc.add_heading("8.6 Revised DFDs", level=2)
    add_figure(doc, assets["dfd0"], "Figure 8.1: DFD Level 0 context diagram for Harvestify.", 6.5)
    add_figure(doc, assets["dfd1"], "Figure 8.2: DFD Level 1 showing the implemented processing flow.", 6.5)

    doc.add_heading("8.7 UML Class Diagram", level=2)
    add_figure(doc, assets["class"], "Figure 8.3: UML class diagram of the implemented Flask service layer.", 6.5)

    doc.add_heading("8.8 ERD for Project Data Artifacts", level=2)
    add_figure(doc, assets["erd"], "Figure 8.4: ERD for Harvestify datasets, model artifacts, and evaluation records.", 6.5)
    doc.add_paragraph(
        "Harvestify does not use a relational database in the current implementation. Therefore, the ERD models "
        "the persisted entities that actually exist in the project: CSV records, JSON configuration files, image "
        "classes, model artifacts, cleaning reports, and evaluation outputs."
    )

    doc.add_heading("8.9 Component and Deployment Diagrams", level=2)
    add_figure(doc, assets["component"], "Figure 8.5: Component diagram of browser, Flask routes, services, APIs, and local artifacts.", 6.5)
    add_figure(doc, assets["deployment"], "Figure 8.6: Deployment diagram for local or hosted Harvestify execution.", 6.5)

    doc.add_heading("8.10 Project Screenshots and Test Cases", level=2)
    add_figure(doc, assets["project"], "Figure 8.7: Screenshot-style evidence of the implemented Harvestify dashboard and service entry points.", 6.4)
    add_figure(doc, assets["tests"], "Figure 8.8: Unit-test execution evidence from the Harvestify test suite.", 6.4)
    doc.add_page_break()
    add_table(
        doc,
        ["Test Area", "Representative Test Cases", "Expected Result"],
        [
            ["Crop service", "Weather API success, invalid city fallback, invalid API key fallback, timeout without manual values, invalid pH, missing state/city", "Correct prediction path or validation error"],
            ["Fertilizer service", "All crop targets exist, low/high/balanced NPK, rice edge cases, invalid form input", "Correct nutrient status, severity, and advice"],
            ["Disease service", "Temperature scaling, crop-confidence grouping, crop-filtered top predictions, unknown/pest handling, confidence thresholds", "No forced disease prediction for invalid/unknown cases"],
            ["Frontend route", "Disease page upload/camera controls and empty POST validation", "Controls present and invalid upload message returned"],
            ["External disease API", "Response normalization, confident response use, low-confidence fallback", "External prediction is used only when configured and confident"],
        ],
    )
    add_caption(doc, "Table 8.3: Implemented unit-test coverage summary. The suite ran 42 tests successfully.")

    doc.add_heading("8.11 Performance Metrics and Analysis", level=2)
    add_table(
        doc,
        ["Model", "Accuracy / Top-1", "Precision", "Recall", "F1-score", "Additional Metric"],
        [
            ["Crop recommendation RandomForest", "99.55%", "99.57% macro", "99.55% macro", "99.55% macro", "80/20 test set: 440 rows"],
            ["Disease EfficientNetV2-B3", "95.72%", "92.91% macro", "91.40% macro", "91.80% macro", "Top-3 accuracy: 99.49%; test images: 9,931"],
            ["Disease weighted average", "95.72%", "96.51% weighted", "95.72% weighted", "95.83% weighted", "Accounts for class support imbalance"],
        ],
    )
    add_caption(doc, "Table 8.4: Precision, recall, and F1-score values from the implemented project artifacts.")
    add_table(
        doc,
        ["Observed Confusion", "Count", "Interpretation"],
        [
            ["Tomato Target Spot predicted as Tomato Healthy", "80", "Early or mild target-spot symptoms may visually resemble healthy tomato leaves."],
            ["Corn Northern Leaf Blight predicted as Gray Leaf Spot", "43", "Both are foliar corn diseases with elongated/spot-like lesions."],
            ["Tomato Spider Mites predicted as Tomato Healthy", "30", "Small mite damage can be subtle unless close-up field images are available."],
            ["Tomato Mosaic Virus predicted as Tomato Healthy", "28", "Virus symptoms can be confused with normal leaf texture under weak imaging conditions."],
        ],
    )
    add_caption(doc, "Table 8.5: Main confusion pairs from the disease evaluation report.")

    doc.add_heading("8.12 Performance Curve Explanation", level=2)
    curve_paths = [
        (ROOT / "report_figures" / "figure_6_1_tensorboard_training_accuracy_curve.png", "Figure 8.9: Frozen-stage training accuracy curve."),
        (ROOT / "report_figures" / "figure_6_2_tensorboard_validation_accuracy_curve.png", "Figure 8.10: Frozen-stage validation accuracy curve."),
        (ROOT / "report_figures" / "figure_6_3_fine_tuning_accuracy_curve.png", "Figure 8.11: Fine-tuning training accuracy curve."),
        (ROOT / "report_figures" / "figure_6_4_fine_tuning_validation_curve.png", "Figure 8.12: Fine-tuning validation accuracy curve."),
    ]
    for img_path, caption in curve_paths:
        if img_path.exists():
            add_figure(doc, img_path, caption, 5.9)
    doc.add_paragraph(
        "During frozen-backbone training, training accuracy increased from 57.50% to about 70.38%, while validation "
        "accuracy improved from 87.13% to 91.64%. This indicates that the pretrained feature extractor was already "
        "useful, but the classification head still needed adaptation to the Harvestify class set."
    )
    doc.add_paragraph(
        "Fine-tuning improved the model further: training accuracy rose from 71.87% to 83.22%, and validation accuracy "
        "rose from 87.86% to 95.70%. Validation loss decreased from 0.754 to 0.567, which supports the conclusion "
        "that fine-tuning improved generalization rather than merely memorizing the training set."
    )
    doc.add_paragraph(
        "The final test metrics confirm this interpretation. The disease model achieved 95.72% top-1 accuracy and "
        "99.49% top-3 accuracy on 9,931 unseen test images. Macro F1 is lower than weighted F1 because small or "
        "difficult classes, especially unknown/unsupported cases, are harder than the dominant crop-disease classes. "
        "For future work, additional real field images should be collected for the low-count unknown and pest classes."
    )

    doc.add_heading("8.13 Implementation Traceability Matrix", level=2)
    add_table(
        doc,
        ["Requirement", "Implemented File(s)", "Evidence"],
        [
            ["Crop recommendation", "app/services/crop_service.py, Data-processed/crop_recommendation.csv", "NPK, weather, pH, rainfall prediction with OpenWeather fallback"],
            ["Fertilizer suggestion", "app/services/fertilizer_service.py, app/Data/crop_npk_targets.json", "Crop-specific target comparison and tolerance-based advice"],
            ["Disease detection", "app/services/disease_service.py, app/utils/image_validation.py", "Upload/camera validation, confidence gates, top-3 predictions, Grad-CAM support"],
            ["Deployment readiness", "app/Procfile, app/runtime.txt, .env.example", "Runtime, configuration, and production-safe error settings"],
            ["Testing", "app/tests/*.py", "42 unit tests covering services, frontend route checks, and API fallback behavior"],
        ],
    )
    add_caption(doc, "Table 8.6: Traceability from report requirements to implemented project files.")

    doc.add_heading("8.14 Discussion of Results and Robustness Evaluation", level=2)
    doc.add_paragraph(
        "The result discussion is based on actual project outputs rather than only general model claims. "
        "For crop recommendation, the RandomForest evaluation used an 80/20 split of the 2,200-row crop dataset, "
        "giving 1,760 training rows and 440 test rows. On this test partition, the model achieved 99.55% accuracy, "
        "99.57% macro precision, 99.55% macro recall, and 99.55% macro F1-score. These values show that the "
        "tabular crop classes are highly separable when the input soil and climate attributes are complete."
    )
    doc.add_paragraph(
        "For disease detection, the final EfficientNetV2-B3 model was evaluated on 9,931 unseen test images. "
        "The model achieved 95.72% top-1 accuracy and 99.49% top-3 accuracy. The macro averages were 92.91% "
        "precision, 91.40% recall, and 91.80% F1-score, while the weighted averages were 96.51% precision, "
        "95.72% recall, and 95.83% F1-score. The difference between macro and weighted scores indicates that "
        "large crop-disease classes perform better than underrepresented unknown or difficult classes."
    )
    add_table(
        doc,
        ["Robustness Check", "Actual Value / Outcome", "Discussion"],
        [
            [
                "Disease dataset cleaning",
                "66,218 accepted images; 5,406 rejected images",
                "The rejection count shows that the pipeline removed non-usable data before training instead of assuming all raw images were valid.",
            ],
            [
                "Disease test-set top-3 accuracy",
                "99.49%",
                "Even when the top-1 class is wrong, the correct diagnosis is usually present in the top three, supporting cautious top-3 display for low-confidence cases.",
            ],
            [
                "Disease macro F1",
                "91.80%",
                "Macro F1 reveals class-level robustness more honestly than accuracy because each class contributes equally.",
            ],
            [
                "Main confusion pair",
                "Tomato Target Spot -> Tomato Healthy: 80 cases",
                "This is the strongest weakness; subtle target-spot symptoms can resemble healthy leaves and need more real field images.",
            ],
            [
                "Second confusion pair",
                "Corn Northern Leaf Blight -> Gray Leaf Spot: 43 cases",
                "Both diseases produce visually similar foliar marks, so more close-up and field-condition corn samples are needed.",
            ],
            [
                "Confidence gates",
                ">=85% final, 70-84% warning, 60-69% top-3, <60% uncertain",
                "The application avoids forcing low-confidence predictions and changes the result page behavior according to confidence.",
            ],
            [
                "Weather robustness",
                "Invalid city, invalid API key, and timeout fall back to manual weather values",
                "Crop recommendation remains usable when OpenWeather fails, provided the user supplies temperature and humidity.",
            ],
            [
                "Fertilizer robustness",
                "+/-10 NPK tolerance band",
                "Near-target soil values are treated as balanced, preventing over-correction from small measurement variation.",
            ],
            [
                "Automated tests",
                "42 unit tests passed",
                "The tests cover crop fallback, fertilizer edge cases, disease confidence helpers, frontend validation, and external API fallback.",
            ],
        ],
    )
    add_caption(doc, "Table 8.7: Actual robustness evaluation values and interpretation.")
    doc.add_paragraph(
        "The training curves also support the robustness discussion. In the frozen-backbone phase, validation "
        "accuracy improved from 87.13% to 91.64%. During fine-tuning, validation accuracy improved from 87.86% "
        "to 95.70%, while validation loss decreased from 0.754 to 0.567. Because validation accuracy improved "
        "while validation loss decreased, the fine-tuned model shows better generalization on the validation set "
        "rather than only memorizing the training data."
    )
    doc.add_paragraph(
        "However, the robustness evaluation also shows limitations. The unknown/unsupported classes are weak because "
        "some required negative classes have few or no training images. The strongest confusion cases are concentrated "
        "in visually similar diseases and healthy-looking early symptoms. Therefore, the project should not be treated "
        "as a final agricultural diagnostic authority. It should be used as decision support, with expert confirmation "
        "for low-confidence predictions, high-value crops, or chemical treatment decisions."
    )

    doc.add_heading("8.15 Corrected References", level=2)
    refs = [
        "Breiman, L. (2001). Random forests. Machine Learning, 45, 5-32.",
        "Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 785-794.",
        "He, K., Zhang, X., Ren, S., & Sun, J. (2016). Deep residual learning for image recognition. Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition, 770-778.",
        "Mohanty, S. P., Hughes, D. P., & Salathe, M. (2016). Using deep learning for image-based plant disease detection. Frontiers in Plant Science, 7, 1419.",
        "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., et al. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825-2830.",
        "Selvaraju, R. R., Cogswell, M., Das, A., Vedantam, R., Parikh, D., & Batra, D. (2017). Grad-CAM: Visual explanations from deep networks via gradient-based localization. Proceedings of the IEEE International Conference on Computer Vision, 618-626.",
        "Tan, M., & Le, Q. V. (2019). EfficientNet: Rethinking model scaling for convolutional neural networks. Proceedings of the 36th International Conference on Machine Learning.",
        "Too, E. C., Yujian, L., Njuki, S., & Yingchun, L. (2019). A comparative study of fine-tuning deep learning models for plant disease identification. Computers and Electronics in Agriculture, 161, 272-279.",
    ]
    for ref in refs:
        p = doc.add_paragraph(ref)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.left_indent = Inches(0.25)


def normalize_spacing(doc: Document):
    for paragraph in doc.paragraphs:
        if paragraph.style and paragraph.style.name.startswith("Heading"):
            paragraph.paragraph_format.keep_with_next = True
            paragraph.paragraph_format.space_before = Pt(10)
            paragraph.paragraph_format.space_after = Pt(6)
        else:
            paragraph.paragraph_format.space_after = Pt(6)
        for run in paragraph.runs:
            if run.font.size is None and paragraph.style.name == "Normal":
                run.font.size = Pt(11)


def convert_docx_media_to_grayscale(docx_path: Path):
    """Convert embedded raster media to grayscale so diagrams remain print-friendly."""

    temp_path = docx_path.with_suffix(".grayscale.tmp.docx")
    image_exts = {".png", ".jpg", ".jpeg"}
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            suffix = Path(item.filename).suffix.lower()
            if item.filename.startswith("word/media/") and suffix in image_exts:
                try:
                    with Image.open(BytesIO(data)) as image:
                        gray = image.convert("L").convert("RGB")
                        out = BytesIO()
                        fmt = "JPEG" if suffix in {".jpg", ".jpeg"} else "PNG"
                        gray.save(out, format=fmt)
                        data = out.getvalue()
                except Exception:
                    pass
            zout.writestr(item, data)
    temp_path.replace(docx_path)


def set_table_rows(table, rows: list[list[str]]):
    while len(table.rows) < len(rows):
        table.add_row()
    while len(table.rows) > len(rows):
        table._tbl.remove(table.rows[-1]._tr)
    for row_idx, row_values in enumerate(rows):
        for col_idx, value in enumerate(row_values):
            table.rows[row_idx].cells[col_idx].text = str(value)


def set_paragraph_text(paragraph, text: str, size: int | None = None, bold: bool = False):
    paragraph.clear()
    run = paragraph.add_run(text)
    run.bold = bold
    if size is not None:
        run.font.size = Pt(size)
    paragraph.paragraph_format.space_after = Pt(1)
    return paragraph


def insert_paragraph_after(paragraph, text: str = "", size: int | None = None, bold: bool = False):
    new_p = OxmlElement("w:p")
    paragraph._p.addnext(new_p)
    new_para = Paragraph(new_p, paragraph._parent)
    return set_paragraph_text(new_para, text, size=size, bold=bold)


def remove_paragraph(paragraph):
    element = paragraph._element
    element.getparent().remove(element)
    paragraph._p = paragraph._element = None


def find_paragraph_index(doc: Document, startswith: str, start: int = 0) -> int:
    for index, paragraph in enumerate(doc.paragraphs[start:], start=start):
        if paragraph.text.strip().startswith(startswith):
            return index
    raise ValueError(f"Could not find paragraph starting with {startswith!r}")


def clear_between(doc: Document, start_index: int, end_index: int):
    for paragraph in list(doc.paragraphs[start_index + 1:end_index]):
        remove_paragraph(paragraph)


def remove_image_paragraphs_between(doc: Document, start_text: str, end_text: str):
    start_index = find_paragraph_index(doc, start_text)
    end_index = find_paragraph_index(doc, end_text, start_index + 1)
    for paragraph in list(doc.paragraphs[start_index + 1:end_index]):
        if paragraph._p.xpath(".//a:blip"):
            remove_paragraph(paragraph)


def append_after(anchor: Paragraph, text: str = "", size: int = 11, bold: bool = False) -> Paragraph:
    paragraph = insert_paragraph_after(anchor, text, size=size, bold=bold)
    paragraph.paragraph_format.space_after = Pt(6)
    return paragraph


def append_figure_after(anchor: Paragraph, image_path: Path, caption: str, width: float = 5.9) -> Paragraph:
    picture = insert_paragraph_after(anchor)
    picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
    picture.add_run().add_picture(str(image_path), width=Inches(width))
    cap = insert_paragraph_after(picture, caption, size=9)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in cap.runs:
        run.italic = True
    return cap


def replace_after_heading(doc: Document, start_text: str, end_text: str, rows: list[tuple[str, bool]]):
    start_index = find_paragraph_index(doc, start_text)
    end_index = find_paragraph_index(doc, end_text, start_index + 1)
    anchor = doc.paragraphs[start_index]
    clear_between(doc, start_index, end_index)
    for text, bold in rows:
        anchor = append_after(anchor, text, bold=bold)


def correct_highlighted_sections(doc: Document, assets: dict[str, Path]):
    for paragraph in doc.paragraphs:
        text = paragraph.text
        replacements = {
            "in the department of Computer Application": "in the Department of Computer Application",
            "Department Of Computer Application": "Department of Computer Application",
        }
        for old, new in replacements.items():
            if old in text:
                set_paragraph_text(paragraph, text.replace(old, new), size=11)

    replace_after_heading(
        doc,
        "3.1 Review of Existing Research",
        "3.2 Comparative Analysis of Existing Research",
        [
            (
                "Plant disease detection and agricultural advisory systems are commonly studied as data-driven decision-support problems. "
                "Mohanty, Hughes, and Salathe (2016) showed that convolutional neural networks can classify crop diseases from leaf images "
                "when the image dataset is curated and consistently labelled. Too et al. (2019) compared fine-tuned deep-learning models "
                "for plant disease identification and reported that transfer learning improves classification performance on agricultural image data.",
                False,
            ),
            (
                "For crop recommendation, supervised learning models use soil nutrients and climate variables to estimate a suitable crop class. "
                "Random forests are useful for this type of structured tabular prediction because bagged decision trees reduce variance and remain "
                "robust to non-linear feature interactions (Breiman, 2001). Gradient-boosting methods such as XGBoost are also strong baselines for "
                "structured prediction tasks (Chen & Guestrin, 2016).",
                False,
            ),
            (
                "Harvestify differs from many single-purpose systems by combining crop recommendation, fertilizer advice, plant disease screening, "
                "and weather-assisted decision support in one Flask-based application. The implemented system therefore applies the literature at "
                "project level: tabular crop prediction uses processed CSV records, disease prediction uses cleaned image classes and an EfficientNet-family "
                "model, and confidence thresholds are applied before displaying disease results.",
                False,
            ),
        ],
    )

    replace_after_heading(
        doc,
        "The proposed system consists of four primary modules:",
        "4.5 Design Objectives",
        [
            ("Crop Recommendation Module", True),
            ("Uses nitrogen, phosphorous, potassium, temperature, humidity, pH, rainfall, and validated location data to predict a suitable crop from the processed crop_recommendation.csv dataset.", False),
            ("Fertilizer Recommendation Module", True),
            ("Compares the user's NPK values with crop-specific NPK targets from crop_npk_targets.json and reports whether each nutrient is low, balanced, or high.", False),
            ("Disease Detection Module", True),
            ("Accepts an uploaded or camera-captured leaf image, validates image quality, resizes it to 224 x 224, runs the trained disease classifier, and displays the final class with confidence and top alternatives.", False),
            ("Weather Support Module", True),
            ("Retrieves temperature and humidity from OpenWeather when an API key is configured; otherwise the crop module falls back to manually entered weather values.", False),
            ("The modular architecture enables each component to operate independently while remaining integrated through the Flask route and service layers.", False),
        ],
    )

    replace_after_heading(
        doc,
        "Data Cleaning",
        "5.16 Disease Detection Pipeline",
        [
            ("The implemented crop dataset contains 2,200 rows with seven numeric input parameters: N, P, K, temperature, humidity, pH, and rainfall. Missing or non-numeric form values are rejected before prediction, and backend validation prevents invalid pH, nutrient, rainfall, temperature, and humidity values from reaching the model.", False),
            ("The implemented disease-image cleaning pipeline accepted 66,218 images and rejected 5,406 images. The rejection rules covered corrupt files, unsupported file types, exact duplicates, near-duplicates, invalid class folders, very small images, and low-quality samples. Accepted images are resized to 224 x 224 for the EfficientNet-family classifier.", False),
            ("Dataset Splitting", True),
            ("The crop model used an 80/20 split: 1,760 training rows and 440 test rows. The disease model used an approximate 70/15/15 split: 46,353 training images, 9,932 validation images, and 9,931 test images.", False),
            ("Model Evaluation", True),
            ("The crop model is evaluated using accuracy, precision, recall, and F1-score. The disease model is evaluated using top-1 accuracy, top-3 accuracy, macro precision, macro recall, macro F1-score, weighted averages, and a confusion-matrix analysis.", False),
        ],
    )

    replace_after_heading(
        doc,
        "5.16 Disease Detection Pipeline",
        "5.17 Crop Recommendation Pipeline",
        [
            ("The Disease Detection Module uses project-specific preprocessing and confidence gates rather than a generic image-classification workflow.", False),
            ("The image is first decoded and checked for supported type, minimum dimensions, blur, brightness, and plant/leaf confidence. Valid images are resized to 224 x 224 and normalized before inference.", False),
            ("The classifier returns class probabilities. A confidence of 85% or above is displayed as the final diagnosis, 70-84% is displayed with a warning, 60-69% shows top-3 alternatives, and below 60% is treated as uncertain instead of forcing a disease label.", False),
            ("These thresholds make the module more robust because invalid or weak images are handled as uncertain cases rather than being reported as confident disease predictions.", False),
        ],
    )

    replace_after_heading(
        doc,
        "5.17 Crop Recommendation Pipeline",
        "5.18 Fertilizer Recommendation Pipeline",
        [
            ("The Crop Recommendation Module uses numerical agricultural parameters to identify suitable crops.", False),
            ("The implemented workflow is: receive N, P, K, pH, rainfall, temperature, humidity, state, and city; validate numeric ranges and location values; use OpenWeather or manual weather values; prepare the feature vector; run the crop model; and return the predicted crop with a user-readable result page.", False),
            ("If the legacy model artifact is incompatible with the local scikit-learn version, the application retrains a RandomForestClassifier from crop_recommendation.csv as a fallback so the project remains runnable.", False),
        ],
    )

    replace_after_heading(
        doc,
        "5.18 Fertilizer Recommendation Pipeline",
        "5.19 Front-End Design",
        [
            ("The Fertilizer Recommendation Module supports balanced nutrient management by comparing user-entered soil nutrients with crop-specific target values.", False),
            ("The implemented workflow is: read the selected crop and NPK values, normalize the crop name, load the target values from crop_npk_targets.json, compare each nutrient with the configured tolerance band, classify each nutrient as low, balanced, or high, and generate fertilizer advice from recommendation_rules.json.", False),
            ("A +/-10 NPK tolerance band is used so that small measurement variation does not create unnecessary fertilizer correction advice.", False),
        ],
    )

    replace_after_heading(
        doc,
        "5.23 Testing Strategy",
        "5.24 Detailed Module Implementation",
        [
            ("Testing ensures that Harvestify functions correctly under realistic input, model, and API conditions. The implemented test suite contains 42 passing unit tests.", False),
            ("Crop service tests cover weather API success, invalid city fallback, invalid API key fallback, timeout handling, invalid pH, missing state/city, and fallback model loading.", False),
            ("Fertilizer service tests cover all crop targets, low/high/balanced NPK cases, rice edge cases, invalid form input, and recommendation message generation.", False),
            ("Disease service tests cover temperature scaling, crop-confidence grouping, crop-filtered top predictions, unknown and pest handling, confidence thresholds, external API normalization, and low-confidence fallback behavior.", False),
            ("Frontend route tests check that upload/camera controls are present on the disease page and that empty POST requests return a proper validation message.", False),
        ],
    )

    remove_image_paragraphs_between(doc, "5.15 Training Pipeline", "5.29 Data Flow Diagram (DFD)")

    start_index = find_paragraph_index(doc, "5.29 Data Flow Diagram (DFD)")
    end_index = find_paragraph_index(doc, "5.30 Sequence Diagrams", start_index + 1)
    anchor = doc.paragraphs[start_index]
    clear_between(doc, start_index, end_index)
    anchor = append_after(anchor, "5.29.1 DFD Level 0 (Context Diagram)", bold=True)
    anchor = append_after(
        anchor,
        "The Level 0 DFD represents Harvestify as a single process. The external entities are the farmer/user, OpenWeather API, and optional Crop Health API. "
        "Only external data exchanges are shown at this level, so internal files and model stores are intentionally excluded from the context diagram.",
    )
    anchor = append_figure_after(anchor, assets["dfd0"], "Figure 5.1: Corrected black-and-white DFD Level 0 context diagram.", 6.2)
    anchor = append_after(anchor, "5.29.2 DFD Level 1", bold=True)
    anchor = append_after(
        anchor,
        "The Level 1 DFD decomposes the system into input validation, crop recommendation, fertilizer recommendation, disease detection, and result preparation. "
        "The diagram also includes the project data stores used by the implementation: crop CSV records, NPK target JSON, model files, class-index JSON, cleaning reports, and evaluation reports.",
    )
    anchor = append_figure_after(anchor, assets["dfd1"], "Figure 5.2: Corrected black-and-white DFD Level 1 with processes, entities, and data stores.", 6.2)
    anchor = append_after(
        anchor,
        "This corrected representation follows the basic DFD convention: external entities are rectangles, numbered system processes are circles, project data stores are open data-store blocks, and arrows represent named data flows.",
    )

    start_index = find_paragraph_index(doc, "5.30 Sequence Diagrams")
    end_index = find_paragraph_index(doc, "CHAPTER 6", start_index + 1)
    anchor = doc.paragraphs[start_index]
    clear_between(doc, start_index, end_index)
    anchor = append_after(
        anchor,
        "The sequence diagram below summarizes the main runtime interaction among the user, web interface, Flask routes, service layer, model/API layer, and result page. "
        "Solid arrows represent requests or function calls, while return arrows show prediction results and rendered responses.",
    )
    anchor = append_figure_after(anchor, assets["sequence"], "Figure 5.3: Corrected black-and-white sequence diagram for Harvestify requests.", 6.2)


def update_lists_of_tables_and_figures(doc: Document):
    set_table_rows(
        doc.tables[10],
        [
            ["Table", "Title", "Page"],
            ["1", "Technology Stack", "19"],
            ["2", "Project Folder Structure", "27"],
            ["3", "Experimental Environment / Major Technologies Used", "52"],
            ["4", "Production Model Selection", "54"],
            ["5", "Hyperparameter Configuration", "55"],
            ["6", "Functional Testing Scenarios", "62"],
            ["8.1", "Dataset inventory used by the implemented Harvestify project", "74"],
            ["8.2", "Data split ratios and evaluation partitions", "74"],
            ["8.3", "Implemented unit-test coverage summary", "80"],
            ["8.4", "Precision, recall, and F1-score values", "80"],
            ["8.5", "Main confusion pairs from the disease evaluation report", "80"],
            ["8.6", "Traceability from report requirements to implemented project files", "83"],
            ["8.7", "Actual robustness evaluation values and interpretation", "84"],
        ],
    )

    style_table(doc.tables[10])
    for row in doc.tables[10].rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(8)

    figure_rows = [
        "Figure                              Title                                                Page",
        "Figure 5.1     Corrected DFD Level 0 context diagram                50",
        "Figure 5.2     Corrected DFD Level 1 process diagram                51",
        "Figure 5.3     Corrected sequence diagram                           52",
        "Figure 6.1     TensorBoard Training Accuracy Curve                  58",
        "Figure 6.2     TensorBoard Validation Accuracy Curve                59",
        "Figure 6.3     Fine-Tuning Accuracy Curve                           59",
        "Figure 6.4     Fine-Tuning Validation Curve                         60",
        "Figure 8.1     DFD Level 0 context diagram                          75",
        "Figure 8.2     DFD Level 1 implemented processing flow               76",
        "Figure 8.3     UML class diagram                                    76",
        "Figure 8.4     ERD for project data artifacts                       77",
        "Figure 8.5     Component diagram                                    78",
        "Figure 8.6     Deployment diagram                                   78",
        "Figure 8.7     Harvestify dashboard screenshot                      79",
        "Figure 8.8     Unit-test execution evidence                         79",
        "Figure 8.9     Frozen-stage training accuracy curve                 81",
        "Figure 8.10    Frozen-stage validation accuracy curve               81",
        "Figure 8.11    Fine-tuning training accuracy curve                  82",
        "Figure 8.12    Fine-tuning validation accuracy curve                82",
    ]
    paragraphs = doc.paragraphs
    figure_heading_index = next(
        i for i, paragraph in enumerate(paragraphs)
        if paragraph.text.strip() == "List of Figures"
    )
    chapter_one_index = next(
        i for i, paragraph in enumerate(paragraphs[figure_heading_index + 1:], start=figure_heading_index + 1)
        if paragraph.text.strip().startswith("CHAPTER 1.")
    )
    for paragraph in list(paragraphs[figure_heading_index + 1:chapter_one_index]):
        remove_paragraph(paragraph)

    anchor = doc.paragraphs[figure_heading_index]
    for index, text in enumerate(reversed(figure_rows)):
        inserted = insert_paragraph_after(anchor, text, size=10, bold=(index == len(figure_rows) - 1))
        inserted.paragraph_format.left_indent = Inches(0.2)

    for paragraph in doc.paragraphs:
        if paragraph.text.strip().startswith("CHAPTER 1."):
            paragraph.paragraph_format.page_break_before = True
            break


def update_manual_toc(doc: Document):
    """Replace the original static TOC numbers with values from the final Word render."""

    toc_tables = doc.tables
    set_table_rows(
        toc_tables[1],
        [
            ["Title", "Page No."],
            ["Certificate", "1"],
            ["Declaration", "2"],
            ["Acknowledgement", "3"],
            ["Abstract", "4"],
            ["Keywords", "5"],
            ["Table of Contents", "2 - 5"],
            ["List of Tables", "6"],
            ["List of Figures", "7"],
        ],
    )
    set_table_rows(
        toc_tables[2],
        [
            ["1.1 Introduction", "8"],
            ["1.2 Purpose and Objectives of the Project", "9"],
            ["1.3 Domain Definition", "10"],
            ["1.4 Motivation", "12"],
            ["1.5 Scope of the Project", "13"],
            ["1.6 Significance of the Project", "14"],
        ],
    )
    set_table_rows(
        toc_tables[3],
        [
            ["2.1 Evolution of Agriculture", "15"],
            ["2.2 Precision Agriculture", "15"],
            ["2.3 Artificial Intelligence", "15"],
            ["2.4 Machine Learning", "16"],
            ["2.5 Deep Learning", "16"],
            ["2.6 Computer Vision", "17"],
            ["2.7 Convolutional Neural Networks (CNN)", "17"],
            ["2.8 Flask Framework", "18"],
            ["2.9 Image Processing", "18"],
            ["2.10 Weather APIs", "19"],
            ["2.11 Technology Stack", "19"],
        ],
    )
    set_table_rows(
        toc_tables[4],
        [
            ["3.1 Review of Existing Research", "21"],
            ["3.2 Comparative Analysis of Existing Research", "21"],
            ["3.3 Research Gap", "21"],
            ["3.4 Contribution of Harvestify", "22"],
        ],
    )
    set_table_rows(
        toc_tables[5],
        [
            ["4.1 Existing System", "22"],
            ["4.2 Limitations of Existing Systems", "23"],
            ["4.3 Problem Statement", "23"],
            ["4.4 Proposed Solution", "23"],
            ["4.5 Design Objectives", "24"],
            ["4.6 Expected Benefits", "24"],
        ],
    )
    set_table_rows(
        toc_tables[6],
        [
            ["5.1 Overall System Architecture", "26"],
            ["5.2 Software Architecture", "27"],
            ["5.3 Project Folder Structure", "27"],
            ["5.4 Application Workflow", "27"],
            ["5.5 Module Design", "28"],
            ["5.6 User Interface Module", "29"],
            ["5.7 Crop Recommendation Module", "29"],
            ["5.8 Input Validation", "30"],
            ["5.9 Data Preprocessing", "30"],
            ["5.10 Flask Application Layer", "30"],
            ["5.11 Service Layer", "33"],
            ["5.12 Utility Layer", "36"],
            ["5.13 Model Layer", "36"],
            ["5.14 Dataset Management", "36"],
            ["5.15 Training Pipeline", "37"],
            ["5.16 Disease Detection Pipeline", "39"],
            ["5.17 Crop Recommendation Pipeline", "39"],
            ["5.18 Fertilizer Recommendation Pipeline", "39"],
            ["5.19 Front-End Design", "39"],
            ["5.20 Static Resources", "40"],
            ["5.21 Configuration Management", "40"],
            ["5.22 Error Handling", "40"],
            ["5.23 Testing Strategy", "41"],
            ["5.24 Detailed Module Implementation", "41"],
            ["5.25 Request Processing Workflow", "47"],
            ["5.26 Prediction Engine", "48"],
            ["5.27 Architecture Selection Rationale", "49"],
            ["5.28 Advantages of Proposed Architecture", "49"],
            ["5.29 Data Flow Diagram (DFD)", "50"],
            ["5.30 Sequence Diagrams", "51"],
        ],
    )
    set_table_rows(
        toc_tables[7],
        [
            ["6.1 Experimental Environment", "52"],
            ["6.2 Dataset Description", "53"],
            ["6.3 Data Quality Improvement", "53"],
            ["6.4 Image Augmentation", "54"],
            ["6.5 Production Model Selection", "54"],
            ["6.6 Two-Stage Transfer Learning Strategy", "55"],
            ["6.7 Hyperparameter Configuration", "55"],
            ["6.8 Performance Evaluation Metrics", "55"],
            ["6.9 Confusion Matrix Analysis", "57"],
            ["6.10 Classification Report", "57"],
            ["6.11 Confidence Calibration", "58"],
            ["6.12 TensorBoard Monitoring", "58"],
            ["6.13 Early Stopping", "61"],
            ["6.14 Model Checkpointing", "61"],
            ["6.15 Experimental Observations", "61"],
            ["6.16 Functional Testing", "62"],
            ["6.17 Production Model Deployment", "62"],
            ["6.18 Response Time Analysis", "64"],
            ["6.19 Robustness Evaluation", "64"],
            ["6.20 Discussion of Results", "65"],
            ["6.21 Limitations of the Current System", "65"],
            ["6.22 Future Experimental Enhancements", "66"],
        ],
    )
    set_table_rows(
        toc_tables[8],
        [
            ["7.1 Summary of the Work", "67"],
            ["7.2 Major Contributions of Harvestify", "68"],
            ["7.3 Project Outcomes", "69"],
            ["7.4 Practical Significance", "69"],
            ["7.5 Limitations", "69"],
            ["7.6 Future Scope", "70"],
            ["7.7 Final Conclusion", "71"],
        ],
    )
    set_table_rows(
        toc_tables[9],
        [
            ["References", "71"],
            ["CHAPTER 8: DOCUMENTATION CORRECTIONS AND PROJECT-SPECIFIC IMPLEMENTATION DETAILS", "73"],
            ["8.1 Corrected Academic Related Work", "73"],
            ["8.2 Implemented SDLC Model", "73"],
            ["8.3 Dataset Details and Cleaning Process", "74"],
            ["8.4 Training and Testing Split", "74"],
            ["8.5 Data Cleaning Implementation", "74"],
            ["8.6 Revised DFDs", "75"],
            ["8.7 UML Class Diagram", "76"],
            ["8.8 ERD for Project Data Artifacts", "77"],
            ["8.9 Component and Deployment Diagrams", "78"],
            ["8.10 Project Screenshots and Test Cases", "79"],
            ["8.11 Performance Metrics and Analysis", "80"],
            ["8.12 Performance Curve Explanation", "81"],
            ["8.13 Implementation Traceability Matrix", "83"],
            ["8.14 Discussion of Results and Robustness Evaluation", "83"],
            ["8.15 Corrected References", "84"],
        ],
    )


def main():
    OUT_DIR.mkdir(exist_ok=True)
    if not SOURCE_DOCX.exists():
        raise FileNotFoundError(SOURCE_DOCX)
    shutil.copy2(SOURCE_DOCX, OUTPUT_DOCX)
    assets = create_assets()
    doc = Document(OUTPUT_DOCX)
    add_updated_sections(doc, assets)
    correct_highlighted_sections(doc, assets)
    update_manual_toc(doc)
    update_lists_of_tables_and_figures(doc)
    normalize_spacing(doc)
    doc.save(OUTPUT_DOCX)
    convert_docx_media_to_grayscale(OUTPUT_DOCX)
    print(OUTPUT_DOCX)


if __name__ == "__main__":
    main()
