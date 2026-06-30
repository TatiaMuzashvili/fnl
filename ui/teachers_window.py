import os
import sqlite3
# მოდულების იმპორტი მასწავლებლების მართვის ფანჯრისთვის
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QLabel, QTableWidget, QTableWidgetItem, QLineEdit, 
                             QMessageBox, QHeaderView, QDialog, QSpinBox)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon
from database.database_manager import DatabaseManager
from security.passwords import password_policy_error
from services.teacher_generation import seed_teachers
from ui.table_filter_helper import TableFilterController


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR = os.path.join(CURRENT_DIR, "ui_icons")




if not os.path.exists(ICONS_DIR):
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
    ICONS_DIR = os.path.join(CURRENT_DIR, "ui_icons")

# მასწავლებლების მართვის ფანჯრის კლასი
class TeachersWindow(QWidget):
    # კონსტრუქტორი ამზადებს ფორმას, ცხრილს და ტვირთავს მონაცემებს
    def __init__(self, parent_dashboard=None, db_manager=None):
        super().__init__()
        self.parent_dashboard = parent_dashboard
        self.db = db_manager or DatabaseManager()
        
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(25)
        
        self.setup_header_and_form()
        self.setup_table()
        self.load_teachers_data()

    # ქმნის სათაურს და სწრაფი დამატების ფორმას
    def setup_header_and_form(self):
        header_form_layout = QHBoxLayout()
        header_form_layout.setSpacing(15)
        
        title_container = QVBoxLayout()
        title_container.setSpacing(0)
        
        title = QLabel("Teachers Management")
        title.setProperty("role", "page-title")
        
        subtitle = QLabel("View and manage university faculty members.")
        subtitle.setProperty("role", "page-subtitle")
        
        title_container.addWidget(title)
        title_container.addWidget(subtitle)
        header_form_layout.addLayout(title_container)
        header_form_layout.addStretch()
        
        self.inline_form = QWidget()
        form_layout = QHBoxLayout(self.inline_form)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(8)
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Full Name")
        self.name_input.setFixedWidth(180)
        
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Email Address")
        self.email_input.setFixedWidth(180)
        
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Phone Number")
        self.phone_input.setFixedWidth(120)
        
        self.add_inline_btn = QPushButton("+ Add")
        self.add_inline_btn.setCursor(Qt.PointingHandCursor)
        self.add_inline_btn.setProperty("role", "success")
        self.add_inline_btn.clicked.connect(self.add_teacher_inline)
        
        form_layout.addWidget(self.name_input)
        form_layout.addWidget(self.email_input)
        form_layout.addWidget(self.phone_input)
        form_layout.addWidget(self.add_inline_btn)
        
        header_form_layout.addWidget(self.inline_form)
        self.main_layout.addLayout(header_form_layout)

        # Faker-ით მასწავლებლებისა და login ანგარიშების გენერაციის ფორმა
        generation_layout = QHBoxLayout()
        generation_layout.addStretch()
        self.generation_count_input = QSpinBox()
        self.generation_count_input.setRange(1, 100)
        self.generation_count_input.setValue(15)
        self.generation_count_input.setPrefix("Teachers: ")
        self.generation_password_input = QLineEdit("teacher123")
        self.generation_password_input.setPlaceholderText("Generated account password")
        self.generation_password_input.setMinimumWidth(180)
        self.generate_teachers_button = QPushButton("Generate Teachers")
        self.generate_teachers_button.setProperty("role", "success")
        self.generate_teachers_button.clicked.connect(self.generate_teachers)
        generation_layout.addWidget(self.generation_count_input)
        generation_layout.addWidget(self.generation_password_input)
        generation_layout.addWidget(self.generate_teachers_button)
        self.main_layout.addLayout(generation_layout)

    # ქმნის მასწავლებლების ცხრილს და მის სვეტებს
    def setup_table(self):
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Full Name", "Username", "Email", "Phone", "Actions"]
        )
        
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(45) 
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setShowGrid(False)
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 180)
        
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4],
            placeholder="Search teachers by name, username, email...",
        )
        self.main_layout.addLayout(self.table_filter.layout)
        self.main_layout.addWidget(self.table)

    # ბაზიდან ტვირთავს მასწავლებლებს და აჩვენებს ცხრილში
    def load_teachers_data(self):
        self.table.setRowCount(0)
        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT teachers.id,
                       teachers.full_name,
                       teachers.email,
                       teachers.phone,
                       users.username
                FROM teachers
                LEFT JOIN teacher_accounts
                  ON teacher_accounts.teacher_id = teachers.id
                LEFT JOIN users ON users.id = teacher_accounts.user_id
                ORDER BY teachers.id ASC
            """)
            rows = cursor.fetchall()
            conn.close()
            
            for row_idx, row_data in enumerate(rows):
                self.table.insertRow(row_idx)
                
                # 1. ID
                id_item = QTableWidgetItem(str(row_data[0]))
                id_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_idx, 0, id_item)
                
                # 2. Full Name
                name_val = row_data[1] if row_data[1] else "-"
                name_item = QTableWidgetItem(name_val)
                avatar_path = os.path.join(ICONS_DIR, "avatar.png")
                if not os.path.exists(avatar_path): 
                    avatar_path = os.path.join(ICONS_DIR, "teachers.png")
                if os.path.exists(avatar_path):
                    name_item.setIcon(QIcon(avatar_path))
                self.table.setItem(row_idx, 1, name_item)
                
                # 3. Username
                username_item = QTableWidgetItem(row_data[4] or "-")
                self.table.setItem(row_idx, 2, username_item)

                # 4. Email
                email_val = row_data[2] if row_data[2] else "-"
                email_item = QTableWidgetItem(email_val)
                email_path = os.path.join(ICONS_DIR, "email_icon.png")
                if os.path.exists(email_path):
                    email_item.setIcon(QIcon(email_path))
                self.table.setItem(row_idx, 3, email_item)
                
                # 5. Phone
                phone_val = row_data[3] if row_data[3] else "-"
                phone_item = QTableWidgetItem(phone_val)
                phone_path = os.path.join(ICONS_DIR, "phone_icon.png")
                if os.path.exists(phone_path):
                    phone_item.setIcon(QIcon(phone_path))
                self.table.setItem(row_idx, 4, phone_item)
                
                # 6. Actions
                actions_container = QWidget()
                actions_layout = QHBoxLayout(actions_container)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_layout.setSpacing(8)
                actions_layout.setAlignment(Qt.AlignCenter)
                
                # Edit
                edit_btn = QPushButton("Edit")
                edit_btn.setCursor(Qt.PointingHandCursor)
                edit_btn.setFixedSize(70, 30)
                edit_path = os.path.join(ICONS_DIR, "edit.png")
                
                if os.path.exists(edit_path) and os.path.getsize(edit_path) > 0:
                    edit_btn.setIcon(QIcon(edit_path))
                    edit_btn.setIconSize(QSize(14, 14))
                    edit_btn.setText("")
                
                edit_btn.setProperty("role", "table-action")
                edit_btn.clicked.connect(lambda checked, r=row_data: self.edit_teacher_inline(r))
                
                # Delete
                del_btn = QPushButton("Delete")
                del_btn.setCursor(Qt.PointingHandCursor)
                del_btn.setFixedSize(70, 30)
                del_path = os.path.join(ICONS_DIR, "delete.png")
                
                if os.path.exists(del_path) and os.path.getsize(del_path) > 0:
                    del_btn.setIcon(QIcon(del_path))
                    del_btn.setIconSize(QSize(14, 14))
                    del_btn.setText("")
                    
                del_btn.setProperty("role", "table-delete")
                del_btn.clicked.connect(lambda checked, t_id=row_data[0]: self.delete_teacher(t_id))
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(del_btn)
                
                self.table.setCellWidget(row_idx, 5, actions_container)
                
            if self.parent_dashboard:
                self.parent_dashboard.update_dashboard_stats()
            self.table_filter.refresh()
                
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Could not load teachers: {e}")

    # Faker-ით ქმნის მასწავლებლის პროფილებსა და მათ login ანგარიშებს
    def generate_teachers(self):
        password = self.generation_password_input.text().strip()
        if not password:
            QMessageBox.warning(
                self,
                "Validation Error",
                "Generated account password is required.",
            )
            return
        password_error = password_policy_error(password)
        if password_error:
            QMessageBox.warning(self, "Validation Error", password_error)
            return

        teacher_count = self.generation_count_input.value()
        if QMessageBox.question(
            self,
            "Generate Teachers",
            f"Generate {teacher_count} teacher account(s)?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        try:
            teachers = seed_teachers(
                self.db,
                count=teacher_count,
                locale="ka_GE",
                password=password,
            )
        except (sqlite3.Error, ValueError, RuntimeError) as error:
            QMessageBox.critical(
                self,
                "Generation Error",
                f"Could not generate teachers: {error}",
            )
            return

        self.load_teachers_data()
        QMessageBox.information(
            self,
            "Teachers Generated",
            f"Created {len(teachers)} teacher profile(s) and linked login account(s).",
        )

    # ამატებს ახალ მასწავლებელს ზედა ფორმიდან
    def add_teacher_inline(self):
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        phone = self.phone_input.text().strip()
        
        if not name:
            QMessageBox.warning(self, "Validation Error", "Teacher Full Name is required!")
            return
            
        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO teachers (full_name, email, phone) VALUES (?, ?, ?)", (name, email, phone))
            conn.commit()
            conn.close()
            
            self.name_input.clear()
            self.email_input.clear()
            self.phone_input.clear()
            self.load_teachers_data()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Could not save teacher: {e}")

    # ხსნის დიალოგს მასწავლებლის მონაცემების შესაცვლელად
    def edit_teacher_inline(self, teacher_data):
        """დიალოგური ფანჯარა ვერტიკალური Layout-ით, სადაც ინპუტები იშლება სრულ სიგანეზე"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Teacher Details")
        dialog.setFixedWidth(460) 
        
        layout = QVBoxLayout(dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(25, 20, 25, 20)
        
        title = QLabel("Update Faculty Info")
        title.setProperty("role", "dialog-title")
        layout.addWidget(title)
        
        # ლეიბლების და ინპუტების სტილი
        # 1. Full Name ბლოკი
        lbl_name = QLabel("Full Name:")
        lbl_name.setProperty("role", "field-label")
        name_in = QLineEdit(teacher_data[1])
        layout.addWidget(lbl_name)
        layout.addWidget(name_in)
        
        # 2. Email Address ბლოკი 
        lbl_email = QLabel("Email Address:")
        lbl_email.setProperty("role", "field-label")
        email_in = QLineEdit(teacher_data[2])
        layout.addWidget(lbl_email)
        layout.addWidget(email_in)
        
        # 3. Phone Number ბლოკი
        lbl_phone = QLabel("Phone Number:")
        lbl_phone.setProperty("role", "field-label")
        phone_in = QLineEdit(teacher_data[3])
        layout.addWidget(lbl_phone)
        layout.addWidget(phone_in)
        
        # ქვედა დაშორება ღილაკებამდე
        layout.addSpacing(10)
        
        # ღილაკები
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.clicked.connect(dialog.reject)
        
        save_btn = QPushButton("Save Changes")
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setProperty("role", "primary")
        save_btn.clicked.connect(dialog.accept)
        
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
        
        if dialog.exec_() == QDialog.Accepted:
            new_name = name_in.text().strip()
            new_email = email_in.text().strip()
            new_phone = phone_in.text().strip()
            
            if not new_name:
                QMessageBox.warning(self, "Validation Error", "Name cannot be empty!")
                return
                
            try:
                conn = self.db.connect()
                cursor = conn.cursor()
                cursor.execute("UPDATE teachers SET full_name=?, email=?, phone=? WHERE id=?", 
                               (new_name, new_email, new_phone, teacher_data[0]))
                conn.commit()
                conn.close()
                self.load_teachers_data()
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Database Error", f"Could not update teacher: {e}")

    # შლის არჩეულ მასწავლებელს დადასტურების შემდეგ
    def delete_teacher(self, teacher_id):
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirm Delete")
        msg_box.setText("Are you sure you want to delete this teacher?")
        msg_box.setInformativeText("This action cannot be undone.")
        
        delete_button = msg_box.addButton("Delete", QMessageBox.AcceptRole)
        delete_button.setProperty("role", "table-delete")
        
        cancel_button = msg_box.addButton("Cancel", QMessageBox.RejectRole)
        
        msg_box.exec_()
        
        if msg_box.clickedButton() == delete_button:
            try:
                conn = self.db.connect()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM teachers WHERE id=?", (teacher_id,))
                conn.commit()
                conn.close()
                self.load_teachers_data()
            except sqlite3.IntegrityError:
                QMessageBox.warning(
                    self,
                    "Cannot Delete",
                    "This teacher is still linked to a login account, subject, "
                    "availability period, or timetable entry.",
                )
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Database Error", f"Could not delete teacher: {e}")
