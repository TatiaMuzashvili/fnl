import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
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
from services.grading_service import GradingService
from services.score_anomaly_service import ScoreAnomalyService
from ui.table_filter_helper import TableFilterController


# მასწავლებელს ქულების შეტანის, სტუდენტს კი საკუთარი შედეგების ნახვის საშუალებას აძლევს
class ScoresWindow(QWidget):
    # კონსტრუქტორი მომხმარებლის როლის შესაბამის შეფასების გვერდს ქმნის
    def __init__(self, user, db_manager=None):
        super().__init__()
        self.user = user
        self.db = db_manager or DatabaseManager()
        self.is_teacher = user.can_grade_students()
        self.anomaly_service = ScoreAnomalyService(self.db)
        self.grading_service = GradingService(self.db)
        self.component_maximums = {}
        self.publish_button = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Student Scores" if self.is_teacher else "My Scores")
        title.setProperty("role", "section-title")
        subtitle = QLabel(
            "Select a subject group and student to record component scores."
            if self.is_teacher
            else "Review your task and exam scores for each enrolled subject."
        )
        subtitle.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        selector_layout = QHBoxLayout()
        self.group_combo = QComboBox()
        self.group_combo.setMinimumWidth(280)
        selector_layout.addWidget(QLabel("Subject Group:"))
        selector_layout.addWidget(self.group_combo)

        self.student_combo = None
        if self.is_teacher:
            self.student_combo = QComboBox()
            self.student_combo.setMinimumWidth(220)
            selector_layout.addWidget(QLabel("Student:"))
            selector_layout.addWidget(self.student_combo)
        selector_layout.addStretch()
        layout.addLayout(selector_layout)

        # მასწავლებლისთვის შეფასების კომპონენტისა და ქულის შესატანი ფორმა
        self.component_combo = None
        self.score_input = None
        if self.is_teacher:
            grading_layout = QHBoxLayout()
            self.component_combo = QComboBox()
            self.component_combo.setMinimumWidth(250)
            self.score_input = QDoubleSpinBox()
            self.score_input.setDecimals(1)
            self.score_input.setRange(0.0, 100.0)
            self.score_input.setSingleStep(0.5)
            self.score_input.setSuffix(" points")
            save_button = QPushButton("Save Score")
            save_button.setProperty("role", "success")
            save_button.clicked.connect(self.save_score)
            self.publish_button = QPushButton("Publish Final Grade")
            self.publish_button.setProperty("role", "primary")
            self.publish_button.clicked.connect(self.publish_final_grade)
            grading_layout.addWidget(QLabel("Task or Exam:"))
            grading_layout.addWidget(self.component_combo)
            grading_layout.addWidget(QLabel("Score:"))
            grading_layout.addWidget(self.score_input)
            grading_layout.addWidget(save_button)
            grading_layout.addWidget(self.publish_button)
            grading_layout.addStretch()
            layout.addLayout(grading_layout)

        self.total_label = QLabel("Total: 0 / 100")
        self.total_label.setProperty("role", "field-label")
        self.status_label = QLabel("")
        self.status_label.setProperty("role", "muted")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.total_label)
        layout.addWidget(self.status_label)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(
            ["Task or Exam", "Maximum", "Score", "Last Updated"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.score_table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3],
            placeholder="Search score components...",
        )
        layout.addLayout(self.score_table_filter.layout)
        layout.addWidget(self.table)

        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.refresh_data)
        layout.addWidget(refresh_button)

        self.group_combo.currentIndexChanged.connect(self._group_changed)
        if self.student_combo is not None:
            self.student_combo.currentIndexChanged.connect(self._student_changed)
        if self.component_combo is not None:
            self.component_combo.currentIndexChanged.connect(self._sync_score_input)

        self.refresh_data()

    # მიმდინარე მომხმარებლისთვის ხელმისაწვდომ საგნის ჯგუფებს ტვირთავს
    def refresh_data(self):
        selected_group_id = self.group_combo.currentData()
        conn = self.db.connect()
        try:
            if self.is_teacher:
                rows = conn.execute(
                    """
                    SELECT subject_groups.id,
                           subjects.name,
                           subject_groups.group_code
                    FROM subject_groups
                    JOIN subjects ON subjects.id = subject_groups.subject_id
                    JOIN teacher_accounts
                      ON teacher_accounts.teacher_id = subject_groups.teacher_id
                    WHERE teacher_accounts.user_id = ?
                    ORDER BY subject_groups.id ASC
                    """,
                    (self.user.user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT subject_groups.id,
                           subjects.name,
                           subject_groups.group_code
                    FROM student_subject_group_enrollments
                    JOIN subject_groups
                      ON subject_groups.id = student_subject_group_enrollments.subject_group_id
                    JOIN subjects ON subjects.id = subject_groups.subject_id
                    WHERE student_subject_group_enrollments.user_id = ?
                    ORDER BY subject_groups.id ASC
                    """,
                    (self.user.user_id,),
                ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Database Error", f"Could not load scores: {error}")
            return
        finally:
            conn.close()

        self.group_combo.blockSignals(True)
        self.group_combo.clear()
        self.group_combo.addItem("Select Subject Group", None)
        for group_id, subject_name, group_code in rows:
            self.group_combo.addItem(f"{subject_name} / {group_code}", group_id)
        if selected_group_id is not None:
            self.group_combo.setCurrentIndex(
                self.group_combo.findData(selected_group_id)
            )
        self.group_combo.blockSignals(False)
        self._group_changed()

    # ჯგუფის შეცვლისას სტუდენტებსა და შეფასების კომპონენტებს ანახლებს
    def _group_changed(self):
        if self.is_teacher:
            self._load_students()
        else:
            self._load_components()
            self._load_scores()

    # მასწავლებლის არჩეულ ჯგუფში ჩარიცხულ სტუდენტებს ტვირთავს
    def _load_students(self):
        selected_student_id = self.student_combo.currentData()
        group_id = self.group_combo.currentData()
        self.student_combo.blockSignals(True)
        self.student_combo.clear()
        self.student_combo.addItem("Select Student", None)
        if group_id is not None:
            conn = self.db.connect()
            try:
                rows = conn.execute(
                    """
                    SELECT student_profiles.user_id, student_profiles.full_name
                    FROM student_subject_group_enrollments
                    JOIN student_profiles
                      ON student_profiles.user_id = student_subject_group_enrollments.user_id
                    WHERE student_subject_group_enrollments.subject_group_id = ?
                    ORDER BY student_profiles.user_id ASC
                    """,
                    (group_id,),
                ).fetchall()
            finally:
                conn.close()
            for student_id, student_name in rows:
                self.student_combo.addItem(student_name, student_id)
            if selected_student_id is not None:
                self.student_combo.setCurrentIndex(
                    self.student_combo.findData(selected_student_id)
                )
        self.student_combo.blockSignals(False)
        self._load_components()
        self._load_scores()

    # არჩეული საგნის შეფასების კომპონენტებს მასწავლებლის ფორმაში ტვირთავს
    def _load_components(self):
        if self.component_combo is None:
            return
        selected_component_id = self.component_combo.currentData()
        group_id = self.group_combo.currentData()
        self.component_combo.blockSignals(True)
        self.component_combo.clear()
        self.component_combo.addItem("Select Task or Exam", None)
        self.component_maximums = {}
        if group_id is not None:
            conn = self.db.connect()
            try:
                rows = conn.execute(
                    """
                    SELECT subject_score_components.id,
                           subject_score_components.name,
                           subject_score_components.max_score
                    FROM subject_score_components
                    JOIN subject_groups
                      ON subject_groups.subject_id = subject_score_components.subject_id
                    WHERE subject_groups.id = ?
                    ORDER BY subject_score_components.component_order ASC,
                             subject_score_components.id ASC
                    """,
                    (group_id,),
                ).fetchall()
            finally:
                conn.close()
            for component_id, component_name, maximum in rows:
                self.component_combo.addItem(
                    f"{component_name} ({self._format_score(maximum)} max)",
                    component_id,
                )
                self.component_maximums[component_id] = float(maximum)
            if selected_component_id is not None:
                self.component_combo.setCurrentIndex(
                    self.component_combo.findData(selected_component_id)
                )
        self.component_combo.blockSignals(False)
        self._sync_score_input()

    # სტუდენტის არჩევისას მის ქულებსა და მიმდინარე კომპონენტის ველს ანახლებს
    def _student_changed(self):
        self._load_scores()
        self._sync_score_input()

    # არჩეული სტუდენტის ქულებს კომპონენტების სრულ სიასთან ერთად აჩვენებს
    def _load_scores(self):
        self.table.setRowCount(0)
        group_id = self.group_combo.currentData()
        student_id = self._selected_student_id()
        if group_id is None or student_id is None:
            self.total_label.setText("Total: 0 / 100")
            self.status_label.setText("Select a subject group and student." if self.is_teacher else "Select a subject group.")
            if self.publish_button is not None:
                self.publish_button.setEnabled(False)
            self.score_table_filter.refresh()
            return

        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT subject_score_components.id,
                       subject_score_components.name,
                       subject_score_components.max_score,
                       student_scores.score,
                       student_scores.updated_at
                FROM subject_groups
                JOIN subject_score_components
                  ON subject_score_components.subject_id = subject_groups.subject_id
                LEFT JOIN student_scores
                  ON student_scores.score_component_id = subject_score_components.id
                 AND student_scores.user_id = ?
                WHERE subject_groups.id = ?
                ORDER BY subject_score_components.component_order ASC,
                         subject_score_components.id ASC
                """,
                (student_id, group_id),
            ).fetchall()
            grade_summary = self.grading_service.get_group_grade_summary(
                student_id,
                group_id,
                conn,
            )
        except sqlite3.Error as error:
            QMessageBox.critical(self, "Database Error", f"Could not load scores: {error}")
            return
        finally:
            conn.close()

        for row_index, row in enumerate(rows):
            self.table.insertRow(row_index)
            values = (
                row[1],
                self._format_score(row[2]),
                "Not graded" if row[3] is None else self._format_score(row[3]),
                row[4] or "-",
            )
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column_index in (1, 2):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)

        self._apply_grade_summary(grade_summary)
        self.score_table_filter.refresh()

    # საბოლოო ქულისა და გამოქვეყნების ტექსტებს როლის მიხედვით აჩვენებს
    def _apply_grade_summary(self, grade_summary):
        if self.publish_button is not None:
            self.publish_button.setEnabled(grade_summary["final_available"])

        publication_message = grade_summary.get("publication_message")
        if self.is_teacher:
            self.total_label.setText(grade_summary["total_label"])
            if publication_message:
                self.status_label.setText(
                    f"{grade_summary['status_message']}\n{publication_message}"
                )
            else:
                self.status_label.setText(grade_summary["status_message"])
            return

        if grade_summary.get("published_current"):
            self.total_label.setText(
                "Published final grade: "
                f"{self._format_score(grade_summary['published_score'])} / 100"
            )
            self.status_label.setText(publication_message)
            return

        if grade_summary["final_available"]:
            self.total_label.setText(
                "Provisional score: "
                f"{self._format_score(grade_summary['earned_total'])} / 100"
            )
            self.status_label.setText(publication_message)
            return

        self.total_label.setText(grade_summary["total_label"])
        if publication_message:
            self.status_label.setText(
                f"{grade_summary['status_message']}\n{publication_message}"
            )
        else:
            self.status_label.setText(grade_summary["status_message"])

    # კომპონენტის მაქსიმუმსა და არსებულ ქულას მასწავლებლის ფორმაში აჩვენებს
    def _sync_score_input(self):
        if self.score_input is None or self.component_combo is None:
            return
        component_id = self.component_combo.currentData()
        student_id = self._selected_student_id()
        maximum = self.component_maximums.get(component_id, 100.0)
        self.score_input.setMaximum(maximum)
        self.score_input.setValue(0.0)
        if component_id is None or student_id is None:
            return

        conn = self.db.connect()
        try:
            row = conn.execute(
                """
                SELECT score
                FROM student_scores
                WHERE user_id = ? AND score_component_id = ?
                """,
                (student_id, component_id),
            ).fetchone()
        finally:
            conn.close()
        if row is not None:
            self.score_input.setValue(float(row[0]))

    # მასწავლებლის მიერ შეყვანილ ქულას ამატებს ან ანახლებს
    def save_score(self):
        group_id = self.group_combo.currentData()
        student_id = self._selected_student_id()
        component_id = self.component_combo.currentData()
        if group_id is None or student_id is None or component_id is None:
            QMessageBox.warning(
                self,
                "Selection Required",
                "Select a subject group, student, and task or exam.",
            )
            return

        conn = self.db.connect()
        try:
            teacher = conn.execute(
                """
                SELECT teacher_accounts.teacher_id,
                       subject_groups.subject_id
                FROM teacher_accounts
                JOIN subject_groups
                  ON subject_groups.teacher_id = teacher_accounts.teacher_id
                WHERE teacher_accounts.user_id = ?
                  AND subject_groups.id = ?
                """,
                (self.user.user_id, group_id),
            ).fetchone()
            if teacher is None:
                QMessageBox.warning(
                    self,
                    "Permission Denied",
                    "You are not assigned to teach this subject group.",
                )
                return
            conn.execute(
                """
                INSERT INTO student_scores (
                    user_id,
                    score_component_id,
                    score,
                    graded_by_teacher_id,
                    updated_at
                )
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id, score_component_id) DO UPDATE SET
                    score = excluded.score,
                    graded_by_teacher_id = excluded.graded_by_teacher_id,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    student_id,
                    component_id,
                    self.score_input.value(),
                    teacher[0],
                ),
            )
            # ქულის შენახვის შემდეგ იმავე საგნის ყველა ქულას თავიდან ამოწმებს
            self.anomaly_service.check_subject_scores(
                student_id,
                teacher[1],
                connection=conn,
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(self, "Score Rejected", str(error))
            return
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(self, "Database Error", f"Could not save score: {error}")
            return
        finally:
            conn.close()

        self._load_scores()
        self._sync_score_input()

    # მასწავლებელი არჩეული სტუდენტის საბოლოო ქულას ოფიციალურად აქვეყნებს
    def publish_final_grade(self):
        if not self.is_teacher:
            return
        group_id = self.group_combo.currentData()
        student_id = self._selected_student_id()
        if group_id is None or student_id is None:
            QMessageBox.warning(
                self,
                "Selection Required",
                "Select a subject group and student before publishing.",
            )
            return

        try:
            self.grading_service.publish_final_grade(
                student_id,
                group_id,
                self.user.user_id,
            )
        except ValueError as error:
            QMessageBox.warning(self, "Cannot Publish Final Grade", str(error))
            return
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not publish final grade: {error}",
            )
            return

        QMessageBox.information(
            self,
            "Final Grade Published",
            "Final grade was published successfully.",
        )
        self._load_scores()

    # მასწავლებლისთვის არჩეულ სტუდენტს, სტუდენტისთვის კი მიმდინარე ანგარიშს აბრუნებს
    def _selected_student_id(self):
        if self.is_teacher:
            return self.student_combo.currentData()
        return self.user.user_id

    # ქულას ზედმეტი ათწილადი ნულების გარეშე აჩვენებს
    def _format_score(self, value):
        numeric_value = float(value)
        return f"{numeric_value:.2f}".rstrip("0").rstrip(".")
