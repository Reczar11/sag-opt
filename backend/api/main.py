import json
import asyncio
import time
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import sys
sys.path.append(str(Path(__file__).parent.parent))
from simulator.sag_simulator import SAGSimulator
from config.config_manager import load_config, save_config, validate_config, get_alarm_limits

from core.optimizer import SAGOptimizer, formato_recomendacion
from core.predictor import SAGPredictor
from core.historian import Historian
from core.historian_db import HistorianDB
from core.plc_connector import PLCConnector
from fastapi.responses import Response

# ── Cargar configuracion ───────────────────────────────────────────────────
CONFIG = load_config()
errors = validate_config(CONFIG)
if errors:
    print(f"⚠️  Errores de configuración: {errors}")

# ── App ────────────────────────────────────────────────────────────────────
app = FastAPI(title="SAG-OPT API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="backend/static"), name="static")

# ── Simulador global ───────────────────────────────────────────────────────
simulator  = SAGSimulator(CONFIG)
connector  = PLCConnector(CONFIG, simulator=simulator)
connector.conectar()
optimizer  = SAGOptimizer(CONFIG)
predictor  = SAGPredictor(CONFIG)
historian  = Historian(data_path="data/processed")
historian_db = HistorianDB()

# ── Endpoints ──────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {
        "status": "SAG-OPT corriendo",
        "mill":   CONFIG.get("_equipo", "SAG Mill Norilsk"),
        "version":"1.0.0"
    }

@app.get("/data")
def get_data():
    data = simulator.step(dt=5)
    data["alarmas"] = get_alarmas(data)
    return data

@app.get("/config")
def get_config():
    return CONFIG

@app.put("/config")
def update_config(nueva_config: dict):
    """Actualiza la configuracion del molino."""
    errors = validate_config(nueva_config)
    if errors:
        raise HTTPException(status_code=400, detail=errors)
    save_config(nueva_config)
   
    CONFIG = nueva_config
    simulator = SAGSimulator(CONFIG)
   
    return {"ok": True, "message": "Configuracion actualizada"}

@app.post("/setpoint/{variable}/{value}")
def set_setpoint(variable: str, value: float):
    simulator.set_setpoint(variable, value)
    return {"ok": True, "variable": variable, "value": value}

@app.get("/alarmas")
def get_alarmas_endpoint():
    data = simulator.step(dt=1)
    return get_alarmas(data)

