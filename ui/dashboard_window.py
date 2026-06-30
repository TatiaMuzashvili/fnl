import os
import sqlite3

# მოდულების იმპორტი Dashboard ფანჯრისთვის
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QFrame, QStackedWidget, QMessageBox,
                             QDialog, QLineEdit, QComboBox)

from database.database_manager import DatabaseManager
from models.user import Admin, SchedulerManager, StudentUser, TeacherUser, ViewerUser
from services.auth_service import AuthService
from services.notification_service import NotificationService
from services.pdf_exporter import PdfExporter
from ui.admin_analytics_window import AdminAnalyticsWindow
from ui.my_lectures_window import MyLecturesWindow
from ui.notifications_window import NotificationsWindow
from ui.registration_requests_window import RegistrationRequestsWindow
from ui.rooms_window import RoomsWindow
from ui.score_alerts_window import ScoreAlertsWindow
from ui.scores_window import ScoresWindow
from ui.settings_window import SettingsWindow
from ui.statistics_window import StatisticsWindow
from ui.students_window import StudentsWindow
from ui.subject_groups_window import SubjectGroupsWindow
from ui.subjects_window import SubjectsWindow
from ui.teacher_availability_window import TeacherAvailabilityWindow
from ui.teachers_window import TeachersWindow
from ui.timetable_generator_window import TimetableGeneratorWindow
from ui.timetable_viewer_window import TimetableWindow
from ui.viewer_portal_window import ViewerPortalWindow


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR = os.path.join(CURRENT_DIR, "ui_icons")


