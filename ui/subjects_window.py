# მოდულების იმპორტი საგნების მართვის ფანჯრისთვის
import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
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
from models.room import LECTURE_ROOM_TYPES
from services.score_anomaly_service import ScoreAnomalyService
from ui.table_filter_helper import TableFilterController


# საგნების დამოუკიდებელი მონაცემების მართვის ფანჯარა
class SubjectsWindow(QWidget):
    # ახალი საგნისთვის საწყისი შეფასების გეგმა
    DEFAULT_SCORE_COMPONENTS = (
        ("Task 1", 1, 8.0),
        ("Task 2", 2, 8.0),
        ("Task 3", 3, 8.0),
        ("Task 4", 4, 8.0),
        ("Task 5", 5, 8.0),
        ("Midterm", 6, 30.0),
        ("Final", 7, 30.0),
    )

    # კონსტრუქტორი ქმნის ფორმას, ცხრილსა და მოქმედების ღილაკებს
    def __init__(self, db_manager=None, parent_dashboard=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()
        self.parent_dashboard = parent_dashboard
        self.anomaly_service = ScoreAnomalyService(self.db)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Subjects Management")
        title.setProperty("role", "section-title")
        layout.addWidget(title)

        form = QHBoxLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Subject name")
        self.hours_input = QSpinBox()
        self.hours_input.setRange(2, 40)
        self.hours_input.setSingleStep(2)
        self.hours_input.setValue(2)
        self.room_type_combo = QComboBox()
        self.room_type_combo.addItems(LECTURE_ROOM_TYPES)
        form.addWidget(QLabel("Subject:"))
        form.addWidget(self.name_input, 2)
        form.addWidget(QLabel("Hours/week:"))
        form.addWidget(self.hours_input)
        form.addWidget(QLabel("Required room:"))
        form.addWidget(self.room_type_combo, 1)
        layout.addLayout(form)

        actions = QHBoxLayout()
        add_button = QPushButton("+ Add Subject")
        add_button.setProperty("role", "success")
        edit_button = QPushButton("Edit Selected")
        delete_button = QPushButton("Delete Selected")
        delete_button.setProperty("role", "danger")
        add_button.clicked.connect(self.add_subject)
        edit_button.clicked.connect(self.edit_subject)
        delete_button.clicked.connect(self.delete_subject)
        actions.addWidget(add_button)
        actions.addWidget(edit_button)
        actions.addWidget(delete_button)
        actions.addStretch()
        layout.addLayout(actions)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Subject", "Hours per Week", "Required Room Type", "Score Plan"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._load_selected_subject)
        self.subject_table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4],
            filters=[
                {
                    "label": "Room:",
                    "column": 3,
                    "all_label": "All Room Types",
                    "contains": False,
                },
                {
                    "label": "Hours:",
                    "column": 2,
                    "all_label": "All Hours",
                    "width": 110,
                    "contains": False,
                },
            ],
            placeholder="Search subjects...",
        )
        layout.addLayout(self.subject_table_filter.layout)
        layout.addWidget(self.table)

        # არჩეული საგნის შეფასების კომპონენტების კონფიგურაცია
        component_title = QLabel("Subject Score Components")
        component_title.setProperty("role", "section-title")
        layout.addWidget(component_title)

        component_form = QHBoxLayout()
        self.component_subject_combo = QComboBox()
        self.component_subject_combo.setMinimumWidth(180)
        self.component_name_input = QLineEdit()
        self.component_name_input.setPlaceholderText("Task or exam name")
        self.component_order_input = QSpinBox()
        self.component_order_input.setRange(1, 999)
        self.component_order_input.setValue(1)
        self.component_max_input = QDoubleSpinBox()
        self.component_max_input.setRange(0.1, 100.0)
        self.component_max_input.setDecimals(1)
        self.component_max_input.setSingleStep(0.5)
        self.component_max_input.setValue(10.0)
        self.component_max_input.setSuffix(" points")
        component_form.addWidget(QLabel("Subject:"))
        component_form.addWidget(self.component_subject_combo)
        component_form.addWidget(QLabel("Component:"))
        component_form.addWidget(self.component_name_input, 2)
        component_form.addWidget(QLabel("Order:"))
        component_form.addWidget(self.component_order_input)
        component_form.addWidget(QLabel("Maximum:"))
        component_form.addWidget(self.component_max_input)
        layout.addLayout(component_form)

        component_actions = QHBoxLayout()
        add_component_button = QPushButton("+ Add Component")
        add_component_button.setProperty("role", "success")
        edit_component_button = QPushButton("Edit Component")
        delete_component_button = QPushButton("Delete Component")
        delete_component_button.setProperty("role", "danger")
        add_component_button.clicked.connect(self.add_score_component)
        edit_component_button.clicked.connect(self.edit_score_component)
        delete_component_button.clicked.connect(self.delete_score_component)
        self.component_summary_label = QLabel(
            "Grading plan incomplete: 0/100 configured."
        )
        self.component_summary_label.setProperty("role", "muted")
        component_actions.addWidget(add_component_button)
        component_actions.addWidget(edit_component_button)
        component_actions.addWidget(delete_component_button)
        component_actions.addStretch()
        component_actions.addWidget(self.component_summary_label)
        layout.addLayout(component_actions)

        self.components_table = QTableWidget()
        self.components_table.setColumnCount(4)
        self.components_table.setHorizontalHeaderLabels(
            ["ID", "Order", "Task or Exam", "Maximum Score"]
        )
        self.components_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.components_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.components_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.components_table.itemSelectionChanged.connect(
            self._load_selected_component
        )
        self.component_table_filter = TableFilterController(
            self.components_table,
            searchable_columns=[0, 1, 2, 3],
            placeholder="Search score components...",
        )
        layout.addLayout(self.component_table_filter.layout)
        layout.addWidget(self.components_table)

        self.component_subject_combo.currentIndexChanged.connect(
            self.load_score_components
        )

        self.refresh_data()

    # საგნების ცხრილს ID-ის ზრდადობით ტვირთავს
    def refresh_data(self):
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT subjects.id,
                       subjects.name,
                       subjects.hours_per_week,
                       subjects.required_room_type,
                       COALESCE(SUM(subject_score_components.max_score), 0)
                FROM subjects
                LEFT JOIN subject_score_components
                  ON subject_score_components.subject_id = subjects.id
                GROUP BY subjects.id,
                         subjects.name,
                         subjects.hours_per_week,
                         subjects.required_room_type
                ORDER BY subjects.id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Database Error", f"Could not load subjects: {error}")
            return
        finally:
            conn.close()

        self.table.setRowCount(0)
        for row_index, row in enumerate(rows):
            self.table.insertRow(row_index)
            visible_row = (*row[:4], f"{self._format_score(row[4])} / 100")
            for column_index, value in enumerate(visible_row):
                item = QTableWidgetItem(str(value))
                if column_index in (0, 2, 4):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)

        self._refresh_component_subjects(rows)
        self.subject_table_filter.refresh()
        self.load_score_components()

    # ახალ საგანს მასწავლებლისა და ჯგუფის გარეშე ქმნის
    def add_subject(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Subject name is required.")
            return

        conn = self.db.connect()
        try:
            existing_subject = conn.execute(
                """
                SELECT 1
                FROM subjects
                WHERE name = ? COLLATE NOCASE
                """,
                (name,),
            ).fetchone()
            if existing_subject is not None:
                QMessageBox.warning(
                    self,
                    "Duplicate Subject",
                    "A subject with this name already exists.",
                )
                return
            cursor = conn.execute(
                """
                INSERT INTO subjects (name, hours_per_week, required_room_type)
                VALUES (?, ?, ?)
                """,
                (name, self.hours_input.value(), self.room_type_combo.currentText()),
            )
            new_subject_id = cursor.lastrowid
            self._insert_default_score_components(conn, new_subject_id)
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(self, "Subject Rejected", str(error))
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(self, "Database Error", f"Could not add subject: {error}")
            return
        finally:
            conn.close()

        self._clear_form()
        self.refresh_data()
        self.component_subject_combo.setCurrentIndex(
            self.component_subject_combo.findData(new_subject_id)
        )

    # ახალ საგანს საწყის შეფასების კომპონენტებს ავტომატურად უმატებს
    def _insert_default_score_components(self, connection, subject_id):
        connection.executemany(
            """
            INSERT INTO subject_score_components (
                subject_id,
                component_order,
                name,
                max_score
            )
            VALUES (?, ?, ?, ?)
            """,
            [
                (subject_id, component_order, name, max_score)
                for name, component_order, max_score in self.DEFAULT_SCORE_COMPONENTS
            ],
        )

    # არჩეული საგნის ძირითად მონაცემებს ანახლებს
    def edit_subject(self):
        subject_id = self._selected_id()
        name = self.name_input.text().strip()
        if subject_id is None or not name:
            QMessageBox.warning(self, "Validation Error", "Select a subject and enter its name.")
            return

        conn = self.db.connect()
        try:
            scheduled_count = conn.execute(
                """
                SELECT COUNT(*)
                FROM timetable
                JOIN subject_groups
                  ON subject_groups.id = timetable.subject_group_id
                WHERE subject_groups.subject_id = ?
                """,
                (subject_id,),
            ).fetchone()[0]
            if scheduled_count:
                QMessageBox.warning(
                    self,
                    "Subject Is Scheduled",
                    "Remove this subject's timetable entries before editing it.",
                )
                return
            conn.execute(
                """
                UPDATE subjects
                SET name = ?, hours_per_week = ?, required_room_type = ?
                WHERE id = ?
                """,
                (
                    name,
                    self.hours_input.value(),
                    self.room_type_combo.currentText(),
                    subject_id,
                ),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(self, "Subject Rejected", str(error))
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(self, "Database Error", f"Could not update subject: {error}")
            return
        finally:
            conn.close()

        self._clear_form()
        self.refresh_data()

    # არჩეულ საგანს მხოლოდ მაშინ შლის, როცა მასზე საგნის ჯგუფი აღარ არის მიბმული
    def delete_subject(self):
        subject_id = self._selected_id()
        if subject_id is None:
            QMessageBox.warning(self, "Selection Required", "Select a subject to delete.")
            return
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            "Delete the selected subject?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        conn = self.db.connect()
        try:
            conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Subject In Use",
                "Delete this subject's groups and score components before deleting it.",
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(self, "Database Error", f"Could not delete subject: {error}")
            return
        finally:
            conn.close()

        self._clear_form()
        self.refresh_data()

    # ცხრილიდან არჩეულ საგანს ფორმაში აჩვენებს
    def _load_selected_subject(self):
        row = self.table.currentRow()
        if row < 0:
            return
        self.name_input.setText(self.table.item(row, 1).text())
        self.hours_input.setValue(int(self.table.item(row, 2).text()))
        room_type = self.table.item(row, 3).text()
        self.room_type_combo.setCurrentIndex(self.room_type_combo.findText(room_type))
        subject_id = int(self.table.item(row, 0).text())
        self.component_subject_combo.setCurrentIndex(
            self.component_subject_combo.findData(subject_id)
        )

    # საგნების არჩევის სიას მიმდინარე ცხრილის მონაცემებით ანახლებს
    def _refresh_component_subjects(self, subject_rows):
        selected_subject_id = self.component_subject_combo.currentData()
        self.component_subject_combo.blockSignals(True)
        self.component_subject_combo.clear()
        self.component_subject_combo.addItem("Select Subject", None)
        for row in subject_rows:
            self.component_subject_combo.addItem(row[1], row[0])
        if selected_subject_id is not None:
            self.component_subject_combo.setCurrentIndex(
                self.component_subject_combo.findData(selected_subject_id)
            )
        self.component_subject_combo.blockSignals(False)

    # არჩეული საგნის შეფასების კომპონენტებს ID-ის ზრდადობით ტვირთავს
    def load_score_components(self):
        subject_id = self.component_subject_combo.currentData()
        self.components_table.setRowCount(0)
        self.component_summary_label.setText(
            "Grading plan incomplete: 0/100 configured."
        )
        if subject_id is None:
            self.component_table_filter.refresh()
            return

        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT id, component_order, name, max_score
                FROM subject_score_components
                WHERE subject_id = ?
                ORDER BY component_order ASC, id ASC
                """,
                (subject_id,),
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load score components: {error}",
            )
            return
        finally:
            conn.close()

        configured_total = 0.0
        for row_index, row in enumerate(rows):
            configured_total += float(row[3])
            self.components_table.insertRow(row_index)
            values = (row[0], row[1], row[2], self._format_score(row[3]))
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column_index != 2:
                    item.setTextAlignment(Qt.AlignCenter)
                self.components_table.setItem(row_index, column_index, item)

        remaining = max(0.0, 100.0 - configured_total)
        if abs(configured_total - 100.0) < 0.0001:
            self.component_summary_label.setText(
                "Grading plan complete: 100/100 configured."
            )
        else:
            self.component_summary_label.setText(
                "Grading plan incomplete: "
                f"{self._format_score(configured_total)}/100 configured · "
                f"Remaining: {self._format_score(remaining)}"
            )
        if self.components_table.currentRow() < 0:
            self.component_order_input.setValue(
                self._next_component_order(subject_id)
            )
        self.component_table_filter.refresh()

    # არჩეულ საგანს ახალ დავალებას ან გამოცდას უმატებს
    def add_score_component(self):
        subject_id = self.component_subject_combo.currentData()
        component_name = self.component_name_input.text().strip()
        if subject_id is None or not component_name:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Select a subject and enter a task or exam name.",
            )
            return

        conn = self.db.connect()
        try:
            conn.execute(
                """
                INSERT INTO subject_score_components (
                    subject_id,
                    component_order,
                    name,
                    max_score
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    subject_id,
                    self.component_order_input.value(),
                    component_name,
                    self.component_max_input.value(),
                ),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(self, "Component Rejected", str(error))
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not add score component: {error}"
            )
            return
        finally:
            conn.close()

        self._clear_component_form()
        self.refresh_data()

    # არჩეული შეფასების კომპონენტის სახელსა და მაქსიმალურ ქულას ანახლებს
    def edit_score_component(self):
        component_id = self._selected_component_id()
        component_name = self.component_name_input.text().strip()
        if component_id is None or not component_name:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Select a component and enter its name.",
            )
            return

        conn = self.db.connect()
        try:
            subject_row = conn.execute(
                """
                SELECT subject_id
                FROM subject_score_components
                WHERE id = ?
                """,
                (component_id,),
            ).fetchone()
            if subject_row is None:
                QMessageBox.warning(
                    self,
                    "Selection Required",
                    "Select an existing component.",
                )
                return
            conn.execute(
                """
                UPDATE subject_score_components
                SET component_order = ?,
                    name = ?,
                    max_score = ?
                WHERE id = ?
                """,
                (
                    self.component_order_input.value(),
                    component_name,
                    self.component_max_input.value(),
                    component_id,
                ),
            )
            # კომპონენტის რიგის ან მაქსიმუმის შეცვლა ანომალიებს თავიდან ითვლის
            self.anomaly_service.check_all_subject_scores(
                subject_row[0],
                connection=conn,
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(self, "Component Rejected", str(error))
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not update score component: {error}"
            )
            return
        finally:
            conn.close()

        self._clear_component_form()
        self.refresh_data()
        self._refresh_score_alert_count()

    # არჩეულ შეფასების კომპონენტს შლის, თუ მასზე ქულები არ არის შეტანილი
    def delete_score_component(self):
        component_id = self._selected_component_id()
        if component_id is None:
            QMessageBox.warning(self, "Selection Required", "Select a component to delete.")
            return
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            "Delete the selected score component?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        conn = self.db.connect()
        try:
            conn.execute(
                "DELETE FROM subject_score_components WHERE id = ?",
                (component_id,),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Component In Use",
                "Remove the recorded student scores before deleting this component.",
            )
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not delete score component: {error}"
            )
            return
        finally:
            conn.close()

        self._clear_component_form()
        self.refresh_data()

    # კომპონენტების ცხრილიდან არჩეულ ჩანაწერს ფორმაში აჩვენებს
    def _load_selected_component(self):
        row = self.components_table.currentRow()
        if row < 0:
            return
        self.component_order_input.setValue(
            int(self.components_table.item(row, 1).text())
        )
        self.component_name_input.setText(self.components_table.item(row, 2).text())
        self.component_max_input.setValue(
            float(self.components_table.item(row, 3).text())
        )

    # არჩეული შეფასების კომპონენტის ID-ს აბრუნებს
    def _selected_component_id(self):
        row = self.components_table.currentRow()
        if row < 0 or self.components_table.item(row, 0) is None:
            return None
        return int(self.components_table.item(row, 0).text())

    # კომპონენტის ფორმას ასუფთავებს
    def _clear_component_form(self):
        self.component_name_input.clear()
        self.component_order_input.setValue(
            self._next_component_order(self.component_subject_combo.currentData())
        )
        self.component_max_input.setValue(10.0)
        self.components_table.clearSelection()

    # არჩეული საგნისთვის შეფასების შემდეგ რიგით ნომერს აბრუნებს
    def _next_component_order(self, subject_id):
        if subject_id is None:
            return 1
        conn = self.db.connect()
        try:
            return conn.execute(
                """
                SELECT COALESCE(MAX(component_order), 0) + 1
                FROM subject_score_components
                WHERE subject_id = ?
                """,
                (subject_id,),
            ).fetchone()[0]
        except sqlite3.Error:
            return 1
        finally:
            conn.close()

    # Dashboard-ის Score Alerts მთვლელს ანახლებს, თუ ეს ფანჯარა Dashboard-იდან გაიხსნა
    def _refresh_score_alert_count(self):
        if self.parent_dashboard is not None:
            self.parent_dashboard.update_score_alerts_menu_count()

    # ქულას ზედმეტი ათწილადი ნულების გარეშე აჩვენებს
    def _format_score(self, value):
        numeric_value = float(value)
        return f"{numeric_value:.2f}".rstrip("0").rstrip(".")

    # არჩეული საგნის ID-ს აბრუნებს
    def _selected_id(self):
        row = self.table.currentRow()
        if row < 0 or self.table.item(row, 0) is None:
            return None
        return int(self.table.item(row, 0).text())

    # ფორმას ახალი ჩანაწერისთვის ასუფთავებს
    def _clear_form(self):
        self.name_input.clear()
        self.hours_input.setValue(2)
        self.room_type_combo.setCurrentIndex(0)
        self.table.clearSelection()
