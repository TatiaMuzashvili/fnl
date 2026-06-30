# მოდულების იმპორტი განრიგის მართვის ფანჯრისთვის
import sqlite3

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QTableWidget, QTableWidgetItem,
                             QLabel, QComboBox, QMessageBox, QHeaderView,
                             QDialog)
from PyQt5.QtCore import QSize, Qt

from database.database_manager import DatabaseManager
from services.conflict_checker import ConflictChecker
from services.schedule_generator import DAYS, LECTURE_BLOCKS, format_lecture_time
from ui.table_filter_helper import TableFilterController


# განრიგის ხელით დამატებისა და ნახვის ფანჯრის კლასი
class TimetableWindow(QWidget):
    # კონსტრუქტორი ქმნის ფორმას, ცხრილს და მოქმედებების ღილაკებს
    def __init__(self, db_manager=None):
        super().__init__()
        self.setWindowTitle("Timetable Management")
        self.resize(900, 600)

        self.db = db_manager or DatabaseManager()
        self.conflict_checker = ConflictChecker(self.db)
        self.main_layout = QVBoxLayout()

        # --- სათაური ---
        self.title_label = QLabel("University Timetable Scheduler")
        self.title_label.setProperty("role", "section-title")
        self.main_layout.addWidget(self.title_label)

        # --- ფორმის ნაწილი (განრიგში ახალი ჩანაწერის დასამატებლად) ---
        self.form_layout = QHBoxLayout()

        # ჩამოსაშლელი მენიუები ბაზიდან წამოსაღებად
        self.subject_combo = QComboBox()
        self.room_combo = QComboBox()

        # კვირის დღეების მენიუ
        self.day_combo = QComboBox()
        self.day_combo.addItems(DAYS)

        # საათების მენიუ
        self.time_combo = QComboBox()
        for start_time, end_time in LECTURE_BLOCKS:
            item_index = self.time_combo.count()
            self.time_combo.addItem(
                format_lecture_time(start_time, end_time),
                (start_time, end_time)
            )
            self.time_combo.setItemData(item_index, QSize(170, 48), Qt.SizeHintRole)
        self.time_combo.setMinimumWidth(150)
        self.time_combo.setMinimumHeight(52)

        self.add_btn = QPushButton("+ Schedule")
        self.add_btn.setProperty("role", "success")
        self.add_btn.clicked.connect(self.add_timetable_entry)

        self.load_dropdown_data()
        self.subject_combo.currentIndexChanged.connect(self.load_room_dropdown_data)

        self.form_layout.addWidget(QLabel("Subject Group:"))
        self.form_layout.addWidget(self.subject_combo)
        self.form_layout.addWidget(QLabel("Room:"))
        self.form_layout.addWidget(self.room_combo)
        self.form_layout.addWidget(QLabel("Day:"))
        self.form_layout.addWidget(self.day_combo)
        self.form_layout.addWidget(QLabel("Time:"))
        self.form_layout.addWidget(self.time_combo)
        self.form_layout.addWidget(self.add_btn)

        self.main_layout.addLayout(self.form_layout)

        # --- განრიგის ცხრილის ნაწილი ---
        self.table_label = QLabel("Current Timetable Schedule:")
        self.table_label.setProperty("role", "field-label")
        self.main_layout.addWidget(self.table_label)

        self.timetable_table = QTableWidget()
        self.timetable_table.setColumnCount(8)
        self.timetable_table.setWordWrap(True)
        self.timetable_table.setTextElideMode(Qt.ElideNone)
        self.timetable_table.setHorizontalHeaderLabels([
            "Day",
            "Time",
            "Subject",
            "Teacher",
            "Group",
            "Building",
            "Room",
            "Locked"
        ])

        header = self.timetable_table.horizontalHeader()
        for column in range(8):
            header.setSectionResizeMode(column, QHeaderView.Stretch)
        self.timetable_table.verticalHeader().setMinimumSectionSize(58)

        self.table_filter = TableFilterController(
            self.timetable_table,
            searchable_columns=[0, 1, 2, 3, 4, 5, 6, 7],
            filters=[
                {
                    "label": "Day:",
                    "column": 0,
                    "all_label": "All Days",
                    "values": DAYS,
                    "width": 120,
                    "contains": False,
                },
                {
                    "label": "Locked:",
                    "column": 7,
                    "all_label": "All",
                    "values": ["Yes", "No"],
                    "width": 110,
                    "contains": False,
                },
            ],
            placeholder="Search timetable by subject, teacher, group, room...",
        )
        self.main_layout.addLayout(self.table_filter.layout)
        self.main_layout.addWidget(self.timetable_table)

        # --- მოქმედებები ---
        self.actions_layout = QHBoxLayout()

        self.edit_btn = QPushButton("Edit Selected")
        self.edit_btn.setProperty("role", "primary")
        self.edit_btn.clicked.connect(self.edit_timetable_entry)

        self.lock_btn = QPushButton("Lock Selected")
        self.lock_btn.setProperty("role", "primary")
        self.lock_btn.clicked.connect(self.lock_timetable_entry)

        self.unlock_btn = QPushButton("Unlock Selected")
        self.unlock_btn.clicked.connect(self.unlock_timetable_entry)

        self.delete_btn = QPushButton("Delete Entry")
        self.delete_btn.setProperty("role", "danger")
        self.delete_btn.clicked.connect(self.delete_timetable_entry)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setProperty("role", "primary")
        self.refresh_btn.clicked.connect(self.refresh_data)

        self.actions_layout.addWidget(self.edit_btn)
        self.actions_layout.addWidget(self.lock_btn)
        self.actions_layout.addWidget(self.unlock_btn)
        self.actions_layout.addWidget(self.delete_btn)
        self.actions_layout.addWidget(self.refresh_btn)

        self.main_layout.addLayout(self.actions_layout)

        self.setLayout(self.main_layout)
        self.load_timetable()

    # ანახლებს dropdown მონაცემებს და განრიგის ცხრილს
    def refresh_data(self):
        self.load_dropdown_data()
        self.load_timetable()

    # ბაზიდან ტვირთავს საგნის ჯგუფებსა და ოთახებს არჩევის მენიუებში
    def load_dropdown_data(self):
        conn = self.db.connect()
        cursor = conn.cursor()

        self.subject_combo.clear()
        self.subject_combo.addItem("Select Subject Group", None)
        cursor.execute("""
            SELECT subject_groups.id,
                   subjects.name,
                   teachers.full_name,
                   subject_groups.group_code
            FROM subject_groups
            JOIN subjects ON subjects.id = subject_groups.subject_id
            JOIN teachers ON teachers.id = subject_groups.teacher_id
            WHERE subject_groups.is_active = 1
            ORDER BY subject_groups.id ASC
        """)
        for group_id, subject_name, teacher_name, group_code in cursor.fetchall():
            self.subject_combo.addItem(
                f"{subject_name} / {group_code} — {teacher_name}",
                group_id,
            )

        conn.close()
        self.load_room_dropdown_data()

    def load_room_dropdown_data(self):
        self.room_combo.clear()
        self.room_combo.addItem("Select Room", None)

        subject_group_id = self.subject_combo.currentData()
        if subject_group_id is None:
            return

        conn = self.db.connect()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT subjects.required_room_type, subject_groups.max_students
            FROM subject_groups
            JOIN subjects ON subjects.id = subject_groups.subject_id
            WHERE subject_groups.id = ?
              AND subject_groups.is_active = 1
            """,
            (subject_group_id,)
        )
        subject = cursor.fetchone()
        if subject is None:
            conn.close()
            return

        room_type, max_students = subject
        cursor.execute("""
            SELECT rooms.id, rooms.room_number, buildings.name, rooms.capacity
            FROM rooms
            JOIN buildings ON rooms.building_id = buildings.id
            WHERE rooms.room_type = ? AND rooms.capacity >= ?
            ORDER BY rooms.id ASC
        """, (room_type, max_students))
        for room_id, room_number, building_name, capacity in cursor.fetchall():
            self.room_combo.addItem(
                f"{room_number} ({building_name}, cap {capacity})",
                room_id
            )

        conn.close()

    # ბაზიდან ტვირთავს მიმდინარე განრიგს და აჩვენებს ცხრილში
    def load_timetable(self):
        self.timetable_table.setRowCount(0)

        conn = self.db.connect()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timetable.id,
                   timetable.day,
                   timetable.start_time,
                   timetable.end_time,
                   subjects.name,
                   teachers.full_name,
                   subject_groups.group_code,
                   buildings.name,
                   rooms.room_number,
                   timetable.is_locked
            FROM timetable
            JOIN subject_groups
              ON subject_groups.id = timetable.subject_group_id
            JOIN subjects ON subjects.id = subject_groups.subject_id
            JOIN teachers ON teachers.id = subject_groups.teacher_id
            JOIN rooms ON timetable.room_id = rooms.id
            JOIN buildings ON rooms.building_id = buildings.id
            ORDER BY CASE timetable.day
                WHEN 'Monday' THEN 1
                WHEN 'Tuesday' THEN 2
                WHEN 'Wednesday' THEN 3
                WHEN 'Thursday' THEN 4
                WHEN 'Friday' THEN 5
                WHEN 'Saturday' THEN 6
                ELSE 7
            END,
            timetable.start_time
        """)
        data = cursor.fetchall()
        conn.close()

        for row_index, row_data in enumerate(data):
            entry_id = row_data[0]
            time_text = format_lecture_time(row_data[2], row_data[3])
            visible_values = [
                row_data[1],
                time_text,
                row_data[4],
                row_data[5],
                row_data[6],
                row_data[7],
                row_data[8],
                "Yes" if row_data[9] else "No"
            ]
            self.timetable_table.insertRow(row_index)

            for column_index, value in enumerate(visible_values):
                item = QTableWidgetItem(str(value))
                if column_index == 0:
                    item.setData(Qt.UserRole, entry_id)
                if column_index == 1:
                    item.setTextAlignment(Qt.AlignCenter)
                self.timetable_table.setItem(row_index, column_index, item)

            self.timetable_table.resizeRowToContents(row_index)
            self.timetable_table.setRowHeight(
                row_index,
                max(58, self.timetable_table.rowHeight(row_index))
            )
        self.table_filter.refresh()

    # ამატებს ახალ ჩანაწერს განრიგში ხელით შერჩეული მონაცემებით
    def add_timetable_entry(self):
        subject_group_id = self.subject_combo.currentData()
        room_id = self.room_combo.currentData()
        day = self.day_combo.currentText()
        time_data = self.time_combo.currentData()

        if subject_group_id is None or room_id is None or time_data is None:
            QMessageBox.warning(self, "Error", "Please select a subject group, room, day, and time.")
            return

        start_time, end_time = time_data

        has_conflict, message = self.conflict_checker.check_entry(
            subject_group_id=subject_group_id,
            room_id=room_id,
            day=day,
            start_time=start_time,
            end_time=end_time,
        )

        if has_conflict:
            QMessageBox.warning(self, "Schedule Conflict", message)
            return

        # ბაზის ტრიგერი ჩანაწერს საბოლოოდ ამოწმებს შენახვამდე
        conn = self.db.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO timetable (
                    subject_group_id,
                    room_id,
                    day,
                    start_time,
                    end_time
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                subject_group_id,
                room_id,
                day,
                start_time,
                end_time
            ))
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Schedule Conflict",
                f"The database rejected this timetable entry: {error}"
            )
            return
        finally:
            conn.close()

        QMessageBox.information(self, "Success", "Timetable slot scheduled successfully!")
        self.load_timetable()

    # არჩეული ჩანაწერის დროს, დღეს ან ოთახს კონფლიქტების შემოწმებით ცვლის
    def edit_timetable_entry(self):
        entry_id = self._selected_entry_id()
        if entry_id is None:
            QMessageBox.warning(self, "Error", "Please select a schedule row to edit.")
            return

        entry = self._load_timetable_entry(entry_id)
        if entry is None:
            QMessageBox.warning(self, "Error", "Could not load the selected timetable entry.")
            return
        if entry["is_locked"]:
            QMessageBox.warning(
                self,
                "Locked Lecture",
                "Unlock this lecture before editing it.",
            )
            return

        rooms = self._load_compatible_rooms(entry["subject_group_id"])
        if not rooms:
            QMessageBox.warning(
                self,
                "No Compatible Rooms",
                "No compatible rooms are available for this subject group.",
            )
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Timetable Entry")
        dialog.setMinimumWidth(420)
        layout = QVBoxLayout(dialog)
        layout.setSpacing(10)

        subject_label = QLabel(f"{entry['subject_name']} / {entry['group_code']}")
        subject_label.setProperty("role", "field-label")

        day_combo = QComboBox()
        day_combo.addItems(DAYS)
        day_combo.setCurrentIndex(day_combo.findText(entry["day"]))

        time_combo = QComboBox()
        for start_time, end_time in LECTURE_BLOCKS:
            item_index = time_combo.count()
            time_combo.addItem(
                format_lecture_time(start_time, end_time),
                (start_time, end_time),
            )
            time_combo.setItemData(item_index, QSize(170, 48), Qt.SizeHintRole)
        time_index = time_combo.findData((entry["start_time"], entry["end_time"]))
        if time_index >= 0:
            time_combo.setCurrentIndex(time_index)
        time_combo.setMinimumHeight(52)

        room_combo = QComboBox()
        for room_id, room_number, building_name, capacity in rooms:
            room_combo.addItem(
                f"{room_number} ({building_name}, cap {capacity})",
                room_id,
            )
        room_index = room_combo.findData(entry["room_id"])
        if room_index >= 0:
            room_combo.setCurrentIndex(room_index)

        layout.addWidget(QLabel("Lecture:"))
        layout.addWidget(subject_label)
        layout.addWidget(QLabel("Day:"))
        layout.addWidget(day_combo)
        layout.addWidget(QLabel("Time:"))
        layout.addWidget(time_combo)
        layout.addWidget(QLabel("Room:"))
        layout.addWidget(room_combo)

        button_layout = QHBoxLayout()
        cancel_button = QPushButton("Cancel")
        save_button = QPushButton("Save Changes")
        save_button.setProperty("role", "primary")
        cancel_button.clicked.connect(dialog.reject)
        save_button.clicked.connect(dialog.accept)
        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(save_button)
        layout.addLayout(button_layout)

        if dialog.exec_() != QDialog.Accepted:
            return

        room_id = room_combo.currentData()
        day = day_combo.currentText()
        time_data = time_combo.currentData()
        if room_id is None or time_data is None:
            QMessageBox.warning(self, "Error", "Please select a room, day, and time.")
            return

        start_time, end_time = time_data
        has_conflict, message = self.conflict_checker.check_entry(
            subject_group_id=entry["subject_group_id"],
            room_id=room_id,
            day=day,
            start_time=start_time,
            end_time=end_time,
            exclude_entry_id=entry_id,
        )
        if has_conflict:
            QMessageBox.warning(self, "Schedule Conflict", message)
            return

        conn = self.db.connect()
        try:
            conn.execute(
                """
                UPDATE timetable
                SET room_id = ?, day = ?, start_time = ?, end_time = ?
                WHERE id = ?
                """,
                (room_id, day, start_time, end_time, entry_id),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Schedule Conflict",
                f"The database rejected this timetable update: {error}",
            )
            return
        finally:
            conn.close()

        QMessageBox.information(self, "Success", "Timetable entry updated successfully.")
        self.load_timetable()

    # არჩეულ ლექციას გენერაციისგან იცავს
    def lock_timetable_entry(self):
        self._set_selected_lock_state(1)

    # არჩეულ ლექციას ისევ გენერირებადს ხდის
    def unlock_timetable_entry(self):
        self._set_selected_lock_state(0)

    # შლის არჩეულ ჩანაწერს განრიგის ცხრილიდან
    def delete_timetable_entry(self):
        entry_id = self._selected_entry_id()
        if entry_id is None:
            QMessageBox.warning(self, "Error", "Please select a schedule row to delete!")
            return

        entry = self._load_timetable_entry(entry_id)
        if entry is not None and entry["is_locked"]:
            QMessageBox.warning(
                self,
                "Locked Lecture",
                "Unlock this lecture before deleting it.",
            )
            return

        reply = QMessageBox.question(self, "Confirm Delete", "Delete this schedule slot?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if reply == QMessageBox.Yes:
            conn = self.db.connect()
            try:
                conn.execute("DELETE FROM timetable WHERE id = ?", (entry_id,))
                conn.commit()
            except sqlite3.Error as error:
                conn.rollback()
                QMessageBox.critical(
                    self,
                    "Database Error",
                    f"Could not delete timetable entry: {error}",
                )
                return
            finally:
                conn.close()

            QMessageBox.information(self, "Success", "Slot removed from timetable!")
            self.load_timetable()

    # არჩეული ცხრილის ჩანაწერის ID-ს აბრუნებს
    def _selected_entry_id(self):
        selected_row = self.timetable_table.currentRow()
        if selected_row < 0:
            return None
        day_item = self.timetable_table.item(selected_row, 0)
        return day_item.data(Qt.UserRole) if day_item else None

    # არჩეული ჩანაწერის სრულ მონაცემებს კითხულობს რედაქტირებისთვის
    def _load_timetable_entry(self, entry_id):
        conn = self.db.connect()
        try:
            row = conn.execute(
                """
                SELECT timetable.id,
                       timetable.subject_group_id,
                       timetable.room_id,
                       timetable.day,
                       timetable.start_time,
                       timetable.end_time,
                       timetable.is_locked,
                       subjects.name,
                       subject_groups.group_code
                FROM timetable
                JOIN subject_groups
                  ON subject_groups.id = timetable.subject_group_id
                JOIN subjects ON subjects.id = subject_groups.subject_id
                WHERE timetable.id = ?
                """,
                (entry_id,),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return None
        return {
            "id": row[0],
            "subject_group_id": row[1],
            "room_id": row[2],
            "day": row[3],
            "start_time": row[4],
            "end_time": row[5],
            "is_locked": bool(row[6]),
            "subject_name": row[7],
            "group_code": row[8],
        }

    # კონკრეტული ჯგუფისთვის შესაბამის ოთახებს აბრუნებს
    def _load_compatible_rooms(self, subject_group_id):
        conn = self.db.connect()
        try:
            return conn.execute(
                """
                SELECT rooms.id, rooms.room_number, buildings.name, rooms.capacity
                FROM rooms
                JOIN buildings ON rooms.building_id = buildings.id
                JOIN subject_groups ON subject_groups.id = ?
                JOIN subjects ON subjects.id = subject_groups.subject_id
                WHERE subject_groups.is_active = 1
                  AND rooms.room_type = subjects.required_room_type
                  AND rooms.capacity >= subject_groups.max_students
                ORDER BY rooms.id ASC
                """,
                (subject_group_id,),
            ).fetchall()
        finally:
            conn.close()

    # არჩეული ჩანაწერის lock სტატუსს ცვლის
    def _set_selected_lock_state(self, is_locked):
        entry_id = self._selected_entry_id()
        if entry_id is None:
            QMessageBox.warning(self, "Error", "Please select a schedule row first.")
            return

        conn = self.db.connect()
        try:
            conn.execute(
                "UPDATE timetable SET is_locked = ? WHERE id = ?",
                (is_locked, entry_id),
            )
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            QMessageBox.warning(
                self,
                "Schedule Conflict",
                f"The database rejected this lock change: {error}",
            )
            return
        finally:
            conn.close()

        action_text = "locked" if is_locked else "unlocked"
        QMessageBox.information(self, "Success", f"Lecture {action_text} successfully.")
        self.load_timetable()
