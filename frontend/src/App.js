import React, { useState, useEffect, useRef } from 'react';
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend,
  AreaChart, Area, ScatterChart, Scatter, BarChart, Bar, CartesianGrid
} from 'recharts';

const API = 'http://127.0.0.1:8005';
const MAX_PTS = 60;

const fmt1 = v => v != null ? Number(v).toFixed(1) : '—';
const fmt2 = v => v != null ? Number(v).toFixed(2) : '—';
const fmt0 = v => v != null ? Number(v).toFixed(0) : '—';
const fmtTs = () => new Date().toLocaleTimeString('es-MX', { hour12: false });

const VARIABLES_LABELS = {
  feed_rate_th:        'Feed Rate',
  water_flow_m3h:      'Agua',
  mill_speed_pcs:      'RPM',
  bearing_press_psi:   'Presión Cojinete',
  power_draw_kw:       'Potencia',
  pulp_density_pct:    'Densidad Pulpa',
  charge_level_pct:    'Nivel de Carga',
  p80_product_um:      'P80',
  energy_kwh_t:        'Energía Específica',
  temp_trunnion_max:   'Temp Trunnion',
  temp_pinion_max:     'Temp Piñón',
  temp_gear_max:       'Temp Engrane',
  temp_motor_max:      'Temp Motor',
  vib_pinion_max_mms:  'Vibración Piñón',
  vib_reducer_max_mms: 'Vibración Reductor',
  vib_motor_max_mms:   'Vibración Motor',
};

const VARIABLES_UNITS = {
  feed_rate_th:        't/h',
  water_flow_m3h:      'm³/h',
  mill_speed_pcs:      'rpm',
  bearing_press_psi:   'psi',
  power_draw_kw:       'kW',
  pulp_density_pct:    '%',
  charge_level_pct:    '%',
  p80_product_um:      'µm',
  energy_kwh_t:        'kWh/t',
  temp_trunnion_max:   '°C',
  temp_pinion_max:     '°C',
  temp_gear_max:       '°C',
  temp_motor_max:      '°C',
  vib_pinion_max_mms:  'mm/s',
  vib_reducer_max_mms: 'mm/s',
  vib_motor_max_mms:   'mm/s',
};

const COLORES = [
  '#3b82f6','#f59e0b','#10b981','#f87171',
  '#8b5cf6','#06b6d4','#f97316','#4ade80',
];

const TABS = ['Dashboard', 'Historial', 'Análisis', 'Reportes'];

// ── Componentes base ───────────────────────────────────────────────────────

function Panel({ title, subtitle, rightContent, children, style = {} }) {
  return (
    <div style={{
      background: '#1a1f2e', border: '1px solid #2d3748',
      borderRadius: 3, overflow: 'hidden', ...style,
    }}>
      <div style={{
        background: 'linear-gradient(90deg, #1e3a5f, #1a2e4a)',
        borderBottom: '1px solid #2d4a6e', padding: '7px 14px',
        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
      }}>
        <div>
          <div style={{ color: '#93c5fd', fontSize: 11, fontWeight: 600 }}>{title}</div>
          {subtitle && <div style={{ color: '#475569', fontSize: 10, marginTop: 1 }}>{subtitle}</div>}
        </div>
        {rightContent}
      </div>
      <div style={{ padding: 12 }}>{children}</div>
    </div>
  );
}

function KpiCard({ label, value, unit, color = '#e2e8f0' }) {
  return (
    <div style={{
      background: '#0f172a', border: '1px solid #2d3748',
      borderRadius: 3, padding: '12px 16px',
    }}>
      <div style={{ color: '#475569', fontSize: 10, letterSpacing: 0.5, marginBottom: 4 }}>{label}</div>
      <div style={{ color, fontSize: 22, fontWeight: 700 }}>
        {value} <span style={{ color: '#475569', fontSize: 11, fontWeight: 400 }}>{unit}</span>
      </div>
    </div>
  );
}

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: '#1a1f2e', border: '1px solid #2d3748',
      padding: '8px 12px', borderRadius: 3, fontSize: 11,
    }}>
      <div style={{ color: '#475569', marginBottom: 6 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color, marginBottom: 2 }}>
          {p.name}: <strong>{Number(p.value).toFixed(2)}</strong> {VARIABLES_UNITS[p.dataKey] || ''}
        </div>
      ))}
    </div>
  );
};

