import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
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
from services.schedule_generator import DAYS, LECTURE_BLOCKS, format_lecture_time
from ui.table_filter_helper import TableFilterController


# მასწავლებლების ხელმისაწვდომობის მართვის ფანჯარა
class TeacherAvailabilityWindow(QWidget):
    # ქმნის არჩევის ფორმას, შენახული პერიოდების ცხრილსა და მოქმედებებს
    def __init__(self, db_manager=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(16)

        title = QLabel("Teacher Availability")
        title.setProperty("role", "section-title")
        subtitle = QLabel("Save lecture blocks when a teacher is unavailable.")
        subtitle.setProperty("role", "muted")
        self.main_layout.addWidget(title)
        self.main_layout.addWidget(subtitle)

        # არჩევის ფორმა
        form_layout = QHBoxLayout()
        self.teacher_combo = QComboBox()
        self.day_combo = QComboBox()
        self.day_combo.addItems(DAYS)
        self.block_combo = QComboBox()
        for start_time, end_time in LECTURE_BLOCKS:
            block_text = format_lecture_time(start_time, end_time).replace("\n", " / ")
            self.block_combo.addItem(block_text, (start_time, end_time))

        self.add_button = QPushButton("+ Add")
        self.add_button.setProperty("role", "success")
        self.add_button.clicked.connect(self.add_availability)

        form_layout.addWidget(self.teacher_combo)
        form_layout.addWidget(self.day_combo)
        form_layout.addWidget(self.block_combo)
        form_layout.addWidget(self.add_button)
        self.main_layout.addLayout(form_layout)

        # შენახული ხელმისაწვდომობის ცხრილი
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Teacher", "Day", "Unavailable Lecture Block"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3],
            filters=[
                {
                    "label": "Teacher:",
                    "column": 1,
                    "all_label": "All Teachers",
                    "contains": False,
                },
                {
                    "label": "Day:",
                    "column": 2,
                    "all_label": "All Days",
                    "values": DAYS,
                    "width": 120,
                    "contains": False,
                },
            ],
            placeholder="Search availability by teacher, day, time...",
        )
        self.main_layout.addLayout(self.table_filter.layout)
        self.main_layout.addWidget(self.table)

        action_layout = QHBoxLayout()
        self.delete_button = QPushButton("Delete Selected")
        self.delete_button.setProperty("role", "danger")
        self.delete_button.clicked.connect(self.delete_availability)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setProperty("role", "primary")
        self.refresh_button.clicked.connect(self.refresh_data)
        action_layout.addWidget(self.delete_button)
        action_layout.addWidget(self.refresh_button)
        action_layout.addStretch()
        self.main_layout.addLayout(action_layout)

        self.refresh_data()

    # მასწავლებლებს აიდის ზრდადობით ტვირთავს
    def load_teachers(self):
        selected_teacher = self.teacher_combo.currentData()
        self.teacher_combo.clear()
        self.teacher_combo.addItem("Select Teacher", None)
        conn = self.db.connect()
        try:
            rows = conn.execute(
                "SELECT id, full_name FROM teachers ORDER BY id ASC"
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load teachers: {error}",
            )
            return
        finally:
            conn.close()

        for teacher_id, teacher_name in rows:
            self.teacher_combo.addItem(teacher_name, teacher_id)
        if selected_teacher is not None:
            self.teacher_combo.setCurrentIndex(
                self.teacher_combo.findData(selected_teacher)
            )

    # ბაზიდან შენახულ ხელმისაწვდომობას ტვირთავს
    def load_availability(self):
        self.table.setRowCount(0)
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT teacher_availability.id,
                       teachers.full_name,
                       teacher_availability.day,
                       teacher_availability.start_time,
                       teacher_availability.end_time
                FROM teacher_availability
                JOIN teachers
                  ON teachers.id = teacher_availability.teacher_id
                ORDER BY teacher_availability.id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load teacher availability: {error}",
            )
            return
        finally:
            conn.close()

        for row_index, row in enumerate(rows):
            availability_id, teacher_name, day, start_time, end_time = row
            values = (
                availability_id,
                teacher_name,
                day,
                format_lecture_time(start_time, end_time).replace("\n", " / "),
            )
            self.table.insertRow(row_index)
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column_index in (0, 2):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)
        self.table_filter.refresh()

    # არჩევის სიებსა და ცხრილს ერთად ანახლებს
    def refresh_data(self):
        self.load_teachers()
        self.load_availability()

    # არჩეულ ხელმისაწვდომობის პერიოდს ინახავს
    def add_availability(self):
        teacher_id = self.teacher_combo.currentData()
        block = self.block_combo.currentData()
        if teacher_id is None or block is None:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Teacher and lecture block are required.",
            )
            return

        start_time, end_time = block
        conn = self.db.connect()
        try:
            conn.execute(
                """
                INSERT INTO teacher_availability (
                    teacher_id,
                    day,
                    start_time,
                    end_time
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    teacher_id,
                    self.day_combo.currentText(),
                    start_time,
                    end_time,
                ),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            error_text = str(error)
            if "UNIQUE constraint failed" in error_text:
                error_text = "This teacher is already unavailable during the selected period."
            QMessageBox.warning(
                self,
                "Availability Rejected",
                error_text,
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not save teacher availability: {error}",
            )
            return
        finally:
            conn.close()

        self.load_availability()

    # ცხრილიდან არჩეულ ხელმისაწვდომობის ჩანაწერს შლის
    def delete_availability(self):
        selected_row = self.table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Selection Required", "Select a row first.")
            return

        availability_id = int(self.table.item(selected_row, 0).text())
        if QMessageBox.question(
            self,
            "Confirm Delete",
            "Delete the selected availability period?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        conn = self.db.connect()
        try:
            conn.execute(
                "DELETE FROM teacher_availability WHERE id = ?",
                (availability_id,),
            )
            conn.commit()
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not delete teacher availability: {error}",
            )
            return
        finally:
            conn.close()

        self.load_availability()
