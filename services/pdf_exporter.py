# მოდულების იმპორტი
import os
import re
# ტექსტში არსებულ სპეციალურ სიმბოლოებს უსაფრთხო ფორმად გარდაქმნის მოდული
from xml.sax.saxutils import escape
# მოდულები ექსპორტისთვის
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from services.schedule_generator import format_lecture_time

# კლასი pdf ექსპორტისთვის
class PdfExporter:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.font_name = self._register_unicode_font()

    # PDF-ში ქართული ტექსტისთვის პროექტში შენახულ Noto Sans Georgian ფონტს არეგისტრირებს
    def _register_unicode_font(self):
        font_name = "TimetableUnicode"
        if font_name in pdfmetrics.getRegisteredFontNames():
            return font_name

        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        font_path = os.path.join(
            project_root,
            "assets",
            "fonts",
            "NotoSansGeorgian.ttf",
        )
        if not os.path.exists(font_path):
            raise RuntimeError("The project Georgian font asset was not found.")
        pdfmetrics.registerFont(TTFont(font_name, font_path))
        return font_name

    # მეთოდი pdf-ის შესაქმნელად
    def export_timetable(self, output_path=None, user=None):
        if output_path is None:
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if user is None:
                filename = "timetable_export.pdf"
            else:
                safe_username = re.sub(r"[^a-zA-Z0-9_.-]+", "_", user.username)
                filename = f"{safe_username}_timetable.pdf"
            output_path = os.path.join(project_root, filename)

        rows = self._load_timetable_rows(user)
        # თუ არ არსებობს განრიგი აბრუნებს მესიჯს
        if not rows:
            raise ValueError("There are no timetable entries to export.")

        # დოკუმენტის კონფიგურაცია
        document = SimpleDocTemplate(
            output_path,
            pagesize=landscape(A4),
            rightMargin=24,
            leftMargin=24,
            topMargin=24,
            bottomMargin=24
        )

        # სტილები
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "UnicodeTitle",
            parent=styles["Title"],
            fontName=self.font_name,
        )
        elements = [
            Paragraph("University Timetable", title_style),
            Spacer(1, 12),
            self._build_table(rows)
        ]

        document.build(elements)
        return output_path

    # მეთოდი ბაზიდან იღებს დოკუმენტისთვის საჭირო მონაცემებს
    def _load_timetable_rows(self, user=None):
        link_join = ""
        link_filter = ""
        parameters = ()
        if user is not None and user.role == "Teacher":
            link_join = """
                JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = subject_groups.teacher_id
            """
            link_filter = "WHERE teacher_accounts.user_id = ?"
            parameters = (user.user_id,)
        elif user is not None and user.role == "Student":
            link_join = """
                JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.subject_group_id = timetable.subject_group_id
            """
            link_filter = "WHERE student_subject_group_enrollments.user_id = ?"
            parameters = (user.user_id,)
        elif user is not None:
            raise ValueError("Personal timetable export is only available to Teachers and Students.")

        conn = self.db_manager.connect()
        try:
            cursor = conn.cursor()
            cursor.execute(f"""
                SELECT timetable.day,
                       timetable.start_time,
                       timetable.end_time,
                       subjects.name,
                       teachers.full_name,
                       subject_groups.group_code,
                       buildings.name,
                       rooms.room_number
                FROM timetable
                JOIN subject_groups
                  ON subject_groups.id = timetable.subject_group_id
                JOIN subjects ON subjects.id = subject_groups.subject_id
                JOIN teachers ON teachers.id = subject_groups.teacher_id
                JOIN rooms ON timetable.room_id = rooms.id
                JOIN buildings ON rooms.building_id = buildings.id
                {link_join}
                {link_filter}
                ORDER BY CASE timetable.day
                    WHEN 'Monday' THEN 1
                    WHEN 'Tuesday' THEN 2
                    WHEN 'Wednesday' THEN 3
                    WHEN 'Thursday' THEN 4
                    WHEN 'Friday' THEN 5
                    WHEN 'Saturday' THEN 6
                    ELSE 7
                END,
                timetable.start_time
            """, parameters)
            return cursor.fetchall()
        finally:
            conn.close()

    # მეთოდი ბაზიდან მიღებულ ჩანაწერებს ReportLab-ის ცხრილად გარდაქმნის
    def _build_table(self, rows):
        styles = getSampleStyleSheet()
        cell_style = ParagraphStyle(
            "UnicodeBody",
            parent=styles["BodyText"],
            fontName=self.font_name,
        )
        table_data = [
            ["Day", "Time", "Subject", "Teacher", "Group", "Building", "Room"]
        ]
        for row in rows:
            table_data.append([
                self._cell(row[0], cell_style),
                self._cell(format_lecture_time(row[1], row[2]), cell_style),
                self._cell(row[3], cell_style),
                self._cell(row[4], cell_style),
                self._cell(row[5], cell_style),
                self._cell(row[6], cell_style),
                self._cell(row[7], cell_style)
            ])

        # დიზაინი
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, -1), self.font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return table

    # აბრუნებს ფორმატირებულ ტექსტურ ობიექტს
    def _cell(self, value, style):
        text = escape(str(value)).replace("\n", "<br/>")
        return Paragraph(text, style)
