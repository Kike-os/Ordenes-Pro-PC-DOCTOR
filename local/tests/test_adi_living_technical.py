"""Consultas naturales y referencias: sin llamadas de red ni datos reales."""
import unittest
import adi_technical


class LivingTechnical(unittest.TestCase):
    def test_natural_bios_query(self):
        got = adi_technical.answer('¿Qué es UEFI y BIOS?', {'role': 'administrador'})
        self.assertEqual(got['sources'], ['Microsoft Learn · UEFI'])
        self.assertIn('copia original verificada', got['answer'])

    def test_specific_circuit(self):
        got = adi_technical.answer('¿Cómo diagnosticar MOSFET y PWM?', {'role': 'administrador'})
        self.assertIn('Texas Instruments · Etapas buck SLVA057', got['sources'])
        self.assertIn('No inyectes tensión', got['answer'])

    def test_firmware(self):
        got = adi_technical.answer('Consulta técnica: Intel ME CSME', {'role': 'administrador'})
        self.assertIn('Intel Support · Firmware ME', got['sources'])

    def test_administrative_intents_and_permissions(self):
        for user, text in (
            ({'role': 'tecnico'}, 'Consulta técnica: BIOS'),
            (None, '¿Qué es BIOS?'),
            ({'role': 'administrador'}, '¿Cómo diagnosticar órdenes con BIOS?'),
            ({'role': 'administrador'}, '¿Qué significa la licencia en inventario?'),
        ):
            self.assertIsNone(adi_technical.answer(text, user))

    def test_unknown_reference(self):
        got = adi_technical.answer('Consulta técnica: zzzmodelo999', {'role': 'administrador'})
        self.assertEqual(got['links'], [])
        self.assertIn('No encontré', got['answer'])


if __name__ == '__main__':
    unittest.main()
