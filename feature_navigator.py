
# import os
# import sip
# from qgis.PyQt.QtWidgets import QAction, QMessageBox
# from qgis.PyQt.QtCore import Qt
# from qgis.PyQt.QtGui import QIcon
# from qgis.core import QgsProject, QgsFeature, QgsVectorLayer
# from .navigator_dock import NavigatorDockWidget


# class FeatureNavigator:
#     """QGIS plugin to navigate QAQC features by instance_id and merge survivors."""

#     # ------------------------------------------------------------------ #
#     #  Change this to whatever attribute field your layer uses            #
#     # ------------------------------------------------------------------ #
#     ID_FIELD = "instance_id"

#     def __init__(self, iface):
#         self.iface = iface
#         self.dock = None
#         self.qaqc_layer = None
#         self.main_layer = None

#         # Navigation state
#         self.feature_ids = []       # sorted list of instance_id values
#         self.fid_lookup = {}        # instance_id -> internal QGIS FID
#         self.current_index = -1

#         # Undo state: list of (list_index, instance_id, QgsFeature) tuples
#         self.delete_stack = []

#     # ================================================================== #
#     #  QGIS plugin lifecycle                                             #
#     # ================================================================== #

#     def initGui(self):
#         icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
#         icon = QIcon(icon_path)
#         self.action = QAction(icon, "Feature Navigator", self.iface.mainWindow())
#         self.action.triggered.connect(self.toggle_dock)
#         self.iface.addToolBarIcon(self.action)
#         self.iface.addPluginToMenu("Feature Navigator", self.action)

#     def unload(self):
#         self._disconnect_signals()
#         if self.dock:
#             self.iface.removeDockWidget(self.dock)
#             self.dock = None
#         self.iface.removeToolBarIcon(self.action)
#         self.iface.removePluginFromMenu("Feature Navigator", self.action)

#     # ================================================================== #
#     #  Dock widget                                                       #
#     # ================================================================== #

#     def toggle_dock(self):
#         if self.dock is None:
#             self.dock = NavigatorDockWidget(self.iface.mainWindow())
#             self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock)

#             # Wire buttons
#             self.dock.btn_load.clicked.connect(self.load_layers)
#             self.dock.btn_next.clicked.connect(self.go_next)
#             self.dock.btn_prev.clicked.connect(self.go_prev)
#             self.dock.btn_delete.clicked.connect(self.delete_current)
#             self.dock.btn_undo.clicked.connect(self.undo_delete)
#             self.dock.btn_done.clicked.connect(self.merge_to_main)

#             self._populate_combos()
#         else:
#             self.dock.setVisible(not self.dock.isVisible())
#             if self.dock.isVisible():
#                 self._populate_combos()

#     def _populate_combos(self):
#         """Fill both combo boxes with current vector layers."""
#         self.dock.combo_qaqc.clear()
#         self.dock.combo_main.clear()
#         for layer in QgsProject.instance().mapLayers().values():
#             if isinstance(layer, QgsVectorLayer):
#                 self.dock.combo_qaqc.addItem(layer.name(), layer.id())
#                 self.dock.combo_main.addItem(layer.name(), layer.id())

#     # ================================================================== #
#     #  Layer loading                                                     #
#     # ================================================================== #

#     def load_layers(self):
#         project = QgsProject.instance()
#         qaqc_id = self.dock.combo_qaqc.currentData()
#         main_id = self.dock.combo_main.currentData()

#         if not qaqc_id or not main_id:
#             self.dock.info_label.setText("Select both layers")
#             return
#         if qaqc_id == main_id:
#             self.dock.info_label.setText("QAQC and Main must be different layers")
#             return

#         self._disconnect_signals()

#         self.qaqc_layer = project.mapLayer(qaqc_id)
#         self.main_layer = project.mapLayer(main_id)

#         # Validate that the ID field exists
#         if self.qaqc_layer.fields().indexOf(self.ID_FIELD) < 0:
#             self.dock.info_label.setText(
#                 f"Field '{self.ID_FIELD}' not found in QAQC layer"
#             )
#             return