def get_alarmas(data: dict) -> list:
    alarmas = []
    cfg = CONFIG

    # ── Presión cojinete trunnion ─────────────────────────────────────
    bp  = data.get("bearing_press_psi", 0) * 6.895  # convertir PSI → kPa
    bp_trip = cfg.get("oil_press_trunnion_trip_kpa", 2758)
    bp_alarm = cfg.get("oil_press_trunnion_alarm_kpa", 3103)
    if bp < bp_trip:
        alarmas.append({"tipo": "CRITICO", "sistema": "Trunnion", "mensaje": f"Presión cojinete PARO ({bp:.0f} kPa < {bp_trip} kPa)"})
    elif bp < bp_alarm:
        alarmas.append({"tipo": "AVISO", "sistema": "Trunnion", "mensaje": f"Presión cojinete baja ({bp:.0f} kPa)"})

    # ── Temperatura trunnion ──────────────────────────────────────────
    t_trunn = data.get("temp_trunnion_max", 0)
    if t_trunn > cfg.get("trunnion_temp_trip_c", 60):
        alarmas.append({"tipo": "CRITICO", "sistema": "Trunnion", "mensaje": f"Temp cojinete trunnion PARO ({t_trunn}°C > {cfg.get('trunnion_temp_trip_c')}°C)"})
    elif t_trunn > cfg.get("trunnion_temp_alarm_c", 54):
        alarmas.append({"tipo": "AVISO", "sistema": "Trunnion", "mensaje": f"Temp cojinete trunnion alta ({t_trunn}°C)"})

    # ── Temperatura pinion ────────────────────────────────────────────
    t_pin = data.get("temp_pinion_max", 0)
    if t_pin > cfg.get("pinion_temp_trip_c", 77):
        alarmas.append({"tipo": "CRITICO", "sistema": "Pinion", "mensaje": f"Temp cojinete pinion PARO ({t_pin}°C)"})
    elif t_pin > cfg.get("pinion_temp_alarm_c", 66):
        alarmas.append({"tipo": "AVISO", "sistema": "Pinion", "mensaje": f"Temp cojinete pinion alta ({t_pin}°C)"})

    # ── Temperatura engrane ───────────────────────────────────────────
    t_gear = data.get("temp_gear_max", 0)
    if t_gear > cfg.get("gear_temp_trip_c", 110):
        alarmas.append({"tipo": "CRITICO", "sistema": "Engrane", "mensaje": f"Temp engrane PARO ({t_gear}°C)"})
    elif t_gear > cfg.get("gear_temp_alarm_c", 105):
        alarmas.append({"tipo": "AVISO", "sistema": "Engrane", "mensaje": f"Temp engrane alta ({t_gear}°C)"})

    # ── Temperatura motor ─────────────────────────────────────────────
    t_mot = data.get("temp_motor_max", 0)
    if t_mot > cfg.get("motor_temp_trip_c", 100):
        alarmas.append({"tipo": "CRITICO", "sistema": "Motor", "mensaje": f"Temp cojinete motor PARO ({t_mot}°C)"})
    elif t_mot > cfg.get("motor_temp_alarm_c", 90):
        alarmas.append({"tipo": "AVISO", "sistema": "Motor", "mensaje": f"Temp cojinete motor alta ({t_mot}°C)"})

    # ── Vibración ─────────────────────────────────────────────────────
    vib_max = max(data.get("vib_pinion_max_mms", 0),
                  data.get("vib_reducer_max_mms", 0),
                  data.get("vib_motor_max_mms", 0))
    if vib_max > cfg.get("vibration_trip_mms", 5.0):
        alarmas.append({"tipo": "CRITICO", "sistema": "Vibracion", "mensaje": f"Vibración PARO ({vib_max:.2f} mm/s)"})
    elif vib_max > cfg.get("vibration_alarm_mms", 2.54):
        alarmas.append({"tipo": "AVISO", "sistema": "Vibracion", "mensaje": f"Vibración alta ({vib_max:.2f} mm/s)"})

    # ── Flujo aceite trunnion ─────────────────────────────────────────
    fl_tr = data.get("oil_flow_trunnion_min_lpm", 99)
    if fl_tr < cfg.get("oil_flow_trunnion_trip_lpm", 27.6):
        alarmas.append({"tipo": "CRITICO", "sistema": "Lubricacion", "mensaje": f"Flujo aceite trunnion PARO ({fl_tr:.1f} LPM)"})
    elif fl_tr < cfg.get("oil_flow_trunnion_alarm_lpm", 31.8):
        alarmas.append({"tipo": "AVISO", "sistema": "Lubricacion", "mensaje": f"Flujo aceite trunnion bajo ({fl_tr:.1f} LPM)"})

    # ── Flujo aceite reductor ─────────────────────────────────────────
    fl_red = data.get("oil_flow_reducer_lpm", 99)
    if fl_red < cfg.get("oil_flow_reducer_trip_lpm", 74):
        alarmas.append({"tipo": "CRITICO", "sistema": "Reductor", "mensaje": f"Flujo aceite reductor PARO ({fl_red:.1f} LPM)"})
    elif fl_red < cfg.get("oil_flow_reducer_alarm_lpm", 92):
        alarmas.append({"tipo": "AVISO", "sistema": "Reductor", "mensaje": f"Flujo aceite reductor bajo ({fl_red:.1f} LPM)"})

    # ── P80 ───────────────────────────────────────────────────────────
    p80 = data.get("p80_product_um", 0)
    p80_target = cfg.get("p80_target", 250)
    p80_tol = cfg.get("alarm_p80_tolerance", 20)
    if p80 > p80_target + p80_tol:
        alarmas.append({"tipo": "AVISO", "sistema": "Proceso", "mensaje": f"P80 fuera de spec ({p80:.0f} µm > {p80_target + p80_tol} µm)"})

    # ── Densidad pulpa ────────────────────────────────────────────────
    dens = data.get("pulp_density_pct", 0)
    if dens > cfg.get("alarm_density_max", 78):
        alarmas.append({"tipo": "AVISO", "sistema": "Proceso", "mensaje": f"Densidad pulpa alta ({dens:.1f}%)"})
    elif dens < cfg.get("alarm_density_min", 65):
        alarmas.append({"tipo": "AVISO", "sistema": "Proceso", "mensaje": f"Densidad pulpa baja ({dens:.1f}%)"})

    return alarmas
