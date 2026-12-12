// ===================================================
// ECOPULSE 2026 - components/dashboard/PulsoNarrativo.tsx
// Narrativa editorial en vivo — texto puro sobre la página
// Sin cajas. Sin contenedores. Solo tipografía y datos.
// ===================================================
import { useMemo } from 'react';
import { useNodes, useDataMode } from '../../hooks/useNodes';
import { calculateNodeMetrics, isNodeReporting } from '../../utils/nodeMetrics';
import { useCurrentWeather } from '../../hooks/useCurrentWeather';
import { getIcaLevel, SIN_DATO_GRIS } from '../../utils/airQuality';

const PulsoNarrativo = () => {
  const { nodes, isLoading } = useNodes();
  const metrics = useMemo(() => calculateNodeMetrics(nodes), [nodes]);
  const weather = useCurrentWeather();
  const { sinDatosEnVivo } = useDataMode();

  const ica   = metrics.icaGeneral;
  const pm25  = metrics.contaminants.find(c => c.id === 'pm25')?.value ?? null;
  const co2   = metrics.contaminants.find(c => c.id === 'co2')?.value ?? null;
  // Temperatura de Open-Meteo, no del promedio de sensores (autocalentamiento
  // del gabinete en la mayoría de los nodos, ver useCurrentWeather).
  const temp  = weather.temperature;
  // Humedad de Open-Meteo, mismo motivo que la temperatura.
  const hum   = weather.humidity;
  const level = ica == null ? null : getIcaLevel(ica);
  // Hay lecturas de aire que mostrar; sin red en vivo, solo pueden ser la estimación del modo Pronóstico.
  const hayLecturas = ica != null || pm25 != null || co2 != null;
  const enVivo = hayLecturas && !sinDatosEnVivo;
  const encabezado = enVivo ? 'En vivo' : hayLecturas ? 'Estimación' : 'Sin lecturas en vivo';
  const colorEstado = enVivo ? '#2D6A4F' : SIN_DATO_GRIS;
  // El número de sensores solo se anuncia cuando están midiendo.
  const count = enVivo ? nodes.filter(isNodeReporting).length : 0;

  // Mientras carga — placeholder tipográfico, no skeleton de caja
  if (isLoading && ica == null) {
    return (
      <div className="w-full py-2">
        <div className="h-1 w-12 bg-[#2D6A4F] mb-8 rounded-full" />
        <div className="space-y-4 animate-pulse">
          <div className="h-12 bg-[#DDD5C4]/50 rounded w-full" />
          <div className="h-12 bg-[#DDD5C4]/50 rounded w-4/5" />
          <div className="h-12 bg-[#DDD5C4]/40 rounded w-3/5" />
        </div>
      </div>
    );
  }

  return (
    <div className="w-full">
      {/* Línea decorativa superior — sustituye cualquier borde de caja */}
      <div className="flex items-center gap-4 mb-8">
        <div className="w-10 h-0.5 bg-[#2D6A4F]" />
        <div className="flex items-center gap-2">
          <span className="relative flex h-1.5 w-1.5">
            {enVivo && <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#2D6A4F] opacity-60" />}
            <span className="relative inline-flex rounded-full h-1.5 w-1.5" style={{ backgroundColor: colorEstado }} />
          </span>
          <span className="text-[10px] font-black uppercase tracking-[0.25em]" style={{ color: colorEstado }}>
            {encabezado} · Cali
          </span>
        </div>
      </div>

      {/* Línea 1: ICA y nivel */}
      <p
        className="font-display text-3xl sm:text-4xl md:text-5xl lg:text-6xl font-black leading-[1.1] tracking-tight text-[#1A1A18] mb-12"
      >
        {count > 0 && (
          <span className="text-[#8C8C86] font-normal">{count} sensores. </span>
        )}
        <span>ICA </span>
        {level ? (
          <>
            <span style={{ color: level.color }}>{ica}</span>
            <span className="text-[#8C8C86] font-normal"> — </span>
            <span style={{ color: level.color }}>{level.label}.</span>
          </>
        ) : (
          <span style={{ color: SIN_DATO_GRIS }}>sin datos.</span>
        )}
      </p>

      {/* Tres métricas — solo números y etiquetas, sin ninguna caja */}
      <div className="flex flex-wrap gap-x-12 gap-y-6">
        {[
          { label: 'PM₂.₅',      value: pm25, unit: 'µg/m³' },
          { label: 'Temperatura', value: temp, unit: '°C'    },
          { label: 'Humedad',     value: hum,  unit: '%'     },
        ].map(m => (
          <div key={m.label} className="flex flex-col">
            <span className="text-[10px] font-black text-[#8C8C86] uppercase tracking-[0.2em] mb-1">
              {m.label}
            </span>
            {m.value == null ? (
              <span className="text-2xl sm:text-3xl font-black leading-none" style={{ color: SIN_DATO_GRIS }}>
                sin datos
              </span>
            ) : (
              <span className="text-4xl sm:text-5xl font-black text-[#1A1A18] leading-none tabular-nums">
                {m.value}
                <span className="text-base font-normal text-[#8C8C86] ml-1.5">{m.unit}</span>
              </span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export default PulsoNarrativo;