#         # Build instance_id -> FID lookup
#         self.fid_lookup.clear()
#         duplicates = []
#         for f in self.qaqc_layer.getFeatures():
#             instance_id = f[self.ID_FIELD]
#             if instance_id in self.fid_lookup:
#                 duplicates.append(str(instance_id))
#             self.fid_lookup[instance_id] = f.id()

#         if duplicates:
#             QMessageBox.warning(
#                 self.dock, "Duplicate IDs",
#                 f"Duplicate '{self.ID_FIELD}' values found: "
#                 f"{', '.join(duplicates[:10])}"
#                 f"{'...' if len(duplicates) > 10 else ''}.\n\n"
#                 f"Navigation may skip duplicates."
#             )

#         self.feature_ids = sorted(self.fid_lookup.keys())
#         self.current_index = -1
#         self.delete_stack.clear()

#         # Start editing so deletes are buffered and undoable
#         if not self.qaqc_layer.isEditable():
#             self.qaqc_layer.startEditing()

#         # Listen for external deletions (user deleting via canvas tools)
#         self.qaqc_layer.featuresDeleted.connect(self._on_external_delete)

#         self._update_progress()
#         self.dock.info_label.setText(
#             f"Loaded {len(self.feature_ids)} QAQC features "
#             f"(field: {self.ID_FIELD})"
#         )

#     # ================================================================== #
#     #  Navigation                                                        #
#     # ================================================================== #

#     def go_next(self):
#         if not self.feature_ids:
#             return
#         self.current_index = min(
#             self.current_index + 1, len(self.feature_ids) - 1
#         )
#         self._navigate_to_current()

#     def go_prev(self):
#         if not self.feature_ids:
#             return
#         self.current_index = max(self.current_index - 1, 0)
#         self._navigate_to_current()

#     def _navigate_to_current(self):
#         if self.current_index < 0 or self.current_index >= len(self.feature_ids):
#             return

#         instance_id = self.feature_ids[self.current_index]
#         fid = self.fid_lookup.get(instance_id)
#         if fid is None:
#             return

#         self.qaqc_layer.removeSelection()
#         self.qaqc_layer.select(fid)

#         feat = self.qaqc_layer.getFeature(fid)
#         box = feat.geometry().boundingBox()
#         # 30% padding, with a fallback of 50 map units for tiny geometries
#         padding = box.width() * 0.3 if box.width() > 0 else 50
#         box.grow(padding)
#         self.iface.mapCanvas().setExtent(box)
#         self.iface.mapCanvas().refresh()

#         self._update_status()

#     # ================================================================== #
#     #  Delete / Undo delete                                              #
#     # ================================================================== #

#     def delete_current(self):
#         if not self.feature_ids or self.current_index < 0:
#             return

#         instance_id = self.feature_ids[self.current_index]
#         fid = self.fid_lookup.get(instance_id)
#         if fid is None:
#             return

#         # Snapshot the full feature before deleting
#         feat = QgsFeature(self.qaqc_layer.getFeature(fid))
#         self.delete_stack.append((self.current_index, instance_id, feat))

#         # Delete from layer and tracking structures
#         self.qaqc_layer.deleteFeature(fid)
#         self.fid_lookup.pop(instance_id, None)
#         self.feature_ids.pop(self.current_index)

#         # Adjust index
#         if self.current_index >= len(self.feature_ids):
#             self.current_index = len(self.feature_ids) - 1

#         if self.feature_ids:
#             self._navigate_to_current()
#         else:
#             self.qaqc_layer.removeSelection()
#             self.dock.info_label.setText("All features deleted or reviewed")

#         self._update_progress()

#     def undo_delete(self):
#         if not self.delete_stack:
#             QMessageBox.information(
#                 self.dock, "Undo", "Nothing to undo."
#             )
#             return

#         original_index, instance_id, feat = self.delete_stack.pop()

#         # Re-add the feature to the layer
#         self.qaqc_layer.addFeature(feat)

