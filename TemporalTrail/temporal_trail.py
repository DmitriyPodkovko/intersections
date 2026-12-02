from qgis.PyQt.QtWidgets import QAction, QLabel, QSpinBox, QHBoxLayout, QWidget
from qgis.PyQt.QtCore import QDateTime, Qt, QTimer
from qgis.core import QgsProject, QgsVectorLayer, QgsFeatureRequest
from qgis.utils import iface

class TemporalTrail:
    def __init__(self, iface):
        self.iface = iface
        self.step_minutes = 30
        self.current_time = None
        self.layers = {}
        self.trail_layers = {}  # ❗️ теперь хранит только один прошлый шаг
        self.actions = []
        self.label = QLabel()
        self.step_box = QSpinBox()
        self.previous_time = None  # ❗️ добавлено
        self.auto_timer = QTimer()
        self.auto_direction = None  # 'forward' or 'backward'
        self.min_time = None
        self.max_time = None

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

        self.action_auto_bwd = QAction('⏪⏪ Auto Backward', self.iface.mainWindow())
        self.action_auto_bwd.triggered.connect(self.start_auto_backward)
        self.iface.addToolBarIcon(self.action_auto_bwd)

        self.action_stop = QAction('⏹ Stop', self.iface.mainWindow())
        self.action_stop.triggered.connect(self.stop_auto)
        self.iface.addToolBarIcon(self.action_stop)

        self.action_auto_fwd = QAction('⏩⏩ Auto Forward', self.iface.mainWindow())
        self.action_auto_fwd.triggered.connect(self.start_auto_forward)
        self.iface.addToolBarIcon(self.action_auto_fwd)

        self.actions.extend([
                self.action_back, self.action_forward,
                self.action_auto_fwd, self.action_auto_bwd,
                self.action_stop
            ])

        self.auto_timer.timeout.connect(self.auto_step)

        container = QWidget()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)
        layout.addWidget(self.step_box)
        container.setLayout(layout)
        self.iface.statusBarIface().addPermanentWidget(container)
        self.find_layers()
        # Создать trail-слои сразу
        past_color = '150,150,150'
        for name, layer in self.layers.items():
            self.trail_layers[name] = self.create_trail_layer(layer, past_color)
        self.set_initial_time()
        self.update_layers(initial=True)

#    def unload(self):
#        for action in self.actions:
#            self.iface.removeToolBarIcon(action)
#        self.label.deleteLater()
#        self.step_box.deleteLater()

    def unload(self):
        for action in self.actions:
            self.iface.removeToolBarIcon(action)
        self.label.deleteLater()
        self.step_box.deleteLater()
        self.auto_timer.stop()


    def update_step_minutes(self, value):
        self.step_minutes = value

    def find_layers(self):
        for layer in QgsProject.instance().mapLayers().values():
            if layer.type() == QgsVectorLayer.VectorLayer:
                name = layer.name()
                field_names = [f.name() for f in layer.fields()]
                if name in ['dp', 'vm'] and 'DATETIME' in field_names:
                    self.layers[name] = layer
                elif name == 'intersections' and 'DT_1' in field_names and 'DT_2' in field_names:
                    self.layers[name] = layer

