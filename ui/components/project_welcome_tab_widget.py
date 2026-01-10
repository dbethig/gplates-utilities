"""
Project Welcome Tab Widget

Shows project status and provides quick access to project operations.
"""

from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QFrame,
    QGroupBox,
    QGridLayout,
    QLineEdit,
    QTextEdit,
    QDoubleSpinBox,
)

from core.session import Session


class ProjectWelcomeTabWidget(QWidget):
    """Welcome tab with project information and quick actions."""

    loadProjectRequested = pyqtSignal()
    saveProjectRequested = pyqtSignal()
    manageFeatureCollectionsRequested = pyqtSignal()

    def __init__(self, session: Session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setup_ui()

    def setup_ui(self):
        """Setup the UI components."""
        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(20)

        # Welcome header
        self.welcome_label = QLabel("<h1>Welcome to GPlates Operations Suite</h1>")
        self.welcome_label.setWordWrap(True)
        content_layout.addWidget(self.welcome_label)

        # Project status section (dynamically shows/hides based on project state)
        self.no_project_widget = self.create_no_project_widget()
        self.project_loaded_widget = self.create_project_loaded_widget()

        content_layout.addWidget(self.no_project_widget)
        content_layout.addWidget(self.project_loaded_widget)

        content_layout.addStretch()

        # Wrap content in scroll area
        content_widget = QWidget()
        content_widget.setLayout(content_layout)
        scroll_area = QScrollArea()
        scroll_area.setWidget(content_widget)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll_area)
        self.setLayout(main_layout)

        # Initial update
        self.update_project_display()

        # Load saved settings if available (for when app starts with a session)
        self.load_saved_settings()

    def load_saved_settings(self):
        """Load previously saved settings from project settings on startup."""
        if not hasattr(self.session, 'project_settings') or not self.session.project_settings:
            return

        # If we have project settings, update the info fields
        if self.session._project_file:
            self.update_project_info()

    def create_no_project_widget(self) -> QWidget:
        """Create the widget shown when no project is loaded."""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        # Info message
        info_label = QLabel(
            """
            <p style="font-size: 14px;">
            No project is currently loaded. Load an existing project to get started
            or create a new project from the File menu.
            </p>
            """
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        # Load project button
        load_button = QPushButton("Load Project")
        load_button.setMinimumHeight(40)
        load_button.clicked.connect(self.loadProjectRequested.emit)
        layout.addWidget(load_button)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def create_project_loaded_widget(self) -> QWidget:
        """Create the widget shown when a project is loaded."""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(15)

        # Quick actions section
        actions_group = QGroupBox("Quick Actions")
        actions_layout = QHBoxLayout()

        self.save_button = QPushButton("Save Project")
        self.save_button.setMinimumHeight(40)
        self.save_button.clicked.connect(self.saveProjectRequested.emit)
        actions_layout.addWidget(self.save_button)

        self.manage_fc_button = QPushButton("Manage Feature Collections")
        self.manage_fc_button.setMinimumHeight(40)
        self.manage_fc_button.clicked.connect(self.manageFeatureCollectionsRequested.emit)
        actions_layout.addWidget(self.manage_fc_button)

        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)

        # Project information section
        info_group = QGroupBox("Project Information")
        info_layout = QGridLayout()
        info_layout.setColumnStretch(1, 1)

        # Project title (editable)
        info_layout.addWidget(QLabel("<b>Title:</b>"), 0, 0, Qt.AlignTop)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Untitled Project")
        info_layout.addWidget(self.title_input, 0, 1)

        # Project creator (editable)
        info_layout.addWidget(QLabel("<b>Creator:</b>"), 1, 0, Qt.AlignTop)
        self.creator_input = QLineEdit()
        self.creator_input.setPlaceholderText("Unknown")
        info_layout.addWidget(self.creator_input, 1, 1)

        # Project description (editable)
        info_layout.addWidget(QLabel("<b>Description:</b>"), 2, 0, Qt.AlignTop)
        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("No description")
        self.description_input.setMaximumHeight(80)
        info_layout.addWidget(self.description_input, 2, 1)

        # Timeline (editable)
        info_layout.addWidget(QLabel("<b>Timeline:</b>"), 3, 0, Qt.AlignTop)
        timeline_layout = QHBoxLayout()
        self.start_time_input = QDoubleSpinBox()
        self.start_time_input.setRange(0, 5000)
        self.start_time_input.setDecimals(2)
        self.start_time_input.setSuffix(" Ma")
        self.start_time_input.setSpecialValueText("Not set")
        timeline_layout.addWidget(QLabel("Start:"))
        timeline_layout.addWidget(self.start_time_input)
        timeline_layout.addWidget(QLabel("End:"))
        self.end_time_input = QDoubleSpinBox()
        self.end_time_input.setRange(0, 5000)
        self.end_time_input.setDecimals(2)
        self.end_time_input.setSuffix(" Ma")
        self.end_time_input.setSpecialValueText("Not set")
        timeline_layout.addWidget(self.end_time_input)
        timeline_layout.addStretch()
        info_layout.addLayout(timeline_layout, 3, 1)

        # Rotation model (read-only)
        info_layout.addWidget(QLabel("<b>Rotation Model:</b>"), 4, 0, Qt.AlignTop)
        self.rotation_model_label = QLabel("No rotation model loaded")
        self.rotation_model_label.setWordWrap(True)
        info_layout.addWidget(self.rotation_model_label, 4, 1)

        # Feature collections (read-only)
        info_layout.addWidget(QLabel("<b>Feature Collections:</b>"), 5, 0, Qt.AlignTop)
        self.feature_collections_label = QLabel("No feature collections loaded")
        self.feature_collections_label.setWordWrap(True)
        info_layout.addWidget(self.feature_collections_label, 5, 1)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        layout.addStretch()
        widget.setLayout(layout)
        return widget

    def update_project_display(self):
        """Update the display based on current project state."""
        has_project = bool(self.session._project_file)

        # Show/hide appropriate widgets
        self.no_project_widget.setVisible(not has_project)
        self.project_loaded_widget.setVisible(has_project)

        if has_project:
            self.update_project_info()

    def update_project_info(self):
        """Update project information fields from session."""
        # Get project settings
        settings = self.session.project_settings or {}

        # Update title
        title = settings.get("title", "")
        self.title_input.setText(title)

        # Update creator
        creator = settings.get("creator", "")
        self.creator_input.setText(creator)

        # Update description
        description = settings.get("description", "")
        self.description_input.setPlainText(description)

        # Update timeline
        start_time = settings.get("start_time")
        end_time = settings.get("end_time")
        if start_time is not None:
            self.start_time_input.setValue(start_time)
        else:
            self.start_time_input.setValue(0)

        if end_time is not None:
            self.end_time_input.setValue(end_time)
        else:
            self.end_time_input.setValue(0)

        # Update rotation model
        if self.session._rotationModel_path:
            import os
            model_name = os.path.basename(self.session._rotationModel_path)
            self.rotation_model_label.setText(model_name)
        else:
            self.rotation_model_label.setText("No rotation model loaded")

        # Update feature collections
        fc_count = len(self.session.loaded_feature_collections)
        if fc_count > 0:
            fc_names = [fc.shortname for fc in self.session.loaded_feature_collections]
            if fc_count <= 3:
                fc_text = "<br>".join(f"• {name}" for name in fc_names)
            else:
                fc_text = "<br>".join(f"• {name}" for name in fc_names[:3])
                fc_text += f"<br>• ... and {fc_count - 3} more"
            self.feature_collections_label.setText(fc_text)
        else:
            self.feature_collections_label.setText("No feature collections loaded")

    def save_project_info_to_session(self):
        """Save the current input field values to session project_settings."""
        if not self.session.project_settings:
            self.session.project_settings = {}

        # Save title (always save, even if empty)
        title = self.title_input.text().strip()
        self.session.project_settings["title"] = title if title else ""

        # Save creator (always save, even if empty)
        creator = self.creator_input.text().strip()
        self.session.project_settings["creator"] = creator if creator else ""

        # Save description (always save, even if empty)
        description = self.description_input.toPlainText().strip()
        self.session.project_settings["description"] = description if description else ""

        # Save timeline (only save if values are > 0, otherwise remove from settings)
        start_time = self.start_time_input.value()
        end_time = self.end_time_input.value()

        if start_time > 0:
            self.session.project_settings["start_time"] = start_time
        elif "start_time" in self.session.project_settings:
            del self.session.project_settings["start_time"]

        if end_time > 0:
            self.session.project_settings["end_time"] = end_time
        elif "end_time" in self.session.project_settings:
            del self.session.project_settings["end_time"]
