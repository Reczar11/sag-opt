import React, { useState, useEffect, useRef } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import SAGMill3D from './components/SAGMill3D';

const ESTADOS = {
  1: { label: 'NORMAL',     color: '#1a6b3a', bg: '#d1fae5' },
  2: { label: 'BORDE',      color: '#b45309', bg: '#fef3c7' },
  3: { label: 'SOBRECARGA', color: '#9b1c1c', bg: '#fee2e2' },
  4: { label: 'PARADO',     color: '#4a5568', bg: '#e2e8f0' },
};

function Tarjeta({ titulo, valor, unidad, alerta }) {
  return (
    <div style={{
      background: alerta ? '#fee2e2' : '#1e293b',
      border: `1px solid ${alerta ? '#f87171' : '#334155'}`,
      borderRadius: 12, padding: '16px 20px', minWidth: 160,
    }}>
      <div style={{ color: '#94a3b8', fontSize: 12, marginBottom: 6 }}>{titulo}</div>
      <div style={{ color: alerta ? '#dc2626' : '#f1f5f9', fontSize: 26, fontWeight: 700 }}>
        {valor}
      </div>
      <div style={{ color: '#64748b', fontSize: 12 }}>{unidad}</div>
    </div>
  );
}

function Grafica({ datos, clave, color, unidad }) {
  return (
    <ResponsiveContainer width="100%" height={110}>
      <LineChart data={datos}>
        <XAxis dataKey="t" stroke="#475569" tick={{ fill: '#64748b', fontSize: 10 }}
          label={{ value: 'ciclos', position: 'insideRight', fill: '#475569', fontSize: 10 }} />
        <YAxis stroke="#475569" tick={{ fill: '#64748b', fontSize: 10 }}
          width={55} domain={['auto', 'auto']} />
        <Tooltip
          contentStyle={{ background: '#1e293b', border: '1px solid #334155', borderRadius: 8 }}
          labelStyle={{ color: '#94a3b8', fontSize: 11 }}
          formatter={(v) => [`${v} ${unidad}`, clave]}
        />
        <Line type="monotone" dataKey={clave} stroke={color}
          dot={false} strokeWidth={2} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

function PanelTendencia({ titulo, datos, clave, color, unidad }) {
  return (
    <div style={{
      background: '#1e293b', border: '1px solid #334155',
      borderRadius: 12, padding: '16px 20px', flex: 1, minWidth: 260
    }}>
      <div style={{ color: '#94a3b8', fontSize: 12, marginBottom: 8 }}>{titulo}</div>
      <Grafica datos={datos} clave={clave} color={color} unidad={unidad} />
    </div>
  );
}

const MAX_PUNTOS = 40;

export default function App() {
  const [data, setData]       = useState(null);
  const [historial, setHistorial] = useState([]);
  const contador = useRef(0);

  useEffect(() => {
    const es = new EventSource('http://127.0.0.1:8005/stream');
    es.onmessage = (e) => {
      const d = JSON.parse(e.data);
      contador.current += 1;
      const punto = {
        t:                  contador.current,
        feed_rate_th:       d.feed_rate_th,
        bearing_press_psi:  d.bearing_press_psi,
        power_draw_kw:      d.power_draw_kw,
        p80_product_um:     d.p80_product_um,
        pulp_density_pct:   d.pulp_density_pct,
        charge_level_pct:   d.charge_level_pct,
      };
      setData(d);
      setHistorial(prev => [...prev.slice(-MAX_PUNTOS), punto]);
    };
    return () => es.close();
  }, []);

  if (!data) return (
    <div style={{ background:'#0f172a', minHeight:'100vh', display:'flex',
      alignItems:'center', justifyContent:'center', color:'#94a3b8', fontFamily:'Arial' }}>
      Conectando con el molino SAG...
    </div>
  );

  const estado = ESTADOS[data.state] || ESTADOS[1];
  const presionAlerta = data.bearing_press_psi > 1260;

  
    return (
      <div style={{ background:'#0f172a', minHeight:'100vh', fontFamily:'Arial', padding: 24 }}>
        {/* Header */}
        <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom: 24 }}>
          <div style={{ display:'flex', alignItems:'center', gap: 16 }}>
        <img 
          src="http://127.0.0.1:8005/static/logo.png?v=2"
          alt="Logo" 
          style={{ height: 48, width: 'auto', objectFit: 'contain' }}
        />
        <div>
          <h1 style={{ color:'#f1f5f9', margin:0, fontSize: 22 }}>SAG-OPT Dashboard</h1>
          <div style={{ color:'#64748b', fontSize: 13 }}>
            {data.timestamp?.replace('T',' ').slice(0,19)} UTC
          </div>
        </div>
      </div>
        <div style={{
          background: estado.bg, color: estado.color,
          padding: '8px 20px', borderRadius: 999, fontWeight: 700, fontSize: 15
        }}>
          {estado.label}
        </div>
      </div>

      {/* Tarjetas */}
      <div style={{ display:'flex', gap: 16, flexWrap:'wrap', marginBottom: 24 }}>
        <Tarjeta titulo="Feed Rate"        valor={data.feed_rate_th}      unidad="t/h"    />
        <Tarjeta titulo="Presión Cojinete" valor={data.bearing_press_psi} unidad="psi"    alerta={presionAlerta} />
        <Tarjeta titulo="Potencia"         valor={data.power_draw_kw}     unidad="kW"     />
        <Tarjeta titulo="P80 Producto"     valor={data.p80_product_um}    unidad="µm"     />
        <Tarjeta titulo="Densidad Pulpa"   valor={data.pulp_density_pct}  unidad="% sól"  />
        <Tarjeta titulo="Nivel de Carga"   valor={data.charge_level_pct}  unidad="% vol"  />
        <Tarjeta titulo="Agua al Molino"   valor={data.water_flow_m3h}    unidad="m³/h"   />
        <Tarjeta titulo="Energía Espec."   valor={data.energy_kwh_t}      unidad="kWh/t"  />
      </div>

      {/* Barra de carga */}
      <div style={{ background:'#1e293b', borderRadius: 12, padding: 20, marginBottom: 20 }}>
        <div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 10 }}>
          Nivel de Carga del Molino — {data.charge_level_pct}%
        </div>
        <div style={{ background:'#334155', borderRadius: 999, height: 18 }}>
          <div style={{
            background: data.charge_level_pct > 45 ? '#dc2626'
                      : data.charge_level_pct > 38 ? '#d97706' : '#1a6b3a',
            width: `${Math.min(data.charge_level_pct * 2, 100)}%`,
            height: 18, borderRadius: 999, transition: 'width 0.5s'
          }}/>
        </div>
      </div>
      {/* Gráficas de Temperaturas */}
      <div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 12 }}>
        TENDENCIAS DE TEMPERATURA — Sistemas de Protección
      </div>
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 24 }}>
        {[
          { titulo: 'Trunnion (°C)', clave: 'temp_trunnion_max', color: '#f59e0b', alarm: 54, trip: 60 },
          { titulo: 'Pinion (°C)',   clave: 'temp_pinion_max',   color: '#a78bfa', alarm: 66, trip: 77 },
          { titulo: 'Engrane IR (°C)', clave: 'temp_gear_max',   color: '#f87171', alarm: 105, trip: 110 },
          { titulo: 'Motor (°C)',    clave: 'temp_motor_max',    color: '#34d399', alarm: 90, trip: 100 },
        ].map((s, i) => (
          <div key={i} style={{ background: '#1e293b', border: '1px solid #334155',
            borderRadius: 12, padding: '16px 20px', flex: 1, minWidth: 260 }}>
            <div style={{ color: '#94a3b8', fontSize: 12, marginBottom: 8 }}>{s.titulo}</div>
            <ResponsiveContainer width="100%" height={120}>
              <LineChart data={historial}>
                <XAxis dataKey="cycle" hide />
                <YAxis domain={['auto','auto']} tick={{ fill:'#64748b', fontSize:10 }}
                  tickFormatter={v => `${v}°`} width={32} />
                <Tooltip formatter={v => [`${v}°C`, s.titulo]}
                  contentStyle={{ background:'#1e293b', border:'1px solid #334155', borderRadius:8 }}
                  labelStyle={{ color:'#94a3b8' }} itemStyle={{ color: s.color }} />
                <Line type="monotone" dataKey={s.clave} stroke={s.color}
                  dot={false} strokeWidth={2} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
            <div style={{ display:'flex', gap:12, marginTop:6, fontSize:11, color:'#64748b' }}>
              <span>⚠️ Aviso: {s.alarm}°C</span>
              <span>🛑 Paro: {s.trip}°C</span>
            </div>
          </div>
        ))}
      </div>
      {/* Panel de Protecciones */}
      <div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 12 }}>
        ESTADO DE PROTECCIONES — Sistemas Auxiliares
      </div>
      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 24 }}>
        {[
          { label: 'Trunnion', temp: data.temp_trunnion_max, alarmT: 54, tripT: 60, unit: '°C' },
          { label: 'Pinion', temp: data.temp_pinion_max, alarmT: 66, tripT: 77, unit: '°C' },
          { label: 'Engrane IR', temp: data.temp_gear_max, alarmT: 105, tripT: 110, unit: '°C' },
          { label: 'Motor', temp: data.temp_motor_max, alarmT: 90, tripT: 100, unit: '°C' },
        ].map((s, i) => {
          const color = s.temp > s.tripT ? '#ef4444' : s.temp > s.alarmT ? '#f59e0b' : '#22c55e';
          const bg    = s.temp > s.tripT ? '#fee2e2' : s.temp > s.alarmT ? '#fef3c7' : '#dcfce7';
          const label = s.temp > s.tripT ? 'PARO' : s.temp > s.alarmT ? 'AVISO' : 'OK';
          return (
            <div key={i} style={{ background: '#1e293b', border: `2px solid ${color}`,
              borderRadius: 12, padding: '14px 18px', minWidth: 160, flex: 1 }}>
              <div style={{ color: '#94a3b8', fontSize: 12, marginBottom: 4 }}>{s.label}</div>
              <div style={{ fontSize: 22, fontWeight: 700, color }}>{s.temp?.toFixed(1)} {s.unit}</div>
              <div style={{ marginTop: 6, background: bg, borderRadius: 6,
                padding: '2px 8px', display: 'inline-block', fontSize: 11, fontWeight: 700, color }}>
                {label}
              </div>
              <div style={{ color: '#64748b', fontSize: 11, marginTop: 4 }}>
                Aviso {s.alarmT}{s.unit} / Paro {s.tripT}{s.unit}
              </div>
            </div>
          );
        })}
      </div>

      {/* Vibración y Lubricación */}
      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 24 }}>
        {[
          { label: 'Vibración Pinion', val: data.vib_pinion_max_mms, alarm: 2.54, trip: 5.0, unit: 'mm/s' },
          { label: 'Vibración Reductor', val: data.vib_reducer_max_mms, alarm: 2.54, trip: 5.0, unit: 'mm/s' },
          { label: 'Vibración Motor', val: data.vib_motor_max_mms, alarm: 2.54, trip: 5.0, unit: 'mm/s' },
          { label: 'Flujo Trunnion', val: data.oil_flow_trunnion_min_lpm, alarm: 31.8, trip: 27.6, unit: 'LPM', invert: true },
          { label: 'Flujo Reductor', val: data.oil_flow_reducer_lpm, alarm: 92, trip: 74, unit: 'LPM', invert: true },
        ].map((s, i) => {
          const bad  = s.invert ? s.val < s.trip  : s.val > s.trip;
          const warn = s.invert ? s.val < s.alarm : s.val > s.alarm;
          const color = bad ? '#ef4444' : warn ? '#f59e0b' : '#22c55e';
          const label = bad ? 'PARO' : warn ? 'AVISO' : 'OK';
          return (
            <div key={i} style={{ background: '#1e293b', border: `2px solid ${color}`,
              borderRadius: 12, padding: '14px 18px', minWidth: 150, flex: 1 }}>
              <div style={{ color: '#94a3b8', fontSize: 12, marginBottom: 4 }}>{s.label}</div>
              <div style={{ fontSize: 20, fontWeight: 700, color }}>{s.val?.toFixed(2)} {s.unit}</div>
              <div style={{ marginTop: 6, background: bad ? '#fee2e2' : warn ? '#fef3c7' : '#dcfce7',
                borderRadius: 6, padding: '2px 8px', display: 'inline-block',
                fontSize: 11, fontWeight: 700, color }}>{label}</div>
            </div>
          );
        })}
      </div>
{/* Molino 3D */}
<div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 12 }}>
        GEMELO DIGITAL — Vista 3D del Molino SAG
      </div>
      <div style={{ marginBottom: 24 }}>
        <SAGMill3D chargeLevel={data.charge_level_pct} state={data.state} />
      </div>
      {/* Tendencias */}
      <div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 12 }}>
        TENDENCIAS — Últimos {MAX_PUNTOS} ciclos
      </div>
      <div style={{ display:'flex', gap: 16, flexWrap:'wrap', marginBottom: 20 }}>
        <PanelTendencia titulo="Feed Rate (t/h)"
          datos={historial} clave="feed_rate_th"      color="#3b82f6" unidad="t/h" />
        <PanelTendencia titulo="Presión Cojinete (psi)"
          datos={historial} clave="bearing_press_psi" color="#f59e0b" unidad="psi" />
        <PanelTendencia titulo="Potencia (kW)"
          datos={historial} clave="power_draw_kw"     color="#8b5cf6" unidad="kW"  />
      </div>
      <div style={{ display:'flex', gap: 16, flexWrap:'wrap', marginBottom: 20 }}>
        <PanelTendencia titulo="P80 Producto (µm)"
          datos={historial} clave="p80_product_um"    color="#10b981" unidad="µm"  />
        <PanelTendencia titulo="Densidad Pulpa (% sól)"
          datos={historial} clave="pulp_density_pct"  color="#ef4444" unidad="%"   />
        <PanelTendencia titulo="Nivel de Carga (% vol)"
          datos={historial} clave="charge_level_pct"  color="#f97316" unidad="%"   />
      </div>
      {/* Alarmas Activas */}
      <div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 12 }}>
        ALARMAS ACTIVAS
      </div>
      <div style={{ marginBottom: 24 }}>
        {data.alarmas && data.alarmas.length > 0 ? (
          data.alarmas.map((a, i) => (
            <div key={i} style={{
              display: 'flex', alignItems: 'center', gap: 12,
              background: a.tipo === 'CRITICO' ? '#fee2e2' : '#fef3c7',
              border: `1px solid ${a.tipo === 'CRITICO' ? '#f87171' : '#fcd34d'}`,
              borderRadius: 10, padding: '10px 16px', marginBottom: 8
            }}>
              <div style={{ fontSize: 20 }}>{a.tipo === 'CRITICO' ? '🔴' : '🟡'}</div>
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 700, fontSize: 13, color: a.tipo === 'CRITICO' ? '#991b1b' : '#92400e' }}>
                  [{a.sistema}] {a.tipo}
                </div>
                <div style={{ fontSize: 12, color: '#374151' }}>{a.mensaje}</div>
              </div>
            </div>
          ))
        ) : (
          <div style={{ background: '#dcfce7', border: '1px solid #86efac',
            borderRadius: 10, padding: '12px 16px', color: '#166534', fontWeight: 600, fontSize: 13 }}>
            ✅ Sin alarmas activas — Todos los sistemas en rango normal
          </div>
        )}
      </div>

  {/* ML Anomalia */}
  {data.ml_anomalia && (
    <div style={{
      background: data.ml_anomalia.nivel === 'ANOMALIA' ? '#fee2e2'
                : data.ml_anomalia.nivel === 'PRECAUCION' ? '#fef3c7' : '#dcfce7',
      border: `1px solid ${data.ml_anomalia.nivel === 'ANOMALIA' ? '#f87171'
                : data.ml_anomalia.nivel === 'PRECAUCION' ? '#fcd34d' : '#86efac'}`,
      borderRadius: 12, padding: '14px 18px', marginBottom: 20
    }}>
      <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 4,
        color: data.ml_anomalia.nivel === 'ANOMALIA' ? '#991b1b'
            : data.ml_anomalia.nivel === 'PRECAUCION' ? '#92400e' : '#065f46' }}>
         MODELO ML — Detección de Anomalías
      </div>
      <div style={{ fontSize: 13, color: '#374151' }}>
        Estado: <b>{data.ml_anomalia.nivel}</b> &nbsp;·&nbsp;
        Riesgo: <b>{data.ml_anomalia.riesgo}%</b> &nbsp;·&nbsp;
        Score: <b>{data.ml_anomalia.score}</b>
      </div>
    </div>
  )}
{/* Recomendaciones del optimizador */}
<div style={{ color:'#94a3b8', fontSize: 13, marginBottom: 12 }}>
  RECOMENDACIONES DEL OPTIMIZADOR