#    def set_initial_time(self):
#        min_times = []
#        for name, layer in self.layers.items():
#            field = 'DATETIME' if name in ['dp', 'vm'] else 'DT_1'
#            for f in layer.getFeatures():
#                dt = f[field]
#                if isinstance(dt, QDateTime) and dt.isValid():
#                    min_times.append(dt)
#        if min_times:
#            self.current_time = min(min_times)


    def set_initial_time(self):
        all_times = []
        for name, layer in self.layers.items():
            if name in ['dp', 'vm']:
                for f in layer.getFeatures():
                    dt = f['DATETIME']
                    if isinstance(dt, QDateTime) and dt.isValid():
                        all_times.append(dt)
        if all_times:
            self.min_time = min(all_times)
            self.max_time = max(all_times)
            self.current_time = self.min_time


    def step_forward(self):
        if self.current_time:
            self.current_time = self.current_time.addSecs(self.step_minutes * 60)
            self.update_layers()

    def step_backward(self):
        if self.current_time:
            self.current_time = self.current_time.addSecs(-self.step_minutes * 60)
            self.update_layers()

    def start_auto_forward(self):
        self.auto_direction = 'forward'
        self.auto_timer.start(1000)  # шагать каждую секунду

    def start_auto_backward(self):
        self.auto_direction = 'backward'
        self.auto_timer.start(1000)

    def auto_step(self):
        if not self.current_time:
            self.auto_timer.stop()
            return

        # Проверка на достижение конца/начала
        if self.auto_direction == 'forward':
            if self.current_time >= self.max_time:
                self.auto_timer.stop()
                return
            self.step_forward()
        elif self.auto_direction == 'backward':
            if self.current_time <= self.min_time:
                self.auto_timer.stop()
                return
            self.step_backward()

    def stop_auto(self):
        self.auto_timer.stop()

    def create_trail_layer(self, original_layer, color_rgb):
        trail = original_layer.clone()
        trail.setName(f"trail_{original_layer.name()}")
        symbol = trail.renderer().symbol()
        symbol.setColor(Qt.gray)
        symbol.setOpacity(0.4)
        QgsProject.instance().addMapLayer(trail, False)
        QgsProject.instance().layerTreeRoot().insertLayer(0, trail)
        return trail


    def update_layers(self, initial=False):
        if not self.current_time:
            return

        current_str = self.current_time.toString("yyyy-MM-ddTHH:mm:ss")
        past_color = '150,150,150'

        for name, layer in self.layers.items():
            # --- Формируем выражения для текущего слоя ---
            if name == 'intersections':
                expr_current = f"\"DT_1\" >= '{current_str}' AND \"DT_2\" <= '{current_str}'"
            else:
                window_start = self.current_time.addSecs(-30)
                window_end = self.current_time.addSecs(30)
                start_str = window_start.toString("yyyy-MM-ddTHH:mm:ss")
                end_str = window_end.toString("yyyy-MM-ddTHH:mm:ss")
                expr_current = f"\"DATETIME\" >= '{start_str}' AND \"DATETIME\" <= '{end_str}'"

            # Устанавливаем фильтр текущего слоя
            layer.setSubsetString(expr_current)

            # --- Trail слой: фильтр по previous_time ---
            if self.previous_time:
                if name == 'intersections':
                    prev_str = self.previous_time.toString("yyyy-MM-ddTHH:mm:ss")
                    expr_trail = f"\"DT_1\" >= '{prev_str}' AND \"DT_2\" <= '{prev_str}'"
                else:
                    prev_start = self.previous_time.addSecs(-30)
                    prev_end = self.previous_time.addSecs(30)
                    prev_start_str = prev_start.toString("yyyy-MM-ddTHH:mm:ss")
                    prev_end_str = prev_end.toString("yyyy-MM-ddTHH:mm:ss")
                    expr_trail = f"\"DATETIME\" >= '{prev_start_str}' AND \"DATETIME\" <= '{prev_end_str}'"
            else:
                expr_trail = "false"

            # --- Если trail-слоя нет — создаём ---
            if name not in self.trail_layers:
                trail = self.create_trail_layer(layer, past_color)
                self.trail_layers[name] = trail

            # Устанавливаем фильтр для trail слоя
            self.trail_layers[name].setSubsetString(expr_trail)

        # Обновляем previous_time только в конце
        self.previous_time = self.current_time

        self.label.setText(f"Current time: {self.current_time.toString('yyyy-MM-dd HH:mm:ss')}")
        iface.mapCanvas().refresh()


#    def update_layers(self, initial=False):
#        if not self.current_time:
#            return

#        current_str = self.current_time.toString("yyyy-MM-ddTHH:mm:ss")

#        for name, layer in self.layers.items():
            # --- Формируем выражения для текущего времени ---
#            if name == 'intersections':
#                expr_current = f"\"DT_1\" >= '{current_str}' AND \"DT_2\" <= '{current_str}'"
#            else:
#                window_start = self.current_time.addSecs(-30)
#                window_end = self.current_time.addSecs(30)
#                start_str = window_start.toString("yyyy-MM-ddTHH:mm:ss")
#                end_str = window_end.toString("yyyy-MM-ddTHH:mm:ss")
#                expr_current = f"\"DATETIME\" >= '{start_str}' AND \"DATETIME\" <= '{end_str}'"

            # --- Получаем слой шлейфа ---
#            trail_layer = self.trail_layers.get(name)

            # --- Проверяем: есть ли новые данные ---
#            new_features = list(layer.getFeatures(QgsFeatureRequest().setFilterExpression(expr_current)))

            # 👉 Устанавливаем фильтр текущего слоя — всегда
#            layer.setSubsetString(expr_current)

            # 👉 Если появились новые данные — обновляем trail
#            if new_features:
#                if self.previous_time:
#                    if name == 'intersections':
#                        prev_str = self.previous_time.toString("yyyy-MM-ddTHH:mm:ss")
#                        expr_trail = f"\"DT_1\" >= '{prev_str}' AND \"DT_2\" <= '{prev_str}'"
#                    else:
#                        prev_start = self.previous_time.addSecs(-30)
#                        prev_end = self.previous_time.addSecs(30)
#                        prev_start_str = prev_start.toString("yyyy-MM-ddTHH:mm:ss")
#                        prev_end_str = prev_end.toString("yyyy-MM-ddTHH:mm:ss")
#                        expr_trail = f"\"DATETIME\" >= '{prev_start_str}' AND \"DATETIME\" <= '{prev_end_str}'"

#                    if trail_layer:
#                        trail_layer.setSubsetString(expr_trail)

                # 👉 Обновляем previous_time только если новые появились
#                self.previous_time = self.current_time

#            elif initial:
                # 🔸 Если initial=True и нет previous_time — отключаем trail
#                if trail_layer:
#                    trail_layer.setSubsetString("false")

            # 👉 Если нет новых данных и not initial — trail остаётся как был (не обновляем)

#        self.label.setText(f"Current time: {self.current_time.toString('yyyy-MM-dd HH:mm:ss')}")
#        iface.mapCanvas().refresh()
