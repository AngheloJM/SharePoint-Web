"""Tests de la edición de gestiones (Lista 1 y Lista 2) con un writer simulado: no escribe en SharePoint."""
import pytest

from application.use_cases.update_item import UpdateItemUseCase, ValidacionError


class WriterFalso:
    def __init__(self):
        self.llamadas = []

    def update_item_fields(self, list_id, item_id, fields):
        self.llamadas.append((list_id, item_id, fields))
        return {"fields": fields}


@pytest.fixture(autouse=True)
def listas(monkeypatch):
    monkeypatch.setenv("SP_LIST_ID", "lista-uno")
    monkeypatch.setenv("SP_LIST_ID_2", "lista-dos")


def test_lista1_por_defecto_edita_campos_permitidos():
    w = WriterFalso()
    UpdateItemUseCase(w).execute("10", {"eBajaRealizada": "Baja Procesada", "Observaciones": "ok"})
    assert w.llamadas == [("lista-uno", "10", {"eBajaRealizada": "Baja Procesada", "Observaciones": "ok"})]


def test_lista2_edita_solo_la_observacion_en_su_lista():
    w = WriterFalso()
    UpdateItemUseCase(w).execute("20", {"Observaciones": "Cliente pagó la deuda"}, lista="l2")
    assert w.llamadas == [("lista-dos", "20", {"Observaciones": "Cliente pagó la deuda"})]


def test_lista2_rechaza_otros_campos():
    w = WriterFalso()
    with pytest.raises(ValidacionError, match="Lista 2"):
        UpdateItemUseCase(w).execute("20", {"eBajaRealizada": "Baja Procesada"}, lista="l2")
    assert w.llamadas == []


def test_valor_invalido_y_lista_invalida():
    w = WriterFalso()
    with pytest.raises(ValidacionError):
        UpdateItemUseCase(w).execute("10", {"eBajaRealizada": "Cualquier cosa"})
    with pytest.raises(ValidacionError, match="Lista inválida"):
        UpdateItemUseCase(w).execute("10", {"Observaciones": "x"}, lista="l3")
    assert w.llamadas == []
