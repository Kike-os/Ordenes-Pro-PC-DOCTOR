"""v1.17.0: los accesos con mensaje oficial equivalente abren la ventana de WhatsApp Business; el resto se identifica como chat manual."""
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / 'static'
APP, LICENSES = (STATIC / 'app.js').read_text(), (STATIC / 'licenses.js').read_text()


class WhatsAppEntryPointTests(unittest.TestCase):
    def test_official_window_where_an_equivalent_message_exists(self):
        self.assertIn("waCenter('cita',id)", APP)
        self.assertIn("waCenter('orden',order.id,{preferred:'pago_confirmado'})", APP)
        self.assertIn("waCenter('orden',data.unit.order_id,{preferred:'licencia_renovacion'})", LICENSES)

    def test_every_wa_me_link_is_labelled_as_manual(self):
        for name, source in (('app.js', APP), ('licenses.js', LICENSES)):
            for match in re.finditer(r"wa\.me", source):
                start = source.rfind('\n', 0, match.start())
                line = source[start:source.find('\n', match.end())]
                if line.lstrip().startswith('//'):
                    continue
                near = source[max(0, match.start() - 900):match.end() + 300]   # la acción visible está en la misma línea o justo antes
                self.assertRegex(near, r'[Cc]hat manual|function openWhatsApp|function whatsappLink|function doManual', name + ': ' + line.strip()[:120])
        self.assertNotIn("'Abrir WhatsApp'", APP)

    def test_health_is_shared_unless_staff_hides_it(self):
        self.assertIn("hide_health:'Ocultar salud y desgaste al cliente'", APP)
        self.assertNotIn("health:'Salud y desgaste'", APP)

    def test_proposed_templates_match_the_engine(self):
        import whatsapp_business as wa
        doc = (Path(__file__).resolve().parents[2] / 'docs' / 'WHATSAPP-PLANTILLAS-PROPUESTAS.md').read_text()
        for event in ('anticipo_solicitado', 'pago_recordatorio', 'pago_confirmado', 'licencia_entregada', 'licencia_renovacion'):
            self.assertIn(wa.EVENTS[event][0], doc)
            self.assertEqual(len(wa.PARAMS[wa.EVENTS[event][1]]), 3)
        for body in re.findall(r'\| `pcdoctor_[a-z_0-9]+` \| (.+) \|', doc):
            self.assertEqual(sorted(set(re.findall(r'\{\{(\d)\}\}', body))), ['1', '2', '3'], body)


if __name__ == '__main__':
    unittest.main()