// ── Tab Dashboard ──────────────────────────────────────────────────────────
function TabDashboard({ data, historial, connected }) {
  const [varsSeleccionadas, setVarsSeleccionadas] = useState([
    'feed_rate_th', 'power_draw_kw', 'mill_speed_pcs', 'bearing_press_psi'
  ]);

  const toggleVar = (v) => {
    setVarsSeleccionadas(prev =>
      prev.includes(v) ? prev.filter(x => x !== v) : [...prev, v]
    );
  };

  if (!data) return (
    <div style={{ padding: 40, color: '#475569', textAlign: 'center', fontSize: 13 }}>
      Conectando con el PLC...
    </div>
  );

  return (
    <div style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>

      {/* KPIs en tiempo real */}
      <Panel title="Variables en Tiempo Real" subtitle={`Fuente: ${data.fuente || 'simulacion'}`}
        rightContent={
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <div style={{
              width: 8, height: 8, borderRadius: '50%',
              background: connected ? '#4ade80' : '#f87171',
              boxShadow: connected ? '0 0 6px #4ade80' : 'none',
            }} />
            <span style={{ color: connected ? '#4ade80' : '#f87171', fontSize: 10 }}>
              {connected ? 'ONLINE' : 'OFFLINE'}
            </span>
          </div>
        }
      >
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 10, marginBottom: 12 }}>
          <KpiCard label="Feed Rate"       value={fmt1(data.feed_rate_th)}      unit="t/h"   color="#93c5fd" />
          <KpiCard label="Potencia"        value={fmt0(data.power_draw_kw)}     unit="kW"    color="#c4b5fd" />
          <KpiCard label="RPM"             value={fmt2(data.mill_speed_pcs)}    unit="rpm"   color="#67e8f9" />
          <KpiCard label="Presión Coj."    value={fmt0(data.bearing_press_psi)} unit="psi"   color="#fcd34d" />
          <KpiCard label="Densidad Pulpa"  value={fmt1(data.pulp_density_pct)}  unit="% sól" color="#6ee7b7" />
          <KpiCard label="Nivel de Carga"  value={fmt1(data.charge_level_pct)}  unit="% vol" color="#fdba74" />
          <KpiCard label="Temp Trunnion"   value={fmt1(data.temp_trunnion_max)} unit="°C"    color="#fca5a5" />
          <KpiCard label="Energía Espec."  value={fmt2(data.energy_kwh_t)}      unit="kWh/t" color="#94a3b8" />
        </div>
      </Panel>

      {/* Selector de variables para gráfica */}
      <Panel title="Gráfica en Tiempo Real" subtitle="Selecciona las variables a visualizar">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 14 }}>
          {Object.entries(VARIABLES_LABELS).map(([key, label]) => (
            <button key={key} onClick={() => toggleVar(key)} style={{
              padding: '4px 10px', borderRadius: 2, fontSize: 11,
              cursor: 'pointer', fontFamily: 'inherit',
              background: varsSeleccionadas.includes(key) ? '#1e3a5f' : '#0f172a',
              border: `1px solid ${varsSeleccionadas.includes(key) ? '#3b82f6' : '#2d3748'}`,
              color: varsSeleccionadas.includes(key) ? '#93c5fd' : '#475569',
            }}>{label}</button>
          ))}
        </div>

        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={historial}>
            <XAxis dataKey="ts" tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b" />
            <YAxis tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b" domain={['auto', 'auto']} />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: 11, color: '#475569' }} />
            {varsSeleccionadas.map((v, i) => (
              <Line key={v} type="monotone" dataKey={v}
                stroke={COLORES[i % COLORES.length]}
                strokeWidth={1.5} dot={false} isAnimationActive={false}
                name={VARIABLES_LABELS[v] || v}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </Panel>
    </div>
  );
}

// ── Tab Historial ──────────────────────────────────────────────────────────
function TabHistorial() {
  const [variables,  setVariables]  = useState(['feed_rate_th', 'power_draw_kw']);
  const [desde,      setDesde]      = useState('');
  const [hasta,      setHasta]      = useState('');
  const [datos,      setDatos]      = useState([]);
  const [rango,      setRango]      = useState(null);
  const [cargando,   setCargando]   = useState(false);

  useEffect(() => {
    fetch(`${API}/historian/rango`)
      .then(r => r.json())
      .then(d => {
        setRango(d);
        if (d.desde) setDesde(d.desde.slice(0, 16).replace('T', ' '));
        if (d.hasta) setHasta(d.hasta.slice(0, 16).replace('T', ' '));
      })
      .catch(() => {});
  }, []);

  const consultar = async () => {
    if (!variables.length || !desde || !hasta) return;
    setCargando(true);
    try {
      const params = new URLSearchParams({
        variables: variables.join(','),
        desde: desde.trim().length === 10 ? desde.trim() + 'T00:00:00' : desde.trim().replace(' ', 'T'),
        hasta: hasta.trim().length === 10 ? hasta.trim() + 'T23:59:59' : hasta.trim().replace(' ', 'T'),
      });
      const r = await fetch(`${API}/historian/consultar?${params}`);
      setDatos(await r.json());
    } catch(e) {}
    setCargando(false);
  };

  const toggleVar = (v) => {
    setVariables(prev =>
      prev.includes(v) ? prev.filter(x => x !== v) : [...prev, v]
    );
  };

  return (
    <div style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>

      <Panel
        title="Consulta de Historial"
        subtitle={rango ? `${rango.registros} registros · ${rango.desde?.slice(0,19)} → ${rango.hasta?.slice(0,19)}` : 'Cargando...'}
      >
        {/* Selector variables */}
        <div style={{ marginBottom: 14 }}>
          <div style={{ color: '#64748b', fontSize: 10, letterSpacing: 0.5, marginBottom: 8 }}>
            VARIABLES A CONSULTAR
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {Object.entries(VARIABLES_LABELS).map(([key, label]) => (
              <button key={key} onClick={() => toggleVar(key)} style={{
                padding: '4px 10px', borderRadius: 2, fontSize: 11,
                cursor: 'pointer', fontFamily: 'inherit',
                background: variables.includes(key) ? '#1e3a5f' : '#0f172a',
                border: `1px solid ${variables.includes(key) ? '#3b82f6' : '#2d3748'}`,
                color: variables.includes(key) ? '#93c5fd' : '#475569',
              }}>{label}</button>
            ))}
          </div>
        </div>

        {/* Rango de fechas */}
        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 4 }}>DESDE</div>
            <input type="text" value={desde} onChange={e => setDesde(e.target.value)}
              placeholder="YYYY-MM-DD HH:MM"
              style={{
                background: '#0f172a', border: '1px solid #2d3748',
                color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
                borderRadius: 2, fontFamily: 'monospace', width: 180,
              }}
            />
          </div>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 4 }}>HASTA</div>
            <input type="text" value={hasta} onChange={e => setHasta(e.target.value)}
              placeholder="YYYY-MM-DD HH:MM"
              style={{
                background: '#0f172a', border: '1px solid #2d3748',
                color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
                borderRadius: 2, fontFamily: 'monospace', width: 180,
              }}
            />
          </div>
          <button onClick={consultar} disabled={cargando} style={{
            background: '#1e3a5f', border: '1px solid #3b82f6',
            color: '#93c5fd', padding: '6px 20px', fontSize: 12,
            cursor: 'pointer', fontFamily: 'inherit', borderRadius: 2,
          }}>
            {cargando ? 'Consultando...' : 'Consultar'}
          </button>
          {datos.length > 0 && (
            <span style={{ color: '#475569', fontSize: 11, alignSelf: 'center' }}>
              {datos.length} registros encontrados
            </span>
          )}
        </div>
      </Panel>

      {/* Gráfica */}
      {datos.length > 0 && (
        <Panel
          title="Gráfica Histórica"
          rightContent={
            <div style={{ display: 'flex', gap: 12 }}>
              {variables.map((v, i) => (
                <div key={v} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <div style={{ width: 14, height: 2, background: COLORES[i % COLORES.length] }} />
                  <span style={{ color: '#64748b', fontSize: 10 }}>{VARIABLES_LABELS[v] || v}</span>
                </div>
              ))}
            </div>
          }
        >
          <ResponsiveContainer width="100%" height={350}>
            <LineChart data={datos}>
              <XAxis dataKey="timestamp" tick={{ fill: '#334155', fontSize: 9 }}
                stroke="#1e293b" tickFormatter={v => v?.slice(11, 19)} />
              <YAxis tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b" domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 3, fontSize: 11 }}
                labelFormatter={v => v?.slice(0, 19).replace('T', ' ')}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: '#475569' }} />
              {variables.map((v, i) => (
                <Line key={v} type="monotone" dataKey={v}
                  stroke={COLORES[i % COLORES.length]}
                  strokeWidth={1.5} dot={false} isAnimationActive={false}
                  name={VARIABLES_LABELS[v] || v}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </Panel>
      )}

      {datos.length === 0 && !cargando && (
        <div style={{
          background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 3,
          padding: 40, textAlign: 'center', color: '#475569', fontSize: 13,
        }}>
          Selecciona variables y rango de fechas para ver el historial
        </div>
      )}
    </div>
  );
}

