# -*- coding: utf-8 -*-
# ===================================================
# Hallazgo de severidad alta (reporte interno del corpus de chat, no publicado): aire_zona_02,
# aire_zona_03, sensor_02 y tendencia_03 resolvieron sin escalar pero
# estaban mal -- ignoraron una zona/sensor mencionado sin avisar, o usaron
# el periodo por default en vez del que el mensaje pedía. Regla genérica
# (config.yaml::acciones_sin_desagregacion + entities.yaml), no un if por
# caso en chat.py.
# ===================================================
import pytest

from app.muaddib_client import tools


def test_region_mencionada_se_aclara_en_consultar_calidad_aire(client):
    """aire_zona_03 del corpus: 'Siloé' se ignoraba sin avisar."""
    response = client.post("/api/chat/", json={"message": "cómo está el aire en Siloé"})
    reply = response.json()["reply"]
    assert "desagregado" in reply.lower() or "zona" in reply.lower()


def test_sensor_mencionado_se_aclara_en_consultar_estado_sensor(client):
    """sensor_02 del corpus: 'melendez' se ignoraba sin avisar -- y el tipo de entidad
    'sensor' ni existía en el catálogo."""
    response = client.post("/api/chat/", json={"message": "revisa el sensor de melendez"})
    reply = response.json()["reply"]
    assert "sensor puntual" in reply.lower() or "por nombre" in reply.lower()


def test_sin_zona_ni_sensor_mencionado_no_agrega_aclaracion_de_mas(client):
    """No sobre-aplicar la regla: una pregunta genérica no necesita aclaración."""
    response = client.post("/api/chat/", json={"message": "como esta el aire hoy"})
    reply = response.json()["reply"]
    assert "desagregado" not in reply.lower()
    assert "sensor puntual" not in reply.lower()


@pytest.fixture
def periodos_consultados(monkeypatch):
    """Registra qué consulta pide el chat (mensual o 24h) sin mirar cifras: sin ClickHouse no hay ninguna."""
    consultados = []

    def _mensual(*_a, **_k):
        consultados.append("mensual")
        return []

    def _24h(*_a, **_k):
        consultados.append("24h")
        return {"green": []}

    monkeypatch.setattr(tools, "get_monthly_historical_clickhouse", _mensual)
    monkeypatch.setattr(tools, "get_24h_trends_clickhouse", _24h)
    return consultados


def test_periodo_anual_se_detecta_como_mensual_no_default_24h(client, periodos_consultados):
    """tendencia_03 del corpus: 'en lo que va del año' no matcheaba ninguna keyword de
    periodo y caía en el default 24h en vez de mensual."""
    client.post("/api/chat/", json={"message": "¿cómo ha cambiado el aire en lo que va del año?"})
    assert periodos_consultados == ["mensual"]


@pytest.mark.parametrize(
    "mensaje",
    [
        "como ha cambiado el aire este mes",
        "como ha cambiado el aire en el ultimo mes",
        "¿Cómo ha cambiado el aire en el último mes?",
        "como ha cambiado el aire del ultimo mes",
    ],
)
def test_periodo_de_un_mes_se_detecta_como_mensual_no_default_24h(client, periodos_consultados, mensaje):
    client.post("/api/chat/", json={"message": mensaje})
    assert periodos_consultados == ["mensual"]


def test_periodo_ultimas_24_horas_sigue_en_24h(client, periodos_consultados):
    client.post("/api/chat/", json={"message": "como ha cambiado el aire en las ultimas 24 horas"})
    assert periodos_consultados == ["24h"]
