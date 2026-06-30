from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QLabel,
    QPushButton,
)


# ცხრილებისთვის საერთო ძებნისა და ფილტრების ზოლი
class TableFilterController:
    # ქმნის ცარიელ საძიებო ველს, live suggestions-ს და დამატებით dropdown ფილტრებს
    def __init__(
        self,
        table,
        searchable_columns=None,
        filters=None,
        placeholder="Search...",
    ):
        self.table = table
        self.searchable_columns = searchable_columns
        self.filters = filters or []
        self.filter_combos = []
        self.layout = QHBoxLayout()

        self.search_combo = QComboBox()
        self.search_combo.setEditable(True)
        self.search_combo.setInsertPolicy(QComboBox.NoInsert)
        self.search_combo.setMinimumWidth(260)
        self.search_combo.lineEdit().setPlaceholderText(placeholder)

        completer = self.search_combo.completer()
        if completer is not None:
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setFilterMode(Qt.MatchContains)
            completer.setCompletionMode(QCompleter.PopupCompletion)

        self.search_combo.lineEdit().textEdited.connect(self._show_suggestions)
        self.search_combo.currentTextChanged.connect(
            lambda _text: self.apply_filter()
        )

        self.layout.addWidget(QLabel("Search:"))
        self.layout.addWidget(self.search_combo, 2)

        for filter_config in self.filters:
            combo = QComboBox()
            combo.setMinimumWidth(filter_config.get("width", 150))
            combo.currentIndexChanged.connect(
                lambda _index, _combo=combo: self.apply_filter()
            )
            self.filter_combos.append((combo, filter_config))
            self.layout.addWidget(QLabel(filter_config.get("label", "Filter:")))
            self.layout.addWidget(combo)

        clear_button = QPushButton("Clear Filters")
        clear_button.setProperty("role", "primary")
        clear_button.clicked.connect(self.clear)
        self.layout.addWidget(clear_button)
        self.layout.addStretch()

    # ცხრილის განახლების შემდეგ suggestions-ს და dropdown-ებს აახლებს
    def refresh(self):
        self._refresh_search_suggestions()
        self._refresh_filter_options()
        self.apply_filter()

    # ყველა ფილტრს ასუფთავებს
    def clear(self):
        self.search_combo.setCurrentIndex(-1)
        self.search_combo.setEditText("")
        for combo, _filter_config in self.filter_combos:
            combo.setCurrentIndex(0)
        self.apply_filter()

    # მიმდინარე ტექსტისა და dropdown ფილტრების მიხედვით რიგებს მალავს ან აჩენს
    def apply_filter(self):
        search_text = self._normalize(self.search_combo.currentText())
        for row in range(self.table.rowCount()):
            row_matches = self._row_matches_search(row, search_text)
            row_matches = row_matches and self._row_matches_dropdown_filters(row)
            self.table.setRowHidden(row, not row_matches)

    # ჩაწერისას შესაბამის ვარიანტებს dropdown popup-ში აჩვენებს
    def _show_suggestions(self, text):
        completer = self.search_combo.completer()
        if completer is None:
            return
        text = (text or "").strip()
        if not text:
            completer.popup().hide()
            return
        completer.setCompletionPrefix(text)
        completer.complete()

    # ცხრილის უჯრებიდან საძიებო შეთავაზებებს აგროვებს
    def _refresh_search_suggestions(self):
        current_text = self.search_combo.currentText()
        suggestions = []
        columns = self._search_columns()
        for row in range(self.table.rowCount()):
            for column in columns:
                text = self._cell_text(row, column)
                if text and text != "-":
                    suggestions.append(text)

        self.search_combo.blockSignals(True)
        self.search_combo.clear()
        self.search_combo.addItems(self._unique_sorted(suggestions))
        self.search_combo.setCurrentIndex(-1)
        self.search_combo.setEditText(current_text)
        self.search_combo.blockSignals(False)

    # dropdown ფილტრების მნიშვნელობებს ცხრილიდან აგროვებს
    def _refresh_filter_options(self):
        for combo, filter_config in self.filter_combos:
            selected_value = combo.currentData()
            values = filter_config.get("values")
            if values is None:
                values = self._column_values(
                    filter_config["column"],
                    split_values=filter_config.get("split_values", False),
                )

            combo.blockSignals(True)
            combo.clear()
            combo.addItem(filter_config.get("all_label", "All"), None)
            for value in values:
                combo.addItem(str(value), str(value))
            if selected_value is not None:
                selected_index = combo.findData(selected_value)
                if selected_index >= 0:
                    combo.setCurrentIndex(selected_index)
            combo.blockSignals(False)

    # საძიებო ტექსტის დამთხვევას ამოწმებს
    def _row_matches_search(self, row, search_text):
        if not search_text:
            return True
        return any(
            search_text in self._normalize(self._cell_text(row, column))
            for column in self._search_columns()
        )

    # dropdown-ების დამთხვევას ამოწმებს
    def _row_matches_dropdown_filters(self, row):
        for combo, filter_config in self.filter_combos:
            selected_value = combo.currentData()
            if selected_value is None:
                continue
            cell_text = self._normalize(
                self._cell_text(row, filter_config["column"])
            )
            selected_text = self._normalize(selected_value)
            if filter_config.get("contains", True):
                if selected_text not in cell_text:
                    return False
            elif cell_text != selected_text:
                return False
        return True

    # რომელი სვეტები მოძებნოს
    def _search_columns(self):
        if self.searchable_columns is not None:
            return self.searchable_columns
        return range(self.table.columnCount())

    # ერთი სვეტის უნიკალურ მნიშვნელობებს აბრუნებს
    def _column_values(self, column, split_values=False):
        values = []
        for row in range(self.table.rowCount()):
            text = self._cell_text(row, column)
            if split_values:
                values.extend(part.strip() for part in text.split(","))
            else:
                values.append(text)
        return self._unique_sorted(value for value in values if value and value != "-")

    # უჯრის ტექსტს უსაფრთხოდ იღებს
    def _cell_text(self, row, column):
        item = self.table.item(row, column)
        return "" if item is None else item.text()

    # შედარებისთვის ტექსტს ერთნაირ ფორმატში გადაჰყავს
    def _normalize(self, value):
        return " ".join(str(value or "").strip().lower().split())

    # დუბლიკატებს აშორებს და ანბანურად ალაგებს
    def _unique_sorted(self, values):
        return sorted({str(value) for value in values}, key=lambda value: value.lower())
