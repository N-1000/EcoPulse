# -*- coding: utf-8 -*-
# ===================================================
# ECOPULSE 2026 - Router de Calidad del Aire y Analítica (Capa Oro)
# ===================================================
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Query, Request
from typing import List, Dict, Any

from app.core.limiter import limiter
from app.services.clickhouse_analytics import (
    get_monthly_historical_clickhouse,
    get_24h_trends_clickhouse,
    get_serie_por_sensor,
    get_hourly_pattern_clickhouse,
)


router = APIRouter(prefix="/api/v1/air-quality", tags=["calidad-aire"])

# Por IP y por ruta. La web pide cada una al cargar (la serie por sensor, además,
# una vez por minuto): deja margen para varias pestañas tras la misma IP.
LIMITE_ANALITICA = "120/minute"


@router.get("/monthly-historical")
@limiter.limit(LIMITE_ANALITICA)
def get_monthly_historical(
    request: Request,
    year: int = Query(2026, ge=2018, le=2100, description="Año a consultar (e.g. 2026, 2025)"),
) -> List[Dict[str, Any]]:
    """Devuelve las métricas mensuales agregadas de la Capa Oro (`tangara_oro`)."""
    # Un año futuro no tiene datos: cada uno sería otro barrido completo de la tabla.
    if year > datetime.now(timezone(timedelta(hours=-5))).year:
        return []
    return get_monthly_historical_clickhouse(year)


@router.get("/trends-24h")
@limiter.limit(LIMITE_ANALITICA)
def get_24h_trends(
    request: Request,
    metric: str = Query("24h", description="Métrica a consultar: 24h, pm25, co2")
) -> Dict[str, Any]:
    """Devuelve la tendencia horaria cronológica de las últimas 24h desde ClickHouse."""
    return get_24h_trends_clickhouse(metric)


@router.get("/serie-por-sensor")
@limiter.limit(LIMITE_ANALITICA)
def get_serie_sensores(request: Request) -> Dict[str, Any]:
    """
    Devuelve las series temporales de PM2.5 de los top 12 sensores más activos
    en intervalos de 30 minutos durante las últimas 24h (hora Cali).
    Usado para el spaghetti chart multi-sensor de TendenciaSemana.
    """
    return get_serie_por_sensor()


@router.get("/hourly-pattern")
@limiter.limit(LIMITE_ANALITICA)
def get_hourly_pattern(request: Request) -> Dict[str, Any]:
    """
    Promedio real de PM2.5/ICA por hora del día (0-23h), agregado sobre
    todo el histórico de la red Tángara. Usado por HeatmapHoras para
    mostrar cómo varía el aire durante el día con datos reales, no un
    patrón hardcodeado. `source` indica si respondió la consulta o la foto
    del histórico (`snapshotDate`).
    """
    return get_hourly_pattern_clickhouse()


