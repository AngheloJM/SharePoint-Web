"""Tests del diagnóstico de línea. Datos simulados (no son líneas reales)."""
import pytest

from application.use_cases.diagnosticar_linea import DiagnosticarUseCase, detalle, etiqueta
from domain.entities.sharepoint_item import SharePointItem


class FakeReader:
    def __init__(self, por_lista):
        self.por_lista = por_lista  # fuente -> [items]
        self.llamadas = []

    def get_item_by_id(self, list_id, source, item_id):
        self.llamadas.append(("id", source))
        return next((i for i in self.por_lista.get(source, []) if i.id == item_id), None)

    def get_items(self, list_id, source, filter_query="", **kw):
        self.llamadas.append(("linea", source, filter_query))
        valor = filter_query.split("'")[1]
        campo = "nLineaCodigoHogar" if source == "gestion_baja" else "Title"
        return [i for i in self.por_lista.get(source, []) if i.raw_fields.get(campo) == valor]


L1 = SharePointItem("10", "", {"nLineaCodigoHogar": "70000000", "eBajaRealizada": "Baja Observada",
                               "Observaciones": "Con deuda", "sOTRS": "123",
                               "Created": "2026-11-01T12:00:00Z", "Modified": "2026-11-02T12:00:00Z",
                               "Fecha_x0020_y_x0020_Hora_x0020_O": "2026-11-02T03:00:00Z",
                               "@odata.etag": "x", "_UIVersionString": "1.0", "AuthorLookupId": "7"},
                    "gestion_baja")
L2 = SharePointItem("70000000", "", {"Title": "70000001", "BajaRealizada": "Baja Procesada",
                                     "Created": "2026-11-05T12:00:00Z"}, "migracion_post_pre")


@pytest.fixture(autouse=True)
def listas(monkeypatch):
    monkeypatch.setenv("SP_LIST_ID", "l1")
    monkeypatch.setenv("SP_LIST_ID_2", "l2")


def test_modo_linea_busca_en_ambas_listas_por_su_campo_de_linea():
    reader = FakeReader({"gestion_baja": [L1], "migracion_post_pre": [L2]})
    res = DiagnosticarUseCase(reader).execute("70000000", "linea")
    assert [i.id for i in res] == ["10"]  # L2 tiene ID 70000000 pero su línea es otra
    assert ("linea", "migracion_post_pre", "fields/Title eq '70000000'") in reader.llamadas
    # Solo se relee por ID lo encontrado por línea (L1), no se busca el número como ID.
    assert [c for c in reader.llamadas if c[0] == "id"] == [("id", "gestion_baja")]


def test_modo_id_no_busca_por_linea():
    reader = FakeReader({"gestion_baja": [L1], "migracion_post_pre": [L2]})
    res = DiagnosticarUseCase(reader).execute("70000000", "id")
    assert [(i.source_list, i.id) for i in res] == [("migracion_post_pre", "70000000")]
    assert all(c[0] == "id" for c in reader.llamadas)


def test_entrada_no_numerica_o_modo_invalido_no_consulta():
    reader = FakeReader({})
    assert DiagnosticarUseCase(reader).execute("1 or 1", "linea") == []
    assert DiagnosticarUseCase(reader).execute("123", "otro") == []
    assert reader.llamadas == []


def test_detalle_trae_estado_observacion_lista_y_fechas_bolivia():
    d = detalle(L1)
    assert (d["lista_numero"], d["lista_nombre"]) == ("Lista 1", "Gestión Baja de Servicio Móvil u Hogar")
    assert d["baja_realizada"] == "Baja Observada"
    assert d["observaciones"] == "Con deuda"
    assert d["otrs"] == "123"
    assert d["observacion_rpa"] == "2026-11-01T23:00:00"  # 03:00 UTC → 23:00 del día anterior
    nombres = {c["campo"] for c in d["campos"]}
    assert "Observaciones" in nombres
    assert not nombres & {"@odata.etag", "AuthorLookupId"}


def test_detalle_lista2_sin_estado_y_sin_diagnostico_de_flujo():
    d = detalle(SharePointItem("5", "", {"Title": "70000001"}, "migracion_post_pre"))
    assert d["lista_nombre"] == "Ejecución Migración PostPago a PrePago"
    assert d["baja_realizada"] is None
    assert d["otrs"] is None  # sin sOTRS: no debe salir el texto "None"
    assert d["estado"] is None and d["faltantes"] == []


def test_etiqueta_decodifica_nombres_internos():
    assert etiqueta("Fecha_x0020_y_x0020_Hora_x0020_O") == "Fecha y Hora Observación Baja_RPA"
    assert etiqueta("Title", "gestion_baja") == "EH"
    assert etiqueta("Title", "migracion_post_pre") == "Línea Móvil / Código Hogar"
    assert etiqueta("Columna_x0020_Nueva") == "Columna Nueva"


def test_todos_los_campos_muestra_fechas_en_hora_bolivia():
    campos = {c["campo"]: c["valor"] for c in detalle(L1)["campos"]}
    assert campos["Created"] == "01/11/2026 08:00"


def test_busqueda_por_linea_relee_cada_item_por_id_para_traer_lo_ultimo():
    viejo = SharePointItem("10", "", {"nLineaCodigoHogar": "70000000", "eBajaRealizada": ""}, "gestion_baja")
    nuevo = SharePointItem("10", "", {"nLineaCodigoHogar": "70000000", "eBajaRealizada": "Baja Procesada"},
                           "gestion_baja")

    class ReaderConCopiaAtrasada(FakeReader):
        def get_items(self, list_id, source, filter_query="", **kw):
            self.llamadas.append(("linea", source, filter_query))
            return [viejo] if source == "gestion_baja" else []

        def get_item_by_id(self, list_id, source, item_id):
            self.llamadas.append(("id", source))
            return nuevo if (source, item_id) == ("gestion_baja", "10") else None

    res = DiagnosticarUseCase(ReaderConCopiaAtrasada({})).execute("70000000", "linea")
    assert [i.estado_baja for i in res] == ["Baja Procesada"]
