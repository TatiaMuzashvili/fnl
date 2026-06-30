import os
import sqlite3
# მოდულების იმპორტი ოთახებისა და შენობების მართვის ფანჯრისთვის
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QLabel, QTableWidget, QTableWidgetItem, QLineEdit, 
                             QMessageBox, QHeaderView, QDialog, QComboBox, QListView, QStyleFactory)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from database.database_manager import DatabaseManager
from models.room import ROOM_TYPES
from ui.table_filter_helper import TableFilterController


CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR = os.path.join(CURRENT_DIR, "ui_icons")

if not os.path.exists(ICONS_DIR):
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
    ICONS_DIR = os.path.join(CURRENT_DIR, "ui_icons")

# ოთახებისა და შენობების მართვის ფანჯრის კლასი
class RoomsWindow(QWidget):
    # კონსტრუქტორი ქმნის ფორმას, ცხრილს და ტვირთავს ოთახებს
    def __init__(self, parent_dashboard=None, db_manager=None):
        super().__init__()
        self.parent_dashboard = parent_dashboard
        self.db = db_manager or DatabaseManager()
        
        self.ensure_tables_exist()
        
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(25)
        
        self.setup_header_and_form()
        self.setup_table()
        self.load_rooms_data()

    # ამოწმებს, რომ ოთახებისა და შენობების ცხრილები არსებობს
    def ensure_tables_exist(self):
        try:
            self.db.create_tables()
        except sqlite3.Error as e:
            print(f"Error initializing rooms/buildings tables: {e}")

    # ქმნის სათაურს, შენობების ღილაკს და ოთახის დამატების ფორმას
    def setup_header_and_form(self):
        header_container = QVBoxLayout()
        header_container.setSpacing(15)
        
        top_bar = QHBoxLayout()
        title_container = QVBoxLayout()
        title_container.setSpacing(0)
        
        title = QLabel("Rooms & Buildings Management")
        title.setProperty("role", "page-title")
        subtitle = QLabel("Manage university campus buildings and classrooms.")
        subtitle.setProperty("role", "page-subtitle")
        
        title_container.addWidget(title)
        title_container.addWidget(subtitle)
        top_bar.addLayout(title_container)
        top_bar.addStretch()
        
        self.manage_buildings_btn = QPushButton("Manage Buildings")
        self.manage_buildings_btn.setCursor(Qt.PointingHandCursor)
        self.manage_buildings_btn.clicked.connect(self.open_buildings_dialog)
        top_bar.addWidget(self.manage_buildings_btn)
        
        header_container.addLayout(top_bar)
        
        self.inline_form = QWidget()
        form_layout = QHBoxLayout(self.inline_form)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(8)
        
        self.room_input = QLineEdit()
        self.room_input.setPlaceholderText("Room No. (e.g. 304)")
        self.room_input.setFixedWidth(130)
        
       
        fusion_style = QStyleFactory.create("Fusion")
        
        self.building_combo = QComboBox()
        self.building_combo.setStyle(fusion_style)
        self.building_combo.setFixedWidth(170)
        self.building_combo.setView(QListView())
        self.refresh_building_combos()
        
        self.capacity_input = QLineEdit()
        self.capacity_input.setPlaceholderText("Capacity")
        self.capacity_input.setFixedWidth(90)
        
        self.type_combo = QComboBox()
        self.type_combo.setStyle(fusion_style)
        self.type_combo.addItems(ROOM_TYPES)
        self.type_combo.setFixedWidth(150)
        self.type_combo.setView(QListView())
        
        
        self.add_room_btn = QPushButton("+ Add")
        self.add_room_btn.setCursor(Qt.PointingHandCursor)
        self.add_room_btn.setProperty("role", "success")
        self.add_room_btn.clicked.connect(self.add_room_inline)
        
        form_layout.addWidget(self.room_input)
        form_layout.addWidget(self.building_combo)
        form_layout.addWidget(self.capacity_input)
        form_layout.addWidget(self.type_combo)
        form_layout.addWidget(self.add_room_btn)
        
        header_container.addWidget(self.inline_form, alignment=Qt.AlignRight)
        self.main_layout.addLayout(header_container)

    # ანახლებს შენობების სიას combo box-ში
    def refresh_building_combos(self):
        self.building_combo.clear()
        self.building_combo.addItem("Select Building", None)
        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM buildings ORDER BY id ASC")
            for b_id, b_name in cursor.fetchall():
                self.building_combo.addItem(b_name, b_id)
            conn.close()
        except sqlite3.Error as e:
            print(f"Error loading buildings into combo: {e}")

    # ქმნის ოთახების ცხრილს
    def setup_table(self):
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "Room Number", "Building", "Capacity", "Room Type", "Actions"])
        
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(45) 
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setShowGrid(False)
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for i in range(1, 5):
            header.setSectionResizeMode(i, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 180) 
        
        self.table_filter = TableFilterController(
            self.table,
            searchable_columns=[0, 1, 2, 3, 4],
            filters=[
                {
                    "label": "Building:",
                    "column": 2,
                    "all_label": "All Buildings",
                    "contains": False,
                },
                {
                    "label": "Type:",
                    "column": 4,
                    "all_label": "All Types",
                    "contains": False,
                },
            ],
            placeholder="Search rooms by number, building, type...",
        )
        self.main_layout.addLayout(self.table_filter.layout)
        self.main_layout.addWidget(self.table)

    # ბაზიდან ტვირთავს ოთახებს და აჩვენებს ცხრილში
    def load_rooms_data(self):
        self.table.setRowCount(0)
        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT r.id, r.room_number, b.name, r.capacity, r.room_type, r.building_id 
                FROM rooms r 
                LEFT JOIN buildings b ON r.building_id = b.id
                ORDER BY r.id ASC
            """)
            rows = cursor.fetchall()
            conn.close()
            
            for row_idx, row_data in enumerate(rows):
                self.table.insertRow(row_idx)
                
                for col_idx in range(5):
                    val = str(row_data[col_idx]) if row_data[col_idx] is not None else "-"
                    item = QTableWidgetItem(val)
                    if col_idx == 0:
                        item.setTextAlignment(Qt.AlignCenter)
                    elif col_idx == 1:
                        icon_path = os.path.join(ICONS_DIR, "rooms.png")
                        if os.path.exists(icon_path):
                            item.setIcon(QIcon(icon_path))
                    self.table.setItem(row_idx, col_idx, item)
                
                actions_container = QWidget()
                actions_layout = QHBoxLayout(actions_container)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_layout.setSpacing(8)
                actions_layout.setAlignment(Qt.AlignCenter)
                
                edit_btn = QPushButton()
                edit_btn.setFixedSize(70, 30)
                edit_btn.setCursor(Qt.PointingHandCursor)
                edit_path = os.path.join(ICONS_DIR, "edit.png")
                if os.path.exists(edit_path) and os.path.getsize(edit_path) > 0: edit_btn.setIcon(QIcon(edit_path))
                else: edit_btn.setText("Edit")
                edit_btn.setProperty("role", "table-action")
                edit_btn.clicked.connect(lambda checked, r=row_data: self.edit_room_inline(r))
                
                del_btn = QPushButton()
                del_btn.setFixedSize(70, 30)
                del_btn.setCursor(Qt.PointingHandCursor)
                del_path = os.path.join(ICONS_DIR, "delete.png")
                if os.path.exists(del_path) and os.path.getsize(del_path) > 0: del_btn.setIcon(QIcon(del_path))
                else: del_btn.setText("Delete")
                del_btn.setProperty("role", "table-delete")
                del_btn.clicked.connect(lambda checked, r_id=row_data[0]: self.delete_room(r_id))
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(del_btn)
                self.table.setCellWidget(row_idx, 5, actions_container)
                
            if self.parent_dashboard:
                self.parent_dashboard.update_dashboard_stats()
            self.table_filter.refresh()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Could not load rooms: {e}")

    # ამატებს ახალ ოთახს ზედა ფორმიდან
    def add_room_inline(self):
        num = self.room_input.text().strip()
        b_id = self.building_combo.currentData()
        cap = self.capacity_input.text().strip()
        r_type = self.type_combo.currentText()
        
        if not num or b_id is None:
            QMessageBox.warning(self, "Validation Error", "Room Number and Building are required!")
            return

        if not cap.isdigit() or int(cap) <= 0:
            QMessageBox.warning(self, "Validation Error", "Capacity must be a positive integer!")
            return
            
        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO rooms (room_number, building_id, capacity, room_type) VALUES (?, ?, ?, ?)", 
                           (num, b_id, int(cap), r_type))
            conn.commit()
            conn.close()
            
            self.room_input.clear()
            self.capacity_input.clear()
            self.load_rooms_data()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Could not save room: {e}")

    # ხსნის დიალოგს ოთახის მონაცემების შესაცვლელად
    def edit_room_inline(self, room_data):
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Room Details")
        dialog.setFixedWidth(460)
        layout = QVBoxLayout(dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(25, 20, 25, 20)
        
        title = QLabel("Update Classroom Info")
        title.setProperty("role", "dialog-title")
        layout.addWidget(title)
        
        lbl_num = QLabel("Room Number:")
        lbl_num.setProperty("role", "field-label")
        num_in = QLineEdit(str(room_data[1]))
        layout.addWidget(lbl_num)
        layout.addWidget(num_in)
        
        lbl_b = QLabel("Building:")
        lbl_b.setProperty("role", "field-label")
        
        b_combo = QComboBox()
        b_combo.setStyle(QStyleFactory.create("Fusion"))
        b_combo.setView(QListView())
        
        conn = self.db.connect()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM buildings ORDER BY id ASC")
        active_idx = 0
        for idx, (b_id, b_name) in enumerate(cursor.fetchall()):
            b_combo.addItem(b_name, b_id)
            if b_id == room_data[5]: active_idx = idx
        conn.close()
        b_combo.setCurrentIndex(active_idx)
        layout.addWidget(lbl_b)
        layout.addWidget(b_combo)
        
        lbl_cap = QLabel("Capacity:")
        lbl_cap.setProperty("role", "field-label")
        cap_in = QLineEdit(str(room_data[3]))
        layout.addWidget(lbl_cap)
        layout.addWidget(cap_in)
        
        lbl_t = QLabel("Room Type:")
        lbl_t.setProperty("role", "field-label")
        
        t_combo = QComboBox()
        t_combo.setStyle(QStyleFactory.create("Fusion"))
        t_combo.setView(QListView())
        t_combo.addItems(ROOM_TYPES)
        t_combo.setCurrentText(room_data[4] or "Lecture Hall")
        layout.addWidget(lbl_t)
        layout.addWidget(t_combo)
        
        layout.addSpacing(10)
        
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(dialog.reject)
        
        save_btn = QPushButton("Save Changes")
        save_btn.setProperty("role", "primary")
        save_btn.clicked.connect(dialog.accept)
        
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
        
        if dialog.exec_() == QDialog.Accepted:
            if not num_in.text().strip():
                QMessageBox.warning(self, "Validation Error", "Room Number is required!")
                return
            if b_combo.currentData() is None:
                QMessageBox.warning(self, "Validation Error", "Building is required!")
                return
            if not cap_in.text().isdigit() or int(cap_in.text()) <= 0:
                QMessageBox.warning(self, "Validation Error", "Capacity must be a positive integer!")
                return
            try:
                conn = self.db.connect()
                cursor = conn.cursor()
                cursor.execute("UPDATE rooms SET room_number=?, building_id=?, capacity=?, room_type=? WHERE id=?", 
                               (num_in.text().strip(), b_combo.currentData(), int(cap_in.text()), t_combo.currentText(), room_data[0]))
                conn.commit()
                conn.close()
                self.load_rooms_data()
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Database Error", f"Could not update room: {e}")

    # შლის არჩეულ ოთახს, თუ ის განრიგში არ გამოიყენება
    def delete_room(self, r_id):
        if QMessageBox.question(self, "Confirm Delete", "Delete this room?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            try:
                conn = self.db.connect()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM rooms WHERE id=?", (r_id,))
                conn.commit()
                conn.close()
                self.load_rooms_data()
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "Cannot Delete", "This room is still used by a timetable entry.")
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Database Error", f"Could not delete room: {e}")

    # ხსნის შენობების მართვის დიალოგს
    def open_buildings_dialog(self):
        b_dialog = QDialog(self)
        b_dialog.setWindowTitle("Campus Buildings")
        b_dialog.setFixedWidth(440)
        b_dialog.setFixedHeight(500)
        
        b_layout = QVBoxLayout(b_dialog)
        b_layout.setContentsMargins(28, 28, 28, 28)
        b_layout.setSpacing(16)
        
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl = QLabel("Campus Buildings")
        lbl.setProperty("role", "dialog-title")
        sub_lbl = QLabel("Create and organize university campus blocks.")
        sub_lbl.setProperty("role", "muted")
        title_box.addWidget(lbl)
        title_box.addWidget(sub_lbl)
        b_layout.addLayout(title_box)
        
        add_layout = QHBoxLayout()
        add_layout.setSpacing(8)
        
        new_b_input = QLineEdit()
        new_b_input.setPlaceholderText("e.g. Central Building, Block B")
        
        add_b_btn = QPushButton("+ Add")
        add_b_btn.setCursor(Qt.PointingHandCursor)
        add_b_btn.setProperty("role", "primary")
        add_layout.addWidget(new_b_input)
        add_layout.addWidget(add_b_btn)
        b_layout.addLayout(add_layout)
        
        b_table = QTableWidget()
        b_table.setColumnCount(2)
        b_table.setHorizontalHeaderLabels(["Building Name", "Action"])
        b_table.verticalHeader().setVisible(False)
        b_table.verticalHeader().setDefaultSectionSize(40)
        b_table.setSelectionBehavior(QTableWidget.SelectRows)
        b_table.setEditTriggers(QTableWidget.NoEditTriggers)
        b_table.setFocusPolicy(Qt.NoFocus)
        b_table.setShowGrid(False)
        
        b_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        b_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        b_table.setColumnWidth(1, 85)
        b_layout.addWidget(b_table)
        
        close_btn = QPushButton("Close")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(b_dialog.accept)
        b_layout.addWidget(close_btn, alignment=Qt.AlignRight)
        
        # დიალოგში ტვირთავს შენობების სიას
        def load_buildings_in_dialog():
            b_table.setRowCount(0)
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM buildings ORDER BY id ASC")
            for r_idx, (b_id, b_name) in enumerate(cursor.fetchall()):
                b_table.insertRow(r_idx)
                b_table.setItem(r_idx, 0, QTableWidgetItem(b_name))
                
                del_b = QPushButton("Delete")
                del_b.setCursor(Qt.PointingHandCursor)
                del_b.setFixedSize(65, 26)
                del_b.setProperty("role", "table-delete")
                del_b.clicked.connect(lambda checked, id_to_del=b_id: delete_building(id_to_del))
                
                cell_widget = QWidget()
                cell_layout = QHBoxLayout(cell_widget)
                cell_layout.setContentsMargins(0, 0, 0, 0)
                cell_layout.setAlignment(Qt.AlignCenter)
                cell_layout.addWidget(del_b)
                
                b_table.setCellWidget(r_idx, 1, cell_widget)
            conn.close()
            self.refresh_building_combos()
            
        # ამატებს ახალ შენობას
        def add_building():
            name = new_b_input.text().strip()
            if not name: return
            try:
                conn = self.db.connect()
                cursor = conn.cursor()
                cursor.execute("INSERT INTO buildings (name) VALUES (?)", (name,))
                conn.commit()
                conn.close()
                new_b_input.clear()
                load_buildings_in_dialog()
            except sqlite3.IntegrityError:
                QMessageBox.warning(b_dialog, "Error", "Building already exists.")
            except sqlite3.Error as error:
                QMessageBox.critical(
                    b_dialog,
                    "Database Error",
                    f"Could not save building: {error}",
                )
                
        # შლის შენობას, თუ მასზე ოთახები არ არის მიბმული
        def delete_building(b_id):
            msg_box = QMessageBox(b_dialog)
            msg_box.setWindowTitle("Confirm Delete")
            msg_box.setText("Delete this building?")
            msg_box.setInformativeText("Buildings can only be deleted after their rooms are removed.")
            yes_btn = msg_box.addButton("Delete", QMessageBox.AcceptRole)
            yes_btn.setProperty("role", "table-delete")
            no_btn = msg_box.addButton("Cancel", QMessageBox.RejectRole)
            
            msg_box.exec_()
            if msg_box.clickedButton() == yes_btn:
                try:
                    conn = self.db.connect()
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM rooms WHERE building_id=?", (b_id,))
                    if cursor.fetchone()[0] > 0:
                        conn.close()
                        QMessageBox.warning(b_dialog, "Cannot Delete", "This building still has rooms assigned to it.")
                        return
                    cursor.execute("DELETE FROM buildings WHERE id=?", (b_id,))
                    conn.commit()
                    conn.close()
                    load_buildings_in_dialog()
                    self.load_rooms_data()
                except sqlite3.IntegrityError:
                    QMessageBox.warning(b_dialog, "Cannot Delete", "This building is still required by another record.")
                
        add_b_btn.clicked.connect(add_building)
        load_buildings_in_dialog()
        b_dialog.exec_()
