// ===================================================
// ECOPULSE 2026 - hooks/useMapData.ts
// >>> HOOK ÚNICO DE DATOS PARA TODOS LOS MAPAS <<<
// Garantiza que el widget del inicio y la página de mapas
// consuman EXACTAMENTE los mismos nodos activos, ríos y vientos.
// ===================================================
import { useEffect, useMemo, useState } from 'react';
import { useNodes } from './useNodes';
import { clusterNodesByLocation } from '../utils/geo';
import { isNodeReporting } from '../utils/nodeMetrics';
import {
  CALI_CENTER,
  CALI_WMS_LAYERS,
  fetchRealWind,
  generateWindStreams,
  type WindData,
  type WMSLayerConfig,
} from '../services/mapData';
import type { NodeCluster, TangaraNode } from '../types';

export interface UseMapDataResult {
  nodes: TangaraNode[];
  activeNodes: TangaraNode[];
  clusters: NodeCluster[];
  wind: WindData;
  wmsLayers: WMSLayerConfig[];
  center: [number, number];
  isLoading: boolean;
}

export const useMapData = (): UseMapDataResult => {
  const { nodes, isLoading } = useNodes();
  const [rawWind, setRawWind] = useState<{ speed: number; direction: number } | null>(null);

  // 1. Filtrar nodos activos estrictamente
  const activeNodes = useMemo(() => {
    return nodes.filter(isNodeReporting);
  }, [nodes]);

  // 2. Clusterización unificada por geohash / ubicación
  const clusters = useMemo(() => {
    return clusterNodesByLocation(activeNodes);
  }, [activeNodes]);

  // 3. Cargar viento real de Cali (Open-Meteo)
  useEffect(() => {
    let cancelled = false;
    fetchRealWind().then(w => {
      if (!cancelled) setRawWind(w);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  // 4. Generación de corrientes de viento y duración de animación
  const wind = useMemo<WindData>(() => {
    // Sin dato de viento no se dibujan corrientes.
    const streams = rawWind ? generateWindStreams(rawWind.direction, CALI_CENTER) : [];
    const durationSec = rawWind ? Math.max(3, Math.min(18, 90 / Math.max(1, rawWind.speed))) : 0;
    return {
      speed: rawWind?.speed ?? null,
      direction: rawWind?.direction ?? null,
      streams,
      animationDuration: `${durationSec}s`,
    };
  }, [rawWind]);

  return {
    nodes,
    activeNodes,
    clusters,
    wind,
    wmsLayers: CALI_WMS_LAYERS,
    center: CALI_CENTER,
    isLoading,
  };
};
