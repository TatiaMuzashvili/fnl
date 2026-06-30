# მოდულების იმპორტი განრიგის გენერატორის ფანჯრისთვის
import sqlite3

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QTableWidget, QTableWidgetItem,
                             QMessageBox, QHeaderView)

from database.database_manager import DatabaseManager
from services.notification_service import NotificationService
from services.schedule_generator import ScheduleGenerator


# განრიგის ავტომატური გენერაციის ფანჯრის კლასი
class TimetableGeneratorWindow(QWidget):
    # კონსტრუქტორი ამზადებს გენერაციის ღილაკს და შედეგების ცხრილს
    def __init__(self, db_manager=None, parent_dashboard=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()
        self.parent_dashboard = parent_dashboard

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(16)

        self.title_label = QLabel("Timetable Generator")
        self.title_label.setProperty("role", "section-title")
        self.main_layout.addWidget(self.title_label)

        action_layout = QHBoxLayout()
        self.generate_btn = QPushButton("+ Generate Timetable")
        self.generate_btn.setMinimumWidth(190)
        self.generate_btn.setProperty("role", "success")
        self.generate_btn.clicked.connect(self.generate_timetable)
        action_layout.addWidget(self.generate_btn)
        action_layout.addStretch()
        self.main_layout.addLayout(action_layout)

        self.result_label = QLabel("Ready to generate a Monday-Saturday timetable.")
        self.result_label.setProperty("role", "muted")
        self.main_layout.addWidget(self.result_label)

        self.unscheduled_table = QTableWidget()
        self.unscheduled_table.setColumnCount(2)
        self.unscheduled_table.setWordWrap(True)
        self.unscheduled_table.setHorizontalHeaderLabels(["Subject Group", "Reason"])
        self.unscheduled_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.unscheduled_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.main_layout.addWidget(self.unscheduled_table)

    # ქმნის განრიგს ScheduleGenerator სერვისის დახმარებით
    def generate_timetable(self):
        reply = QMessageBox.question(
            self,
            "Confirm Regeneration",
            "All unlocked timetable entries will be regenerated.\n"
            "Locked entries will remain unchanged.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        notification_service = NotificationService(self.db)
        previous_recipient_ids = []
        notification_error = None
        current_user = (
            getattr(self.parent_dashboard, "current_user", None)
            if self.parent_dashboard
            else None
        )
        if current_user is not None and current_user.user_id is not None:
            try:
                previous_recipient_ids = notification_service.get_timetable_recipient_ids(
                    current_user.user_id
                )
            except (sqlite3.Error, ValueError) as error:
                notification_error = error

        try:
            generator = ScheduleGenerator(self.db)
            result = generator.generate()
        except (sqlite3.Error, ValueError) as error:
            QMessageBox.critical(self, "Generation Error", f"Could not generate timetable: {error}")
            return

        scheduled_count = result["scheduled_count"]
        locked_count = result.get("locked_count", 0)
        unscheduled = result["unscheduled"]
        notification_count = 0

        if result.get("timetable_replaced", False) and self.parent_dashboard:
            try:
                notification_count = notification_service.notify_timetable_regenerated(
                    self.parent_dashboard.current_user,
                    scheduled_count,
                    locked_count,
                    previous_recipient_ids,
                )
                self.parent_dashboard.update_notifications_menu_count()
            except (sqlite3.Error, ValueError) as error:
                notification_error = error

        if result.get("timetable_replaced", False):
            self.result_label.setText(
                f"Generated {scheduled_count} lecture sessions. "
                f"Preserved locked lectures: {locked_count}. "
                f"Unscheduled sessions: {len(unscheduled)}. "
                f"Notifications sent: {notification_count}."
            )
        else:
            self.result_label.setText(
                f"Existing timetable preserved. Candidate placed {scheduled_count} "
                f"session(s), preserved {locked_count} locked lecture(s), "
                f"with {len(unscheduled)} unscheduled."
            )
        self.load_unscheduled(unscheduled)

        if (
            self.parent_dashboard
            and getattr(self.parent_dashboard, "timetable_page", None) is not None
        ):
            self.parent_dashboard.timetable_page.refresh_data()
        if self.parent_dashboard:
            self.parent_dashboard.update_dashboard_stats()

        if unscheduled:
            QMessageBox.warning(self, "Generation Complete", "Some sessions could not be scheduled.")
        elif notification_error is not None:
            QMessageBox.warning(
                self,
                "Generation Complete",
                f"Timetable generated, but notifications failed: {notification_error}",
            )
        else:
            QMessageBox.information(self, "Generation Complete", "Timetable generated successfully.")

    # აჩვენებს იმ სესიებს, რომლებიც გენერატორმა ვერ ჩასვა განრიგში
    def load_unscheduled(self, unscheduled):
        self.unscheduled_table.setRowCount(0)
        for row_index, item in enumerate(unscheduled):
            self.unscheduled_table.insertRow(row_index)
            self.unscheduled_table.setItem(row_index, 0, QTableWidgetItem(str(item["subject"])))
            self.unscheduled_table.setItem(row_index, 1, QTableWidgetItem(str(item["reason"])))
            self.unscheduled_table.resizeRowToContents(row_index)
