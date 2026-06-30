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
from services.score_anomaly_service import ScoreAnomalyService
from ui.table_filter_helper import TableFilterController


# ადმინისტრატორს უჩვეულო ქულის ცვლილებების ხელით გადამოწმების საშუალებას აძლევს
class ScoreAlertsWindow(QWidget):
    # კონსტრუქტორი ქმნის ფილტრს, გაფრთხილებების ცხრილსა და სტატუსის ღილაკებს
    def __init__(self, user, db_manager=None, parent_dashboard=None):
        super().__init__()
        self.user = user
        self.db = db_manager or DatabaseManager()
        self.parent_dashboard = parent_dashboard
        self.anomaly_service = ScoreAnomalyService(self.db)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Score Alerts")
        title.setProperty("role", "section-title")
        subtitle = QLabel(
            "Neutral indicators of unusual score changes that require manual review."
        )
        subtitle.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        filter_layout = QHBoxLayout()
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "Pending", "Reviewed", "Dismissed"])
        self.status_filter.currentTextChanged.connect(self.load_alerts)
        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.load_alerts)
        filter_layout.addWidget(QLabel("Status:"))
        filter_layout.addWidget(self.status_filter)
        filter_layout.addWidget(refresh_button)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        self.alert_message = QLabel("Select an alert to review its details.")
        self.alert_message.setWordWrap(True)
        self.alert_message.setProperty("role", "field-label")
        layout.addWidget(self.alert_message)

        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels(
            [
                "ID",
                "Student",
                "Subject",
                "Group",
                "Task or Exam",
                "Previous Avg.",
                "New Score",
                "Improvement",
                "Status",
                "Created",
            ]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setWordWrap(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for column in range(1, 10):
            header.setSectionResizeMode(column, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._show_selected_alert)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4, 8, 9],
            filters=[
                {
                    "label": "Subject:",
                    "column": 2,
                    "all_label": "All Subjects",
                    "contains": False,
                },
                {
                    "label": "Group:",
                    "column": 3,
                    "all_label": "All Groups",
                    "width": 120,
                    "contains": False,
                },
            ],
            placeholder="Search alerts by student, subject, task...",
        )
        layout.addLayout(self.table_filter.layout)
        layout.addWidget(self.table)

        actions = QHBoxLayout()
        reviewed_button = QPushButton("Mark Reviewed")
        reviewed_button.setProperty("role", "success")
        reviewed_button.clicked.connect(
            lambda: self.update_selected_status("Reviewed")
        )
        dismissed_button = QPushButton("Dismiss Alert")
        dismissed_button.setProperty("role", "danger")
        dismissed_button.clicked.connect(
            lambda: self.update_selected_status("Dismissed")
        )
        actions.addWidget(reviewed_button)
        actions.addWidget(dismissed_button)
        actions.addStretch()
        layout.addLayout(actions)

        self.load_alerts()

    # არჩეული სტატუსის გაფრთხილებებს უახლესიდან ძველისკენ ტვირთავს
    def load_alerts(self, _selected_status=None):
        try:
            self._sync_saved_alert_states()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self, "Database Error", f"Could not refresh score alerts: {error}"
            )
            return

        selected_status = self.status_filter.currentText()
        parameters = []
        status_condition = ""
        if selected_status != "All":
            status_condition = "WHERE score_alerts.status = ?"
            parameters.append(selected_status)

        conn = self.db.connect()
        try:
            rows = conn.execute(
                f"""
                SELECT score_alerts.id,
                       student_profiles.full_name,
                       subjects.name,
                       COALESCE((
                           SELECT subject_groups.group_code
                           FROM student_subject_group_enrollments
                           JOIN subject_groups
                             ON subject_groups.id = student_subject_group_enrollments.subject_group_id
                           WHERE student_subject_group_enrollments.user_id = score_alerts.student_user_id
                             AND subject_groups.subject_id = subject_score_components.subject_id
                           LIMIT 1
                       ), '-'),
                       subject_score_components.name,
                       score_alerts.previous_average_percent,
                       score_alerts.new_score_percent,
                       score_alerts.improvement_percent,
                       score_alerts.status,
                       score_alerts.created_at
                FROM score_alerts
                JOIN student_profiles
                  ON student_profiles.user_id = score_alerts.student_user_id
                JOIN subject_score_components
                  ON subject_score_components.id = score_alerts.score_component_id
                JOIN subjects ON subjects.id = subject_score_components.subject_id
                {status_condition}
                ORDER BY score_alerts.id DESC
                """,
                parameters,
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self, "Database Error", f"Could not load score alerts: {error}"
            )
            return
        finally:
            conn.close()

        self.table.setRowCount(0)
        for row_index, row in enumerate(rows):
            self.table.insertRow(row_index)
            values = (
                row[0],
                row[1],
                row[2],
                row[3],
                row[4],
                self._format_percent(row[5]),
                self._format_percent(row[6]),
                f"+{self._format_percent(row[7])}",
                row[8],
                row[9],
            )
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column_index in (0, 5, 6, 7, 8):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, column_index, item)
            self.table.resizeRowToContents(row_index)

        self.alert_message.setText(
            "Select an alert to review its details."
            if rows
            else "No score alerts match the selected status."
        )
        self.table_filter.refresh()
        self._refresh_dashboard_alert_count()

    # ცხრილის ჩვენებამდე უკვე შენახულ გაფრთხილებებს მიმდინარე ქულებთან ასინქრონებს
    def _sync_saved_alert_states(self):
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT score_alerts.student_user_id,
                                subject_score_components.subject_id
                FROM score_alerts
                JOIN subject_score_components
                  ON subject_score_components.id = score_alerts.score_component_id
                """
            ).fetchall()
            for student_user_id, subject_id in rows:
                self.anomaly_service.check_subject_scores(
                    student_user_id,
                    subject_id,
                    connection=conn,
                )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    # არჩეული გაფრთხილების ნეიტრალურ დეტალურ ტექსტს აჩვენებს
    def _show_selected_alert(self):
        row = self.table.currentRow()
        if row < 0:
            return
        previous_average = self.table.item(row, 5).text().rstrip("%")
        new_score = self.table.item(row, 6).text().rstrip("%")
        self.alert_message.setText(
            self.anomaly_service.format_alert_message(
                previous_average,
                new_score,
            )
        )

    # არჩეულ გაფრთხილებას Reviewed ან Dismissed სტატუსს ანიჭებს
    def update_selected_status(self, status):
        if self.user.role != "Admin":
            QMessageBox.warning(
                self, "Permission Denied", "Only administrators can review score alerts."
            )
            return
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selection Required", "Select an alert first.")
            return
        alert_id = int(self.table.item(row, 0).text())

        conn = self.db.connect()
        try:
            conn.execute(
                """
                UPDATE score_alerts
                SET status = ?,
                    reviewed_at = CURRENT_TIMESTAMP,
                    reviewed_by_user_id = ?
                WHERE id = ?
                """,
                (status, self.user.user_id, alert_id),
            )
            conn.commit()
        except sqlite3.Error as error:
            conn.rollback()
            QMessageBox.critical(
                self, "Database Error", f"Could not update score alert: {error}"
            )
            return
        finally:
            conn.close()

        self.load_alerts()
        self._refresh_dashboard_alert_count()

    # Dashboard-ის Score Alerts ღილაკზე Pending რაოდენობას ანახლებს
    def _refresh_dashboard_alert_count(self):
        if self.parent_dashboard is not None:
            self.parent_dashboard.update_score_alerts_menu_count()

    # პროცენტს მთელ ან ერთ ათწილად ნიშნამდე აჩვენებს
    def _format_percent(self, value):
        formatted = f"{float(value):.1f}".rstrip("0").rstrip(".")
        return f"{formatted}%"
