import pandas as pd
import math

# Haversine-функция
def haversine(lat1, lon1, lat2, lon2):
    R = 6371000  # Радиус Земли в метрах
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2) ** 2 + \
        math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2

    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

# Загрузка CSV с явным указанием разделителя
# df1 = pd.read_csv('/Users/dmitriypodkovko/Desktop/dp.csv', sep=';')
# df2 = pd.read_csv('/Users/dmitriypodkovko/Desktop/vm.csv', sep=';')
df1 = pd.read_csv('/home/pda/Desktop/dp.csv', sep=';')
df2 = pd.read_csv('/home/pda/Desktop/vm.csv', sep=';')


# Удаляем возможные пробелы вокруг имён колонок
df1.columns = df1.columns.str.strip()
df2.columns = df2.columns.str.strip()

# 👉 Проверка: выводим имена колонок и первые строки
#print("📌 df1.columns:", df1.columns.tolist())
#print("📌 df2.columns:", df2.columns.tolist())

#print("\n🔍 Пример DATETIME из df1:")
#print(df1.iloc[0])

#print("\n🔍 Пример DATETIME из df2:")
#print(df2.iloc[0])


# Преобразование времени
df1['DATETIME'] = pd.to_datetime(df1['DATETIME'], format='%Y.%m.%d %H:%M:%S')
df2['DATETIME'] = pd.to_datetime(df2['DATETIME'], format='%Y.%m.%d %H:%M:%S')

MAX_TIME_DIFF = pd.Timedelta(minutes=2)
MAX_DISTANCE_METERS = 50

intersections = []

for i, row1 in df1.iterrows():
    lat1, lon1 = row1['latitude'], row1['longitude']
    time1 = row1['DATETIME']

    df2_near_time = df2[(df2['DATETIME'] >= time1 - MAX_TIME_DIFF) & (df2['DATETIME'] <= time1 + MAX_TIME_DIFF)]

    for j, row2 in df2_near_time.iterrows():
        lat2, lon2 = row2['latitude'], row2['longitude']
        time2 = row2['DATETIME']

        distance = haversine(lat1, lon1, lat2, lon2)
        if distance <= MAX_DISTANCE_METERS:
            intersections.append({
                'TA_1': row1['TA'],
                'LAT_1': lat1,
                'LON_1': lon1,
                'DT_1': time1,
                'TA_2': row2['TA'],
                'LAT_2': lat2,
                'LON_2': lon2,
                'DT_2': time2,
                'distance_m': round(distance, 2),
                'time_diff_s': abs((time1 - time2).total_seconds())
            })

result_df = pd.DataFrame(intersections)
result_df.to_csv('/home/pda/Desktop/intersections.csv', index=False)
print(f'✅ Найдено пересечений: {len(result_df)}')


