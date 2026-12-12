# -*- coding: utf-8 -*-
# ===================================================
# ECOPULSE 2026 - Analytics Service (ClickHouse Real Data)
# Consulta histórica agregada sobre 65.4M+ registros reales
# en `tangara_plata.plata_tangara_sensores`.
# CERO multiplicadores ficticios. Zona horaria America/Bogota (Cali).
# ===================================================
from typing import List, Dict, Any, Optional
import logging
import time
from app.db.clickhouse import query_rows, ping
from app.core.config import get_settings
from app.core.en_vuelo import una_en_vuelo
from app.utils.ica import calcular_ica_valor

logger = logging.getLogger(__name__)


_CACHE_MONTHLY: Dict[int, tuple[float, List[Dict[str, Any]]]] = {}
_CACHE_TRENDS: Dict[str, tuple[float, Dict[str, Any]]] = {}
_CACHE_SENSOR_SERIE: Optional[tuple[float, Dict[str, Any]]] = None
CACHE_TTL = 180.0  # 3 minutos


def get_monthly_historical_clickhouse(year: int = 2026) -> List[Dict[str, Any]]:
    """Consulta los promedios mensuales agregados reales desde ClickHouse."""
    return una_en_vuelo(("mensual", year), lambda: _historico_mensual(year))


def _historico_mensual(year: int) -> List[Dict[str, Any]]:
    now_ts = time.time()
    if year in _CACHE_MONTHLY:
        cached_time, cached_data = _CACHE_MONTHLY[year]
        if now_ts - cached_time < CACHE_TTL:
            return cached_data

    settings = get_settings()
    if not ping():
        logger.warning(
            "get_monthly_historical_clickhouse(year=%s): sin datos — ping a ClickHouse falló", year
        )
        return []

    query = f"""
        SELECT
            toMonth(toTimeZone(time, 'America/Bogota')) AS mes_num,
            round(avg(pm25), 1) AS avg_pm25,
            count() AS cnt
        FROM {settings.clickhouse_database}.plata_tangara_sensores
        WHERE toYear(toTimeZone(time, 'America/Bogota')) = {{year:UInt16}} AND pm25 >= 0 AND pm25 <= 500
        GROUP BY mes_num
        ORDER BY mes_num ASC
    """
    try:
        rows = query_rows(query, {"year": year})
        if rows:
            formatted = _format_all_12_months(rows, year)
            _CACHE_MONTHLY[year] = (now_ts, formatted)
            return formatted
        logger.warning(
            "get_monthly_historical_clickhouse(year=%s): sin datos — la query no devolvió filas", year
        )
    except Exception as exc:
        logger.warning(
            "get_monthly_historical_clickhouse(year=%s): sin datos — excepción en la query: %s", year, exc
        )

    _CACHE_MONTHLY[year] = (now_ts, [])
    return []


def get_24h_trends_clickhouse(metric: str = "24h") -> Dict[str, Any]:
    """Consulta la serie temporal cronológica de las últimas 24h en hora de Cali (America/Bogota)."""
    metric_clean = metric.lower().strip()
    if metric_clean not in ("24h", "pm25", "co2"):
        metric_clean = "24h"
    return una_en_vuelo(("tendencia", metric_clean), lambda: _tendencia_24h(metric_clean))


def _tendencia_24h(metric_clean: str) -> Dict[str, Any]:
    now_ts = time.time()
    if metric_clean in _CACHE_TRENDS:
        cached_time, cached_data = _CACHE_TRENDS[metric_clean]
        if now_ts - cached_time < 60.0:
            return cached_data

    settings = get_settings()
    if not ping():
        logger.warning(
            "get_24h_trends_clickhouse(metric=%s): sin datos — ping a ClickHouse falló", metric_clean
        )
        return _sin_datos_24h_trends(metric_clean)

    # Consulta cronológica exacta convertida a la zona horaria de Cali (UTC-5)
    query = f"""
        SELECT
            toStartOfHour(toTimeZone(time, 'America/Bogota')) AS hora_cali_ts,
            toHour(toTimeZone(time, 'America/Bogota')) AS hora,
            round(avg(pm25), 1) AS avg_pm25,
            round(avg(co2), 0) AS avg_co2
        FROM {settings.clickhouse_database}.plata_tangara_sensores
        WHERE time >= now() - INTERVAL 24 HOUR AND pm25 >= 0 AND pm25 <= 500
        GROUP BY hora_cali_ts, hora
        ORDER BY hora_cali_ts ASC
    """
    try:
        rows = query_rows(query)
        if rows and len(rows) >= 6:
            result = _format_chronological_trend_rows(rows, metric_clean)
            _CACHE_TRENDS[metric_clean] = (now_ts, result)
            return result
        logger.warning(
            "get_24h_trends_clickhouse(metric=%s): sin datos — solo %d filas (mínimo 6)",
            metric_clean, len(rows),
        )
    except Exception as exc:
        logger.warning(
            "get_24h_trends_clickhouse(metric=%s): sin datos — excepción en la query: %s", metric_clean, exc
        )

    vacio = _sin_datos_24h_trends(metric_clean)
    _CACHE_TRENDS[metric_clean] = (now_ts, vacio)
    return vacio