#         # addFeature mutates feat and assigns a new internal FID
#         new_fid = feat.id()

#         # Restore tracking structures
#         self.fid_lookup[instance_id] = new_fid
#         insert_at = min(original_index, len(self.feature_ids))
#         self.feature_ids.insert(insert_at, instance_id)
#         self.current_index = insert_at

#         self._navigate_to_current()
#         self._update_progress()
#         self.iface.mapCanvas().refresh()

#     # ================================================================== #
#     #  Handle external deletions (user using native QGIS tools)          #
#     # ================================================================== #

#     def _on_external_delete(self, deleted_fids):
#         # Reverse lookup: internal FID -> instance_id
#         reverse = {v: k for k, v in self.fid_lookup.items()}

#         for fid in deleted_fids:
#             instance_id = reverse.get(fid)
#             if instance_id is not None and instance_id in self.feature_ids:
#                 idx = self.feature_ids.index(instance_id)
#                 self.feature_ids.remove(instance_id)
#                 if instance_id in self.fid_lookup:
#                     self.fid_lookup.pop(instance_id, None)
#                 if idx <= self.current_index and self.current_index > 0:
#                     self.current_index -= 1

#         self._update_progress()
#         if self.feature_ids:
#             if self.current_index >= len(self.feature_ids):
#                 self.current_index = len(self.feature_ids) - 1
#             self._navigate_to_current()
#         else:
#             self.dock.info_label.setText("All features reviewed")

#     def _disconnect_signals(self):
#         if self.qaqc_layer and not sip.isdeleted(self.qaqc_layer):
#             try:
#                 self.qaqc_layer.featuresDeleted.disconnect(
#                     self._on_external_delete
#                 )
#             except TypeError:
#                 pass

#     # ================================================================== #
#     #  Done — merge surviving QAQC features into main layer              #
#     # ================================================================== #

#     def merge_to_main(self):
#         if not self.qaqc_layer or not self.main_layer:
#             QMessageBox.warning(
#                 self.dock, "Error", "Load both layers first."
#             )
#             return

#         if sip.isdeleted(self.qaqc_layer) or sip.isdeleted(self.main_layer):
#             QMessageBox.warning(
#                 self.dock, "Error", "One of the layers has been removed. Reload."
#             )
#             return

#         # Commit QAQC edits so getFeatures() reflects final state
#         self.qaqc_layer.commitChanges()

#         surviving = list(self.qaqc_layer.getFeatures())
#         if not surviving:
#             QMessageBox.information(
#                 self.dock, "Merge",
#                 "No features left in QAQC layer to merge."
#             )
#             return

#         main_count = self.main_layer.featureCount()
#         confirm = QMessageBox.question(
#             self.dock, "Confirm Merge",
#             f"Create a new layer with {main_count} main features + "
#             f"{len(surviving)} QAQC features?",
#             QMessageBox.Yes | QMessageBox.No
#         )
#         if confirm != QMessageBox.Yes:
#             return

#         # Create a new memory layer matching the main layer's geometry and CRS
#         geom_type = self.main_layer.geometryType()
#         geom_map = {0: "Point", 1: "LineString", 2: "Polygon"}
#         geom_str = geom_map.get(geom_type, "Polygon")

#         if self.main_layer.wkbType() in (1004, 1005, 1006, 4, 5, 6):
#             geom_str = f"Multi{geom_str}"

#         crs = self.main_layer.crs().authid()
#         merged_layer = QgsVectorLayer(
#             f"{geom_str}?crs={crs}",
#             f"{self.main_layer.name()}_merged",
#             "memory"
#         )

#         # Copy field definitions from main layer
#         main_fields = self.main_layer.fields()
#         qaqc_fields = self.qaqc_layer.fields()
#         merged_layer.startEditing()
#         merged_layer.dataProvider().addAttributes(main_fields.toList())
#         merged_layer.updateFields()

#         # Copy all features from main layer
#         for feat in self.main_layer.getFeatures():
#             new_feat = QgsFeature(main_fields)
#             new_feat.setGeometry(feat.geometry())
#             new_feat.setAttributes(feat.attributes())
#             merged_layer.addFeature(new_feat)

