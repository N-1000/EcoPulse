# -*- coding: utf-8 -*-
# Traza de MuadDib en ChatResponse: apagada por default (producción),
# encendida con EXPONER_TRAZA_MUADDIB para la demo pública sin LLM.
from app.core.config import get_settings


def _chat(client, mensaje: str) -> dict:
    r = client.post("/api/chat/", json={"message": mensaje})
    assert r.status_code == 200
    return r.json()


def test_traza_apagada_por_default(client):
    assert _chat(client, "pance")["trace"] == []


def test_traza_nivel0(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "exponer_traza_muaddib", True)
    traza = _chat(client, "pance")["trace"]
    assert len(traza) == 1
    assert traza[0]["nivel"] == 0
    assert traza[0]["intencion"]
    assert traza[0]["motivos_escalada"] == []


def test_traza_nivel2_sin_api_key_dice_por_que(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "exponer_traza_muaddib", True)
    traza = _chat(client, "xqzv plorf wibble 4471")["trace"]
    assert [d["nivel"] for d in traza] == [2]
    assert "api_key_ausente" in traza[0]["motivos_escalada"]
