from .main_plugin import TemporalNavigator

def classFactory(iface):
    return TemporalNavigator(iface)
