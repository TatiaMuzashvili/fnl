# მოდულების იმპორტი სტატისტიკის ფანჯრისთვის
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton

from database.database_manager import DatabaseManager
from services.statistics_service import StatisticsService


# სტატისტიკის ჩვენების ფანჯრის კლასი
class StatisticsWindow(QWidget):
    # კონსტრუქტორი ქმნის სტატისტიკის ხაზებს და refresh ღილაკს
    def __init__(self, db_manager=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()
        self.statistics_service = StatisticsService(self.db)
        self.value_labels = {}

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(12)

        title = QLabel("Statistics")
        title.setProperty("role", "section-title")
        self.main_layout.addWidget(title)

        # თითოეული სტატისტიკური მაჩვენებლისთვის იქმნება ცალკე ხაზი
        for key, label in [
            ("teachers", "Teachers"),
            ("subject_groups", "Subject Groups"),
            ("buildings", "Buildings"),
            ("rooms", "Rooms"),
            ("subjects", "Subjects"),
            ("timetable", "Scheduled Lectures")
        ]:
            row = QHBoxLayout()
            name_label = QLabel(label)
            name_label.setProperty("role", "field-label")
            value_label = QLabel("0")
            row.addWidget(name_label)
            row.addStretch()
            row.addWidget(value_label)
            self.value_labels[key] = value_label
            self.main_layout.addLayout(row)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_data)
        self.main_layout.addWidget(refresh_btn)
        self.main_layout.addStretch()

        self.refresh_data()

    # ბაზიდან იღებს სტატისტიკას და ანახლებს ეკრანზე ნაჩვენებ მნიშვნელობებს
    def refresh_data(self):
        counts = self.statistics_service.get_counts()
        for key, value in counts.items():
            if key in self.value_labels:
                self.value_labels[key].setText(str(value))
