from qgis.PyQt.QtWidgets import QAction, QLabel, QSpinBox, QHBoxLayout, QWidget
from qgis.PyQt.QtCore import QDateTime, QTimer, Qt
from qgis.core import QgsProject, QgsVectorLayer
from qgis.utils import iface
import datetime

class TemporalNavigator:
    def __init__(self, iface):
        self.iface = iface
        self.step_minutes = 30
        self.current_time = None
        self.layers = {}
        self.actions = []
        self.label = QLabel()
        self.step_box = QSpinBox()

    def initGui(self):
        self.action_back = QAction('⏪ Backward', self.iface.mainWindow())
        self.action_back.triggered.connect(self.step_backward)
        self.iface.addToolBarIcon(self.action_back)

        self.action_forward = QAction('⏩ Forward', self.iface.mainWindow())
        self.action_forward.triggered.connect(self.step_forward)
        self.iface.addToolBarIcon(self.action_forward)

        self.step_box.setMinimum(1)
        self.step_box.setMaximum(1440)
        self.step_box.setValue(self.step_minutes)
        self.step_box.setSuffix(" min")
        self.step_box.valueChanged.connect(self.update_step_minutes)

        container = QWidget()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)
        layout.addWidget(self.step_box)
        container.setLayout(layout)
        self.iface.statusBarIface().addPermanentWidget(container)

        self.actions.extend([self.action_back, self.action_forward])
        self.find_layers()
        self.trail_layers = {}
        for name, lyr in self.layers.items():
            trail = duplicate_layer(lyr, "_trail")
            self.trail_layers[name] = trail
        self.set_initial_time()
        self.update_layers()

    def unload(self):
        for action in self.actions:
            self.iface.removeToolBarIcon(action)
        self.label.deleteLater()
        self.step_box.deleteLater()

    def update_step_minutes(self, value):
        self.step_minutes = value

    def find_layers(self):
        for layer in QgsProject.instance().mapLayers().values():
            if layer.type() == QgsVectorLayer.VectorLayer:
                field_names = [f.name() for f in layer.fields()]
                if (
                    layer.name() in ['dp', 'vm'] and 'DATETIME' in field_names
                ) or (
                    layer.name() == 'intersections' and 'DT_1' in field_names and 'DT_2' in field_names
                ):
                    self.layers[layer.name()] = layer

    def set_initial_time(self):
        min_times = []
        for name, layer in self.layers.items():
            if name in ['dp', 'vm']:
                times = [f['DATETIME'] for f in layer.getFeatures()
                         if isinstance(f['DATETIME'], QDateTime) and f['DATETIME'].isValid()]
            elif name == 'intersections':
                times = []
                for f in layer.getFeatures():
                    dt1 = f['DT_1']
                    dt2 = f['DT_2']
                    if isinstance(dt1, QDateTime) and dt1.isValid():
                        times.append(dt1)
                    if isinstance(dt2, QDateTime) and dt2.isValid():
                        times.append(dt2)
            else:
                times = []

            if times:
                min_times.append(min(times))

        if min_times:
            self.current_time = min(min_times)

    def step_forward(self):
        if self.current_time:
            self.current_time = self.current_time.addSecs(self.step_minutes * 60)
            self.update_layers()

    def step_backward(self):
        if self.current_time:
            self.current_time = self.current_time.addSecs(-self.step_minutes * 60)
            self.update_layers()

    def duplicate_layer(src_layer, name_suffix):
        prj = QgsProject.instance()
        dup = src_layer.clone()
        dup.setName(src_layer.name() + name_suffix)
        # Простейший стиль: тот же символ, но меняем прозрачность
        sym = dup.renderer().symbol().clone()
        sym.setOpacity(0.3)                # 30 % = более тускло
        dup.renderer().setSymbol(sym)
        prj.addMapLayer(dup, False)        # False → не в легенду корнем
        prj.layerTreeRoot().insertLayer(0, dup)
        return dup

    def update_layers(self):
        if not self.current_time:
            return

        now_iso  = self.current_time.toString("yyyy-MM-ddTHH:mm:ss")
        win_start = self.current_time.addSecs(-30)
        win_end   = self.current_time.addSecs( 30)
        start_iso = win_start.toString("yyyy-MM-ddTHH:mm:ss")
        end_iso   = win_end.toString  ("yyyy-MM-ddTHH:mm:ss")

        for name, live in self.layers.items():
            trail = self.trail_layers[name]

            # --- точки dp / vm --------------------------------------------
            if name in ["dp", "vm"]:
                live_expr  = f"\"DATETIME\" >= '{start_iso}' AND \"DATETIME\" <= '{end_iso}'"
                trail_expr = f"\"DATETIME\" <  '{start_iso}'"         # всё раньше окна

            # --- линии intersections --------------------------------------
            else:  # intersections
                # вариант «активно сейчас» (началось раньше, не закончилось):
                live_expr  = f"\"DT_1\" <= '{now_iso}' AND \"DT_2\" >= '{now_iso}'"
                trail_expr = f"\"DT_2\" <  '{now_iso}'"               # закончились раньше

            live.setSubsetString(live_expr)
            trail.setSubsetString(trail_expr)

        self.label.setText(f"Current: {self.current_time.toString('yyyy-MM-dd HH:mm:ss')}")
        iface.mapCanvas().refresh()

