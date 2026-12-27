"""Catálogo único de tamaños de etiqueta (órdenes e inventario). docs/ETIQUETAS-TAMANOS.md.

Cada tamaño indica su aplicación recomendada; los dos módulos ofrecen la misma lista y el tamaño personalizado.
100 × 80 mm se conserva como tamaño anterior de la etiqueta del equipo (preferencias ya guardadas)."""

PRESETS = (
    ('100x60', 100, 60, 'Equipos de servicio técnico'),
    ('100x50', 100, 50, 'Servicio compacto'),
    ('80x50', 80, 50, 'Equipos y accesorios'),
    ('60x40', 60, 40, 'Inventario'),
    ('50x30', 50, 30, 'Repuestos'),
    ('40x30', 40, 30, 'Componentes'),
)
LEGACY = {'100x80': (100, 80)}
CUSTOM = {'width': (40, 120), 'height': (30, 120)}
SIZES = {key: (w, h) for key, w, h, _ in PRESETS}


def resolve(size, width='', height='', default='100x60', legacy=False):
    """Devuelve (ancho, alto) en mm. Lanza ValueError con un mensaje claro si el tamaño no es válido."""
    size = (size or default).strip()
    if size in SIZES:
        return SIZES[size]
    if legacy and size in LEGACY:
        return LEGACY[size]
    if size != 'custom':
        raise ValueError('Selecciona un tamaño de etiqueta disponible.')
    (wmin, wmax), (hmin, hmax) = CUSTOM['width'], CUSTOM['height']
    try:
        w, h = float(width), float(height)
    except (TypeError, ValueError):
        w = h = 0
    if not (wmin <= w <= wmax and hmin <= h <= hmax):
        raise ValueError('El tamaño personalizado admite ancho %d–%d mm y alto %d–%d mm.' % (wmin, wmax, hmin, hmax))
    return w, h