// ── Tab Reportes ───────────────────────────────────────────────────────────
function TabReportes() {
  const [variables,  setVariables]  = useState(['feed_rate_th', 'power_draw_kw', 'mill_speed_pcs']);
  const [desde,      setDesde]      = useState('');
  const [hasta,      setHasta]      = useState('');
  const [rango,      setRango]      = useState(null);
  const [generando,  setGenerando]  = useState(false);

  useEffect(() => {
    fetch(`${API}/historian/rango`)
      .then(r => r.json())
      .then(d => {
        setRango(d);
        if (d.desde) setDesde(d.desde.slice(0, 16).replace('T', ' '));
        if (d.hasta) setHasta(d.hasta.slice(0, 16).replace('T', ' '));
      })
      .catch(() => {});
  }, []);

  const toggleVar = (v) => {
    setVariables(prev =>
      prev.includes(v) ? prev.filter(x => x !== v) : [...prev, v]
    );
  };

  const descargarPDF = () => {
    if (!variables.length || !desde || !hasta) return;
    setGenerando(true);
    const params = new URLSearchParams({
      variables: variables.join(','),
      desde: desde.replace(' ', 'T'),
      hasta: hasta.replace(' ', 'T'),
    });
    window.open(`${API}/historian/reporte?${params}`, '_blank');
    setTimeout(() => setGenerando(false), 2000);
  };

  return (
    <div style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>

      <Panel
        title="Generador de Reportes PDF"
        subtitle="Selecciona variables y período para generar el reporte"
      >
        {/* Info del rango disponible */}
        {rango && (
          <div style={{
            background: '#0f172a', border: '1px solid #2d3748',
            borderRadius: 3, padding: '10px 14px', marginBottom: 14,
            display: 'flex', gap: 24,
          }}>
            <div>
              <div style={{ color: '#475569', fontSize: 10, marginBottom: 2 }}>REGISTROS DISPONIBLES</div>
              <div style={{ color: '#93c5fd', fontSize: 16, fontWeight: 700 }}>{rango.registros?.toLocaleString()}</div>
            </div>
            <div>
              <div style={{ color: '#475569', fontSize: 10, marginBottom: 2 }}>DESDE</div>
              <div style={{ color: '#e2e8f0', fontSize: 12, fontFamily: 'monospace' }}>{rango.desde?.slice(0, 19)}</div>
            </div>
            <div>
              <div style={{ color: '#475569', fontSize: 10, marginBottom: 2 }}>HASTA</div>
              <div style={{ color: '#e2e8f0', fontSize: 12, fontFamily: 'monospace' }}>{rango.hasta?.slice(0, 19)}</div>
            </div>
          </div>
        )}

        {/* Selector variables */}
        <div style={{ marginBottom: 14 }}>
          <div style={{ color: '#64748b', fontSize: 10, letterSpacing: 0.5, marginBottom: 8 }}>
            VARIABLES A INCLUIR EN EL REPORTE
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {Object.entries(VARIABLES_LABELS).map(([key, label]) => (
              <button key={key} onClick={() => toggleVar(key)} style={{
                padding: '4px 10px', borderRadius: 2, fontSize: 11,
                cursor: 'pointer', fontFamily: 'inherit',
                background: variables.includes(key) ? '#1e3a5f' : '#0f172a',
                border: `1px solid ${variables.includes(key) ? '#3b82f6' : '#2d3748'}`,
                color: variables.includes(key) ? '#93c5fd' : '#475569',
              }}>{label}</button>
            ))}
          </div>
        </div>

        {/* Rango de fechas */}
        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end', flexWrap: 'wrap', marginBottom: 16 }}>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 4 }}>DESDE</div>
            <input type="text" value={desde} onChange={e => setDesde(e.target.value)}
              placeholder="YYYY-MM-DD HH:MM"
              style={{
                background: '#0f172a', border: '1px solid #2d3748',
                color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
                borderRadius: 2, fontFamily: 'monospace', width: 180,
              }}
            />
          </div>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 4 }}>HASTA</div>
            <input type="text" value={hasta} onChange={e => setHasta(e.target.value)}
              placeholder="YYYY-MM-DD HH:MM"
              style={{
                background: '#0f172a', border: '1px solid #2d3748',
                color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
                borderRadius: 2, fontFamily: 'monospace', width: 180,
              }}
            />
          </div>
        </div>

        {/* Botón generar */}
        <button onClick={descargarPDF} disabled={generando || !variables.length} style={{
          background: generando ? '#1a3a1a' : '#0a2a1a',
          border: '1px solid #4ade80', color: '#4ade80',
          padding: '10px 32px', fontSize: 13, cursor: 'pointer',
          fontFamily: 'inherit', borderRadius: 2, fontWeight: 600,
          letterSpacing: 0.5,
        }}>
          {generando ? 'Generando PDF...' : '↓ Generar y Descargar Reporte PDF'}
        </button>

        <div style={{ color: '#334155', fontSize: 11, marginTop: 10 }}>
          El reporte incluye: resumen estadístico (mín, máx, promedio) y tabla de últimos 30 registros del período seleccionado.
        </div>
      </Panel>
    </div>
  );
}

