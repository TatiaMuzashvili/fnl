from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from database.database_manager import DatabaseManager
from services.auth_service import AuthService


# მომხმარებლის პირადი პარამეტრების ფანჯარა
class SettingsWindow(QWidget):
    # ქმნის პაროლის შეცვლის ფორმას მიმდინარე მომხმარებლისთვის
    def __init__(self, user, db_manager=None):
        super().__init__()
        self.user = user
        self.db = db_manager or DatabaseManager()
        self.auth_service = AuthService(self.db)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        title = QLabel("Settings")
        title.setProperty("role", "section-title")
        subtitle = QLabel("Change your account password.")
        subtitle.setProperty("role", "muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.current_password_input = QLineEdit()
        self.current_password_input.setEchoMode(QLineEdit.Password)
        self.current_password_input.setPlaceholderText("Current password")

        self.new_password_input = QLineEdit()
        self.new_password_input.setEchoMode(QLineEdit.Password)
        self.new_password_input.setPlaceholderText("New password")

        self.confirm_password_input = QLineEdit()
        self.confirm_password_input.setEchoMode(QLineEdit.Password)
        self.confirm_password_input.setPlaceholderText("Confirm new password")

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("role", "muted")

        save_button = QPushButton("Change Password")
        save_button.setProperty("role", "primary")
        save_button.clicked.connect(self.change_password)

        layout.addWidget(QLabel("Current Password:"))
        layout.addWidget(self.current_password_input)
        layout.addWidget(QLabel("New Password:"))
        layout.addWidget(self.new_password_input)
        layout.addWidget(QLabel("Confirm New Password:"))
        layout.addWidget(self.confirm_password_input)
        layout.addWidget(self.status_label)

        button_layout = QHBoxLayout()
        button_layout.addWidget(save_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)
        layout.addStretch()

    # შეყვანილ პაროლებს ამოწმებს და ახალ ჰეშს ბაზაში ინახავს
    def change_password(self):
        current_password = self.current_password_input.text().strip()
        new_password = self.new_password_input.text().strip()
        confirmation = self.confirm_password_input.text().strip()

        self.status_label.setText("")
        if not current_password or not new_password or not confirmation:
            self.status_label.setText("All password fields are required.")
            return
        if new_password != confirmation:
            self.status_label.setText("New passwords do not match.")
            return

        if not self.auth_service.change_password(
            self.user,
            current_password,
            new_password,
        ):
            self.status_label.setText(
                self.auth_service.last_error or "Could not change password."
            )
            return

        self.current_password_input.clear()
        self.new_password_input.clear()
        self.confirm_password_input.clear()
        self.status_label.setText("Password changed successfully.")
        QMessageBox.information(
            self,
            "Password Changed",
            "Your password has been changed successfully.",
        )
