import os
import sqlite3
import tempfile

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.database_manager import DatabaseManager
from services.statistics_service import StatisticsService
from ui.table_filter_helper import TableFilterController

# Matplotlib-ის ქეშს დროებით საქაღალდეში ვინახავთ, რომ მომხმარებლის პროფილზე წერის პრობლემა არ შეიქმნას
matplotlib_config_dir = os.path.join(tempfile.gettempdir(), "smart_timetable_matplotlib")
os.makedirs(matplotlib_config_dir, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", matplotlib_config_dir)

try:
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
except ImportError:
    FigureCanvas = None
    Figure = None


# ადმინის ანალიტიკის გვერდი უნივერსიტეტის მთავარ მაჩვენებლებს აჩვენებს
class AdminAnalyticsWindow(QWidget):
    # ქმნის შემაჯამებელ ბარათებსა და დეტალურ ცხრილებს
    def __init__(self, db_manager=None):
        super().__init__()
        self.db = db_manager or DatabaseManager()
        self.statistics_service = StatisticsService(self.db)
        self.summary_cards = {}
        self.chart_canvases = {}
        self.chart_figures = {}
        self.table_filters = []

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(14)

        title_row = QHBoxLayout()
        title = QLabel("Admin Analytics")
        title.setProperty("role", "section-title")
        refresh_button = QPushButton("Refresh")
        refresh_button.setProperty("role", "primary")
        refresh_button.clicked.connect(self.refresh_data)
        title_row.addWidget(title)
        title_row.addStretch()
        title_row.addWidget(refresh_button)
        main_layout.addLayout(title_row)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.content_layout = QVBoxLayout(self.scroll_content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(18)
        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)

        self._build_summary_cards()
        self._build_chart_sections()
        self.average_scores_table = self._add_table_section(
            "Average Scores by Subject",
            ["Subject", "Average", "Graded Entries"],
        )
        self.student_extremes_table = self._add_table_section(
            "Students with Low or High Results",
            ["Student", "Subject", "Average", "Graded Entries", "Type"],
        )
        self.teacher_workload_table = self._add_table_section(
            "Teacher Workload",
            ["Teacher", "Active Groups", "Sessions", "Weekly Hours"],
        )
        self.room_utilization_table = self._add_table_section(
            "Room Utilization",
            ["Room", "Building", "Type", "Sessions", "Utilization"],
        )
        self.alert_status_table = self._add_table_section(
            "Score Alert Statuses",
            ["Status", "Count"],
        )

        self.refresh_data()

    # ზედა შემაჯამებელ ბარათებს ამზადებს
    def _build_summary_cards(self):
        cards_layout = QGridLayout()
        cards_layout.setSpacing(12)
        card_specs = (
            ("pending_alerts", "Pending Score Alerts"),
            ("schedule", "Scheduled vs Unscheduled"),
            ("locks", "Locked vs Unlocked"),
            ("teachers", "Teachers"),
            ("rooms", "Rooms"),
            ("subjects", "Subjects"),
        )
        for index, (key, title) in enumerate(card_specs):
            card, value_label = self._create_summary_card(title)
            self.summary_cards[key] = value_label
            cards_layout.addWidget(card, index // 3, index % 3)
        self.content_layout.addLayout(cards_layout)

    # ანალიტიკის დიაგრამების ბლოკებს ამზადებს
    def _build_chart_sections(self):
        if FigureCanvas is None or Figure is None:
            warning_label = QLabel(
                "Matplotlib is not installed. Install requirements.txt to show charts."
            )
            warning_label.setStyleSheet(
                "color: #b45309; background-color: #fffbeb; "
                "border: 1px solid #fde68a; border-radius: 8px; padding: 10px;"
            )
            warning_label.setWordWrap(True)
            self.content_layout.addWidget(warning_label)
            return

        charts_layout = QGridLayout()
        charts_layout.setSpacing(12)
        chart_specs = (
            ("alert_statuses", "Score Alerts by Status"),
            ("average_scores", "Average Scores by Subject"),
            ("student_extremes", "Low / High Student Results"),
            ("teacher_workload", "Teacher Workload"),
            ("room_utilization", "Room Utilization"),
            ("schedule_locks", "Schedule and Lock Status"),
        )
        for index, (key, title) in enumerate(chart_specs):
            card = self._create_chart_card(key, title)
            charts_layout.addWidget(card, index // 2, index % 2)
        self.content_layout.addLayout(charts_layout)

    # ერთ დიაგრამას თავისი ჩარჩოთი და სათაურით ქმნის
    def _create_chart_card(self, key, title):
        card = QFrame()
        card.setStyleSheet(
            "background-color: #ffffff; border: 1px solid #e2e8f0; "
            "border-radius: 10px; padding: 8px;"
        )
        layout = QVBoxLayout(card)
        layout.setSpacing(6)

        title_label = QLabel(title)
        title_label.setStyleSheet("color: #334155; font-size: 13px; font-weight: 700;")
        layout.addWidget(title_label)

        figure = Figure(figsize=(4.5, 2.8), dpi=100)
        canvas = FigureCanvas(figure)
        canvas.setMinimumHeight(250)
        layout.addWidget(canvas)

        self.chart_figures[key] = figure
        self.chart_canvases[key] = canvas
        return card

    # ერთი ბარათის ვიზუალურ ჩარჩოს ქმნის
    def _create_summary_card(self, title):
        card = QFrame()
        card.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; "
            "border-radius: 10px; padding: 12px;"
        )
        layout = QVBoxLayout(card)
        layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #64748b; font-size: 12px; font-weight: 600;")
        value_label = QLabel("0")
        value_label.setStyleSheet("color: #0f172a; font-size: 20px; font-weight: 700;")
        value_label.setWordWrap(True)
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        return card, value_label

    # სათაურიან ცხრილის სექციას ქმნის
    def _add_table_section(self, title, headers):
        label = QLabel(title)
        label.setProperty("role", "field-label")
        self.content_layout.addWidget(label)

        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setWordWrap(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().setVisible(False)
        table.setMinimumHeight(130)
        table_filter = TableFilterController(
            table,
            searchable_columns=list(range(len(headers))),
            placeholder=f"Search {title.lower()}...",
        )
        self.table_filters.append(table_filter)
        self.content_layout.addLayout(table_filter.layout)
        self.content_layout.addWidget(table)
        return table

    # ბაზიდან ანალიტიკას კითხულობს და ეკრანზე ანახლებს
    def refresh_data(self):
        try:
            analytics = self.statistics_service.get_admin_analytics()
        except sqlite3.Error as error:
            QMessageBox.critical(
                self,
                "Database Error",
                f"Could not load analytics: {error}",
            )
            return

        counts = analytics["counts"]
        score_alerts = analytics["score_alerts"]
        schedule = analytics["schedule_completion"]
        locks = analytics["lock_summary"]

        self.summary_cards["pending_alerts"].setText(str(score_alerts["pending"]))
        self.summary_cards["schedule"].setText(
            f"{schedule['scheduled']} scheduled / {schedule['unscheduled']} unscheduled"
        )
        self.summary_cards["locks"].setText(
            f"{locks['locked']} locked / {locks['unlocked']} unlocked"
        )
        self.summary_cards["teachers"].setText(str(counts.get("teachers", 0)))
        self.summary_cards["rooms"].setText(str(counts.get("rooms", 0)))
        self.summary_cards["subjects"].setText(str(counts.get("subjects", 0)))

        self._update_charts(analytics)

        self._fill_table(
            self.average_scores_table,
            [
                (
                    subject,
                    self._format_percent(average),
                    graded_entries,
                )
                for subject, average, graded_entries in analytics["average_scores"]
            ],
        )
        self._fill_table(
            self.student_extremes_table,
            [
                (
                    student,
                    subject,
                    self._format_percent(average),
                    graded_entries,
                    category,
                )
                for student, subject, average, graded_entries, category
                in analytics["student_extremes"]
            ],
        )
        self._fill_table(
            self.teacher_workload_table,
            analytics["teacher_workload"],
        )
        self._fill_table(
            self.room_utilization_table,
            [
                (
                    room,
                    building,
                    room_type,
                    sessions,
                    self._format_percent(utilization),
                )
                for room, building, room_type, sessions, utilization
                in analytics["room_utilization"]
            ],
        )
        self._fill_table(
            self.alert_status_table,
            analytics["score_alerts"]["statuses"],
        )
        for table_filter in self.table_filters:
            table_filter.refresh()

    # ანალიტიკის მონაცემებით ყველა დიაგრამას აახლებს
    def _update_charts(self, analytics):
        if not self.chart_figures:
            return

        alert_rows = analytics["score_alerts"]["statuses"]
        self._draw_pie_chart(
            "alert_statuses",
            [status for status, _count in alert_rows],
            [count for _status, count in alert_rows],
            ["#f97316", "#22c55e", "#64748b", "#3b82f6"],
        )

        average_rows = analytics["average_scores"]
        self._draw_bar_chart(
            "average_scores",
            [subject for subject, _average, _entries in average_rows],
            [average or 0 for _subject, average, _entries in average_rows],
            "Average %",
            "#2563eb",
            y_limit=100,
        )

        extreme_counts = {"Low": 0, "High": 0}
        for _student, _subject, _average, _entries, category in analytics["student_extremes"]:
            extreme_counts[category] = extreme_counts.get(category, 0) + 1
        self._draw_bar_chart(
            "student_extremes",
            list(extreme_counts.keys()),
            list(extreme_counts.values()),
            "Students",
            "#dc2626",
        )

        workload_rows = analytics["teacher_workload"]
        self._draw_bar_chart(
            "teacher_workload",
            [teacher for teacher, _groups, _sessions, _hours in workload_rows],
            [hours or 0 for _teacher, _groups, _sessions, hours in workload_rows],
            "Weekly Hours",
            "#7c3aed",
        )

        room_rows = analytics["room_utilization"]
        self._draw_bar_chart(
            "room_utilization",
            [f"{building} {room}" for room, building, _type, _sessions, _utilization in room_rows],
            [utilization or 0 for _room, _building, _type, _sessions, utilization in room_rows],
            "Utilization %",
            "#0891b2",
            y_limit=100,
        )

        self._draw_schedule_lock_chart(
            analytics["schedule_completion"],
            analytics["lock_summary"],
        )

    # სვეტებიან დიაგრამას ხატავს
    def _draw_bar_chart(self, key, labels, values, y_label, color, y_limit=None):
        figure = self.chart_figures[key]
        canvas = self.chart_canvases[key]
        figure.clear()

        if not labels or not any(float(value or 0) for value in values):
            self._draw_empty_chart(figure, canvas)
            return

        ax = figure.add_subplot(111)
        short_labels = [self._short_label(label) for label in labels]
        ax.bar(short_labels, values, color=color)
        ax.set_ylabel(y_label)
        if y_limit is not None:
            ax.set_ylim(0, y_limit)
        ax.tick_params(axis="x", labelrotation=35, labelsize=8)
        ax.tick_params(axis="y", labelsize=8)
        ax.grid(axis="y", color="#e2e8f0", linewidth=0.8)
        ax.set_axisbelow(True)
        figure.tight_layout()
        canvas.draw_idle()

    # წრიულ დიაგრამას ხატავს
    def _draw_pie_chart(self, key, labels, values, colors):
        figure = self.chart_figures[key]
        canvas = self.chart_canvases[key]
        figure.clear()

        filtered = [
            (label, value)
            for label, value in zip(labels, values)
            if float(value or 0) > 0
        ]
        if not filtered:
            self._draw_empty_chart(figure, canvas)
            return

        chart_labels = [label for label, _value in filtered]
        chart_values = [value for _label, value in filtered]
        ax = figure.add_subplot(111)
        ax.pie(
            chart_values,
            labels=chart_labels,
            autopct="%1.0f%%",
            startangle=90,
            colors=colors[:len(chart_values)],
            textprops={"fontsize": 8},
        )
        ax.axis("equal")
        figure.tight_layout()
        canvas.draw_idle()

    # დაგეგმილი/დაუგეგმავი და ჩაკეტილი/თავისუფალი ლექციები ერთ ბლოკში ჩანს
    def _draw_schedule_lock_chart(self, schedule, locks):
        figure = self.chart_figures["schedule_locks"]
        canvas = self.chart_canvases["schedule_locks"]
        figure.clear()

        schedule_values = [
            schedule.get("scheduled", 0),
            schedule.get("unscheduled", 0),
        ]
        lock_values = [
            locks.get("locked", 0),
            locks.get("unlocked", 0),
        ]
        if not any(schedule_values) and not any(lock_values):
            self._draw_empty_chart(figure, canvas)
            return

        schedule_ax = figure.add_subplot(121)
        self._draw_small_pie(
            schedule_ax,
            "Schedule",
            ["Scheduled", "Unscheduled"],
            schedule_values,
            ["#22c55e", "#ef4444"],
        )

        lock_ax = figure.add_subplot(122)
        self._draw_small_pie(
            lock_ax,
            "Locks",
            ["Locked", "Unlocked"],
            lock_values,
            ["#f97316", "#64748b"],
        )

        figure.tight_layout()
        canvas.draw_idle()

    # პატარა წრიული დიაგრამა საერთო ბლოკისთვის
    def _draw_small_pie(self, ax, title, labels, values, colors):
        filtered = [
            (label, value, color)
            for label, value, color in zip(labels, values, colors)
            if float(value or 0) > 0
        ]
        ax.set_title(title, fontsize=9)
        if not filtered:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", fontsize=9)
            ax.axis("off")
            return

        chart_labels = [label for label, _value, _color in filtered]
        chart_values = [value for _label, value, _color in filtered]
        chart_colors = [color for _label, _value, color in filtered]
        ax.pie(
            chart_values,
            labels=chart_labels,
            autopct="%1.0f%%",
            startangle=90,
            colors=chart_colors,
            textprops={"fontsize": 7},
        )
        ax.axis("equal")

    # მონაცემების არქონისას ცარიელ დიაგრამას აჩვენებს
    def _draw_empty_chart(self, figure, canvas):
        ax = figure.add_subplot(111)
        ax.text(0.5, 0.5, "No data", ha="center", va="center", fontsize=10)
        ax.axis("off")
        figure.tight_layout()
        canvas.draw_idle()

    # გრძელ წარწერებს დიაგრამაზე კომპაქტურად აჩვენებს
    def _short_label(self, value, max_length=18):
        text = str(value)
        if len(text) <= max_length:
            return text
        return text[:max_length - 3] + "..."

    # ცხრილში სტრიქონებს წერს
    def _fill_table(self, table, rows):
        table.setRowCount(0)
        if not rows:
            table.insertRow(0)
            item = QTableWidgetItem("No data")
            item.setTextAlignment(Qt.AlignCenter)
            table.setItem(0, 0, item)
            for column in range(1, table.columnCount()):
                table.setItem(0, column, QTableWidgetItem("-"))
            return

        for row_index, row_values in enumerate(rows):
            table.insertRow(row_index)
            for column_index, value in enumerate(row_values):
                item = QTableWidgetItem(str(value))
                if isinstance(value, (int, float)):
                    item.setTextAlignment(Qt.AlignCenter)
                table.setItem(row_index, column_index, item)
            table.resizeRowToContents(row_index)

    # პროცენტებს ერთნაირი ფორმატით აბრუნებს
    def _format_percent(self, value):
        if value is None:
            return "-"
        return f"{float(value):.1f}%"
