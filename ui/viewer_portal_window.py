import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.database_manager import DatabaseManager
from services.schedule_generator import format_lecture_time
from ui.table_filter_helper import TableFilterController


# დამთვალიერებლის მხოლოდ წასაკითხი უნივერსიტეტის პორტალი
class ViewerPortalWindow(QWidget):
    # ქმნის განრიგის, მასწავლებლებისა და სტუდენტების ჩანართებს
    def __init__(self, db_manager=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        title = QLabel("University Schedule")
        title.setProperty("role", "section-title")
        subtitle = QLabel("Read-only university timetable and public name directory.")
        subtitle.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.tabs = QTabWidget()
        self.schedule_table = self._create_table(
            ["Day", "Time", "Subject", "Teacher", "Group", "Building", "Room"]
        )
        self.teachers_table = self._create_table(["ID", "Teacher Name"])
        self.students_table = self._create_table(["ID", "Student Name"])
        self.schedule_filter = TableFilterController(
            self.schedule_table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6],
            filters=[
                {
                    "label": "Day:",
                    "column": 0,
                    "all_label": "All Days",
                    "width": 120,
                    "contains": False,
                },
            ],
            placeholder="Search schedule...",
        )
        self.teachers_filter = TableFilterController(
            self.teachers_table,
            searchable_columns=[0, 1],
            placeholder="Search teachers...",
        )
        self.students_filter = TableFilterController(
            self.students_table,
            searchable_columns=[0, 1],
            placeholder="Search students...",
        )
        self.tabs.addTab(
            self._create_table_page(self.schedule_filter, self.schedule_table),
            "Schedule",
        )
        self.tabs.addTab(
            self._create_table_page(self.teachers_filter, self.teachers_table),
            "Teachers",
        )
        self.tabs.addTab(
            self._create_table_page(self.students_filter, self.students_table),
            "Students",
        )
        layout.addWidget(self.tabs)

        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.refresh_data)
        layout.addWidget(refresh_button)
        self.refresh_data()

    # მხოლოდ წასაკითხ ცხრილს მითითებული სათაურებით ქმნის
    def _create_table(self, headers):
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setWordWrap(True)
        table.verticalHeader().setVisible(False)
        for column in range(len(headers)):
            table.horizontalHeader().setSectionResizeMode(column, QHeaderView.Stretch)
        return table

    # tab-ის შიგნით ფილტრის ზოლსა და ცხრილს აწყობს
    def _create_table_page(self, filter_controller, table):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addLayout(filter_controller.layout)
        layout.addWidget(table)
        return page

    # საჯარო განრიგსა და სახელების სიებს ერთად ანახლებს
    def refresh_data(self):
        conn = self.db.connect()
        try:
            schedule_rows = conn.execute(
                """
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
                """
            ).fetchall()
            teacher_rows = conn.execute(
                "SELECT id, full_name FROM teachers ORDER BY id ASC"
            ).fetchall()
            student_rows = conn.execute(
                """
                SELECT user_id, full_name
                FROM student_profiles
                ORDER BY user_id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load the viewer portal: {error}",
            )
            return
        finally:
            conn.close()

        visible_schedule_rows = [
            (
                row[0],
                format_lecture_time(row[1], row[2]),
                row[3],
                row[4],
                row[5],
                row[6],
                row[7],
            )
            for row in schedule_rows
        ]
        self._fill_table(self.schedule_table, visible_schedule_rows)
        self._fill_table(self.teachers_table, teacher_rows)
        self._fill_table(self.students_table, student_rows)
        self.schedule_filter.refresh()
        self.teachers_filter.refresh()
        self.students_filter.refresh()

    # მიღებულ მონაცემებს შესაბამის ცხრილში აჩვენებს
    def _fill_table(self, table, rows):
        table.setRowCount(0)
        for row_index, row in enumerate(rows):
            table.insertRow(row_index)
            for column_index, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                if column_index == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                table.setItem(row_index, column_index, item)
            table.resizeRowToContents(row_index)
