import os
import sqlite3
# მოდულების იმპორტი login ფანჯრისთვის
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QFrame, QWidget, QComboBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from database.database_manager import DatabaseManager
from services.auth_service import AuthService
from ui.dashboard_window import DashboardWindow


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR = os.path.join(CURRENT_DIR, "ui_icons")

# ავტორიზაციისა და რეგისტრაციის ფანჯრის კლასი
class LoginWindow(QDialog):
    # კონსტრუქტორი იღებს ავტორიზაციის სერვისს და მონაცემთა ბაზის მენეჯერს
    def __init__(self, auth_service=None, db_manager=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()
        self.auth_service = auth_service or AuthService(self.db)
        self.dashboard = None
        self.logged_in_user = None
        self.logged_in_username = None
        self.user_role = None
        self.is_register_mode = False 
        self.password_visible = False
        
        
        #ფანჯრის პარამეტრები
        self.setWindowTitle("Smart Timetable Generator - Sign In")
        self.setFixedSize(1000, 800)
        self.setWindowFlags(Qt.WindowCloseButtonHint | Qt.WindowMinMaxButtonsHint)
        
        # მთავარი ბექგრაუნდი
        
        # მთავარი ჰორიზონტალური ლეიაუთი
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        
        self.left_panel = QFrame()
        self.left_panel.setFixedWidth(450)
        self.left_panel.setStyleSheet("background-color: #0f172a; border: none;")
        
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.setContentsMargins(40, 0, 40, 0)
        left_layout.setAlignment(Qt.AlignCenter)
        left_layout.setSpacing(10)
        
        # ლოგოს კონტეინერი
        logo_layout = QHBoxLayout()
        logo_layout.setSpacing(12)
        logo_layout.setAlignment(Qt.AlignCenter)
        
        self.logo_label = QLabel()
        logo_pixmap = QPixmap(os.path.join(ICONS_DIR, "logo.png"))
        if not logo_pixmap.isNull():
            self.logo_label.setPixmap(logo_pixmap.scaled(45, 45, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.logo_label.setText("🏫")
            self.logo_label.setStyleSheet("font-size: 35px; color: #ffffff;")
            
        brand_text_layout = QVBoxLayout()
        brand_text_layout.setSpacing(2)
        
        brand = QLabel("UNISCHED")
        brand.setStyleSheet("font-size: 26px; font-weight: 800; letter-spacing: 1px; color: #ffffff; font-family: '.AppleSystemUIFont';")
        
        subtitle = QLabel("University Scheduling")
        subtitle.setStyleSheet("font-size: 12px; color: #475569; font-family: '.AppleSystemUIFont';")
        
        brand_text_layout.addWidget(brand)
        brand_text_layout.addWidget(subtitle)
        
        logo_layout.addWidget(self.logo_label)
        logo_layout.addLayout(brand_text_layout)
        left_layout.addLayout(logo_layout)
        
       
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(80, 60, 80, 60)
        right_layout.setAlignment(Qt.AlignCenter)
        
        form_widget = QWidget()
        form_widget.setFixedWidth(360)
        form_layout = QVBoxLayout(form_widget)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(14)
        
        # სათაურები
        self.title = QLabel("Welcome Back")
        self.title.setStyleSheet("font-size: 28px; font-weight: 700; color: #0f172a; font-family: '.AppleSystemUIFont';")
        self.title.setAlignment(Qt.AlignCenter)
        
        self.subtitle = QLabel("Sign in to manage your university schedules")
        self.subtitle.setStyleSheet("font-size: 14px; color: #64748b; font-family: '.AppleSystemUIFont'; margin-bottom: 15px;")
        self.subtitle.setAlignment(Qt.AlignCenter)
        
        form_layout.addWidget(self.title)
        form_layout.addWidget(self.subtitle)
        
        #Username
        username_label = QLabel("Username")
        username_label.setProperty("role", "field-label")
        form_layout.addWidget(username_label)
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Enter your username")
        form_layout.addWidget(self.username_input)
        
        #Password სათაურის ზონა 
        pass_label_layout = QHBoxLayout()
        pass_lbl = QLabel("Password")
        pass_lbl.setProperty("role", "field-label")
        
        self.toggle_view_btn = QPushButton("Show")
        self.toggle_view_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_view_btn.setProperty("role", "link")
        self.toggle_view_btn.clicked.connect(self.toggle_password_visibility)
        
        pass_label_layout.addWidget(pass_lbl)
        pass_label_layout.addStretch()
        pass_label_layout.addWidget(self.toggle_view_btn)
        form_layout.addLayout(pass_label_layout)
        
        # პაროლის ინპუტი
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("••••••••")
        form_layout.addWidget(self.password_input)

        self.confirm_pass_lbl = QLabel("Confirm Password")
        self.confirm_pass_lbl.setProperty("role", "field-label")
        self.confirm_password_input = QLineEdit()
        self.confirm_password_input.setEchoMode(QLineEdit.Password)
        self.confirm_password_input.setPlaceholderText("••••••••")
        self.confirm_pass_lbl.hide()
        self.confirm_password_input.hide()
        form_layout.addWidget(self.confirm_pass_lbl)
        form_layout.addWidget(self.confirm_password_input)

        # საჯარო რეგისტრაციის როლის არჩევა
        self.role_label = QLabel("Account Type")
        self.role_label.setProperty("role", "field-label")
        self.role_combo = QComboBox()
        self.role_combo.addItems(
            ["Viewer", "Student", "Teacher", "Scheduler Manager"]
        )
        self.role_combo.currentTextChanged.connect(self.update_registration_fields)
        self.role_label.hide()
        self.role_combo.hide()
        form_layout.addWidget(self.role_label)
        form_layout.addWidget(self.role_combo)

        # მასწავლებელი უკვე არსებულ პროფილს ირჩევს
        self.teacher_profile_label = QLabel("Teacher Profile")
        self.teacher_profile_label.setProperty("role", "field-label")
        self.teacher_profile_combo = QComboBox()
        self.teacher_profile_label.hide()
        self.teacher_profile_combo.hide()
        form_layout.addWidget(self.teacher_profile_label)
        form_layout.addWidget(self.teacher_profile_combo)

        # სტუდენტის პროფილის მონაცემები
        self.full_name_input = QLineEdit()
        self.full_name_input.setPlaceholderText("Full Name")
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Email Address")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Phone Number (optional)")
        self.full_name_input.hide()
        self.email_input.hide()
        self.phone_input.hide()
        form_layout.addWidget(self.full_name_input)
        form_layout.addWidget(self.email_input)
        form_layout.addWidget(self.phone_input)
        
        self.error_label = QLabel("")
        self.error_label.setAlignment(Qt.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.setMinimumHeight(32)
        self.error_label.setStyleSheet("font-size: 13px; font-weight: 500;")
        form_layout.addWidget(self.error_label)
        
        form_layout.addSpacing(10)
        
        #Sign In ღილაკი
        self.submit_btn = QPushButton("Sign In")
        self.submit_btn.setCursor(Qt.PointingHandCursor)
        self.submit_btn.setMinimumHeight(44)
        self.submit_btn.setProperty("role", "primary")
        self.submit_btn.clicked.connect(self.handle_submit)
        form_layout.addWidget(self.submit_btn)
        
        #რეგისტრაციის ლინკი
        self.toggle_btn = QPushButton("Don't have an account? Register")
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.setProperty("role", "link")
        self.toggle_btn.clicked.connect(self.toggle_mode)
        form_layout.addWidget(self.toggle_btn)
        
        right_layout.addWidget(form_widget)
        
        # პანელების გაერთიანება
        main_layout.addWidget(self.left_panel)
        main_layout.addWidget(right_container)

        
        self.password_input.returnPressed.connect(self.handle_submit)
        self.confirm_password_input.returnPressed.connect(self.handle_submit)
        self.username_input.returnPressed.connect(self.handle_submit)

    # logout-ის შემდეგ აბრუნებს login ფანჯარას საწყის მდგომარეობაში
    def show_login_after_logout(self):
        self.logged_in_user = None
        self.logged_in_username = None
        self.user_role = None
        self.dashboard = None
        self.password_input.clear()
        self.confirm_password_input.clear()
        self.error_label.clear()

        if self.password_visible:
            self.toggle_password_visibility()

        if self.is_register_mode:
            self.toggle_mode()

        self.show()
        self.raise_()
        self.activateWindow()
        self.username_input.setFocus()

    # პაროლის ჩვენებისა და დამალვის ფუნქცია
    def toggle_password_visibility(self):
        self.password_visible = not self.password_visible
        if self.password_visible:
            self.password_input.setEchoMode(QLineEdit.Normal)
            self.confirm_password_input.setEchoMode(QLineEdit.Normal)
            self.toggle_view_btn.setText("Hide")
        else:
            self.password_input.setEchoMode(QLineEdit.Password)
            self.confirm_password_input.setEchoMode(QLineEdit.Password)
            self.toggle_view_btn.setText("Show")

    # ცვლის login და register რეჟიმებს შორის
    def toggle_mode(self):
        self.error_label.clear()
        self.username_input.clear()
        self.password_input.clear()
        self.confirm_password_input.clear()
        self.full_name_input.clear()
        self.email_input.clear()
        self.phone_input.clear()
        self.is_register_mode = not self.is_register_mode
        if self.is_register_mode:
            self.title.setText("Create an Account")
            self.subtitle.setText("Sign up to access the timetable system")
            self.submit_btn.setText("Register")
            self.toggle_btn.setText("Already have an account? Sign In")
            self.confirm_pass_lbl.show()
            self.confirm_password_input.show()
            self.role_label.show()
            self.role_combo.show()
            self.update_registration_fields()
        else:
            self.title.setText("Welcome Back")
            self.subtitle.setText("Sign in to manage your university schedules")
            self.submit_btn.setText("Sign In")
            self.toggle_btn.setText("Don't have an account? Register")
            self.confirm_pass_lbl.hide()
            self.confirm_password_input.hide()
            self.role_label.hide()
            self.role_combo.hide()
            self.teacher_profile_label.hide()
            self.teacher_profile_combo.hide()
            self.full_name_input.hide()
            self.email_input.hide()
            self.phone_input.hide()

    # როლის მიხედვით სტუდენტის ველებს ან მასწავლებლის პროფილის არჩევას აჩვენებს
    def update_registration_fields(self, _selected_role=None):
        selected_role = self.role_combo.currentText()
        is_student = self.is_register_mode and selected_role == "Student"
        is_teacher = self.is_register_mode and selected_role == "Teacher"
        self.full_name_input.setVisible(is_student)
        self.email_input.setVisible(is_student)
        self.phone_input.setVisible(is_student)
        self.teacher_profile_label.setVisible(is_teacher)
        self.teacher_profile_combo.setVisible(is_teacher)
        if is_teacher:
            self.load_available_teacher_profiles()

    # რეგისტრაციისთვის მხოლოდ ანგარიშის გარეშე დარჩენილ მასწავლებლებს ტვირთავს
    def load_available_teacher_profiles(self):
        self.teacher_profile_combo.clear()
        self.teacher_profile_combo.addItem("Select Teacher", None)
        conn = self.db.connect()
        try:
            rows = conn.execute(
                """
                SELECT teachers.id, teachers.full_name
                FROM teachers
                LEFT JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = teachers.id
                LEFT JOIN pending_registrations
                  ON pending_registrations.teacher_id = teachers.id
                WHERE teacher_accounts.user_id IS NULL
                  AND pending_registrations.id IS NULL
                ORDER BY teachers.id ASC
                """
            ).fetchall()
        except sqlite3.Error as error:
            self.show_status(f"Could not load teacher profiles: {error}")
            return
        finally:
            conn.close()

        for teacher_id, teacher_name in rows:
            self.teacher_profile_combo.addItem(teacher_name, teacher_id)

    def show_status(self, message, success=False):
        color = "#22c55e" if success else "#ef4444"
        self.error_label.setStyleSheet(
            f"color: {color}; font-size: 13px; font-weight: 500;"
        )
        self.error_label.setText(message)

    # ამუშავებს Sign In/Register ღილაკის დაჭერას
    def handle_submit(self):
        self.error_label.clear()
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
            
        if self.is_register_mode:
            confirm_password = self.confirm_password_input.text().strip()
            if not username or not password or not confirm_password:
                self.show_status("All fields are required!")
                return

            if password != confirm_password:
                self.show_status("Passwords do not match!")
                return

            role = self.role_combo.currentText()
            full_name = self.full_name_input.text().strip()
            email = self.email_input.text().strip()
            phone = self.phone_input.text().strip()
            teacher_id = self.teacher_profile_combo.currentData()
            if role == "Student" and (not full_name or not email):
                self.show_status("Full name and email are required for this role.")
                return
            if role == "Teacher" and teacher_id is None:
                self.show_status("Select your existing teacher profile.")
                return

            if self.auth_service.register(
                username,
                password,
                role,
                full_name or None,
                email or None,
                phone or None,
                teacher_id,
            ):
                requires_approval = self.auth_service.last_requires_approval
                self.toggle_mode()
                if requires_approval:
                    self.show_status(
                        "Registration request sent to an Admin for approval.",
                        success=True,
                    )
                else:
                    self.show_status(
                        "Registration successful! You can now log in.",
                        success=True
                    )
            else:
                self.show_status(
                    self.auth_service.last_error or "Registration failed."
                )
        else:
            if not username or not password:
                self.show_status("All fields are required!")
                return

            user = self.auth_service.login(username, password)
            if user:
                self.logged_in_user = user
                self.logged_in_username = user.username
                self.user_role = user.role
                self.dashboard = DashboardWindow(
                    user,
                    db_manager=self.db,
                    logout_callback=self.show_login_after_logout
                )
                self.dashboard.show()
                self.hide()
            else:
                self.show_status("Invalid username or password.")