#         # Copy surviving QAQC features (map fields by name)
#         added = 0
#         for src_feat in surviving:
#             new_feat = QgsFeature(main_fields)
#             new_feat.setGeometry(src_feat.geometry())
#             for i, field in enumerate(main_fields):
#                 qaqc_idx = qaqc_fields.indexOf(field.name())
#                 if qaqc_idx >= 0:
#                     new_feat.setAttribute(i, src_feat.attribute(qaqc_idx))
#             merged_layer.addFeature(new_feat)
#             added += 1

#         merged_layer.commitChanges()
#         QgsProject.instance().addMapLayer(merged_layer)
#         self.iface.mapCanvas().refresh()

#         QMessageBox.information(
#             self.dock, "Merge Complete",
#             f"New layer '{merged_layer.name()}' created with "
#             f"{main_count + added} features.\n"
#             f"Original layers are untouched."
#         )

#         # Reset state
#         self.feature_ids.clear()
#         self.fid_lookup.clear()
#         self.current_index = -1
#         self.delete_stack.clear()
#         self._update_progress()
#         self.dock.info_label.setText("Merge complete. Load new layers to continue.")

#     # ================================================================== #
#     #  UI helpers                                                        #
#     # ================================================================== #

#     def _update_status(self):
#         total = len(self.feature_ids)
#         pos = self.current_index + 1
#         instance_id = self.feature_ids[self.current_index]
#         deleted_count = len(self.delete_stack)
#         self.dock.info_label.setText(
#             f"Feature {pos}/{total}  "
#             f"({self.ID_FIELD}: {instance_id})  |  "
#             f"Deleted: {deleted_count}"
#         )
#         self._update_progress()

#     def _update_progress(self):
#         total = len(self.feature_ids)
#         self.dock.progress.setMaximum(max(total, 1))
#         self.dock.progress.setValue(max(self.current_index + 1, 0))
#         self.dock.progress.setFormat(f"%v / {total} reviewed")

# -*- coding: utf-8 -*-
"""
Feature Navigator - Main Plugin Logic
Copyright (C) 2026 Chima Obi
License: GNU GPL v3
"""

import os
import sip

from qgis.PyQt.QtWidgets import QAction, QMessageBox
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProject, QgsFeature, QgsVectorLayer

from .navigator_dock import NavigatorDockWidget


