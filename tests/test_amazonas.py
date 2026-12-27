import unittest
from scripts.amazonas import categorias, periodo


class AmazonasTests(unittest.TestCase):
    def test_secciones(self):
        html = """
        <div class="page_text">
          <b>ANO 2027</b><a href="https://drive.google.com/drive/folders/id27">Zoonosis</a>
          <b>ANO 2026</b><a href="https://drive.google.com/drive/folders/id26?usp=sharing">IRA</a>
          <b>ANO 2025</b><a href="https://drive.google.com/drive/folders/id25">IRA</a>
        </div>"""
        self.assertEqual(categorias(html), {(2027, "id27"): "zoonosis", (2026, "id26"): "ira"})

    def test_historico(self):
        self.assertEqual(periodo("SEM 11/BES ZOONOSIS SE 11 2026.pdf", 2026), (2026, 11, None))
        self.assertEqual(periodo("1) 52 Acum. 29.12.24 a 27.12.25.pdf", 2026), (2025, 52, "2025-12-27"))
        self.assertEqual(periodo("Monitoreo301126.pdf", 2026), (2026, None, "2026-11-30"))
        self.assertEqual(periodo("SEM 25/BOLETIN SIVIGILA SEM25", 2026), (2026, 25, None))
        self.assertEqual(periodo("2025/IAAS.pdf", 2026)[0], 2025)