from qgis.core import (
    QgsVectorLayer, QgsProject, QgsFeature, QgsGeometry,
    QgsPointXY, QgsFields, QgsField, QgsWkbTypes,
    QgsVectorDataProvider
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor
from collections import Counter

# 📌 Удаляем старый слой "Пересечения", если есть
project = QgsProject.instance()
for layer in project.mapLayers().values():
    if layer.name() == "intersections":
        project.removeMapLayer(layer)

# 📌 Создаем новый временный слой линий типа LineString
mem_layer = QgsVectorLayer("LineString?crs=EPSG:4326", "intersections", "memory")
prov = mem_layer.dataProvider()

# Определяем поля
fields = QgsFields()
fields.append(QgsField("TA_1", QVariant.String))
fields.append(QgsField("LAT_1", QVariant.Double))
fields.append(QgsField("LON_1", QVariant.Double))
fields.append(QgsField("DT_1", QVariant.DateTime)) 
#fields.append(QgsField("DT_1", QVariant.String))
fields.append(QgsField("TA_2", QVariant.String))
fields.append(QgsField("LAT_2", QVariant.Double))
fields.append(QgsField("LON_2", QVariant.Double))
fields.append(QgsField("DT_2", QVariant.DateTime))
#fields.append(QgsField("DT_2", QVariant.String))
fields.append(QgsField("distance_m", QVariant.Double))
fields.append(QgsField("time_diff_s", QVariant.Double))
prov.addAttributes(fields)
mem_layer.updateFields()


from qgis.PyQt.QtCore import QDateTime

# 👉Добавляем по одной фиче на каждое пересечение
for row in intersections:
    feat = QgsFeature()
    feat.setFields(fields)
    feat.setGeometry(QgsGeometry.fromPolylineXY([
        QgsPointXY(row['LON_1'], row['LAT_1']),
        QgsPointXY(row['LON_2'], row['LAT_2'])
    ]))
    feat.setAttribute("TA_1", str(row['TA_1']))
    feat.setAttribute("LAT_1", row['LAT_1'])
    feat.setAttribute("LON_1", row['LON_1'])
    
    # ⏱️ Преобразуем в QDateTime строго ISO
    dt1_str = row['DT_1'].strftime('%Y-%m-%dT%H:%M:%S')
    dt2_str = row['DT_2'].strftime('%Y-%m-%dT%H:%M:%S')
    feat.setAttribute("DT_1", QDateTime.fromString(dt1_str, Qt.ISODate))
    feat.setAttribute("TA_2", str(row['TA_2']))
    feat.setAttribute("LAT_2", row['LAT_2'])
    feat.setAttribute("LON_2", row['LON_2'])
    feat.setAttribute("DT_2", QDateTime.fromString(dt2_str, Qt.ISODate))

#    feat.setAttribute("DT_1", row['DT_1'].isoformat())  # 👈 строка, а не QDateTime
#    feat.setAttribute("DT_1", QDateTime.fromString(str(row['DT_1']), Qt.ISODate))
#    feat.setAttribute("DT_1", row['DT_1'].strftime('%Y-%m-%dT%H:%M:%S'))  # 👈 строго ISO без микросекунд

#    feat.setAttribute("DT_2", row['DT_2'].isoformat())  # 👈 строка, а не QDateTime
#    feat.setAttribute("DT_2", QDateTime.fromString(str(row['DT_2']), Qt.ISODate))
#    feat.setAttribute("DT_2", row['DT_2'].strftime('%Y-%m-%dT%H:%M:%S'))  # 👈 тоже

    feat.setAttribute("distance_m", row['distance_m'])
    feat.setAttribute("time_diff_s", row['time_diff_s'])
    prov.addFeature(feat)

mem_layer.updateExtents()
QgsProject.instance().addMapLayer(mem_layer)

# 🎨 Стилизация слоя: красная линия, толщина 1.5px
symbol = mem_layer.renderer().symbol()
symbol.setWidth(1.5)
#symbol.setColor(QColor("red"))
symbol.setColor(QColor("#FF0000"))  # Ярко-красный
mem_layer.triggerRepaint()

# 🗺 Центрирование карты + масштаб
iface.mapCanvas().setExtent(mem_layer.extent())
#iface.mapCanvas().zoomScale(10000)  # Измените масштаб при необходимости
iface.mapCanvas().refresh()

print("✅ Слой-линий 'Пересечения' добавлен, карта отцентрирована и стилизована.")

# ⚠️ Поиск подозрительных TA
from collections import Counter
ta_list = result_df['TA_1'].tolist() + result_df['TA_2'].tolist()
ta_counts = Counter(ta_list)
suspect_ta = [ta for ta, count in ta_counts.items() if count > 3]

if suspect_ta:
    print("\n⚠️ Подозрительные TA (встречаются чаще 3 раз):")
    for ta in suspect_ta:
        print(f"  - {ta}: {ta_counts[ta]} раз")
else:
    print("\n✅ Подозрительных TA не найдено.")
    
print(f"📊 Всего линий пересечений: {len(intersections)}")

