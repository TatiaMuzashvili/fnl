import sqlite3

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.database_manager import DatabaseManager
from services.notification_service import (
    NOTIFICATION_TITLE_LIMIT,
    NotificationService,
)
from ui.table_filter_helper import TableFilterController


# შიდა შეტყობინებების გვერდი გაგზავნასა და შემოსულების ნახვას აერთიანებს
class NotificationsWindow(QWidget):
    # ქმნის გაგზავნის ფორმას, შემოსულების ცხრილსა და მოქმედების ღილაკებს
    def __init__(self, user, db_manager=None, parent_dashboard=None):
        super().__init__()
        self.user = user
        self.db = db_manager or DatabaseManager()
        self.parent_dashboard = parent_dashboard
        self.notification_service = NotificationService(self.db)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Notifications")
        title.setProperty("role", "section-title")
        subtitle = QLabel("Send and read in-app messages.")
        subtitle.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.recipient_combo = None
        self.title_input = None
        self.message_input = None
        self.unread_only_checkbox = None
        self.status_label = QLabel("")
        self.status_label.setProperty("role", "muted")
        self.status_label.setWordWrap(True)

        if self.notification_service.can_send_notifications(self.user):
            self._build_compose_form(layout)
        else:
            read_only_label = QLabel("This account can read in-app notifications.")
            read_only_label.setProperty("role", "muted")
            layout.addWidget(read_only_label)

        layout.addWidget(self.status_label)

        inbox_title = QLabel("Inbox")
        inbox_title.setProperty("role", "field-label")
        layout.addWidget(inbox_title)

        filter_layout = QHBoxLayout()
        self.unread_only_checkbox = QCheckBox("Unread only")
        self.unread_only_checkbox.stateChanged.connect(
            lambda _state: self.load_inbox()
        )
        filter_layout.addWidget(self.unread_only_checkbox)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["ID", "From", "Role", "Title", "Message", "Status", "Date (Tbilisi)"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setWordWrap(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6],
            filters=[
                {
                    "label": "Role:",
                    "column": 2,
                    "all_label": "All Roles",
                    "width": 130,
                    "contains": False,
                },
                {
                    "label": "Status:",
                    "column": 5,
                    "all_label": "All Statuses",
                    "values": ["Unread", "Read"],
                    "width": 130,
                    "contains": False,
                },
            ],
            placeholder="Search notifications...",
        )
        layout.addLayout(self.table_filter.layout)
        layout.addWidget(self.table)

        action_layout = QHBoxLayout()
        mark_read_button = QPushButton("Mark Selected Read")
        mark_read_button.setProperty("role", "primary")
        mark_read_button.clicked.connect(self.mark_selected_read)
        mark_all_read_button = QPushButton("Mark All Read")
        mark_all_read_button.setProperty("role", "primary")
        mark_all_read_button.clicked.connect(self.mark_all_read)
        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.refresh_data)
        action_layout.addWidget(mark_read_button)
        action_layout.addWidget(mark_all_read_button)
        action_layout.addWidget(refresh_button)
        action_layout.addStretch()
        layout.addLayout(action_layout)

        self.refresh_data()

    # შეტყობინების გაგზავნის ფორმას ამატებს
    def _build_compose_form(self, layout):
        recipient_layout = QHBoxLayout()
        self.recipient_combo = QComboBox()
        self.recipient_combo.setMinimumWidth(320)
        self.recipient_combo.setEditable(True)
        self.recipient_combo.setInsertPolicy(QComboBox.NoInsert)
        self.recipient_combo.lineEdit().setPlaceholderText(
            "Choose or type recipient name / username"
        )
        recipient_completer = self.recipient_combo.completer()
        if recipient_completer is not None:
            recipient_completer.setCaseSensitivity(Qt.CaseInsensitive)
            recipient_completer.setFilterMode(Qt.MatchContains)
            recipient_completer.setCompletionMode(QCompleter.PopupCompletion)
        self.recipient_combo.lineEdit().textEdited.connect(
            self._show_recipient_suggestions
        )
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Notification title")
        self.title_input.setMaxLength(NOTIFICATION_TITLE_LIMIT)
        send_button = QPushButton("Send Notification")
        send_button.setProperty("role", "success")
        send_button.clicked.connect(self.send_notification)
        recipient_layout.addWidget(QLabel("To:"))
        recipient_layout.addWidget(self.recipient_combo, 2)
        recipient_layout.addWidget(QLabel("Title:"))
        recipient_layout.addWidget(self.title_input, 2)
        recipient_layout.addWidget(send_button)
        layout.addLayout(recipient_layout)

        self.message_input = QPlainTextEdit()
        self.message_input.setPlaceholderText("Write notification message...")
        self.message_input.setMinimumHeight(90)
        layout.addWidget(self.message_input)

    # მიმღებებისა და შემოსული შეტყობინებების სიას აახლებს
    def refresh_data(self):
        self.load_recipients()
        self.load_inbox()
        self._refresh_menu_count()

    # როლის მიხედვით ხელმისაწვდომ მიმღებებს ტვირთავს
    def load_recipients(self):
        if self.recipient_combo is None:
            return
        selected_recipient = self.recipient_combo.currentData()
        typed_recipient = self.recipient_combo.currentText().strip()
        self.recipient_combo.clear()

        try:
            options = self.notification_service.get_recipient_options(self.user)
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load notification recipients: {error}",
            )
            return

        for recipient_key, label in options:
            self.recipient_combo.addItem(label, recipient_key)

        if selected_recipient is not None:
            selected_index = self.recipient_combo.findData(selected_recipient)
            if selected_index >= 0:
                self.recipient_combo.setCurrentIndex(selected_index)
        elif typed_recipient:
            self.recipient_combo.setCurrentIndex(-1)
            self.recipient_combo.setEditText(typed_recipient)
        else:
            self.recipient_combo.setCurrentIndex(-1)
            self.recipient_combo.setEditText("")
        self.recipient_combo.setEnabled(bool(options))

    # შემოსულ შეტყობინებებს ცხრილში აჩვენებს
    def load_inbox(self):
        self.table.setRowCount(0)
        try:
            rows = self.notification_service.get_inbox(
                self.user,
                unread_only=self.unread_only_checkbox.isChecked(),
            )
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load notifications: {error}",
            )
            return

        for row_index, row in enumerate(rows):
            (
                notification_id,
                sender_username,
                sender_role,
                sender_name,
                title,
                message,
                is_read,
                created_at,
            ) = row
            values = (
                notification_id,
                f"{sender_name} ({sender_username})",
                sender_role,
                title,
                message,
                "Read" if is_read else "Unread",
                created_at,
            )
            self.table.insertRow(row_index)
            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column_index in (0, 2, 5, 6):
                    item.setTextAlignment(Qt.AlignCenter)
                if not is_read:
                    item.setBackground(QColor("#fef3c7"))
                self.table.setItem(row_index, column_index, item)
            self.table.resizeRowToContents(row_index)

        if self.unread_only_checkbox.isChecked():
            self.status_label.setText(f"Unread notifications: {len(rows)}")
        else:
            self.status_label.setText(f"Notifications: {len(rows)}")
        self.table_filter.refresh()

    # არჩეულ მიმღებს შეტყობინებას უგზავნის
    def send_notification(self):
        recipient_key = self._selected_recipient_key()
        recipient_text = self.recipient_combo.currentText().strip()
        title = self.title_input.text().strip()
        message = self.message_input.toPlainText().strip()
        try:
            sent_count = self.notification_service.send_notification(
                self.user,
                recipient_key,
                title,
                message,
                recipient_text,
            )
        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self,
                "Notification Not Sent",
                str(error),
            )
            return

        self.title_input.clear()
        self.message_input.clear()
        self.recipient_combo.setCurrentIndex(-1)
        self.recipient_combo.setEditText("")
        self.refresh_data()
        QMessageBox.information(
            self,
            "Notification Sent",
            f"Notification sent to {sent_count} recipient(s).",
        )

    # არჩეულ შეტყობინებას წაკითხულად ნიშნავს
    def mark_selected_read(self):
        notification_id = self._selected_notification_id()
        if notification_id is None:
            QMessageBox.warning(self, "Selection Required", "Select a notification first.")
            return
        try:
            updated = self.notification_service.mark_as_read(
                self.user,
                notification_id,
            )
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not update notification: {error}",
            )
            return

        if not updated:
            QMessageBox.warning(
                self,
                "Notification Not Found",
                "The selected notification no longer exists.",
            )
            return
        self.refresh_data()

    # ყველა შეტყობინებას წაკითხულად ნიშნავს
    def mark_all_read(self):
        try:
            updated_count = self.notification_service.mark_all_as_read(self.user)
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not update notifications: {error}",
            )
            return

        self.refresh_data()
        QMessageBox.information(
            self,
            "Notifications Updated",
            f"Marked {updated_count} notification(s) as read.",
        )

    # ცხრილიდან არჩეული შეტყობინების ID-ს აბრუნებს
    def _selected_notification_id(self):
        row = self.table.currentRow()
        if row < 0 or self.table.item(row, 0) is None:
            return None
        return int(self.table.item(row, 0).text())

    # dropdown-იდან ან ხელით ჩაწერილი ველიდან არჩეულ მიმღების გასაღებს აბრუნებს
    def _selected_recipient_key(self):
        current_index = self.recipient_combo.currentIndex()
        if current_index < 0:
            return None
        current_text = self.recipient_combo.currentText().strip()
        selected_text = self.recipient_combo.itemText(current_index).strip()
        if current_text != selected_text:
            return None
        return self.recipient_combo.itemData(current_index)

    # ჩაწერისას dropdown-ში მხოლოდ შესაბამის მიმღებებს აჩვენებს
    def _show_recipient_suggestions(self, text):
        if self.recipient_combo is None:
            return
        completer = self.recipient_combo.completer()
        if completer is None:
            return
        text = (text or "").strip()
        if not text:
            completer.popup().hide()
            return
        completer.setCompletionPrefix(text)
        completer.complete()

    # Dashboard-ის მენიუში წაუკითხავი შეტყობინებების რაოდენობას აახლებს
    def _refresh_menu_count(self):
        if self.parent_dashboard is not None:
            self.parent_dashboard.update_notifications_menu_count()