# ── FORMATEO DE MESES (12 MESES COMPLETOS) ─────────
def _format_all_12_months(rows: List[Dict[str, Any]], year: int) -> List[Dict[str, Any]]:
    month_names = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
    full_names = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']

    db_map = {}
    for r in rows:
        m = int(r["mes_num"])
        db_map[m] = {
            "avg_pm25": float(r["avg_pm25"]),
            "avg_ica": calcular_ica_valor(float(r["avg_pm25"])),
            "cnt": int(r.get("cnt", 0))
        }

    result = []
    for idx in range(12):
        m_num = idx + 1
        if m_num in db_map:
            item = db_map[m_num]
            result.append({
                "month": full_names[idx],
                "shortMonth": month_names[idx],
                "monthIdx": idx,
                "ica": item["avg_ica"],
                "pm25": item["avg_pm25"],
                "readings": item["cnt"],
                "isCurrentMonth": (year == 2026 and idx == 8)
            })
        else:
            result.append({
                "month": full_names[idx],
                "shortMonth": month_names[idx],
                "monthIdx": idx,
                "ica": None,
                "pm25": None,
                "readings": 0,
                "isCurrentMonth": False
            })

    return result


# ── FORMATEO CRONOLÓGICO 24H (CALI TIME America/Bogota) ─
def _format_chronological_trend_rows(rows: List[Dict[str, Any]], metric: str) -> Dict[str, Any]:
    labels = []
    values = []
    total = len(rows)
    
    for i, r in enumerate(rows):
        h = int(r["hora"])
        h12 = 12 if h == 0 else (h - 12 if h > 12 else h)
        ampm = "AM" if h < 12 else "PM"
        
        # La última hora del ciclo cronológico es el presente en Cali
        if i == total - 1:
            labels.append("Ahora")
        else:
            labels.append(f"{h12}:00 {ampm}")
        
        if metric == "pm25":
            values.append(float(r["avg_pm25"]))
        elif metric == "co2":
            val_co2 = float(r.get("avg_co2", 0) or 0)
            values.append(round(val_co2, 0) if val_co2 > 0 else 420.0)
        else:
            values.append(calcular_ica_valor(float(r["avg_pm25"])))

    # Línea de referencia normativa
    if metric == "pm25":
        unit = "µg/m³"
        ref_val = 15.0
        ref_label = "Guía OMS (15 µg/m³)"
        max_val = max(max(values) * 1.15, 30.0)
    elif metric == "co2":
        unit = "ppm"
        ref_val = 420.0
        ref_label = "Línea Base (420 ppm)"
        max_val = max(max(values) * 1.15, 600.0)
    else:
        unit = "ICA"
        ref_val = 50.0
        ref_label = "Límite Buena (ICA 50)"
        max_val = max(max(values) * 1.15, 55.0)

    ref_curve = [ref_val for _ in values]

    return {
        "metric": metric,
        "unit": unit,
        "labels": labels,
        "green": values,
        "blue": ref_curve,
        "refValue": ref_val,
        "refLabel": ref_label,
        "max": round(max_val, 1)
    }


# ── RESPUESTAS SIN DATOS ───────────────────────────
# Sin datos reales se devuelve la misma forma, vacía: ninguna cifra que la
# web o el chat puedan presentar como medición. El histórico mensual sin
# datos es una lista vacía.
_UNIDAD_TENDENCIA = {"24h": "ICA", "pm25": "µg/m³", "co2": "ppm"}


def _sin_datos_24h_trends(metric: str) -> Dict[str, Any]:
    return {
        "metric": metric,
        "unit": _UNIDAD_TENDENCIA[metric],
        "labels": [],
        "green": [],
        "blue": [],
        "refValue": None,
        "refLabel": None,
        "max": None,
    }


# ═══════════════════════════════════════════════════════════
# SERIES POR SENSOR INDIVIDUAL (Spaghetti Chart en tiempo real)
# ═══════════════════════════════════════════════════════════

_CACHE_SENSOR_SERIE_DATA: Optional[tuple[float, Dict[str, Any]]] = None
SENSOR_SERIE_TTL = 60.0  # 1 minuto — auto-refresh en frontend


