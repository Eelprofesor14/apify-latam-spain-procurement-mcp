import unittest
from src.parser import parse_procurement_payload


class TestProcurementParser(unittest.TestCase):
    def test_spain_placsp_codice_atom_xml(self) -> None:
        sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom"
              xmlns:cbc="urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2">
          <entry>
            <id>https://contrataciondelestado.es/sindicacion/licitaciones/9901</id>
            <title>Servicio de desarrollo cloud y mantenimiento PostgreSQL</title>
            <summary>Contratacion de soporte DevOps y bases de datos.</summary>
            <updated>2026-11-26T12:00:00Z</updated>
            <link href="https://contrataciondelestado.es/wps/poc?uri=deeplink:detalle_licitacion&amp;idEvl=9901"/>
            <cbc:ContractFolderID>EXP-2026-00991</cbc:ContractFolderID>
            <cbc:TotalAmount currencyID="EUR">145000.00</cbc:TotalAmount>
            <cbc:ItemClassificationCode>72262000</cbc:ItemClassificationCode>
          </entry>
        </feed>"""
        res = parse_procurement_payload(sample_xml, "https://contrataciondelestado.es/feed.atom", ["postgresql"])
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["tender_id"], "EXP-2026-00991")
        self.assertEqual(res[0]["budget"], "145000.00")
        self.assertEqual(res[0]["currency"], "EUR")
        self.assertEqual(res[0]["cpv_codes"], ["72262000"])

    def test_latam_html_table_parsing(self) -> None:
        html = """
        <table>
          <tr><th>Proceso</th><th>Organismo</th><th>Monto</th></tr>
          <tr>
            <td><a href="/proceso/82-0041-LPU26">PROCESO: 82-0041-LPU26 - Licencia Software ERP</a></td>
            <td>Ministerio de Economia</td>
            <td>ARS 48.500.000,00</td>
          </tr>
        </table>"""
        res = parse_procurement_payload(html, "https://comprar.gob.ar/BuscarAvanzado.aspx", ["erp"])
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["tender_id"], "82-0041-LPU26")
        self.assertEqual(res[0]["url"], "https://comprar.gob.ar/proceso/82-0041-LPU26")


if __name__ == "__main__":
    unittest.main()
