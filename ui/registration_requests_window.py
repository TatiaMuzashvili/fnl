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
from services.auth_service import AuthService
from ui.table_filter_helper import TableFilterController


# ადმინისტრატორისთვის საჯარო რეგისტრაციის მოთხოვნების ფანჯარა
class RegistrationRequestsWindow(QWidget):
    # ქმნის მოთხოვნების ცხრილსა და განახლების მოქმედებას
    def __init__(self, admin_user, parent_dashboard=None, db_manager=None):
        super().__init__()
        self.admin_user = admin_user
        self.parent_dashboard = parent_dashboard
        self.db = db_manager or DatabaseManager()
        self.auth_service = AuthService(self.db)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Registration Requests")
        title.setProperty("role", "section-title")
        subtitle = QLabel(
            "Approve or reject Student, Teacher, and Scheduler Manager accounts."
        )
        subtitle.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(
            [
                "ID",
                "Username",
                "Role",
                "Full Name",
                "Email",
                "Phone",
                "Requested",
                "Actions",
            ]
        )
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        for column in range(3, 7):
            header.setSectionResizeMode(column, QHeaderView.Stretch)
        header.setSectionResizeMode(7, QHeaderView.Fixed)
        self.table.setColumnWidth(7, 175)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6],
            filters=[
                {
                    "label": "Role:",
                    "column": 2,
                    "all_label": "All Roles",
                    "contains": False,
                },
            ],
            placeholder="Search registration requests...",
        )
        layout.addLayout(self.table_filter.layout)
        layout.addWidget(self.table)

        action_layout = QHBoxLayout()
        self.summary_label = QLabel("")
        self.summary_label.setProperty("role", "muted")
        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.load_requests)
        action_layout.addWidget(self.summary_label)
        action_layout.addStretch()
        action_layout.addWidget(refresh_button)
        layout.addLayout(action_layout)

        self.load_requests()

    # ბაზიდან ყველა მიმდინარე რეგისტრაციის მოთხოვნას ტვირთავს
    def load_requests(self):
        self.table.setRowCount(0)
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT pending_registrations.id,
                       pending_registrations.username,
                       pending_registrations.requested_role,
                       COALESCE(
                           pending_registrations.full_name,
                           teachers.full_name
                       ),
                       COALESCE(pending_registrations.email, teachers.email),
                       COALESCE(pending_registrations.phone, teachers.phone),
                       pending_registrations.requested_at
                FROM pending_registrations
                LEFT JOIN teachers
                  ON teachers.id = pending_registrations.teacher_id
                ORDER BY pending_registrations.id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load registration requests: {error}",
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

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(0, 0, 0, 0)
            approve_button = QPushButton("Approve")
            approve_button.setProperty("role", "success")
            reject_button = QPushButton("Reject")
            reject_button.setProperty("role", "danger")
            approve_button.clicked.connect(
                lambda checked, request_id=row[0]: self.approve_request(request_id)
            )
            reject_button.clicked.connect(
                lambda checked, request_id=row[0]: self.reject_request(request_id)
            )
            action_layout.addWidget(approve_button)
            action_layout.addWidget(reject_button)
            self.table.setCellWidget(row_index, 7, action_widget)

        self.summary_label.setText(f"Pending requests: {len(rows)}")
        self.table_filter.refresh()

    # ადმინისტრატორის თანხმობით ქმნის მოთხოვნილ ანგარიშს
    def approve_request(self, request_id):
        if QMessageBox.question(
            self,
            "Approve Registration",
            "Approve this registration request and create the account?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        if not self.auth_service.approve_registration(request_id, self.admin_user):
            QMessageBox.warning(
                self,
                "Approval Failed",
                self.auth_service.last_error or "Could not approve registration.",
            )
            return

        self.load_requests()
        if self.parent_dashboard:
            self.parent_dashboard.update_dashboard_stats()
        QMessageBox.information(self, "Approved", "The account has been created.")

    # ადმინისტრატორის გადაწყვეტილებით მოთხოვნას ანგარიშის შექმნის გარეშე შლის
    def reject_request(self, request_id):
        if QMessageBox.question(
            self,
            "Reject Registration",
            "Reject and remove this registration request?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        if not self.auth_service.reject_registration(request_id, self.admin_user):
            QMessageBox.warning(
                self,
                "Rejection Failed",
                self.auth_service.last_error or "Could not reject registration.",
            )
            return

        self.load_requests()