@app.get("/historial")
def get_historial(n: int = 60):
    return historian.ultimos(n)

@app.get("/estadisticas")
def get_estadisticas():
    return historian.resumen_turno()
@app.get("/status")
def get_status():
    import psutil, os
    data = connector.leer()
    alarmas = get_alarmas(data)
    criticas = [a for a in alarmas if a["tipo"] == "CRITICO"]
    avisos   = [a for a in alarmas if a["tipo"] == "AVISO"]
    return {
        "sistema": {
            "version":    "1.0.0",
            "estado":     "operativo",
            "timestamp":  time.strftime("%Y-%m-%dT%H:%M:%S") + "Z",
            "cpu_pct":    psutil.cpu_percent(),
            "mem_pct":    psutil.virtual_memory().percent,
        },
        "conexion": connector.estado(),
        "molino": {
            "equipo":     CONFIG.get("_equipo", "SAG Mill"),
            "documento":  CONFIG.get("_documento", ""),
            "feed_rate":  data.get("feed_rate_th"),
            "power_kw":   data.get("power_draw_kw"),
            "state":      data.get("state"),
        },
        "alarmas": {
            "total":    len(alarmas),
            "criticas": len(criticas),
            "avisos":   len(avisos),
            "detalle":  alarmas
        },
        "historian": historian.resumen_turno(),
    }

@app.get("/recomendaciones")
def get_recomendaciones():
    data = simulator.step(dt=1)
    recs = optimizer.recomendar(data)
    return [formato_recomendacion(r) for r in recs]
@app.get("/conexion")
def get_conexion():
    return connector.estado()

@app.get("/predicciones")
def get_predicciones():
    data      = connector.leer()
    historial = historian.ultimos(60)
    return predictor.predecir(historial, data)

@app.get("/historian/variables")
def get_variables():
    return historian_db.variables_disponibles()

@app.get("/historian/rango")
def get_rango():
    return historian_db.rango_fechas()

@app.get("/historian/consultar")
def consultar_historian(
    variables: str,
    desde: str,
    hasta: str
):
    vars_list = variables.split(",")
    return historian_db.consultar_multiples(vars_list, desde, hasta)

@app.get("/historian/resumen")
def get_resumen_historian(desde: str = None, hasta: str = None):
    return historian_db.resumen_turno(desde, hasta)

@app.get("/historian/reporte")
def generar_reporte_pdf(
    variables: str,
    desde: str,
    hasta: str
):
    from core.report_generator import generar_reporte
    vars_list = variables.split(",")
    datos = historian_db.consultar_multiples(vars_list, desde, hasta)
    estadisticas = historian_db.resumen_turno(desde, hasta)
    config = {
        "_equipo":    "SAG Mill 34ft x 16.75ft",
        "_documento": "Metso Outotec 900111520-NCD Rev 03",
    }
    pdf_bytes = generar_reporte(datos, estadisticas, vars_list, desde, hasta, config)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=reporte_sag.pdf"}
    )


@app.get("/stream")
async def stream():
    ...
    async def generator():
        while True:
            data = connector.leer()
            data["alarmas"] = get_alarmas(data)
            recs = optimizer.recomendar(data)
            data["recomendaciones"] = [formato_recomendacion(r) for r in recs]
            historial = historian.ultimos(60)
            preds = predictor.predecir(historial, data)
            data["ml_anomalia"] = preds["ml_anomalia"]
            historian.registrar({k: v for k, v in data.items()
                if k not in ["alarmas", "recomendaciones", "ml_anomalia"]})
            historian_db.registrar({k: v for k, v in data.items()
                if k not in ["alarmas", "recomendaciones", "ml_anomalia"]})
            yield f"data: {json.dumps(data)}\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(generator(), media_type="text/event-stream", headers={
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
    "ngrok-skip-browser-warning": "true",
})
        

    
        