import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.database_manager import DatabaseManager
from services.pdf_exporter import PdfExporter
from services.schedule_generator import format_lecture_time
from ui.table_filter_helper import TableFilterController


# მასწავლებელსა და სტუდენტს მხოლოდ საკუთარ ლექციებს აჩვენებს
class MyLecturesWindow(QWidget):
    # ქმნის მხოლოდ წასაკითხ ლექციების ცხრილს
    def __init__(self, user, db_manager=None):
        super().__init__()
        self.user = user
        self.db = db_manager or DatabaseManager()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("My Lectures")
        title.setProperty("role", "section-title")
        self.status_label = QLabel("")
        self.status_label.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(self.status_label)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["Day", "Time", "Subject", "Teacher", "Group", "Building", "Room"]
        )
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setMinimumSectionSize(58)
        header = self.table.horizontalHeader()
        for column in range(7):
            header.setSectionResizeMode(column, QHeaderView.Stretch)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6],
            filters=[
                {
                    "label": "Day:",
                    "column": 0,
                    "all_label": "All Days",
                    "contains": False,
                },
            ],
            placeholder="Search my lectures...",
        )
        layout.addLayout(self.table_filter.layout)
        layout.addWidget(self.table)

        action_layout = QHBoxLayout()
        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.refresh_data)
        export_button = QPushButton("Export My Timetable PDF")
        export_button.setProperty("role", "primary")
        export_button.clicked.connect(self.export_personal_pdf)
        action_layout.addWidget(refresh_button)
        action_layout.addWidget(export_button)
        action_layout.addStretch()
        layout.addLayout(action_layout)

        self.refresh_data()

    # მომხმარებლის როლის შესაბამის გაფილტრულ ლექციებს ტვირთავს
    def refresh_data(self):
        self.table.setRowCount(0)
        if self.user.role == "Teacher":
            link_join = """
                JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = subject_groups.teacher_id
            """
            link_filter = "teacher_accounts.user_id = ?"
        elif self.user.role == "Student":
            link_join = """
                JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.subject_group_id = timetable.subject_group_id
            """
            link_filter = "student_subject_group_enrollments.user_id = ?"
        else:
            self.status_label.setText("This account does not use the personal lecture view.")
            return

        conn = self.db.connect()
        try:
            rows = conn.execute(
                f"""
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
                JOIN rooms ON rooms.id = timetable.room_id
                JOIN buildings ON buildings.id = rooms.building_id
                {link_join}
                WHERE {link_filter}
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
                """,
                (self.user.user_id,),
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load personal lectures: {error}",
            )
            return
        finally:
            conn.close()

        self.status_label.setText(
            "No lectures are linked to this account yet."
            if not rows
            else f"Showing {len(rows)} linked lecture(s)."
        )
        for row_index, row in enumerate(rows):
            values = (
                row[0],
                format_lecture_time(row[1], row[2]),
                row[3],
                row[4],
                row[5],
                row[6],
                row[7],
            )
            self.table.insertRow(row_index)
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column_index == 1:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)
            self.table.resizeRowToContents(row_index)
        self.table_filter.refresh()

    # მხოლოდ მიმდინარე მასწავლებლის ან სტუდენტის ლექციებს PDF-ში ინახავს
    def export_personal_pdf(self):
        try:
            output_path = PdfExporter(self.db).export_timetable(user=self.user)
        except (sqlite3.Error, OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(
                self,
                "PDF Export",
                f"Could not export your timetable: {error}",
            )
            return

        QMessageBox.information(
            self,
            "PDF Export",
            f"Your timetable was exported to:\n{output_path}",
        )