</div>
<div style={{ marginBottom: 20 }}>
  {data.recomendaciones && data.recomendaciones.length > 0 ? (
    data.recomendaciones.map((r, i) => (
      <div key={i} style={{
        background: r.prioridad === 1 ? '#fee2e2' : r.prioridad === 2 ? '#fef3c7' : '#d1fae5',
        border: `1px solid ${r.prioridad === 1 ? '#f87171' : r.prioridad === 2 ? '#fcd34d' : '#6ee7b7'}`,
        borderRadius: 12, padding: '14px 18px', marginBottom: 10
      }}>
        <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 4 }}>
          {r.icono} {r.accion}
        </div>
        <div style={{ fontSize: 13, color: '#374151', marginBottom: 4 }}>
          {r.razon}
        </div>
        <div style={{ fontSize: 13, color: '#6b7280' }}>
          {r.variable}: <b>{r.valor_actual}</b> → <b>{r.valor_nuevo}</b>
          &nbsp;({r.cambio_pct > 0 ? '+' : ''}{r.cambio_pct}%)
        </div>
      </div>
    ))
  ) : (
    <div style={{
      background: '#d1fae5', border: '1px solid #6ee7b7',
      borderRadius: 12, padding: '14px 18px', color: '#065f46', fontWeight: 600
    }}>
      🟢 Molino operando en condiciones óptimas — sin recomendaciones activas
    </div>
  )}


  </div>
      {/* Alerta */}
      {presionAlerta && (
        <div style={{
          background:'#fee2e2', border:'1px solid #f87171', borderRadius: 12,
          padding: 16, color:'#9b1c1c', fontWeight: 600
        }}>
          ⚠️ ALERTA: Presión de cojinete elevada ({data.bearing_press_psi} psi)
          — Considerar reducir feed rate
        </div>
      )}

    </div>
  );
}