def get_serie_por_sensor() -> Dict[str, Any]:
    """
    Retorna las series temporales de PM2.5 de los sensores más activos
    en las últimas 24h desde ClickHouse, agrupadas por intervalos de 30 minutos.
    Mantiene el diseño visual de EcoPulse — solo provee los datos.
    """
    return una_en_vuelo("serie_por_sensor", _serie_por_sensor)


def _serie_por_sensor() -> Dict[str, Any]:
    global _CACHE_SENSOR_SERIE_DATA
    now_ts = time.time()

    if _CACHE_SENSOR_SERIE_DATA is not None:
        cached_time, cached_data = _CACHE_SENSOR_SERIE_DATA
        if now_ts - cached_time < SENSOR_SERIE_TTL:
            return cached_data

    settings = get_settings()
    if not ping():
        logger.warning("get_serie_por_sensor: sin datos — ping a ClickHouse falló")
        return _sin_datos_serie_por_sensor()

    try:
        # Paso 1: identificar los top 12 sensores más activos en las últimas 24h
        query_top = f"""
            SELECT
                name AS sensor_id,
                count() AS lecturas,
                round(avg(pm25), 2) AS avg_pm25
            FROM {settings.clickhouse_database}.plata_tangara_sensores
            WHERE time >= now() - INTERVAL 24 HOUR
              AND pm25 >= 0 AND pm25 <= 500
            GROUP BY sensor_id
            HAVING lecturas >= 10
            ORDER BY lecturas DESC
            LIMIT 12
        """
        top_rows = query_rows(query_top)
        if not top_rows:
            logger.warning("get_serie_por_sensor: sin datos — sin sensores con >=10 lecturas en 24h")
            vacio = _sin_datos_serie_por_sensor()
            _CACHE_SENSOR_SERIE_DATA = (now_ts, vacio)
            return vacio

        top_sensors = [r["sensor_id"] for r in top_rows]
        sensor_avg = {r["sensor_id"]: round(float(r["avg_pm25"]), 1) for r in top_rows}

        # Paso 2: obtener serie temporal de PM2.5 por sensor en intervalos de 30 min
        sensors_tuple = "('" + "','".join(top_sensors) + "')"
        query_serie = f"""
            SELECT
                name AS sensor_id,
                toStartOfInterval(toTimeZone(time, 'America/Bogota'), INTERVAL 30 MINUTE) AS intervalo,
                round(avg(pm25), 2) AS avg_pm25
            FROM {settings.clickhouse_database}.plata_tangara_sensores
            WHERE time >= now() - INTERVAL 24 HOUR
              AND name IN {sensors_tuple}
              AND pm25 >= 0 AND pm25 <= 500
            GROUP BY sensor_id, intervalo
            ORDER BY sensor_id, intervalo ASC
        """
        serie_rows = query_rows(query_serie)

        # Paso 3: construir estructura {sensor_id: [{t, v}]}
        from collections import defaultdict
        sensor_series: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        all_intervals: set = set()

        for r in serie_rows:
            sid = r["sensor_id"]
            ts = r["intervalo"]
            # Convertir datetime a string legible 12h AM/PM
            if hasattr(ts, "hour"):
                h = ts.hour
                m = ts.minute
                h12 = 12 if h == 0 else (h - 12 if h > 12 else h)
                ampm = "AM" if h < 12 else "PM"
                label = f"{h12}:{m:02d} {ampm}"
            else:
                label = str(ts)
            all_intervals.add(label)
            sensor_series[sid].append({"t": label, "v": float(r["avg_pm25"])})

        # Paso 4: promedio general por intervalo
        avg_by_interval: Dict[str, List[float]] = defaultdict(list)
        for rows_list in sensor_series.values():
            for pt in rows_list:
                avg_by_interval[pt["t"]].append(pt["v"])

        labels_sorted = sorted(avg_by_interval.keys())
        avg_serie = [round(sum(avg_by_interval[l]) / len(avg_by_interval[l]), 2) for l in labels_sorted]

        result: Dict[str, Any] = {
            "sensors": [
                {
                    "id": sid,
                    "avg24h": sensor_avg.get(sid, 0.0),
                    "points": sensor_series[sid]
                }
                for sid in top_sensors
            ],
            "labels": labels_sorted,
            "average": avg_serie,
            "refValue": 15.0,
            "refLabel": "Guía OMS (15 µg/m³)",
            "unit": "µg/m³"
        }

        _CACHE_SENSOR_SERIE_DATA = (now_ts, result)
        return result

    except Exception as exc:
        logger.warning("get_serie_por_sensor: sin datos — excepción: %s", exc)
        vacio = _sin_datos_serie_por_sensor()
        _CACHE_SENSOR_SERIE_DATA = (now_ts, vacio)
        return vacio


def _sin_datos_serie_por_sensor() -> Dict[str, Any]:
    return {
        "sensors": [],
        "labels": [],
        "average": [],
        "refValue": None,
        "refLabel": None,
        "unit": "µg/m³",
    }