// ── Tab Análisis ───────────────────────────────────────────────────────────
function TabAnalisis() {
  const [varX,     setVarX]     = useState('feed_rate_th');
  const [varY,     setVarY]     = useState('power_draw_kw');
  const [desde,    setDesde]    = useState('');
  const [hasta,    setHasta]    = useState('');
  const [datos,    setDatos]    = useState([]);
  const [cargando, setCargando] = useState(false);
  const [rango,    setRango]    = useState(null);

  useEffect(() => {
    fetch(`${API}/historian/rango`)
      .then(r => r.json())
      .then(d => {
        setRango(d);
        if (d.desde) setDesde(d.desde.slice(0, 16).replace('T', ' '));
        if (d.hasta) setHasta(d.hasta.slice(0, 16).replace('T', ' '));
      })
      .catch(() => {});
  }, []);

  const consultar = async () => {
    setCargando(true);
    try {
      const params = new URLSearchParams({
        variables: `${varX},${varY}`,
        desde: desde.replace(' ', 'T'),
        hasta: hasta.replace(' ', 'T'),
      });
      const r = await fetch(`${API}/historian/consultar?${params}`);
      const d = await r.json();
      setDatos(d);
    } catch(e) {}
    setCargando(false);
  };

  // Preparar datos para XY plot
  const scatterData = datos.map(d => ({
    x: d[varX],
    y: d[varY],
  })).filter(d => d.x != null && d.y != null);

  // Preparar histograma de varX
  const histData = () => {
    const vals = datos.map(d => d[varX]).filter(v => v != null);
    if (!vals.length) return [];
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const bins = 10;
    const binSize = (max - min) / bins;
    const counts = Array(bins).fill(0);
    vals.forEach(v => {
      const idx = Math.min(Math.floor((v - min) / binSize), bins - 1);
      counts[idx]++;
    });
    return counts.map((count, i) => ({
      rango: `${(min + i * binSize).toFixed(1)}`,
      count,
    }));
  };

  return (
    <div style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>

      {/* Controles */}
      <Panel title="Análisis de Correlación y Distribución"
        subtitle={rango ? `${rango.registros} registros disponibles` : ''}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 14 }}>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 6 }}>VARIABLE EJE X</div>
            <select value={varX} onChange={e => setVarX(e.target.value)} style={{
              background: '#0f172a', border: '1px solid #2d3748',
              color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
              borderRadius: 2, width: '100%', fontFamily: 'inherit',
            }}>
              {Object.entries(VARIABLES_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
          </div>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 6 }}>VARIABLE EJE Y</div>
            <select value={varY} onChange={e => setVarY(e.target.value)} style={{
              background: '#0f172a', border: '1px solid #2d3748',
              color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
              borderRadius: 2, width: '100%', fontFamily: 'inherit',
            }}>
              {Object.entries(VARIABLES_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </select>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-end' }}>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 4 }}>DESDE</div>
            <input type="text" value={desde} onChange={e => setDesde(e.target.value)}
              placeholder="YYYY-MM-DD HH:MM"
              style={{
                background: '#0f172a', border: '1px solid #2d3748',
                color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
                borderRadius: 2, fontFamily: 'monospace', width: 180,
              }}
            />
          </div>
          <div>
            <div style={{ color: '#64748b', fontSize: 10, marginBottom: 4 }}>HASTA</div>
            <input type="text" value={hasta} onChange={e => setHasta(e.target.value)}
              placeholder="YYYY-MM-DD HH:MM"
              style={{
                background: '#0f172a', border: '1px solid #2d3748',
                color: '#e2e8f0', padding: '6px 10px', fontSize: 12,
                borderRadius: 2, fontFamily: 'monospace', width: 180,
              }}
            />
          </div>
          <button onClick={consultar} disabled={cargando} style={{
            background: '#1e3a5f', border: '1px solid #3b82f6',
            color: '#93c5fd', padding: '6px 20px', fontSize: 12,
            cursor: 'pointer', fontFamily: 'inherit', borderRadius: 2,
          }}>
            {cargando ? 'Consultando...' : 'Analizar'}
          </button>
          {datos.length > 0 && (
            <span style={{ color: '#475569', fontSize: 11, alignSelf: 'center' }}>
              {datos.length} puntos
            </span>
          )}
        </div>
      </Panel>

      {datos.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>

          {/* XY Plot */}
          <Panel
            title={`XY Plot — Correlación`}
            subtitle={`${VARIABLES_LABELS[varX]} vs ${VARIABLES_LABELS[varY]}`}
          >
            <ResponsiveContainer width="100%" height={300}>
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="x" type="number" name={VARIABLES_LABELS[varX]}
                  tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b"
                  label={{ value: `${VARIABLES_LABELS[varX]} (${VARIABLES_UNITS[varX]})`, position: 'insideBottom', fill: '#475569', fontSize: 10, offset: -5 }}
                  domain={['auto', 'auto']}
                />
                <YAxis
                  dataKey="y" type="number" name={VARIABLES_LABELS[varY]}
                  tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b"
                  label={{ value: `${VARIABLES_LABELS[varY]} (${VARIABLES_UNITS[varY]})`, angle: -90, position: 'insideLeft', fill: '#475569', fontSize: 10 }}
                  domain={['auto', 'auto']}
                />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  contentStyle={{ background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 3, fontSize: 11 }}
                  formatter={(v, name) => [Number(v).toFixed(2), name]}
                />
                <Scatter data={scatterData} fill="#3b82f6" fillOpacity={0.6} r={3} />
              </ScatterChart>
            </ResponsiveContainer>
          </Panel>

          {/* Histograma */}
          <Panel
            title="Histograma de Distribución"
            subtitle={`Distribución de ${VARIABLES_LABELS[varX]}`}
          >
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={histData()}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="rango" tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b"
                  label={{ value: VARIABLES_UNITS[varX], position: 'insideRight', fill: '#475569', fontSize: 10 }}
                />
                <YAxis
                  tick={{ fill: '#334155', fontSize: 9 }} stroke="#1e293b"
                  label={{ value: 'Frecuencia', angle: -90, position: 'insideLeft', fill: '#475569', fontSize: 10 }}
                />
                <Tooltip
                  contentStyle={{ background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 3, fontSize: 11 }}
                  formatter={(v) => [v, 'Frecuencia']}
                />
                <Bar dataKey="count" fill="#8b5cf6" fillOpacity={0.8} name="Frecuencia" />
              </BarChart>
            </ResponsiveContainer>
          </Panel>

          {/* Estadísticas de correlación */}
          <Panel title="Estadísticas" style={{ gridColumn: 'span 2' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 10 }}>
              {[
                { label: `Min ${VARIABLES_LABELS[varX]}`, value: Math.min(...scatterData.map(d => d.x)).toFixed(2), unit: VARIABLES_UNITS[varX] },
                { label: `Max ${VARIABLES_LABELS[varX]}`, value: Math.max(...scatterData.map(d => d.x)).toFixed(2), unit: VARIABLES_UNITS[varX] },
                { label: `Avg ${VARIABLES_LABELS[varX]}`, value: (scatterData.reduce((a, d) => a + d.x, 0) / scatterData.length).toFixed(2), unit: VARIABLES_UNITS[varX] },
                { label: `Min ${VARIABLES_LABELS[varY]}`, value: Math.min(...scatterData.map(d => d.y)).toFixed(2), unit: VARIABLES_UNITS[varY] },
                { label: `Max ${VARIABLES_LABELS[varY]}`, value: Math.max(...scatterData.map(d => d.y)).toFixed(2), unit: VARIABLES_UNITS[varY] },
                { label: `Avg ${VARIABLES_LABELS[varY]}`, value: (scatterData.reduce((a, d) => a + d.y, 0) / scatterData.length).toFixed(2), unit: VARIABLES_UNITS[varY] },
              ].map((s, i) => (
                <div key={i} style={{ background: '#0f172a', padding: '10px 12px', borderRadius: 3 }}>
                  <div style={{ color: '#475569', fontSize: 10, marginBottom: 4 }}>{s.label}</div>
                  <div style={{ color: '#93c5fd', fontSize: 16, fontWeight: 700 }}>
                    {s.value} <span style={{ color: '#475569', fontSize: 10 }}>{s.unit}</span>
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      )}

      {datos.length === 0 && !cargando && (
        <div style={{
          background: '#1a1f2e', border: '1px solid #2d3748', borderRadius: 3,
          padding: 40, textAlign: 'center', color: '#475569', fontSize: 13,
        }}>
          Selecciona variables y rango de fechas para analizar la correlación
        </div>
      )}
    </div>
  );
}

// ── App Principal ──────────────────────────────────────────────────────────
export default function App() {
  const [data,      setData]      = useState(null);
  const [historial, setHistorial] = useState([]);
  const [connected, setConnected] = useState(false);
  const [activeTab, setActiveTab] = useState('Dashboard');
  const [clock,     setClock]     = useState(fmtTs());
  const contador = useRef(0);

  useEffect(() => {
    const t = setInterval(() => setClock(fmtTs()), 1000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    const url = new URL(`${API}/stream`);
    url.searchParams.set('ngrok-skip-browser-warning', 'true');
    const es = new EventSource(url.toString());
    es.onopen    = () => setConnected(true);
    es.onerror   = () => setConnected(false);
    es.onmessage = (e) => {
      const d = JSON.parse(e.data);
      contador.current += 1;
      const ts = new Date().toLocaleTimeString('es-MX', { hour12: false });
      setData(d);
      setHistorial(prev => [...prev.slice(-MAX_PTS), {
        ts,
        t:                  contador.current,
        feed_rate_th:       d.feed_rate_th,
        water_flow_m3h:     d.water_flow_m3h,
        mill_speed_pcs:     d.mill_speed_pcs,
        bearing_press_psi:  d.bearing_press_psi,
        power_draw_kw:      d.power_draw_kw,
        pulp_density_pct:   d.pulp_density_pct,
        charge_level_pct:   d.charge_level_pct,
        p80_product_um:     d.p80_product_um,
        energy_kwh_t:       d.energy_kwh_t,
        temp_trunnion_max:  d.temp_trunnion_max,
        temp_pinion_max:    d.temp_pinion_max,
        temp_gear_max:      d.temp_gear_max,
        temp_motor_max:     d.temp_motor_max,
        vib_pinion_max_mms: d.vib_pinion_max_mms,
        vib_reducer_max_mms:d.vib_reducer_max_mms,
        vib_motor_max_mms:  d.vib_motor_max_mms,
      }]);
    };
    return () => es.close();
  }, []);

  return (
    <div style={{
      background: '#0f1520', minHeight: '100vh',
      fontFamily: '"Segoe UI", "Helvetica Neue", Arial, sans-serif',
      display: 'flex', flexDirection: 'column', color: '#e2e8f0',
    }}>

      {/* ── Header ──────────────────────────────────────────────── */}
      <div style={{
        background: '#0a0f1a', borderBottom: '1px solid #1e2d40',
        padding: '0 16px', height: 48,
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        flexShrink: 0, boxShadow: '0 2px 8px rgba(0,0,0,0.4)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <img
            src="http://127.0.0.1:8005/static/logo.png"
            alt="Logo"
            style={{ height: 30, width: 'auto', objectFit: 'contain' }}
            onError={e => e.target.style.display = 'none'}
          />
          <div style={{ width: 1, height: 28, background: '#1e2d40' }} />
          <div>
            <div style={{ color: '#e2e8f0', fontSize: 13, fontWeight: 600 }}>Historiador de Datos PLC</div>
            <div style={{ color: '#475569', fontSize: 10 }}>Sistema de Monitoreo y Reportes</div>
          </div>
          <div style={{ width: 1, height: 28, background: '#1e2d40' }} />
          <div style={{
            display: 'flex', alignItems: 'center', gap: 8,
            background: '#1a1f2e', border: '1px solid #2d3748',
            padding: '4px 12px', borderRadius: 3,
          }}>
            <div style={{
              width: 8, height: 8, borderRadius: '50%',
              background: connected ? '#4ade80' : '#f87171',
              boxShadow: connected ? '0 0 6px #4ade80' : 'none',
            }} />
            <span style={{ color: '#94a3b8', fontSize: 11 }}>
              {data?.fuente?.toUpperCase() || 'PLC'}
            </span>
            <span style={{ color: connected ? '#4ade80' : '#f87171', fontSize: 10, fontWeight: 600 }}>
              {connected ? 'ONLINE' : 'OFFLINE'}
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          {data && [
            { label: 'Feed',    value: fmt0(data.feed_rate_th),   unit: 't/h' },
            { label: 'Potencia',value: fmt0(data.power_draw_kw),  unit: 'kW'  },
            { label: 'RPM',     value: fmt2(data.mill_speed_pcs), unit: 'rpm' },
          ].map((k, i) => (
            <div key={i} style={{ textAlign: 'right' }}>
              <div style={{ color: '#475569', fontSize: 9 }}>{k.label}</div>
              <div style={{ color: '#e2e8f0', fontSize: 13, fontWeight: 700 }}>
                {k.value} <span style={{ color: '#475569', fontSize: 10, fontWeight: 400 }}>{k.unit}</span>
              </div>
            </div>
          ))}
          <div style={{ width: 1, height: 28, background: '#1e2d40' }} />
          <div style={{ textAlign: 'right' }}>
            <div style={{ color: '#475569', fontSize: 9 }}>HORA LOCAL</div>
            <div style={{ color: '#93c5fd', fontSize: 13, fontFamily: 'monospace', fontWeight: 600 }}>{clock}</div>
          </div>
        </div>
      </div>

      {/* ── Tabs ────────────────────────────────────────────────── */}
      <div style={{
        background: '#0a0f1a', borderBottom: '1px solid #1e2d40',
        display: 'flex', flexShrink: 0,
      }}>
        {TABS.map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)} style={{
            background: 'transparent', border: 'none',
            borderBottom: `2px solid ${activeTab === tab ? '#3b82f6' : 'transparent'}`,
            color: activeTab === tab ? '#93c5fd' : '#475569',
            padding: '10px 24px', fontSize: 12, cursor: 'pointer',
            fontFamily: 'inherit', fontWeight: activeTab === tab ? 600 : 400,
          }}>{tab}</button>
        ))}
      </div>

      {/* ── Contenido ───────────────────────────────────────────── */}
      <div style={{ flex: 1, overflow: 'auto' }}>
        {activeTab === 'Dashboard' && <TabDashboard data={data} historial={historial} connected={connected} />}
        {activeTab === 'Historial' && <TabHistorial />}
        {activeTab === 'Análisis'  && <TabAnalisis />}
        {activeTab === 'Reportes'  && <TabReportes />}
      </div>

      {/* ── Footer ──────────────────────────────────────────────── */}
      <div style={{
        background: '#0a0f1a', borderTop: '1px solid #1e2d40',
        padding: '6px 16px', display: 'flex', justifyContent: 'space-between',
        alignItems: 'center', flexShrink: 0,
      }}>
        <span style={{ color: '#1e3a5f', fontSize: 10 }}>Historiador PLC v1.0.0</span>
        <span style={{ color: '#1e3a5f', fontSize: 10 }}>Actualización cada 2 seg</span>
      </div>
    </div>
  );
}
