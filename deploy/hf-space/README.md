---
title: EcoPulse MuadDib Demo
emoji: 🌿
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
short_description: Backend de EcoPulse con el router de intents MuadDib, sin LLM
---

# EcoPulse · backend de demostración

Backend FastAPI de [EcoPulse](https://github.com/N-1000/EcoPulse) con el router de
intents **MuadDib** respondiendo solo con sus niveles locales:

- **Nivel 0**: reglas exactas normalizadas.
- **Nivel 1**: embeddings (`paraphrase-multilingual-MiniLM-L12-v2`) contra centroides canónicos.
- **Nivel 2** (LLM): **desactivado** en esta demo, porque no hay API key. Lo que escalaría queda
  marcado en la traza con el motivo `api_key_ausente`.

Cada respuesta de `POST /api/chat/` trae `trace`: nivel, intención, confianza y motivos de escalada.

Sin conexión a ClickHouse: los sensores aparecen como inactivos y no hay lecturas inventadas.
El límite es de 20 mensajes por minuto, compartido entre todos los visitantes.