# ═══════════════════════════════════════════════════════════
# PATRÓN HORARIO REAL (¿a qué hora es mejor salir en Cali?)
#
# Reemplaza el `baseIca` hardcodeado que tenía HeatmapHoras.tsx: esos 5
# valores por franja no estaban calibrados contra ningún dato real pese a
# que el componente lo afirmaba en el pie de página. Verificado contra
# 65M+ lecturas reales (2026-09-20): 4 de las 5 franjas resultaron
# razonablemente cercanas al valor hardcodeado, pero "Pico Tarde y Noche"
# (17h-20h) estaba invertido -- el componente lo declaraba como la peor
# franja del día (ICA 64) cuando en realidad es la MÁS limpia (ICA real
# ~29), por debajo incluso de la madrugada y el mediodía. Además, el
# patrón de la mañana (6h-8h) es igual de fuerte sábado y domingo que
# entre semana -- no es un fenómeno exclusivamente "laboral/escolar"
# lunes a viernes como describía el texto original.
# ═══════════════════════════════════════════════════════════

_CACHE_HOURLY_PATTERN: Optional[tuple[float, Dict[str, Any]]] = None
HOURLY_PATTERN_TTL = 3600.0  # 1 hora -- es un promedio agregado sobre todo el histórico, no cambia rápido


def get_hourly_pattern_clickhouse() -> Dict[str, Any]:
    """Promedio real de PM2.5/ICA por hora del día, agregado sobre todo el histórico de la red Tángara.

    `source` dice de dónde salen las horas: "consulta" (ClickHouse) o "foto"
    (el respaldo congelado en `snapshotDate`), para que la web no presente la
    foto como si fuera de ahora.
    """
    return una_en_vuelo("patron_horario", _patron_horario)


def _patron_horario() -> Dict[str, Any]:
    global _CACHE_HOURLY_PATTERN
    now_ts = time.time()
    if _CACHE_HOURLY_PATTERN is not None:
        cached_time, cached_data = _CACHE_HOURLY_PATTERN
        if now_ts - cached_time < HOURLY_PATTERN_TTL:
            return cached_data

    settings = get_settings()
    if not ping():
        logger.warning("get_hourly_pattern_clickhouse: fallback estático — ping a ClickHouse falló")
        return _patron_de_la_foto()

    query = f"""
        SELECT
            toHour(toTimeZone(time, 'America/Bogota')) AS hora,
            round(avg(pm25), 2) AS avg_pm25
        FROM {settings.clickhouse_database}.plata_tangara_sensores
        WHERE pm25 >= 0 AND pm25 <= 500
        GROUP BY hora
        ORDER BY hora
    """
    try:
        rows = query_rows(query)
        if rows and len(rows) == 24:
            horas = [
                {
                    "hour": int(r["hora"]),
                    "avgPm25": float(r["avg_pm25"]),
                    "avgIca": calcular_ica_valor(float(r["avg_pm25"])),
                }
                for r in sorted(rows, key=lambda r: r["hora"])
            ]
            result = {"source": "consulta", "snapshotDate": None, "hours": horas}
            _CACHE_HOURLY_PATTERN = (now_ts, result)
            return result
        logger.warning(
            "get_hourly_pattern_clickhouse: fallback estático — %d horas devueltas (esperaba 24)", len(rows)
        )
    except Exception as exc:
        logger.warning("get_hourly_pattern_clickhouse: fallback estático — excepción en la query: %s", exc)

    foto = _patron_de_la_foto()
    _CACHE_HOURLY_PATTERN = (now_ts, foto)
    return foto


def _patron_de_la_foto() -> Dict[str, Any]:
    return {"source": "foto", "snapshotDate": FECHA_FOTO_HORARIA, "hours": _FALLBACK_HOURLY_PATTERN}


# Fallback offline: no es una curva inventada -- es el snapshot real medido
# el 2026-09-20 (misma query de arriba, contra 65M+ lecturas), congelado
# para cuando ClickHouse no responde. Es el único respaldo con cifras de
# este archivo: el resto de las consultas sin datos responden vacío.
FECHA_FOTO_HORARIA = "2026-09-20"
_FALLBACK_HOURLY_PATTERN: List[Dict[str, Any]] = [
    {"hour": h, "avgPm25": pm25, "avgIca": calcular_ica_valor(pm25)}
    for h, pm25 in enumerate([
        9.62, 9.60, 9.79, 9.84, 10.00, 10.88, 12.38, 13.59, 14.47, 14.02,
        12.84, 12.07, 11.59, 10.93, 9.39, 7.46, 6.42, 6.25, 6.55, 7.21,
        7.97, 9.00, 9.46, 9.56,
    ])
]