# მთავარი Dashboard ფანჯრის კლასი
class DashboardWindow(QWidget):
    # კონსტრუქტორი იღებს მომხმარებელს, როლს, ბაზას და logout callback-ს
    def __init__(self, user=None, username="User", role="Admin", db_manager=None, logout_callback=None):
        super().__init__()
        self.setWindowTitle("UniSched - Premium System Dashboard")
        self.resize(1150, 720)

        self.user = user
        self.username = user.username if user else (username or "User")
        self.role = user.role if user else (role or "Admin")
        self.db = db_manager or DatabaseManager()
        self.current_user = user or self._build_current_user()
        self.logout_callback = logout_callback
        self.page_indices = {}
        self.sidebar_buttons = {}

        # მთავარი ჰორიზონტალური ლეიაუთი
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        #1.გვერდითა მენიუს აწყობა (Sidebar)
        self.setup_sidebar()
        #2.მარჯვენა მთავარი კონტენტის არეალის შექმნა
        self.setup_main_content()
        self.setLayout(self.main_layout)

    # ქმნის შესაბამის მომხმარებლის ობიექტს როლის მიხედვით
    def _build_current_user(self):
        if self.role == "Scheduler Manager":
            return SchedulerManager(None, self.username, self.role)
        if self.role == "Teacher":
            return TeacherUser(None, self.username, self.role)
        if self.role == "Student":
            return StudentUser(None, self.username, self.role)
        if self.role == "Viewer":
            return ViewerUser(None, self.username, self.role)
        return Admin(None, self.username, "Admin")

    # აწყობს მარცხენა გვერდით მენიუს
    def setup_sidebar(self):
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(270)
        self.sidebar.setStyleSheet("""
            QFrame { background-color: #0f172a; border: none; }
            QLabel { color: #f8fafc; }
            QPushButton {
                color: #94a3b8;
                background-color: transparent;
                border: none;
                border-radius: 8px;
                text-align: left;
                padding: 12px 20px;
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton:hover { background-color: #1e293b; color: #ffffff; }
        """)

        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(20, 30, 20, 20)
        sidebar_layout.setSpacing(8)

        # ლოგოს სექცია
        logo_layout = QHBoxLayout()
        logo_layout.setSpacing(12)

        self.logo_label = QLabel()
        logo_pixmap = QPixmap(os.path.join(ICONS_DIR, "logo.png"))
        if not logo_pixmap.isNull():
            self.logo_label.setPixmap(logo_pixmap.scaled(35, 35, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.logo_label.setText("U")

        brand_text_layout = QVBoxLayout()
        brand = QLabel("UNISCHED")
        brand.setStyleSheet("font-size: 20px; font-weight: 800; letter-spacing: 1px; color: #ffffff;")
        subtitle = QLabel("University Scheduling")
        subtitle.setStyleSheet("font-size: 10px; color: #475569;")
        brand_text_layout.addWidget(brand)
        brand_text_layout.addWidget(subtitle)

        logo_layout.addWidget(self.logo_label)
        logo_layout.addLayout(brand_text_layout)
        logo_layout.addStretch()

        sidebar_layout.addLayout(logo_layout)
        sidebar_layout.addSpacing(25)

        for text, icon_file, method in self._menu_items():
            btn = QPushButton(f"   {self._menu_display_text(text)}")
            icon_path = os.path.join(ICONS_DIR, icon_file)
            btn.setIcon(QIcon(icon_path))
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(method)
            self.sidebar_buttons[text] = btn
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()
        sidebar_layout.addWidget(self._create_profile_box())

        logout_btn = QPushButton("Logout")
        logout_btn.setStyleSheet("""
            QPushButton { background-color: #1e293b; color: #f1f5f9; text-align: center; font-weight: 600; padding: 12px; }
            QPushButton:hover { background-color: #ef4444; color: white; }
        """)
        logout_btn.setCursor(Qt.PointingHandCursor)
        logout_btn.clicked.connect(self.handle_logout)
        sidebar_layout.addWidget(logout_btn)

        self.main_layout.addWidget(self.sidebar)

    # logout ღილაკის დაჭერისას აბრუნებს მომხმარებელს login ფანჯარაზე
    def handle_logout(self):
        if self.logout_callback:
            self.logout_callback()
        self.close()

    # მენიუს ღილაკები
    def _menu_items(self):
        items = []
        if self.current_user.can_manage_data():
            items.extend([
                ("Teachers Management", "teachers.png", self.show_teachers_page),
                ("Teacher Availability", "teachers.png", self.show_teacher_availability_page),
                ("Students Management", "groups.png", self.show_students_page),
                ("Subject Groups", "groups.png", self.show_subject_groups_page),
                ("Buildings/Rooms", "rooms.png", self.show_rooms_page),
                ("Subjects Management", "subjects.png", self.show_subjects_page),
            ])

        if isinstance(self.current_user, Admin):
            items.extend(
                [
                    (
                        "Registration Requests",
                        "avatar.png",
                        self.show_registration_requests_page,
                    ),
                    ("Score Alerts", "subjects.png", self.show_score_alerts_page),
                    ("Admin Analytics", "timetable.png", self.show_admin_analytics_page),
                    ("User Accounts", "avatar.png", self.open_user_account_dialog),
                ]
            )

        if self.current_user.can_view_own_lectures():
            items.append(
                ("My Lectures", "timetable.png", self.show_my_lectures_page)
            )

        if self.current_user.can_view_scores():
            items.append(("Scores", "subjects.png", self.show_scores_page))

        if self.current_user.can_view_public_schedule():
            items.append(
                ("University Schedule", "timetable.png", self.show_viewer_portal_page)
            )

        if self.current_user.can_generate_timetable():
            items.extend([
                ("Timetable Generator", "timetable.png", self.show_generator_page),
                ("Timetable Viewer", "timetable.png", self.show_timetable_page),
            ])

        if self.current_user.can_view_statistics():
            items.append(
                ("Statistics", "timetable.png", self.show_statistics_page)
            )

        if self.current_user.can_export_timetable_pdf():
            items.append(
                ("PDF Export", "timetable.png", self.show_pdf_export_page)
            )

        items.append(("Notifications", "avatar.png", self.show_notifications_page))
        items.append(("Settings", "avatar.png", self.show_settings_page))
        return items

    # მენიუს ტექსტს საჭიროების შემთხვევაში მიმდინარე მთვლელით აბრუნებს
    def _menu_display_text(self, text):
        if text == "Score Alerts":
            return f"Score Alerts ({self.get_pending_score_alert_count()})"
        if text == "Notifications":
            return f"Notifications ({self.get_unread_notification_count()})"
        return text

    # ადმინისტრატორის მენიუში Pending ქულის გაფრთხილებების რაოდენობას ითვლის
    def get_pending_score_alert_count(self):
        conn = self.db.connect()
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM score_alerts WHERE status = 'Pending'"
            ).fetchone()[0]
        except sqlite3.Error:
            return 0
        finally:
            conn.close()

    # Score Alerts ღილაკს ახალი Pending რაოდენობით ანახლებს
    def update_score_alerts_menu_count(self):
        button = self.sidebar_buttons.get("Score Alerts")
        if button is not None:
            button.setText(f"   {self._menu_display_text('Score Alerts')}")

    # მენიუში წაუკითხავი შეტყობინებების რაოდენობას ითვლის
    def get_unread_notification_count(self):
        try:
            return NotificationService(self.db).get_unread_count(self.current_user)
        except sqlite3.Error:
            return 0

    # Notifications ღილაკს ახალი წაუკითხავი რაოდენობით ანახლებს
    def update_notifications_menu_count(self):
        button = self.sidebar_buttons.get("Notifications")
        if button is not None:
            button.setText(f"   {self._menu_display_text('Notifications')}")

    # მხოლოდ ადმინისტრატორისთვის ხსნის ახალი მომხმარებლის შექმნის დიალოგს
    def open_user_account_dialog(self):
        if not isinstance(self.current_user, Admin):
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Create User Account")
        dialog.setMinimumWidth(420)
        layout = QVBoxLayout(dialog)
        layout.setSpacing(10)

        title = QLabel("Create User Account")
        title.setProperty("role", "dialog-title")
        username_input = QLineEdit()
        username_input.setPlaceholderText("Username")
        password_input = QLineEdit()
        password_input.setEchoMode(QLineEdit.Password)
        password_input.setPlaceholderText("Password")
        confirm_input = QLineEdit()
        confirm_input.setEchoMode(QLineEdit.Password)
        confirm_input.setPlaceholderText("Confirm Password")
        role_combo = QComboBox()
        role_combo.addItems(DatabaseManager.ALLOWED_ROLES)

        teacher_label = QLabel("Existing Teacher Profile")
        teacher_label.setProperty("role", "field-label")
        teacher_combo = QComboBox()
        student_name_input = QLineEdit()
        student_name_input.setPlaceholderText("Student Full Name")
        student_email_input = QLineEdit()
        student_email_input.setPlaceholderText("Student Email")
        student_phone_input = QLineEdit()
        student_phone_input.setPlaceholderText("Student Phone (optional)")
        teacher_label.hide()
        teacher_combo.hide()
        student_name_input.hide()
        student_email_input.hide()
        student_phone_input.hide()

        status_label = QLabel("")
        status_label.setWordWrap(True)
        status_label.setStyleSheet("color: #ef4444;")

        layout.addWidget(title)
        layout.addWidget(username_input)
        layout.addWidget(password_input)
        layout.addWidget(confirm_input)
        layout.addWidget(role_combo)
        layout.addWidget(teacher_label)
        layout.addWidget(teacher_combo)
        layout.addWidget(student_name_input)
        layout.addWidget(student_email_input)
        layout.addWidget(student_phone_input)
        layout.addWidget(status_label)

        button_layout = QHBoxLayout()
        cancel_button = QPushButton("Cancel")
        create_button = QPushButton("Create Account")
        create_button.setProperty("role", "primary")
        cancel_button.clicked.connect(dialog.reject)
        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(create_button)
        layout.addLayout(button_layout)

        # ანგარიშის გარეშე დარჩენილ მასწავლებლებს არჩევის სიაში ტვირთავს
        def load_unlinked_teachers():
            teacher_combo.clear()
            teacher_combo.addItem("Select Teacher", None)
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
                status_label.setText(f"Could not load teachers: {error}")
                return
            finally:
                conn.close()

            for teacher_id, teacher_name in rows:
                teacher_combo.addItem(teacher_name, teacher_id)

        # არჩეული როლის შესაბამის პროფილის ველებს აჩვენებს
        def update_role_fields(_selected_role=None):
            role = role_combo.currentText()
            is_teacher = role == "Teacher"
            is_student = role == "Student"
            teacher_label.setVisible(is_teacher)
            teacher_combo.setVisible(is_teacher)
            student_name_input.setVisible(is_student)
            student_email_input.setVisible(is_student)
            student_phone_input.setVisible(is_student)
            if is_teacher:
                load_unlinked_teachers()

        role_combo.currentTextChanged.connect(update_role_fields)
        update_role_fields()

        # ამოწმებს ველებს და ანგარიშს მიმდინარე ადმინისტრატორის სახელით ქმნის
        def create_account():
            username = username_input.text().strip()
            password = password_input.text().strip()
            confirmation = confirm_input.text().strip()
            if not username or not password or not confirmation:
                status_label.setText("All fields are required.")
                return
            if password != confirmation:
                status_label.setText("Passwords do not match.")
                return

            role = role_combo.currentText()
            teacher_id = teacher_combo.currentData()
            student_name = student_name_input.text().strip()
            student_email = student_email_input.text().strip()
            student_phone = student_phone_input.text().strip()
            if role == "Teacher" and teacher_id is None:
                status_label.setText("Select an existing teacher profile.")
                return
            if role == "Student" and (not student_name or not student_email):
                status_label.setText("Student full name and email are required.")
                return

            auth_service = AuthService(self.db)
            if auth_service.create_account(
                username,
                password,
                role,
                self.current_user,
                full_name=student_name or None,
                email=student_email or None,
                phone=student_phone or None,
                teacher_id=teacher_id,
            ):
                if self.teachers_page is not None:
                    self.teachers_page.load_teachers_data()
                if self.students_page is not None:
                    self.students_page.load_students()
                QMessageBox.information(
                    dialog,
                    "Success",
                    "User account created successfully.",
                )
                dialog.accept()
            else:
                status_label.setText(
                    auth_service.last_error or "Could not create user account."
                )

        create_button.clicked.connect(create_account)
        dialog.exec_()

    # მომხმარებლის პროფილის ბარათი 
    def _create_profile_box(self):
        profile_box = QFrame()
        profile_box.setStyleSheet("background-color: #1e293b; border-radius: 10px; padding: 12px; margin-bottom: 5px;")
        profile_layout = QHBoxLayout(profile_box)
        profile_layout.setSpacing(12)

        avatar_label = QLabel()
        avatar_pixmap = QPixmap(os.path.join(ICONS_DIR, "avatar.png"))
        if not avatar_pixmap.isNull():
            avatar_label.setPixmap(avatar_pixmap.scaled(38, 38, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            avatar_label.setText("User")

        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        name_label = QLabel(self.username)
        name_label.setStyleSheet("font-weight: 600; font-size: 13px; color: #f8fafc;")
        role_label = QLabel(self.role)
        role_label.setStyleSheet("font-size: 11px; color: #38bdf8; font-weight: 600;")
        text_box.addWidget(name_label)
        text_box.addWidget(role_label)

        profile_layout.addWidget(avatar_label)
        profile_layout.addLayout(text_box)
        profile_layout.addStretch()
        return profile_box

    # ქმნის მარჯვენა მთავარ კონტენტს და ყველა გვერდს
    def setup_main_content(self):
        self.content_area = QFrame()
        self.content_area.setObjectName("contentArea")
        self.content_area.setStyleSheet("""
            QFrame#contentArea {
                background-color: #ffffff;
                border: none;
            }
        """)

        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(45, 45, 45, 45)

        self.stacked_widget = QStackedWidget()
        self.home_view = self._create_home_view()

        # თითოეული როლისთვის მხოლოდ ნებადართულ გვერდებს ქმნის
        self.teachers_page = None
        self.teacher_availability_page = None
        self.students_page = None
        self.subject_groups_page = None
        self.rooms_page = None
        self.subjects_page = None
        self.generator_page = None
        self.timetable_page = None
        self.statistics_page = None
        self.my_lectures_page = None
        self.scores_page = None
        self.score_alerts_page = None
        self.admin_analytics_page = None
        self.registration_requests_page = None
        self.viewer_portal_page = None
        self.pdf_export_page = None
        self.notifications_page = NotificationsWindow(
            self.current_user,
            db_manager=self.db,
            parent_dashboard=self,
        )
        self.settings_page = SettingsWindow(
            self.current_user,
            db_manager=self.db,
        )
        if self.current_user.can_manage_data():
            self.teachers_page = TeachersWindow(
                parent_dashboard=self,
                db_manager=self.db,
            )
            self.teacher_availability_page = TeacherAvailabilityWindow(
                db_manager=self.db
            )
            self.students_page = StudentsWindow(
                parent_dashboard=self,
                db_manager=self.db,
            )
            self.subject_groups_page = SubjectGroupsWindow(
                parent_dashboard=self,
                db_manager=self.db,
            )
            self.rooms_page = RoomsWindow(
                parent_dashboard=self,
                db_manager=self.db,
            )
            self.subjects_page = SubjectsWindow(
                db_manager=self.db,
                parent_dashboard=self,
            )

        if self.current_user.can_generate_timetable():
            self.generator_page = TimetableGeneratorWindow(
                db_manager=self.db,
                parent_dashboard=self,
            )
            self.timetable_page = TimetableWindow(db_manager=self.db)

        if self.current_user.can_view_statistics():
            self.statistics_page = StatisticsWindow(db_manager=self.db)

        if self.current_user.can_view_own_lectures():
            self.my_lectures_page = MyLecturesWindow(
                self.current_user,
                db_manager=self.db,
            )
        if self.current_user.can_view_scores():
            self.scores_page = ScoresWindow(
                self.current_user,
                db_manager=self.db,
            )
        if isinstance(self.current_user, Admin):
            self.registration_requests_page = RegistrationRequestsWindow(
                self.current_user,
                parent_dashboard=self,
                db_manager=self.db,
            )
            self.score_alerts_page = ScoreAlertsWindow(
                self.current_user,
                db_manager=self.db,
                parent_dashboard=self,
            )
            self.admin_analytics_page = AdminAnalyticsWindow(db_manager=self.db)
        if self.current_user.can_view_public_schedule():
            self.viewer_portal_page = ViewerPortalWindow(db_manager=self.db)
        if self.current_user.can_export_timetable_pdf():
            self.pdf_export_page = self._create_pdf_export_page()

        self._add_page("home", self.home_view)
        optional_pages = (
            ("teachers", self.teachers_page),
            ("teacher_availability", self.teacher_availability_page),
            ("students", self.students_page),
            ("subject_groups", self.subject_groups_page),
            ("rooms", self.rooms_page),
            ("subjects", self.subjects_page),
            ("generator", self.generator_page),
            ("timetable", self.timetable_page),
            ("statistics", self.statistics_page),
            ("my_lectures", self.my_lectures_page),
            ("scores", self.scores_page),
            ("score_alerts", self.score_alerts_page),
            ("admin_analytics", self.admin_analytics_page),
            ("registration_requests", self.registration_requests_page),
            ("viewer_portal", self.viewer_portal_page),
            ("pdf_export", self.pdf_export_page),
            ("notifications", self.notifications_page),
            ("settings", self.settings_page),
        )
        for page_name, page_widget in optional_pages:
            if page_widget is not None:
                self._add_page(page_name, page_widget)

        self.content_layout.addWidget(self.stacked_widget)
        self.main_layout.addWidget(self.content_area)
        self.update_dashboard_stats()
        if self.viewer_portal_page is not None:
            self._show_page("viewer_portal")
        elif self.current_user.can_view_own_lectures():
            self._show_page("my_lectures")

    # ქმნის საწყის გვერდს სტატისტიკური ბარათებით
    def _create_home_view(self):
        home_view = QWidget()
        home_layout = QVBoxLayout(home_view)
        home_layout.setContentsMargins(0, 0, 0, 0)

        welcome = QLabel(f"Welcome back, {self.username}!")
        welcome.setStyleSheet("font-size: 28px; font-weight: 700; color: #0f172a;")
        sub_welcome = QLabel(f"Role: {self.role}")
        sub_welcome.setStyleSheet("font-size: 14px; color: #64748b; margin-top: 4px; margin-bottom: 30px;")

        home_layout.addWidget(welcome)
        home_layout.addWidget(sub_welcome)

        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(15)

        self.teacher_card = self.create_stat_card("Total Teachers", "0")
        self.group_card = self.create_stat_card("Subject Groups", "0")
        self.room_card = self.create_stat_card("Assigned Rooms", "0")
        self.timetable_card = self.create_stat_card("Scheduled Lectures", "0")

        stats_layout.addWidget(self.teacher_card)
        stats_layout.addWidget(self.group_card)
        stats_layout.addWidget(self.room_card)
        stats_layout.addWidget(self.timetable_card)

        home_layout.addLayout(stats_layout)

        status_card = QFrame()
        status_card.setStyleSheet("background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 24px; margin-top: 25px;")
        status_layout = QVBoxLayout(status_card)

        status_title = QLabel("System Environment")
        status_title.setStyleSheet("font-size: 16px; font-weight: 600; color: #1e293b;")
        status_desc = QLabel("All modules use system_database.db through the shared DatabaseManager.")
        status_desc.setStyleSheet("font-size: 13px; color: #64748b; margin-top: 8px; line-height: 20px;")

        status_layout.addWidget(status_title)
        status_layout.addWidget(status_desc)
        home_layout.addWidget(status_card)
        home_layout.addStretch()

        return home_view

    # ქმნის PDF ექსპორტის გვერდს
    def _create_pdf_export_page(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        title = QLabel("PDF Export")
        title.setProperty("role", "section-title")
        layout.addWidget(title)

        self.pdf_status_label = QLabel("Export the current timetable to timetable_export.pdf.")
        self.pdf_status_label.setProperty("role", "muted")
        layout.addWidget(self.pdf_status_label)

        self.export_btn = QPushButton("Export Timetable PDF")
        self.export_btn.setMinimumWidth(190)
        self.export_btn.setCursor(Qt.PointingHandCursor)
        self.export_btn.setProperty("role", "primary")
        self.export_btn.clicked.connect(self.export_pdf)
        layout.addWidget(self.export_btn, alignment=Qt.AlignLeft)
        layout.addStretch()

        return widget

    # ამატებს გვერდს stacked widget-ში და ინახავს მის ინდექსს
    def _add_page(self, name, widget):
        self.page_indices[name] = self.stacked_widget.addWidget(widget)

    # ქმნის ერთ სტატისტიკურ ბარათს Dashboard-ის საწყისი გვერდისთვის
    def create_stat_card(self, title, value):
        card = QFrame()
        card.setStyleSheet("background-color: white; border: 1px solid #e2e8f0; border-radius: 10px; padding: 16px;")
        layout = QVBoxLayout(card)
        layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setStyleSheet("color: #64748b; font-size: 12px; font-weight: 500;")

        value_label = QLabel(value)
        value_label.setStyleSheet("color: #0f172a; font-size: 26px; font-weight: 700; margin-top: 2px;")

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        card.value_label = value_label
        return card

    # ბაზიდან იღებს ძირითადი ცხრილების ჩანაწერების რაოდენობას
    def get_stats_counts(self):
        conn = self.db.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM teachers")
            teacher_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM subject_groups")
            group_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM rooms")
            room_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM timetable")
            timetable_count = cursor.fetchone()[0]
            return teacher_count, group_count, room_count, timetable_count
        except sqlite3.Error:
            return 0, 0, 0, 0
        finally:
            conn.close()

    # ანახლებს Dashboard-ის სტატისტიკურ მონაცემებს
    def update_dashboard_stats(self):
        teachers, subject_groups, rooms, timetable = self.get_stats_counts()
        self.teacher_card.value_label.setText(str(teachers))
        self.group_card.value_label.setText(str(subject_groups))
        self.room_card.value_label.setText(str(rooms))
        self.timetable_card.value_label.setText(str(timetable))
        if self.statistics_page is not None:
            self.statistics_page.refresh_data()

    # აჩვენებს არჩეულ გვერდს მისი სახელის მიხედვით
    def _show_page(self, page_name):
        self.stacked_widget.setCurrentIndex(self.page_indices[page_name])

    # აჩვენებს საწყის გვერდს
    def show_home_page(self):
        self._show_page("home")
        self.update_dashboard_stats()

    # აჩვენებს მასწავლებლების გვერდს
    def show_teachers_page(self):
        if self.teachers_page is None:
            return
        self._show_page("teachers")
        self.teachers_page.load_teachers_data()

    # აჩვენებს მასწავლებლების ხელმისაწვდომობის გვერდს
    def show_teacher_availability_page(self):
        if self.teacher_availability_page is None:
            return
        self._show_page("teacher_availability")
        self.teacher_availability_page.refresh_data()

    # აჩვენებს სტუდენტების ნახვისა და Faker გენერაციის გვერდს
    def show_students_page(self):
        if self.students_page is None:
            return
        self._show_page("students")
        self.students_page.refresh_data()

    # აჩვენებს საგნის ჯგუფების მართვის გვერდს
    def show_subject_groups_page(self):
        if self.subject_groups_page is None:
            return
        self._show_page("subject_groups")
        self.subject_groups_page.refresh_data()

    # აჩვენებს ოთახებისა და შენობების გვერდს
    def show_rooms_page(self):
        if self.rooms_page is None:
            return
        self._show_page("rooms")
        self.rooms_page.refresh_building_combos()
        self.rooms_page.load_rooms_data()

    # აჩვენებს საგნების გვერდს
    def show_subjects_page(self):
        if self.subjects_page is None:
            return
        self._show_page("subjects")
        self.subjects_page.refresh_data()

    # აჩვენებს განრიგის გენერატორის გვერდს
    def show_generator_page(self):
        if self.generator_page is None:
            return
        self._show_page("generator")

    # აჩვენებს განრიგის ნახვის გვერდს
    def show_timetable_page(self):
        if self.timetable_page is None:
            return
        self._show_page("timetable")
        self.timetable_page.refresh_data()

    # აჩვენებს სტატისტიკის გვერდს
    def show_statistics_page(self):
        if self.statistics_page is None:
            return
        self._show_page("statistics")
        self.statistics_page.refresh_data()

    # აჩვენებს მასწავლებლის ან სტუდენტის საკუთარ ლექციებს
    def show_my_lectures_page(self):
        if self.my_lectures_page is None:
            return
        self._show_page("my_lectures")
        self.my_lectures_page.refresh_data()

    # აჩვენებს მასწავლებლის შეფასების ან სტუდენტის პირადი ქულების გვერდს
    def show_scores_page(self):
        if self.scores_page is None:
            return
        self._show_page("scores")
        self.scores_page.refresh_data()

    # აჩვენებს ადმინისტრატორის ხელით გადასამოწმებელ ქულის გაფრთხილებებს
    def show_score_alerts_page(self):
        if self.score_alerts_page is None:
            return
        self._show_page("score_alerts")
        self.score_alerts_page.load_alerts()

    # აჩვენებს ადმინისტრატორის ანალიტიკის გვერდს
    def show_admin_analytics_page(self):
        if self.admin_analytics_page is None:
            return
        self._show_page("admin_analytics")
        self.admin_analytics_page.refresh_data()

    # აჩვენებს ადმინისტრატორის დასადასტურებელ რეგისტრაციის მოთხოვნებს
    def show_registration_requests_page(self):
        if self.registration_requests_page is None:
            return
        self._show_page("registration_requests")
        self.registration_requests_page.load_requests()

    # აჩვენებს დამთვალიერებლის მხოლოდ წასაკითხ უნივერსიტეტის პორტალს
    def show_viewer_portal_page(self):
        if self.viewer_portal_page is None:
            return
        self._show_page("viewer_portal")
        self.viewer_portal_page.refresh_data()

    # აჩვენებს PDF ექსპორტის გვერდს
    def show_pdf_export_page(self):
        if self.pdf_export_page is None:
            return
        self._show_page("pdf_export")

    # აჩვენებს შიდა შეტყობინებების გვერდს
    def show_notifications_page(self):
        self._show_page("notifications")
        self.notifications_page.refresh_data()

    # აჩვენებს მომხმარებლის პირადი პარამეტრების გვერდს
    def show_settings_page(self):
        self._show_page("settings")

    # ქმნის და ინახავს PDF ფაილს მიმდინარე განრიგის მიხედვით
    def export_pdf(self):
        try:
            output_path = PdfExporter(self.db).export_timetable()
            self.pdf_status_label.setText(f"Exported to: {output_path}")
            QMessageBox.information(self, "PDF Export", f"Timetable exported to:\n{output_path}")
        except (sqlite3.Error, OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(self, "PDF Export", f"Could not export timetable: {error}")
