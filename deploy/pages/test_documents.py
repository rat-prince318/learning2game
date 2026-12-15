"""Run with python -m unittest deploy.pages.test_documents from the course root."""
from base64 import b64decode
from io import BytesIO
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from docx import Document
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches
from pypdf import PdfWriter

from deploy.pages.documents import CHART, chart_values, read, relationships


def package(document):
    stream = BytesIO()
    document.save(stream)
    return stream.getvalue()


def pattern():
    stream = BytesIO()
    Image.linear_gradient("L").save(stream, "PNG")
    stream.seek(0)
    return stream


class DocumentTests(unittest.TestCase):
    def test_image_only_pdf_reaches_pdf_renderer(self):
        raw = BytesIO()
        pdf = PdfWriter()
        pdf.add_blank_page(500, 500)
        pdf.write(raw)
        self.assertEqual(read(raw.getvalue(), "scan.pdf", "en")["sections"], [])

    def test_word_uses_adjacent_caption_and_deduplicates(self):
        doc = Document()
        doc.add_paragraph("Vertical scale")
        doc.add_picture(pattern())
        doc.add_paragraph("100 levels")
        doc.add_picture(pattern())
        result = read(package(doc), "demo.docx", "en")["visuals"]
        self.assertEqual((result["detected"], result["filtered"], result["skipped"]), (2, 1, 0))
        [figure] = result["figures"]
        self.assertEqual(figure["ref"], "Paragraph 2, figure 1")
        self.assertEqual(figure["context"], "Vertical scale 100 levels")

    def test_slide_preserves_visible_crop_and_filters_tiny_logos(self):
        doc = Presentation()
        slide = doc.slides.add_slide(doc.slide_layouts[6])
        slide.shapes.add_picture(pattern(), 0, 0, width=Inches(.2))
        picture = slide.shapes.add_picture(pattern(), 0, 0, width=Inches(4))
        picture.crop_left = .5
        source = read(package(doc), "deck.pptx", "zh")
        self.assertEqual(source["sections"], [])
        self.assertEqual(source["visuals"]["filtered"], 1)
        [figure] = source["visuals"]["figures"]
        self.assertEqual(figure["ref"], "第 1 张幻灯片，图 2")
        data = figure["data"]
        self.assertLessEqual(len(data), 240_000)
        self.assertTrue(data.startswith("data:image/jpeg;base64,"))
        with Image.open(BytesIO(b64decode(data.split(",")[1]))) as jpeg:
            self.assertEqual(jpeg.size, (128, 256))

    def test_chart_joins_each_series_by_index_not_position(self):
        doc = Presentation()
        slide = doc.slides.add_slide(doc.slide_layouts[6])
        data = CategoryChartData()
        data.categories = ["Spring", "Summer", "Fall"]
        data.add_series("Red", [2, None, 6])
        data.add_series("Blue", [0, 4, None])
        chart = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, 0, 0, Inches(4), Inches(4), data).chart
        chart.chart_title.text_frame.text = "Rainfall"
        rows = read(package(doc), "deck.pptx", "en")["sections"]
        self.assertEqual([r["text"] for r in rows], [
            "Rainfall / Red | Spring = 2, Fall = 6",
            "Rainfall / Blue | Spring = 0, Summer = 4",
        ])
        self.assertEqual(rows[0]["ref"], "deck.pptx / Slide 1, chart 1")

    def test_chart_skips_ambiguous_formats_and_dates(self):
        xml = ET.fromstring(f"""<c:numCache xmlns:c="{CHART[1:-1]}">
            <c:pt idx="0" formatCode="m/d/yy"><c:v>52131</c:v></c:pt>
            <c:pt idx="1" formatCode="0%"><c:v>0.45</c:v></c:pt>
            <c:pt idx="2"><c:v>#REF!</c:v></c:pt>
            </c:numCache>""")
        self.assertEqual(chart_values(xml), {"1": "45.00%"})
        self.assertEqual(chart_values(xml, date_axis=True), {})

    def test_external_or_unrelated_parts_never_become_media(self):
        raw = BytesIO()
        with ZipFile(raw, "w") as doc:
            doc.writestr("word/_rels/document.xml.rels", """<Relationships>
                <Relationship Id="a" Type="r/image" Target="media/picture.png"/>
                <Relationship Id="b" Type="r/image" Target="media/other.png" TargetMode="External"/>
                <Relationship Id="c" Type="r/image" Target="../private/portrait.png"/>
                <Relationship Id="d" Type="r/chart" Target="https://invalid.example/chart.xml"/>
                </Relationships>""")
            self.assertEqual(relationships(doc, "word/document.xml", "image"), {"a": "word/media/picture.png"})
            self.assertEqual(relationships(doc, "word/document.xml", "chart"), {})


if __name__ == "__main__":
    unittest.main()