class FeatureNavigator:
    """QGIS plugin to navigate QAQC features by a configurable attribute
    field, review and delete invalid polygons, and merge survivors into
    a new copy layer."""

    # ------------------------------------------------------------------ #
    #  Change this to whatever attribute field your layer uses.           #
    # ------------------------------------------------------------------ #
    ID_FIELD = "instance_id"

    def __init__(self, iface):
        self.iface = iface
        self.dock = None
        self.action = None
        self.qaqc_layer = None
        self.main_layer = None

        # Navigation state
        self.feature_ids = []       # sorted list of ID_FIELD values
        self.fid_lookup = {}        # ID_FIELD value -> internal QGIS FID
        self.current_index = -1

        # Undo state: list of (list_index, id_value, QgsFeature) tuples
        self.delete_stack = []

    # ================================================================== #
    #  QGIS plugin lifecycle                                             #
    # ================================================================== #

    def initGui(self):
        """Create the toolbar icon and menu entry."""
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        icon = QIcon(icon_path)
        self.action = QAction(
            icon, "Feature Navigator", self.iface.mainWindow()
        )
        self.action.triggered.connect(self.toggle_dock)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu("Feature Navigator", self.action)

    def unload(self):
        """Remove the plugin from QGIS UI."""
        self._disconnect_signals()
        if self.dock:
            self.iface.removeDockWidget(self.dock)
            self.dock = None
        if self.action:
            self.iface.removeToolBarIcon(self.action)
            self.iface.removePluginFromVectorMenu(
                "Feature Navigator", self.action
            )

    # ================================================================== #
    #  Dock widget                                                       #
    # ================================================================== #

    def toggle_dock(self):
        """Show or hide the navigator dock widget."""
        if self.dock is None:
            self.dock = NavigatorDockWidget(self.iface.mainWindow())
            self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock)

            # Wire buttons
            self.dock.btn_load.clicked.connect(self.load_layers)
            self.dock.btn_next.clicked.connect(self.go_next)
            self.dock.btn_prev.clicked.connect(self.go_prev)
            self.dock.btn_delete.clicked.connect(self.delete_current)
            self.dock.btn_undo.clicked.connect(self.undo_delete)
            self.dock.btn_done.clicked.connect(self.merge_to_main)

            self._populate_combos()
        else:
            self.dock.setVisible(not self.dock.isVisible())
            if self.dock.isVisible():
                self._populate_combos()

    def _populate_combos(self):
        """Fill both combo boxes with current vector layers."""
        self.dock.combo_qaqc.clear()
        self.dock.combo_main.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer):
                self.dock.combo_qaqc.addItem(layer.name(), layer.id())
                self.dock.combo_main.addItem(layer.name(), layer.id())

    # ================================================================== #
    #  Layer loading                                                     #
    # ================================================================== #

    def load_layers(self):
        """Validate selections and build the feature navigation list."""
        project = QgsProject.instance()
        qaqc_id = self.dock.combo_qaqc.currentData()
        main_id = self.dock.combo_main.currentData()

        if not qaqc_id or not main_id:
            self.dock.info_label.setText("Select both layers")
            return
        if qaqc_id == main_id:
            self.dock.info_label.setText(
                "QAQC and Main must be different layers"
            )
            return

        self._disconnect_signals()

        self.qaqc_layer = project.mapLayer(qaqc_id)
        self.main_layer = project.mapLayer(main_id)

        # Validate that the ID field exists
        if self.qaqc_layer.fields().indexOf(self.ID_FIELD) < 0:
            self.dock.info_label.setText(
                "Field '{}' not found in QAQC layer".format(self.ID_FIELD)
            )
            return

        # Build ID_FIELD value -> internal FID lookup
        self.fid_lookup.clear()
        duplicates = []
        for feat in self.qaqc_layer.getFeatures():
            id_value = feat[self.ID_FIELD]
            if id_value in self.fid_lookup:
                duplicates.append(str(id_value))
            self.fid_lookup[id_value] = feat.id()

        if duplicates:
            QMessageBox.warning(
                self.dock,
                "Duplicate IDs",
                "Duplicate '{}' values found: {}{}\n\n"
                "Navigation may skip duplicates.".format(
                    self.ID_FIELD,
                    ", ".join(duplicates[:10]),
                    "..." if len(duplicates) > 10 else "",
                ),
            )

        self.feature_ids = sorted(self.fid_lookup.keys())
        self.current_index = -1
        self.delete_stack.clear()

        # Start editing so deletes are buffered and undoable
        if not self.qaqc_layer.isEditable():
            self.qaqc_layer.startEditing()

        # Listen for external deletions (user deleting via canvas tools)
        self.qaqc_layer.featuresDeleted.connect(self._on_external_delete)

        self._update_progress()
        self.dock.info_label.setText(
            "Loaded {} QAQC features (field: {})".format(
                len(self.feature_ids), self.ID_FIELD
            )
        )

    # ================================================================== #
    #  Navigation                                                        #
    # ================================================================== #

    def go_next(self):
        """Advance to the next feature."""
        if not self.feature_ids:
            return
        self.current_index = min(
            self.current_index + 1, len(self.feature_ids) - 1
        )
        self._navigate_to_current()

    def go_prev(self):
        """Go back to the previous feature."""
        if not self.feature_ids:
            return
        self.current_index = max(self.current_index - 1, 0)
        self._navigate_to_current()

    def _navigate_to_current(self):
        """Select and zoom to the current feature."""
        if self.current_index < 0 or \
                self.current_index >= len(self.feature_ids):
            return

        id_value = self.feature_ids[self.current_index]
        fid = self.fid_lookup.get(id_value)
        if fid is None:
            return

        self.qaqc_layer.removeSelection()
        self.qaqc_layer.select(fid)

        feat = self.qaqc_layer.getFeature(fid)
        box = feat.geometry().boundingBox()
        # 30% padding; fallback of 50 map units for tiny geometries
        padding = box.width() * 0.3 if box.width() > 0 else 50
        box.grow(padding)
        self.iface.mapCanvas().setExtent(box)
        self.iface.mapCanvas().refresh()

        self._update_status()

    # ================================================================== #
    #  Delete / Undo delete                                              #
    # ================================================================== #

    def delete_current(self):
        """Delete the current feature and push it onto the undo stack."""
        if not self.feature_ids or self.current_index < 0:
            return

        id_value = self.feature_ids[self.current_index]
        fid = self.fid_lookup.get(id_value)
        if fid is None:
            return

        # Snapshot the full feature before deleting
        feat = QgsFeature(self.qaqc_layer.getFeature(fid))
        self.delete_stack.append((self.current_index, id_value, feat))

        # Delete from layer and tracking structures
        self.qaqc_layer.deleteFeature(fid)
        self.fid_lookup.pop(id_value, None)
        self.feature_ids.pop(self.current_index)

        # Adjust index
        if self.current_index >= len(self.feature_ids):
            self.current_index = len(self.feature_ids) - 1

        if self.feature_ids:
            self._navigate_to_current()
        else:
            self.qaqc_layer.removeSelection()
            self.dock.info_label.setText("All features deleted or reviewed")

        self._update_progress()

    def undo_delete(self):
        """Restore the most recently deleted feature."""
        if not self.delete_stack:
            QMessageBox.information(
                self.dock, "Undo", "Nothing to undo."
            )
            return

        original_index, id_value, feat = self.delete_stack.pop()

        # Re-add the feature to the layer
        self.qaqc_layer.addFeature(feat)

        # addFeature mutates feat and assigns a new internal FID
        new_fid = feat.id()

        # Restore tracking structures
        self.fid_lookup[id_value] = new_fid
        insert_at = min(original_index, len(self.feature_ids))
        self.feature_ids.insert(insert_at, id_value)
        self.current_index = insert_at

        self._navigate_to_current()
        self._update_progress()
        self.iface.mapCanvas().refresh()

    # ================================================================== #
    #  Handle external deletions (user using native QGIS tools)          #
    # ================================================================== #

    def _on_external_delete(self, deleted_fids):
        """Re-sync internal state when features are deleted outside the
        plugin (e.g. via the QGIS delete key)."""
        # Reverse lookup: internal FID -> ID_FIELD value
        reverse = {v: k for k, v in self.fid_lookup.items()}

        for fid in deleted_fids:
            id_value = reverse.get(fid)
            if id_value is not None and id_value in self.feature_ids:
                idx = self.feature_ids.index(id_value)
                self.feature_ids.remove(id_value)
                self.fid_lookup.pop(id_value, None)
                if idx <= self.current_index and self.current_index > 0:
                    self.current_index -= 1

        self._update_progress()
        if self.feature_ids:
            if self.current_index >= len(self.feature_ids):
                self.current_index = len(self.feature_ids) - 1
            self._navigate_to_current()
        else:
            self.dock.info_label.setText("All features reviewed")

    def _disconnect_signals(self):
        """Safely disconnect layer signals, guarding against deleted C++
        objects that can occur when layers are removed from the project."""
        if self.qaqc_layer and not sip.isdeleted(self.qaqc_layer):
            try:
                self.qaqc_layer.featuresDeleted.disconnect(
                    self._on_external_delete
                )
            except TypeError:
                pass

    # ================================================================== #
    #  Done - merge surviving QAQC features into a NEW copy layer        #
    # ================================================================== #

    def merge_to_main(self):
        """Create a new layer combining main + surviving QAQC features.
        Original layers are never modified."""
        if not self.qaqc_layer or not self.main_layer:
            QMessageBox.warning(
                self.dock, "Error", "Load both layers first."
            )
            return

        if sip.isdeleted(self.qaqc_layer) or sip.isdeleted(self.main_layer):
            QMessageBox.warning(
                self.dock, "Error",
                "One of the layers has been removed. Please reload."
            )
            return

        # Commit QAQC edits so getFeatures() reflects final state
        self.qaqc_layer.commitChanges()

        surviving = list(self.qaqc_layer.getFeatures())
        if not surviving:
            QMessageBox.information(
                self.dock, "Merge",
                "No features left in QAQC layer to merge."
            )
            return

        main_count = self.main_layer.featureCount()
        confirm = QMessageBox.question(
            self.dock,
            "Confirm Merge",
            "Create a new layer with {} main features + "
            "{} QAQC features?".format(main_count, len(surviving)),
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return

        # Determine geometry type string for the memory layer
        geom_type = self.main_layer.geometryType()
        geom_map = {0: "Point", 1: "LineString", 2: "Polygon"}
        geom_str = geom_map.get(geom_type, "Polygon")

        # Check for multi-geometry variants
        wkb = self.main_layer.wkbType()
        multi_wkb_types = (4, 5, 6, 1004, 1005, 1006, 3004, 3005, 3006)
        if wkb in multi_wkb_types:
            geom_str = "Multi{}".format(geom_str)

        crs = self.main_layer.crs().authid()
        merged_layer = QgsVectorLayer(
            "{}?crs={}".format(geom_str, crs),
            "{}_merged".format(self.main_layer.name()),
            "memory",
        )

        # Copy field definitions from the main layer
        main_fields = self.main_layer.fields()
        qaqc_fields = self.qaqc_layer.fields()
        merged_layer.startEditing()
        merged_layer.dataProvider().addAttributes(main_fields.toList())
        merged_layer.updateFields()

        # Copy all features from the main layer
        for feat in self.main_layer.getFeatures():
            new_feat = QgsFeature(main_fields)
            new_feat.setGeometry(feat.geometry())
            new_feat.setAttributes(feat.attributes())
            merged_layer.addFeature(new_feat)

        # Copy surviving QAQC features, mapping attributes by field name
        added = 0
        for src_feat in surviving:
            new_feat = QgsFeature(main_fields)
            new_feat.setGeometry(src_feat.geometry())
            for i, field in enumerate(main_fields):
                qaqc_idx = qaqc_fields.indexOf(field.name())
                if qaqc_idx >= 0:
                    new_feat.setAttribute(i, src_feat.attribute(qaqc_idx))
            merged_layer.addFeature(new_feat)
            added += 1

        merged_layer.commitChanges()
        QgsProject.instance().addMapLayer(merged_layer)
        self.iface.mapCanvas().refresh()

        QMessageBox.information(
            self.dock,
            "Merge Complete",
            "New layer '{}' created with {} features.\n"
            "Original layers are untouched.".format(
                merged_layer.name(), main_count + added
            ),
        )

        # Reset state
        self.feature_ids.clear()
        self.fid_lookup.clear()
        self.current_index = -1
        self.delete_stack.clear()
        self._update_progress()
        self.dock.info_label.setText(
            "Merge complete. Load new layers to continue."
        )

    # ================================================================== #
    #  UI helpers                                                        #
    # ================================================================== #

    def _update_status(self):
        """Update the info label with current position and delete count."""
        total = len(self.feature_ids)
        pos = self.current_index + 1
        id_value = self.feature_ids[self.current_index]
        deleted_count = len(self.delete_stack)
        self.dock.info_label.setText(
            "Feature {}/{}  ({}: {})  |  Deleted: {}".format(
                pos, total, self.ID_FIELD, id_value, deleted_count
            )
        )
        self._update_progress()

    def _update_progress(self):
        """Update the progress bar."""
        total = len(self.feature_ids)
        self.dock.progress.setMaximum(max(total, 1))
        self.dock.progress.setValue(max(self.current_index + 1, 0))
        self.dock.progress.setFormat("%v / {} reviewed".format(total))
