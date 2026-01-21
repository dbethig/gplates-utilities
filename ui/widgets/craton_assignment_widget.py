"""
Craton Assignment Widget

A widget for assigning craton features to left or right sides of a continental rift.
"""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QLabel,
    QLayout,
)
from pygplates import Feature


class CratonAssignmentWidget(QWidget):
    """Widget for managing craton assignments to left/right rift sides."""

    cratonsAssigned = pyqtSignal(list, list)  # (left_cratons, right_cratons)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.craton_map = {}  # Maps list item text to Feature object
        self.setup_ui()
        self.connect_signals()

    def setup_ui(self):
        """Setup the UI components."""
        layout = QVBoxLayout()
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)

        # Available cratons group
        available_group = QGroupBox("Available Cratons")
        available_layout = QVBoxLayout()

        self.available_list = QListWidget()
        self.available_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.available_list.setMinimumHeight(100)
        available_layout.addWidget(self.available_list)

        available_group.setLayout(available_layout)

        # Assignment section with left/right lists
        assignment_layout = QHBoxLayout()

        # Left side
        left_group = QGroupBox("Left Side")
        left_layout = QVBoxLayout()

        self.left_list = QListWidget()
        self.left_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.left_list.setMinimumHeight(100)
        left_layout.addWidget(self.left_list)

        # Button to remove from left
        self.remove_left_button = QPushButton("Remove")
        self.remove_left_button.setEnabled(False)
        left_layout.addWidget(self.remove_left_button)

        left_group.setLayout(left_layout)

        # Right side
        right_group = QGroupBox("Right Side")
        right_layout = QVBoxLayout()

        self.right_list = QListWidget()
        self.right_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.right_list.setMinimumHeight(100)
        right_layout.addWidget(self.right_list)

        # Button to remove from right
        self.remove_right_button = QPushButton("Remove")
        self.remove_right_button.setEnabled(False)
        right_layout.addWidget(self.remove_right_button)

        right_group.setLayout(right_layout)

        assignment_layout.addWidget(left_group)
        assignment_layout.addWidget(right_group)

        # Buttons to add to left/right
        button_layout = QHBoxLayout()
        self.add_left_button = QPushButton("Add to Left")
        self.add_left_button.setEnabled(False)
        self.add_right_button = QPushButton("Add to Right")
        self.add_right_button.setEnabled(False)
        button_layout.addWidget(self.add_left_button)
        button_layout.addWidget(self.add_right_button)

        # Status label
        self.status_label = QLabel("No cratons assigned")
        self.status_label.setStyleSheet("font-size: 11px; padding: 5px;")

        layout.addWidget(available_group)
        layout.addLayout(button_layout)
        layout.addLayout(assignment_layout)
        layout.addWidget(self.status_label)

        self.setLayout(layout)
        self.setMinimumSize(layout.minimumSize())

    def connect_signals(self):
        """Connect widget signals."""
        self.add_left_button.clicked.connect(self.add_to_left)
        self.add_right_button.clicked.connect(self.add_to_right)
        self.remove_left_button.clicked.connect(self.remove_from_left)
        self.remove_right_button.clicked.connect(self.remove_from_right)

        self.available_list.itemSelectionChanged.connect(self.update_button_states)
        self.left_list.itemSelectionChanged.connect(self.update_button_states)
        self.right_list.itemSelectionChanged.connect(self.update_button_states)

    def set_available_cratons(self, features: list[Feature]):
        """
        Populate the available cratons list from features.

        Args:
            features: List of craton Feature objects
        """
        self.available_list.clear()
        self.left_list.clear()
        self.right_list.clear()
        self.craton_map.clear()

        for feature in features:
            try:
                plate_id = feature.get_reconstruction_plate_id()
                name = feature.get_name() or f"Craton {plate_id}"
                display_text = f"{name} (PlateID: {plate_id})"

                item = QListWidgetItem(display_text)
                self.available_list.addItem(item)
                self.craton_map[display_text] = feature
            except Exception:
                continue

        self.update_status()
        self.update_button_states()

    def add_to_left(self):
        """Add selected cratons from available list to left side."""
        selected_items = self.available_list.selectedItems()
        for item in selected_items:
            row = self.available_list.row(item)
            self.available_list.takeItem(row)
            self.left_list.addItem(item)

        self.update_status()
        self.update_button_states()
        self.emit_assignment_signal()

    def add_to_right(self):
        """Add selected cratons from available list to right side."""
        selected_items = self.available_list.selectedItems()
        for item in selected_items:
            row = self.available_list.row(item)
            self.available_list.takeItem(row)
            self.right_list.addItem(item)

        self.update_status()
        self.update_button_states()
        self.emit_assignment_signal()

    def remove_from_left(self):
        """Remove selected cratons from left side back to available."""
        selected_items = self.left_list.selectedItems()
        for item in selected_items:
            row = self.left_list.row(item)
            self.left_list.takeItem(row)
            self.available_list.addItem(item)

        self.update_status()
        self.update_button_states()
        self.emit_assignment_signal()

    def remove_from_right(self):
        """Remove selected cratons from right side back to available."""
        selected_items = self.right_list.selectedItems()
        for item in selected_items:
            row = self.right_list.row(item)
            self.right_list.takeItem(row)
            self.available_list.addItem(item)

        self.update_status()
        self.update_button_states()
        self.emit_assignment_signal()

    def update_button_states(self):
        """Update enabled/disabled state of buttons based on selections."""
        has_available_selected = len(self.available_list.selectedItems()) > 0
        has_left_selected = len(self.left_list.selectedItems()) > 0
        has_right_selected = len(self.right_list.selectedItems()) > 0

        self.add_left_button.setEnabled(has_available_selected)
        self.add_right_button.setEnabled(has_available_selected)
        self.remove_left_button.setEnabled(has_left_selected)
        self.remove_right_button.setEnabled(has_right_selected)

    def update_status(self):
        """Update the status label with current assignment summary."""
        left_count = self.left_list.count()
        right_count = self.right_list.count()

        if left_count == 0 and right_count == 0:
            self.status_label.setText("No cratons assigned")
        else:
            # Get PlateIDs for summary
            left_plate_ids = set()
            for i in range(left_count):
                item_text = self.left_list.item(i).text()
                if item_text in self.craton_map:
                    feature = self.craton_map[item_text]
                    try:
                        left_plate_ids.add(feature.get_reconstruction_plate_id())
                    except Exception:
                        pass

            right_plate_ids = set()
            for i in range(right_count):
                item_text = self.right_list.item(i).text()
                if item_text in self.craton_map:
                    feature = self.craton_map[item_text]
                    try:
                        right_plate_ids.add(feature.get_reconstruction_plate_id())
                    except Exception:
                        pass

            left_ids_str = ", ".join(map(str, sorted(left_plate_ids))) if left_plate_ids else "none"
            right_ids_str = ", ".join(map(str, sorted(right_plate_ids))) if right_plate_ids else "none"

            status = f"Left: {left_count} craton(s) (PlateID: {left_ids_str}) | Right: {right_count} craton(s) (PlateID: {right_ids_str})"
            self.status_label.setText(status)

    def emit_assignment_signal(self):
        """Emit signal with current craton assignments."""
        left_cratons = self.get_left_cratons()
        right_cratons = self.get_right_cratons()
        self.cratonsAssigned.emit(left_cratons, right_cratons)

    def get_left_cratons(self) -> list[Feature]:
        """
        Get list of craton features assigned to left side.

        Returns:
            list[Feature]: Craton features on left side
        """
        cratons = []
        for i in range(self.left_list.count()):
            item_text = self.left_list.item(i).text()
            if item_text in self.craton_map:
                cratons.append(self.craton_map[item_text])
        return cratons

    def get_right_cratons(self) -> list[Feature]:
        """
        Get list of craton features assigned to right side.

        Returns:
            list[Feature]: Craton features on right side
        """
        cratons = []
        for i in range(self.right_list.count()):
            item_text = self.right_list.item(i).text()
            if item_text in self.craton_map:
                cratons.append(self.craton_map[item_text])
        return cratons

    def validate(self) -> tuple[bool, str]:
        """
        Validate the current craton assignments.

        Returns:
            tuple: (is_valid, error_message)
        """
        # Check for duplicates (shouldn't happen with current UI, but verify)
        left_cratons = self.get_left_cratons()
        right_cratons = self.get_right_cratons()

        left_ids = set(id(c) for c in left_cratons)
        right_ids = set(id(c) for c in right_cratons)

        if left_ids & right_ids:
            return False, "Same craton cannot be assigned to both sides"

        return True, ""
