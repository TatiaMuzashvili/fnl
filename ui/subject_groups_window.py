# მოდულების იმპორტი საგნის ჯგუფების მართვის ფანჯრისთვის
import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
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
from services.teacher_assignment_service import TeacherAssignmentService
from ui.table_filter_helper import TableFilterController


# საგნის, ჯგუფის კოდის, მასწავლებლისა და ტევადობის კავშირს მართავს
class SubjectGroupsWindow(QWidget):
    # კონსტრუქტორი ქმნის ფორმას, ცხრილსა და მოქმედების ღილაკებს
    def __init__(self, db_manager=None, parent_dashboard=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()
        self.parent_dashboard = parent_dashboard

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Subject Groups Management")
        title.setProperty("role", "section-title")
        layout.addWidget(title)

        form = QHBoxLayout()
        self.subject_combo = QComboBox()
        self.group_code_input = QLineEdit()
        self.group_code_input.setPlaceholderText("Group code, e.g. 1.1")
        self.teacher_combo = QComboBox()
        self.max_students_input = QSpinBox()
        self.max_students_input.setRange(1, 1000)
        self.max_students_input.setValue(30)
        self.active_checkbox = QCheckBox("Active")
        self.active_checkbox.setChecked(True)
        form.addWidget(QLabel("Subject:"))
        form.addWidget(self.subject_combo, 2)
        form.addWidget(QLabel("Group:"))
        form.addWidget(self.group_code_input)
        form.addWidget(QLabel("Teacher:"))
        form.addWidget(self.teacher_combo, 2)
        form.addWidget(QLabel("Max students:"))
        form.addWidget(self.max_students_input)
        form.addWidget(self.active_checkbox)
        layout.addLayout(form)

        actions = QHBoxLayout()
        add_button = QPushButton("+ Add Subject Group")
        add_button.setProperty("role", "success")
        edit_button = QPushButton("Edit Selected")
        delete_button = QPushButton("Delete Selected")
        delete_button.setProperty("role", "danger")
        select_all_button = QPushButton("Select All")
        activate_selected_button = QPushButton("Activate Selected")
        activate_selected_button.setProperty("role", "success")
        deactivate_selected_button = QPushButton("Deactivate Selected")
        deactivate_selected_button.setProperty("role", "danger")
        auto_assign_button = QPushButton("Auto Assign Teachers")
        auto_assign_button.setProperty("role", "primary")
        add_button.clicked.connect(self.add_subject_group)
        edit_button.clicked.connect(self.edit_subject_group)
        delete_button.clicked.connect(self.delete_subject_group)
        select_all_button.clicked.connect(self.select_all_groups)
        activate_selected_button.clicked.connect(self.activate_selected_groups)
        deactivate_selected_button.clicked.connect(self.deactivate_selected_groups)
        auto_assign_button.clicked.connect(self.auto_assign_teachers)
        actions.addWidget(add_button)
        actions.addWidget(edit_button)
        actions.addWidget(delete_button)
        actions.addWidget(select_all_button)
        actions.addWidget(activate_selected_button)
        actions.addWidget(deactivate_selected_button)
        actions.addWidget(auto_assign_button)
        actions.addStretch()
        layout.addLayout(actions)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(
            [
                "ID",
                "Subject",
                "Group Code",
                "Teacher",
                "Active",
                "Max Students",
                "Enrolled",
                "Weekly Hours",
            ]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._load_selected_group)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6, 7],
            filters=[
                {
                    "label": "Subject:",
                    "column": 1,
                    "all_label": "All Subjects",
                    "contains": False,
                },
                {
                    "label": "Teacher:",
                    "column": 3,
                    "all_label": "All Teachers",
                    "contains": False,
                },
                {
                    "label": "Active:",
                    "column": 4,
                    "all_label": "All Statuses",
                    "width": 120,
                    "contains": False,
                },
            ],
            placeholder="Search groups by subject, group code, teacher...",
        )
        layout.addLayout(self.table_filter.layout)
        layout.addWidget(self.table)

        self.refresh_data()

    # არჩევის სიებსა და საგნის ჯგუფების ცხრილს თავიდან ტვირთავს
    def refresh_data(self):
        selected_subject = self.subject_combo.currentData()
        selected_teacher = self.teacher_combo.currentData()
        conn = self.db.connect()
        try:
            subjects = conn.execute(
                "SELECT id, name FROM subjects ORDER BY id ASC"
            ).fetchall()
            teachers = conn.execute(
                "SELECT id, full_name FROM teachers ORDER BY id ASC"
            ).fetchall()
            rows = conn.execute(
                """
                SELECT subject_groups.id,
                       subjects.name,
                       subject_groups.group_code,
                       COALESCE(teachers.full_name, 'Unassigned'),
                       subject_groups.is_active,
                       subject_groups.max_students,
                       COUNT(student_subject_group_enrollments.user_id),
                       subjects.hours_per_week
                FROM subject_groups
                JOIN subjects ON subjects.id = subject_groups.subject_id
                LEFT JOIN teachers ON teachers.id = subject_groups.teacher_id
                LEFT JOIN student_subject_group_enrollments
                  ON student_subject_group_enrollments.subject_group_id = subject_groups.id
                GROUP BY subject_groups.id,
                         subjects.name,
                         subject_groups.group_code,
                         teachers.full_name,
                         subject_groups.is_active,
                         subject_groups.max_students,
                         subjects.hours_per_week
                ORDER BY subject_groups.id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self, "Database Error", f"Could not load subject groups: {error}"
            )
            return
        finally:
            conn.close()

        self.subject_combo.clear()
        self.subject_combo.addItem("Select Subject", None)
        for subject_id, subject_name in subjects:
            self.subject_combo.addItem(subject_name, subject_id)
        self.teacher_combo.clear()
        self.teacher_combo.addItem("Select Teacher", None)
        for teacher_id, teacher_name in teachers:
            self.teacher_combo.addItem(teacher_name, teacher_id)
        if selected_subject is not None:
            self.subject_combo.setCurrentIndex(self.subject_combo.findData(selected_subject))
        if selected_teacher is not None:
            self.teacher_combo.setCurrentIndex(self.teacher_combo.findData(selected_teacher))

        self.table.setRowCount(0)
        for row_index, row in enumerate(rows):
            visible_row = row[:4] + ("Yes" if row[4] else "No",) + row[5:]
            self.table.insertRow(row_index)
            for column_index, value in enumerate(visible_row):
                item = QTableWidgetItem(str(value))
                if column_index in (0, 4, 5, 6, 7):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)
        self.table_filter.refresh()

    # ახალი საგნის ჯგუფს ქმნის
    def add_subject_group(self):
        values = self._form_values()
        if values is None:
            return
        conn = self.db.connect()
        try:
            conn.execute(
                """
                INSERT INTO subject_groups (
                    subject_id, group_code, teacher_id, max_students, is_active
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                values,
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Could Not Add Group",
                f"This subject and group code must be unique: {error}",
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not add subject group: {error}"
            )
            return
        finally:
            conn.close()

        self._clear_form()
        self._refresh_related_pages()

    # არჩეული საგნის ჯგუფის მონაცემებს ანახლებს
    def edit_subject_group(self):
        if len(self._selected_ids()) > 1:
            QMessageBox.warning(
                self,
                "Single Selection Required",
                "Select only one subject group when editing.",
            )
            return
        subject_group_id = self._selected_id()
        values = self._form_values()
        if subject_group_id is None or values is None:
            if subject_group_id is None:
                QMessageBox.warning(self, "Selection Required", "Select a subject group to edit.")
            return

        conn = self.db.connect()
        try:
            current_group = conn.execute(
                "SELECT subject_id, is_active FROM subject_groups WHERE id = ?",
                (subject_group_id,),
            ).fetchone()
            if current_group is None:
                QMessageBox.warning(
                    self,
                    "Group Not Found",
                    "The selected subject group no longer exists.",
                )
                return
            current_subject_id = current_group[0]
            current_is_active = bool(current_group[1])
            scheduled_count = conn.execute(
                "SELECT COUNT(*) FROM timetable WHERE subject_group_id = ?",
                (subject_group_id,),
            ).fetchone()[0]
            enrolled_count = conn.execute(
                """
                SELECT COUNT(*)
                FROM student_subject_group_enrollments
                WHERE subject_group_id = ?
                """,
                (subject_group_id,),
            ).fetchone()[0]
            if enrolled_count and current_subject_id != values[0]:
                QMessageBox.warning(
                    self,
                    "Subject Cannot Be Changed",
                    "Remove all student enrollments from this group before "
                    "changing its subject.",
                )
                return
            if enrolled_count and current_is_active and not values[4]:
                QMessageBox.warning(
                    self,
                    "Group Cannot Be Deactivated",
                    "Remove all student enrollments from this group before "
                    "deactivating it.",
                )
                return
            if scheduled_count:
                QMessageBox.warning(
                    self,
                    "Group Is Scheduled",
                    "Remove this subject group's timetable entries before editing it.",
                )
                return
            if enrolled_count > values[3]:
                QMessageBox.warning(
                    self,
                    "Invalid Capacity",
                    f"The group already has {enrolled_count} enrolled student(s).",
                )
                return

            conn.execute(
                """
                UPDATE subject_groups
                SET subject_id = ?,
                    group_code = ?,
                    teacher_id = ?,
                    max_students = ?,
                    is_active = ?
                WHERE id = ?
                """,
                (*values, subject_group_id),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(self, "Could Not Update Group", str(error))
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not update subject group: {error}"
            )
            return
        finally:
            conn.close()

        self._clear_form()
        self._refresh_related_pages()

    # არჩეულ საგნის ჯგუფს შლის, თუ მას განრიგი ან სტუდენტები აღარ უკავშირდება
    def delete_subject_group(self):
        if len(self._selected_ids()) > 1:
            QMessageBox.warning(
                self,
                "Single Selection Required",
                "Select only one subject group when deleting.",
            )
            return
        subject_group_id = self._selected_id()
        if subject_group_id is None:
            QMessageBox.warning(self, "Selection Required", "Select a subject group to delete.")
            return
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            "Delete the selected subject group?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        conn = self.db.connect()
        try:
            conn.execute("DELETE FROM subject_groups WHERE id = ?", (subject_group_id,))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Group In Use",
                "Remove its timetable entries and student enrollments before deleting it.",
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not delete subject group: {error}"
            )
            return
        finally:
            conn.close()

        self._clear_form()
        self._refresh_related_pages()

    # ცხრილში ყველა საგნის ჯგუფს ირჩევს
    def select_all_groups(self):
        self.table.selectAll()

    # არჩეულ საგნის ჯგუფებს ერთიანად ააქტიურებს
    def activate_selected_groups(self):
        subject_group_ids = self._selected_ids()
        if not subject_group_ids:
            QMessageBox.warning(
                self,
                "Selection Required",
                "Select one or more subject groups to activate.",
            )
            return

        reply = QMessageBox.question(
            self,
            "Activate Groups",
            f"Activate {len(subject_group_ids)} selected subject group(s)?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        activated_count = 0
        already_active_count = 0
        conn = self.db.connect()
        try:
            conn.execute("BEGIN")
            for subject_group_id in subject_group_ids:
                row = conn.execute(
                    "SELECT is_active FROM subject_groups WHERE id = ?",
                    (subject_group_id,),
                ).fetchone()
                if row is None:
                    continue
                if row[0]:
                    already_active_count += 1
                    continue

                cursor = conn.execute(
                    """
                    UPDATE subject_groups
                    SET is_active = 1
                    WHERE id = ?
                    """,
                    (subject_group_id,),
                )
                activated_count += cursor.rowcount

            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Could Not Activate Groups",
                str(error),
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not activate subject groups: {error}",
            )
            return
        finally:
            conn.close()

        self._clear_form()
        self._refresh_related_pages()
        QMessageBox.information(
            self,
            "Groups Activated",
            f"Activated groups: {activated_count}\n"
            f"Already active: {already_active_count}",
        )

    # არჩეულ საგნის ჯგუფებს ერთიანად თიშავს
    def deactivate_selected_groups(self):
        subject_group_ids = self._selected_ids()
        if not subject_group_ids:
            QMessageBox.warning(
                self,
                "Selection Required",
                "Select one or more subject groups to deactivate.",
            )
            return

        reply = QMessageBox.question(
            self,
            "Deactivate Groups",
            f"Deactivate {len(subject_group_ids)} selected subject group(s)?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        deactivated_count = 0
        already_inactive_count = 0
        conn = self.db.connect()
        try:
            conn.execute("BEGIN")
            for subject_group_id in subject_group_ids:
                row = conn.execute(
                    "SELECT is_active FROM subject_groups WHERE id = ?",
                    (subject_group_id,),
                ).fetchone()
                if row is None:
                    continue
                if not row[0]:
                    already_inactive_count += 1
                    continue

                cursor = conn.execute(
                    """
                    UPDATE subject_groups
                    SET is_active = 0
                    WHERE id = ?
                    """,
                    (subject_group_id,),
                )
                deactivated_count += cursor.rowcount

            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Could Not Deactivate Groups",
                str(error),
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not deactivate subject groups: {error}",
            )
            return
        finally:
            conn.close()

        self._clear_form()
        self._refresh_related_pages()
        QMessageBox.information(
            self,
            "Groups Deactivated",
            f"Deactivated groups: {deactivated_count}\n"
            f"Already inactive: {already_inactive_count}",
        )

    # საგნის ჯგუფების კლასტერებს თავისუფალ მასწავლებლებს ავტომატურად უნაწილებს
    def auto_assign_teachers(self):
        reply = QMessageBox.question(
            self,
            "Auto Assign Teachers",
            "Assign one free teacher to each subject group cluster?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        try:
            result = TeacherAssignmentService(
                self.db
            ).auto_assign_subject_group_teachers()
        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self,
                "Auto Assignment Failed",
                str(error),
            )
            return

        self._clear_form()
        self._refresh_related_pages()
        QMessageBox.information(
            self,
            "Teachers Assigned",
            "Automatic assignment finished.\n"
            f"New clusters assigned: {result['assigned_clusters']}\n"
            f"Total clusters checked: {result['total_clusters']}\n"
            f"Groups updated: {result['updated_groups']}",
        )

    # ფორმის მონაცემებს ამოწმებს და ბაზისთვის საჭირო რიგითობით აბრუნებს
    def _form_values(self):
        subject_id = self.subject_combo.currentData()
        group_code = self.group_code_input.text().strip()
        teacher_id = self.teacher_combo.currentData()
        if subject_id is None or not group_code:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Subject and group code are required.",
            )
            return None
        return (
            subject_id,
            group_code,
            teacher_id,
            self.max_students_input.value(),
            1 if self.active_checkbox.isChecked() else 0,
        )

    # არჩეული ცხრილის ჩანაწერს ფორმაში აჩვენებს
    def _load_selected_group(self):
        if len(self._selected_ids()) != 1:
            return
        subject_group_id = self._selected_id()
        if subject_group_id is None:
            return
        conn = self.db.connect()
        try:
            row = conn.execute(
                """
                SELECT subject_id, group_code, teacher_id, max_students, is_active
                FROM subject_groups
                WHERE id = ?
                """,
                (subject_group_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return
        self.subject_combo.setCurrentIndex(self.subject_combo.findData(row[0]))
        self.group_code_input.setText(row[1])
        self.teacher_combo.setCurrentIndex(self.teacher_combo.findData(row[2]))
        self.max_students_input.setValue(row[3])
        self.active_checkbox.setChecked(bool(row[4]))

    # ცხრილში არჩეული ყველა საგნის ჯგუფის ID-ს აბრუნებს
    def _selected_ids(self):
        selected_rows = self.table.selectionModel().selectedRows()
        row_numbers = sorted({index.row() for index in selected_rows})
        subject_group_ids = []
        for row in row_numbers:
            item = self.table.item(row, 0)
            if item is not None:
                subject_group_ids.append(int(item.text()))
        return subject_group_ids

    # არჩეული საგნის ჯგუფის ID-ს აბრუნებს
    def _selected_id(self):
        row = self.table.currentRow()
        if row < 0 or self.table.item(row, 0) is None:
            return None
        return int(self.table.item(row, 0).text())

    # ფორმას ასუფთავებს
    def _clear_form(self):
        self.subject_combo.setCurrentIndex(0)
        self.group_code_input.clear()
        self.teacher_combo.setCurrentIndex(0)
        self.max_students_input.setValue(30)
        self.active_checkbox.setChecked(True)
        self.table.clearSelection()

    # დაკავშირებულ გვერდებსა და Dashboard-ის მონაცემებს ანახლებს
    def _refresh_related_pages(self):
        self.refresh_data()
        if self.parent_dashboard is None:
            return
        if self.parent_dashboard.students_page is not None:
            self.parent_dashboard.students_page.refresh_data()
        if self.parent_dashboard.timetable_page is not None:
            self.parent_dashboard.timetable_page.refresh_data()
        self.parent_dashboard.update_dashboard_stats()
