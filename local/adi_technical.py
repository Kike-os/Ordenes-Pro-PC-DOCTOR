"""Local retrieval for explicit technical queries in the administrative assistant."""
import re
import unicodedata

import adi_lab_search

REFERENCES = (
    ('Microsoft Learn · UEFI', 'https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-uefi',
     'bios uefi arranque firmware post informática',
     'BIOS y UEFI son interfaces de firmware que inicializan el equipo antes del sistema operativo. UEFI define requisitos de arranque específicos; identifica el modelo y la versión antes de aplicar una solución.'),
    ('Microsoft Learn · Batería y alimentación', 'https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/battery-and-power-subsystem-hardware-design',
     'batería alimentación carga microelectrónica ec kbc controlador integrado electrónica',
     'El controlador integrado puede intervenir en alimentación, carga y teclado. La arquitectura general no identifica los puntos de medida de una placa concreta.'),
    ('Microsoft Learn · Powercfg', 'https://learn.microsoft.com/en-gb/windows-hardware/design/device-experiences/powercfg-command-line-options',
     'batería batteryreport powercfg windows autonomía informática',
     'Powercfg /batteryreport genera un informe del historial de uso de la batería en Windows. Suspende las mediciones físicas ante una alerta crítica de seguridad.'),
    ('Microchip · SST26VF064B', 'https://www.microchip.com/en-us/product/SST26VF064B',
     'programación memorias memoria spi nor chip flash microelectrónica firmware',
     'Consulta la referencia completa del circuito y su hoja de datos antes de trasladar parámetros de una memoria a otra.'),
    ('Intel Support · Firmware ME', 'https://www.intel.com/content/www/us/en/support/articles/000025619/graphics.html',
     'intel me csme txe firmware region',
     'Intel explica que los fabricantes personalizan el firmware ME. Busca el paquete oficial para el modelo y revisión de la placa; no sustituyas una región por una de otro equipo sin comprobar compatibilidad.'),
    ('Intel · Glosario BIOS NUC', 'https://www.intel.com/content/dam/support/us/en/documents/mini-pcs/BIOSGlossary_NUC.pdf',
     'ec kbc controlador integrado it8227e firmware revision',
     'La versión del firmware EC es un dato distinto de la versión ME. Para programar un controlador identifica su marcado y revisión, consulta el soporte del programador y la documentación de la placa; no asumas compatibilidad por el encapsulado.'),
    ('Texas Instruments · Etapas buck SLVA057', 'https://www.ti.com/lit/an/slva057/slva057.pdf',
     'mosfet pwm buck convertidor regulador alimentacion cortocircuito electronica microelectronica',
     'La nota técnica describe las etapas de potencia de convertidores buck. Contrasta la topología y el controlador de tu placa con su hoja de datos antes de medir; los valores dependen del circuito específico.'),
    ('Microsoft Learn · Arranque de Windows', 'https://learn.microsoft.com/es-es/troubleshoot/windows-client/performance/windows-boot-issues-troubleshooting',
     'windows arranque inicio boot bcd winload kernel pantalla azul',
     'Localiza la fase en que el equipo se detiene: inicio de firmware, gestor de arranque, cargador o kernel. Anota el error exacto y comprueba si el equipo permite acceder al entorno de recuperación.'),
    ('HP Support · Atascos de papel', 'https://support.hp.com/us-en/document/ish_7194455-7194384-16',
     'impresora impresoras impresión atasco papel diagnóstico',
     'En los modelos cubiertos, la impresora indica la ubicación del atasco. Consulta las instrucciones del modelo y de la ubicación indicada.'),
    ('PlayStation Support · Indicadores de encendido', 'https://www.playstation.com/en-us/support/hardware/ps5-ps4-power-indicator-lights/',
     'consola consolas playstation ps4 ps5 indicador sobrecalentamiento',
     'El color y el patrón del indicador de PS4 o PS5 orientan el diagnóstico. Compáralos con la guía de la consola específica.'),
)


def answer(text, user):
    if not user or user['role'] != 'administrador':
        return None
    match = re.match(r'^consulta t[eé]cnica\s*:\s*(.*)$', text, re.I | re.S)
    if match:
        query = match[1].strip()
    else:
        # Solo preguntas didácticas explícitas. No interceptar datos del taller,
        # órdenes ni preguntas sobre el inventario, clientes o facturación.
        folded = ''.join(ch for ch in unicodedata.normalize('NFD', text.lower())
                         if not unicodedata.combining(ch))
        if (not re.match(r'^\s*[¿¡]?(?:que es|que significa|como funciona|como programar|como diagnosticar|explicame)\b', folded)
                or re.search(r'\b(?:orden(?:es)?|cliente[s]?|inventario|stock|taller|factura[s]?|ventas|caja|presupuesto[s]?|cita[s]?)\b', folded)
                or not re.search(r'\b(?:bios|uefi|kbc|ec|spi|mosfet|pwm|firmware|csme|it8227e|microelectronica|electronica|bateria|impresora|ps5|powercfg|windows|bcd|winload)\b', folded)):
            return None
        query = text.strip()
    if not query:
        return {'answer': 'Escribe el modelo, el síntoma o el tema técnico que quieres consultar.',
                'source': 'documentacion', 'sources': [], 'links': []}

    excerpts, sources, links = [], [], []
    terms = set(adi_lab_search.words(query)) - adi_lab_search.COMMON - {'diagnostico', 'diagnosticar', 'informacion', 'programar', 'funciona', 'significa', 'explicame'}
    ranked = sorted(REFERENCES, key=lambda ref: -len(terms.intersection(adi_lab_search.words(ref[2]))))
    for title, url, tags, excerpt in ranked[:2]:
        if terms.intersection(adi_lab_search.words(tags)):
            excerpts.append(title + ' · ' + excerpt)
            sources.append(title)
            links.append({'label': title, 'href': url})

    response = 'No encontré una referencia técnica pertinente. Indica el modelo exacto, la revisión o el código de error.'
    if excerpts:
        response = 'Referencias para contrastar con el modelo y el síntoma registrados.\n\n' + '\n'.join('- ' + item for item in excerpts)
    if terms.intersection({'bios', 'uefi', 'spi', 'firmware', 'kbc', 'ec', 'it8227e', 'chip', 'memoria'}):
        response += ('\n\nAntes de escribir firmware: confirma modelo de equipo, revisión de placa, referencia completa del chip y documentación del fabricante. '
                     'Conserva una copia original verificada y no escribas si falta compatibilidad confirmada. '
                     'Si me das esos datos y el síntoma, podemos acotar el diagnóstico sin inventar pinouts ni voltajes.')
    if terms.intersection({'mosfet', 'pwm', 'microelectronica', 'electronica', 'cortocircuito'}):
        response += ('\n\nPara orientar el diagnóstico, indica modelo y revisión de placa, referencia del componente, síntoma y mediciones registradas. '
                     'No inyectes tensión ni energices la placa sin conocer sus límites a partir de documentación específica.')
    return {'answer': response, 'source': 'documentacion', 'sources': sources, 'links': links}
