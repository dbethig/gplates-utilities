# Project File Structure

Project files (`.json`) are used to save and load your GPlates work session, including feature collections, rotation models, and frequently-used settings.

## File Format

```json
{
    "version": 1,
    "feature_collections": [
        "continental_crust.gpml",
        "continental_rift.gpml",
        "cratons.gpml"
    ],
    "rotation_model": "rotations.rot",
    "project_settings": {
        "rotation_initialization": {
            "title": "My Continental Reconstruction",
            "creator": "Your Name",
            "description": "Rotation model for Pangea breakup",
            "start_time": 300.0,
            "end_time": 0.0,
            "output_url_rotation": "C:/Users/DanBettel-Higgins/Documents/Worldbuilding Project/Test GPlates/rotation.grot"
        }
    }
}
```

## Fields

### Core Fields
- **version** (integer): File format version (currently 1)
- **feature_collections** (array): List of feature collection file paths (relative to project file or absolute)
- **rotation_model** (string): Path to rotation model file (.rot or .grot format)

### Project Settings (optional)
The `project_settings` object stores user preferences and frequently-used values to reduce repetitive manual input during testing and development.

#### rotation_initialization
Settings for the "Initialize Rotations" workflow:
- **title** (string): Title for rotation file metadata (used in GROT files)
- **creator** (string): Creator name for rotation file metadata (used in GROT files)
- **description** (string): Description for rotation file metadata (used in GROT files)
- **start_time** (float): Default start/older time in millions of years ago (Ma)
- **end_time** (float): Default end/newer time in millions of years ago (Ma)
- **output_url_rotation** (string): Filepath for the rotation file

## Usage

### Saving Settings
When you initialize rotations using the Rotation Management Helper, your settings (metadata, time parameters, etc.) are automatically saved to the project file. The next time you open the project, these values will be pre-filled in the interface.

### Loading Settings
When you load a project with saved settings, the Rotation Initialization tab will automatically populate with your previously used values. This is especially helpful when:
- Testing with consistent time ranges
- Using the same rotation file metadata across multiple operations
- Iteratively refining your reconstruction workflow

### Manual Editing
You can manually edit the JSON file to:
- Set default values for a new project
- Share standard settings across team members
- Create templates for different reconstruction scenarios

## Example Workflows

### Template for Testing
Create a template project file with your standard testing parameters:

```json
{
    "version": 1,
    "feature_collections": [],
    "rotation_model": "",
    "project_settings": {
        "rotation_initialization": {
            "title": "Test Reconstruction",
            "creator": "Development Team",
            "description": "Test rotation model",
            "start_time": 100.0,
            "end_time": 0.0
        }
    }
}
```

Load this file to automatically have your testing parameters pre-filled.

### Continental Reconstruction Project
For a real reconstruction project:

```json
{
    "version": 1,
    "feature_collections": [
        "data/continental_crust.gpml",
        "data/cratons.gpml",
        "data/rifts.gpml"
    ],
    "rotation_model": "output/rotations.grot",
    "project_settings": {
        "rotation_initialization": {
            "title": "Gondwana Breakup Model v2",
            "creator": "Research Group",
            "description": "Rotation model for Gondwana dispersal from 200 Ma to present",
            "start_time": 200.0,
            "end_time": 0.0
        }
    }
}
```

## Notes

- All file paths can be relative to the project file or absolute
- Settings are only saved when operations complete successfully
- The project file is automatically updated when you save your project (File → Save Project)
- Empty or missing `project_settings` sections are acceptable and will use default values
