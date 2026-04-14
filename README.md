# Feature Navigator — QGIS Plugin

A dock-based QGIS plugin for sequential review of QAQC vector features. Step through polygons one-by-one, delete invalid ones, undo mistakes, and merge survivors into a new layer — all while keeping the map canvas fully interactive.

## Features

- **Sequential navigation** by a configurable attribute field (default: `instance_id`)
- **Delete & undo** with a dedicated undo stack independent of the QGIS undo history
- **External delete sync** — deletions made with native QGIS tools are detected automatically
- **Merge to copy** — surviving QAQC features are combined with a main layer into a new layer; originals stay untouched
- **Progress tracking** with a progress bar and feature counter
- **Duplicate ID warning** on load
- **Non-blocking dock widget** — the canvas remains fully interactive throughout

## Installation

### From the QGIS Plugin Repository

1. Open QGIS
2. Go to **Plugins → Manage and Install Plugins**
3. Search for **Feature Navigator**
4. Click **Install**

### From ZIP

1. Download the latest release ZIP
2. In QGIS, go to **Plugins → Manage and Install Plugins → Install from ZIP**
3. Select the downloaded ZIP file

## Usage

1. Load your **QAQC layer** (features to review) and **Main layer** (prediction baseline) into QGIS
2. Click the Feature Navigator toolbar icon to open the dock widget
3. Select both layers in the dropdowns and click **Load / Reload**
4. Use **Next →** and **← Prev** to step through features
5. Click **Delete Current** to remove invalid polygons, or use native QGIS selection and delete tools
6. Click **Undo Delete** to restore the last deleted feature
7. When finished, click **Done — Merge to Main** to create a merged copy layer

## Configuration

To change the attribute field used for navigation, edit the `ID_FIELD` constant at the top of `feature_navigator.py`:

```python
ID_FIELD = "instance_id"  # Change to your field name
```

## Requirements

- QGIS 3.30 or later
- No external Python dependencies

## License

This plugin is licensed under the [GNU General Public License v3.0](LICENSE).

## Author

Chima Obi — cobi@agerpoint.com
