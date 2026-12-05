"""Local retrieval for explicit technical queries in the administrative assistant."""
import re

import adi_lab_search

REFERENCES = (
    ('Microsoft Learn · UEFI', 'https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/oem-uefi',
     'bios uefi arranque firmware post informática',
     'Windows distingue requisitos de arranque y seguridad de UEFI. Identifica la versión y el modelo antes de consultar los requisitos aplicables.'),
    ('Microsoft Learn · Batería y alimentación', 'https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/battery-and-power-subsystem-hardware-design',
     'batería alimentación carga microelectrónica ec kbc controlador integrado electrónica',
     'El controlador integrado puede intervenir en alimentación, carga y teclado. La arquitectura general no identifica los puntos de medida de una placa concreta.'),
    ('Microsoft Learn · Powercfg', 'https://learn.microsoft.com/en-gb/windows-hardware/design/device-experiences/powercfg-command-line-options',
     'batería batteryreport powercfg windows autonomía informática',
     'Powercfg /batteryreport genera un informe del historial de uso de la batería en Windows. Suspende las mediciones físicas ante una alerta crítica de seguridad.'),
    ('Microchip · SST26VF064B', 'https://www.microchip.com/en-us/product/SST26VF064B',
     'programación memorias memoria spi nor chip flash microelectrónica firmware',
     'Consulta la referencia completa del circuito y su hoja de datos antes de trasladar parámetros de una memoria a otra.'),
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
    if not match:
        return None
    query = match[1].strip()
    if not query:
        return {'answer': 'Escribe el modelo, el síntoma o el tema técnico que quieres consultar.',
                'source': 'documentacion', 'sources': [], 'links': []}

    excerpts, sources, links = [], [], []
    terms = set(adi_lab_search.words(query)) - adi_lab_search.COMMON - {'diagnostico', 'informacion'}
    ranked = sorted(REFERENCES, key=lambda ref: -len(terms.intersection(adi_lab_search.words(ref[2]))))
    for title, url, tags, excerpt in ranked[:2]:
        if terms.intersection(adi_lab_search.words(tags)):
            excerpts.append(title + ' · ' + excerpt)
            sources.append(title)
            links.append({'label': title, 'href': url})

    response = 'No encontré una referencia técnica pertinente. Indica el modelo exacto, la revisión o el código de error.'
    if excerpts:
        response = 'Referencias para contrastar con el modelo y el síntoma registrados.\n\n' + '\n'.join('- ' + item for item in excerpts)
    return {'answer': response, 'source': 'documentacion', 'sources': sources, 'links': links}
