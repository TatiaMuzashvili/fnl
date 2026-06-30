import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.database_manager import DatabaseManager
from security.passwords import password_policy_error
from services.student_generation import seed_students
from ui.table_filter_helper import TableFilterController


# სტუდენტების ნახვისა და Faker-ით შექმნის ფანჯარა
class StudentsWindow(QWidget):
    # ქმნის გენერაციის ფორმასა და სტუდენტების ცხრილს
    def __init__(self, parent_dashboard=None, db_manager=None):
        super().__init__()
        self.parent_dashboard = parent_dashboard
        self.db = db_manager or DatabaseManager()

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(16)

        title = QLabel("Students Management")
        title.setProperty("role", "section-title")
        subtitle = QLabel(
            "Generate realistic student accounts and manage subject-group enrollments."
        )
        subtitle.setProperty("role", "muted")
        self.main_layout.addWidget(title)
        self.main_layout.addWidget(subtitle)

        # Faker გენერაციის პარამეტრები
        form_layout = QHBoxLayout()
        self.count_input = QSpinBox()
        self.count_input.setRange(1, 500)
        self.count_input.setValue(30)
        self.count_input.setPrefix("Students: ")

        self.min_subjects_input = QSpinBox()
        self.min_subjects_input.setRange(0, 20)
        self.min_subjects_input.setValue(1)
        self.min_subjects_input.setPrefix("Min subjects: ")

        self.max_subjects_input = QSpinBox()
        self.max_subjects_input.setRange(0, 20)
        self.max_subjects_input.setValue(4)
        self.max_subjects_input.setPrefix("Max subjects: ")

        self.password_input = QLineEdit("student123")
        self.password_input.setPlaceholderText("Generated account password")
        self.password_input.setMinimumWidth(170)

        self.generate_button = QPushButton("Generate Students")
        self.generate_button.setProperty("role", "success")
        self.generate_button.clicked.connect(self.generate_students)

        form_layout.addWidget(self.count_input)
        form_layout.addWidget(self.min_subjects_input)
        form_layout.addWidget(self.max_subjects_input)
        form_layout.addWidget(self.password_input)
        form_layout.addWidget(self.generate_button)
        self.main_layout.addLayout(form_layout)

        # არჩეულ სტუდენტს კონკრეტულ საგნის ჯგუფზე აკავშირებს
        enrollment_layout = QHBoxLayout()
        self.subject_group_combo = QComboBox()
        self.subject_group_combo.setMinimumWidth(360)
        self.assign_subject_button = QPushButton("Enroll in Subject Group")
        self.assign_subject_button.setProperty("role", "primary")
        self.assign_subject_button.clicked.connect(self.assign_subject_group)
        self.remove_subject_button = QPushButton("Remove Enrollment")
        self.remove_subject_button.setProperty("role", "danger")
        self.remove_subject_button.clicked.connect(self.remove_subject_group)
        enrollment_layout.addWidget(QLabel("Selected Student:"))
        enrollment_layout.addWidget(self.subject_group_combo)
        enrollment_layout.addWidget(self.assign_subject_button)
        enrollment_layout.addWidget(self.remove_subject_button)
        enrollment_layout.addStretch()
        self.main_layout.addLayout(enrollment_layout)

        # სტუდენტის საგნები და ჯგუფები ჩარიცხვებიდან გამოითვლება
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Username", "Student", "Email", "Phone", "Subjects", "Groups"]
        )
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setMinimumSectionSize(52)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        for column in range(2, 7):
            header.setSectionResizeMode(column, QHeaderView.Stretch)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6],
            filters=[
                {
                    "label": "Subject:",
                    "column": 5,
                    "all_label": "All Subjects",
                    "split_values": True,
                },
                {
                    "label": "Group:",
                    "column": 6,
                    "all_label": "All Groups",
                    "split_values": True,
                    "width": 120,
                },
            ],
            placeholder="Search students by name, username, email...",
        )
        self.main_layout.addLayout(self.table_filter.layout)
        self.main_layout.addWidget(self.table)

        action_layout = QHBoxLayout()
        self.summary_label = QLabel("")
        self.summary_label.setProperty("role", "muted")
        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.load_students)
        action_layout.addWidget(self.summary_label)
        action_layout.addStretch()
        action_layout.addWidget(refresh_button)
        self.main_layout.addLayout(action_layout)

        self.refresh_data()

    # საგნის ჯგუფების არჩევის სიასა და სტუდენტების ცხრილს ერთად ანახლებს
    def refresh_data(self):
        self.load_subject_groups()
        self.load_students()

    # საგნის ჯგუფებს მასწავლებლის სახელთან და შევსების მაჩვენებელთან ერთად ტვირთავს
    def load_subject_groups(self):
        selected_group = self.subject_group_combo.currentData()
        self.subject_group_combo.clear()
        self.subject_group_combo.addItem("Select Subject Group", None)
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT subject_groups.id,
                       subjects.name,
                       subject_groups.group_code,
                       COALESCE(teachers.full_name, 'Unassigned'),
                       subject_groups.max_students,
                       COUNT(student_subject_group_enrollments.user_id)
                FROM subject_groups
                JOIN subjects ON subjects.id = subject_groups.subject_id
                LEFT JOIN teachers ON teachers.id = subject_groups.teacher_id
                LEFT JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.subject_group_id = subject_groups.id
                WHERE subject_groups.is_active = 1
                GROUP BY subject_groups.id,
                         subjects.name,
                         subject_groups.group_code,
                         teachers.full_name,
                         subject_groups.max_students
                ORDER BY subject_groups.id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load subject groups: {error}",
            )
            return
        finally:
            conn.close()

        for group_id, subject_name, group_code, teacher_name, maximum, enrolled in rows:
            self.subject_group_combo.addItem(
                f"{subject_name} / {group_code} — {teacher_name} ({enrolled}/{maximum})",
                group_id,
            )
        if selected_group is not None:
            self.subject_group_combo.setCurrentIndex(
                self.subject_group_combo.findData(selected_group)
            )

    # ცხრილიდან არჩეული სტუდენტის user ID-ს აბრუნებს
    def selected_student_id(self):
        selected_row = self.table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(
                self,
                "Selection Required",
                "Select a student from the table first.",
            )
            return None
        return int(self.table.item(selected_row, 0).text())

    # არჩეულ სტუდენტს არჩეულ საგნის ჯგუფში არეგისტრირებს
    def assign_subject_group(self):
        user_id = self.selected_student_id()
        subject_group_id = self.subject_group_combo.currentData()
        if user_id is None:
            return
        if subject_group_id is None:
            QMessageBox.warning(self, "Selection Required", "Select a subject group first.")
            return

        conn = self.db.connect()
        try:
            conn.execute(
                """
                INSERT INTO student_subject_group_enrollments (
                    user_id, subject_group_id
                )
                VALUES (?, ?)
                """,
                (user_id, subject_group_id),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Enrollment Rejected",
                str(error),
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not enroll student: {error}",
            )
            return
        finally:
            conn.close()

        self.refresh_data()

    # არჩეულ სტუდენტს არჩეული საგნის ჯგუფიდან ხსნის
    def remove_subject_group(self):
        user_id = self.selected_student_id()
        subject_group_id = self.subject_group_combo.currentData()
        if user_id is None:
            return
        if subject_group_id is None:
            QMessageBox.warning(self, "Selection Required", "Select a subject group first.")
            return

        conn = self.db.connect()
        try:
            cursor = conn.execute(
                """
                DELETE FROM student_subject_group_enrollments
                WHERE user_id = ? AND subject_group_id = ?
                """,
                (user_id, subject_group_id),
            )
            conn.commit()
            if cursor.rowcount == 0:
                QMessageBox.warning(
                    self,
                    "Not Assigned",
                    "The selected student is not enrolled in this subject group.",
                )
                return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not remove enrollment: {error}",
            )
            return
        finally:
            conn.close()

        self.refresh_data()

    # პროფილებს, საგნებსა და მათ კონკრეტულ ჯგუფებს ტვირთავს
    def load_students(self):
        self.table.setRowCount(0)
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT student_profiles.user_id,
                       users.username,
                       student_profiles.full_name,
                       student_profiles.email,
                       student_profiles.phone,
                       COALESCE(GROUP_CONCAT(DISTINCT subjects.name), ''),
                       COALESCE(GROUP_CONCAT(DISTINCT subject_groups.group_code), '')
                FROM student_profiles
                JOIN users ON users.id = student_profiles.user_id
                LEFT JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.user_id = student_profiles.user_id
                LEFT JOIN subject_groups
                  ON subject_groups.id = student_subject_group_enrollments.subject_group_id
                LEFT JOIN subjects
                  ON subjects.id = subject_groups.subject_id
                GROUP BY student_profiles.user_id,
                         users.username,
                         student_profiles.full_name,
                         student_profiles.email,
                         student_profiles.phone
                ORDER BY student_profiles.user_id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load students: {error}",
            )
            return
        finally:
            conn.close()

        for row_index, row in enumerate(rows):
            self.table.insertRow(row_index)
            for column_index, value in enumerate(row):
                item = QTableWidgetItem(str(value or "-"))
                if column_index == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)
            self.table.resizeRowToContents(row_index)

        self.summary_label.setText(f"Total students: {len(rows)}")
        self.table_filter.refresh()

    # არჩეული პარამეტრებით ქმნის სტუდენტებს და ანახლებს ცხრილს
    def generate_students(self):
        minimum_subjects = self.min_subjects_input.value()
        maximum_subjects = self.max_subjects_input.value()
        password = self.password_input.text().strip()
        if minimum_subjects > maximum_subjects:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Minimum subjects cannot be greater than maximum subjects.",
            )
            return
        if not password:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Generated account password is required.",
            )
            return
        password_error = password_policy_error(password)
        if password_error:
            QMessageBox.warning(self, "Validation Error", password_error)
            return

        student_count = self.count_input.value()
        reply = QMessageBox.question(
            self,
            "Generate Students",
            f"Generate {student_count} student account(s)?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            students = seed_students(
                self.db,
                count=student_count,
                locale="ka_GE",
                password=password,
                min_subjects=minimum_subjects,
                max_subjects=maximum_subjects,
            )
        except (sqlite3.Error, ValueError, RuntimeError) as error:
            QMessageBox.critical(
                self,
                "Generation Error",
                f"Could not generate students: {error}",
            )
            return

        self.load_students()
        if self.parent_dashboard:
            self.parent_dashboard.update_dashboard_stats()

        enrolled_count = sum(student["subject_group_count"] for student in students)
        QMessageBox.information(
            self,
            "Students Generated",
            f"Created {len(students)} student account(s) with "
            f"{enrolled_count} subject-group enrollment(s).",
        )
