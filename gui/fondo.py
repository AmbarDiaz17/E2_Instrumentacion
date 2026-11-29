"""Imágenes de fondo de las ventanas de inicio y menú."""
from gui.comun import GUI_DIR


def poner_fondo(ventana, archivo: str):
    """Usa gui/imagenes/<archivo> como fondo. Si no existe, queda el color del .ui."""
    ruta = GUI_DIR / "imagenes" / archivo
    ventana.statusbar.hide()  # deja la ventana cuadrada, como la imagen
    if ruta.exists():
        ventana.centralwidget.setStyleSheet(
            f'#centralwidget {{ border-image: url("{ruta.as_posix()}") 0 0 0 0 stretch stretch; }}')
