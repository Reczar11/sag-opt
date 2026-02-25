"""
core/predictor.py
Modelo predictivo de fallas para molino SAG.
Analiza tendencias del historial y estima riesgo de falla por subsistema.
"""
from core.ml_detector import MLDetector
from dataclasses import dataclass
from typing import Optional
import math


@dataclass
class PrediccionFalla:
    subsistema:     str
    riesgo_pct:     float        # 0-100
    nivel:          str          # NORMAL / PRECAUCION / ALERTA / CRITICO
    tiempo_est_min: Optional[float]  # minutos estimados a falla (None = no estimable)
    tendencia:      str          # ESTABLE / CRECIENTE / DECRECIENTE
    variable_clave: str
    valor_actual:   float
    valor_limite:   float
    mensaje:        str
    accion:         str


class SAGPredictor:
    """
    Analiza el historial de proceso y predice fallas antes de que ocurran.
    Usa regresión lineal simple sobre ventanas de tiempo para calcular
    tendencias y estimar cuándo una variable cruzará su límite crítico.
    """

    def __init__(self, config: dict):
        self.cfg = config
        self.ml_detector = MLDetector()

    # ── Utilidades ─────────────────────────────────────────────────────────

    def _tendencia_lineal(self, valores: list) -> tuple[float, float]:
        """
        Regresión lineal simple.
        Retorna (pendiente, r2) donde pendiente es unidades/muestra.
        """
        n = len(valores)
        if n < 2:
            return 0.0, 0.0
        xs = list(range(n))
        xm = sum(xs) / n
        ym = sum(valores) / n
        num = sum((x - xm) * (y - ym) for x, y in zip(xs, valores))
        den = sum((x - xm) ** 2 for x in xs)
        if den == 0:
            return 0.0, 0.0
        slope = num / den
        # R²
        ss_res = sum((y - (ym + slope * (x - xm))) ** 2 for x, y in zip(xs, valores))
        ss_tot = sum((y - ym) ** 2 for y in valores)
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
        return slope, max(0.0, r2)

    def _tiempo_a_limite(self, valor_actual: float, limite: float,
                         pendiente: float, intervalo_s: float = 2.0) -> Optional[float]:
        """
        Estima minutos hasta cruzar el límite dado la pendiente actual.
        intervalo_s: segundos entre muestras del stream (default 2s).
        """
        if pendiente <= 0:
            return None
        muestras = (limite - valor_actual) / pendiente
        if muestras < 0:
            return None
        return round(muestras * intervalo_s / 60, 1)

    def _nivel_riesgo(self, riesgo_pct: float) -> str:
        if riesgo_pct >= 85:
            return "CRITICO"
        elif riesgo_pct >= 60:
            return "ALERTA"
        elif riesgo_pct >= 35:
            return "PRECAUCION"
        return "NORMAL"

    def _extraer_serie(self, historial: list, variable: str) -> list:
        return [d[variable] for d in historial if variable in d]

    # ── Modelos por subsistema ─────────────────────────────────────────────

    def _predecir_cojinete(self, historial: list, data: dict) -> PrediccionFalla:
        bp      = data.get("bearing_press_psi", 0)
        bp_max  = self.cfg.get("bearing_press_max", 1400)
        bp_nom  = self.cfg.get("bearing_press_nominal", 1050)

        serie = self._extraer_serie(historial, "bearing_press_psi")
        slope, r2 = self._tendencia_lineal(serie[-20:]) if len(serie) >= 4 else (0, 0)

        # Riesgo base: qué tan cerca está del límite
        riesgo_base = max(0, (bp - bp_nom) / (bp_max - bp_nom)) * 70

        # Riesgo por tendencia: si sube rápido, sumar hasta 30 puntos
        riesgo_tend = 0
        if slope > 0 and r2 > 0.5:
            riesgo_tend = min(30, slope / bp_max * 1000 * r2 * 100)

        riesgo = min(100, riesgo_base + riesgo_tend)

        tendencia = "ESTABLE"
        if slope > bp_max * 0.0005:
            tendencia = "CRECIENTE"
        elif slope < -bp_max * 0.0005:
            tendencia = "DECRECIENTE"

        tiempo = None
        if slope > 0 and r2 > 0.4:
            tiempo = self._tiempo_a_limite(bp, bp_max * 0.95, slope)

        nivel = self._nivel_riesgo(riesgo)

        if nivel == "CRITICO":
            mensaje = f"Presión cojinete crítica ({bp:.0f} psi). Riesgo de paro inminente."
            accion  = "Reducir feed rate inmediatamente y revisar sistema de lubricación."
        elif nivel == "ALERTA":
            t_str = f" (~{tiempo} min)" if tiempo else ""
            mensaje = f"Presión cojinete en alerta{t_str}. Tendencia {tendencia.lower()}."
            accion  = "Reducir carga preventivamente y verificar caudal de aceite."
        elif nivel == "PRECAUCION":
            mensaje = f"Presión cojinete elevada ({bp:.0f} psi). Monitorear."
            accion  = "Observar evolución. Preparar reducción de feed si continúa subiendo."
        else:
            mensaje = f"Presión cojinete normal ({bp:.0f} psi)."
            accion  = "Sin acción requerida."

        return PrediccionFalla(
            subsistema="Cojinete Trunnion",
            riesgo_pct=round(riesgo, 1),
            nivel=nivel,
            tiempo_est_min=tiempo,
            tendencia=tendencia,
            variable_clave="bearing_press_psi",
            valor_actual=round(bp, 1),
            valor_limite=round(bp_max * 0.95, 1),
            mensaje=mensaje,
            accion=accion,
        )

    def _predecir_temperatura(self, historial: list, data: dict) -> PrediccionFalla:
        """Evalúa la temperatura más alta entre trunnion, piñón, engrane y motor."""
        vars_temp = {
            "temp_trunnion_max": self.cfg.get("trunnion_temp_trip_c", 60),
            "temp_pinion_max":   self.cfg.get("pinion_temp_trip_c", 77),
            "temp_gear_max":     self.cfg.get("gear_temp_trip_c", 110),
            "temp_motor_max":    self.cfg.get("motor_temp_trip_c", 100),
        }

        peor_var    = None
        peor_riesgo = 0
        peor_val    = 0
        peor_lim    = 1

        for var, lim in vars_temp.items():
            val = data.get(var, 0)
            if val == 0:
                continue
            # Alarma empieza al 85% del trip
            alarm = lim * 0.85
            r = max(0, (val - alarm) / (lim - alarm)) * 100 if lim > alarm else 0
            if r > peor_riesgo:
                peor_riesgo = r
                peor_var    = var
                peor_val    = val
                peor_lim    = lim

        if peor_var is None:
            peor_var = "temp_trunnion_max"
            peor_val = data.get(peor_var, 0)
            peor_lim = 60

        serie  = self._extraer_serie(historial, peor_var)
        slope, r2 = self._tendencia_lineal(serie[-20:]) if len(serie) >= 4 else (0, 0)

        riesgo_tend = min(20, slope * 50 * r2) if slope > 0 else 0
        riesgo = min(100, peor_riesgo + riesgo_tend)

        tendencia = "ESTABLE"
        if slope > 0.05:
            tendencia = "CRECIENTE"
        elif slope < -0.05:
            tendencia = "DECRECIENTE"

        tiempo = None
        if slope > 0 and r2 > 0.4:
            tiempo = self._tiempo_a_limite(peor_val, peor_lim * 0.97, slope)

        nivel = self._nivel_riesgo(riesgo)
        nombre = peor_var.replace("temp_", "").replace("_max", "").replace("_", " ").title()

        if nivel in ("CRITICO", "ALERTA"):
            t_str = f" (~{tiempo} min)" if tiempo else ""
            mensaje = f"Temperatura {nombre} en {nivel.lower()}{t_str} ({peor_val:.1f}°C / límite {peor_lim}°C)."
            accion  = "Verificar lubricación y reducir carga del equipo."
        elif nivel == "PRECAUCION":
            mensaje = f"Temperatura {nombre} elevada ({peor_val:.1f}°C). Tendencia {tendencia.lower()}."
            accion  = "Monitorear frecuencia de lubricación y ventilación."
        else:
            mensaje = f"Temperaturas en rango normal."
            accion  = "Sin acción requerida."

        return PrediccionFalla(
            subsistema="Sistema Térmico",
            riesgo_pct=round(riesgo, 1),
            nivel=nivel,
            tiempo_est_min=tiempo,
            tendencia=tendencia,
            variable_clave=peor_var,
            valor_actual=round(peor_val, 1),
            valor_limite=round(peor_lim * 0.97, 1),
            mensaje=mensaje,
            accion=accion,
        )

    def _predecir_vibracion(self, historial: list, data: dict) -> PrediccionFalla:
        vib_vars = ["vib_pinion_max_mms", "vib_reducer_max_mms", "vib_motor_max_mms"]
        vib_trip  = self.cfg.get("vibration_trip_mms", 5.0)
        vib_alarm = self.cfg.get("vibration_alarm_mms", 2.54)

        vals  = {v: data.get(v, 0) for v in vib_vars}
        peor_var = max(vals, key=vals.get)
        peor_val = vals[peor_var]

        riesgo_base = max(0, (peor_val - vib_alarm) / (vib_trip - vib_alarm)) * 80 if peor_val > vib_alarm else 0

        serie = self._extraer_serie(historial, peor_var)
        slope, r2 = self._tendencia_lineal(serie[-15:]) if len(serie) >= 4 else (0, 0)
        riesgo_tend = min(20, slope * 200 * r2) if slope > 0 else 0
        riesgo = min(100, riesgo_base + riesgo_tend)

        tendencia = "ESTABLE"
        if slope > 0.005:
            tendencia = "CRECIENTE"
        elif slope < -0.005:
            tendencia = "DECRECIENTE"

        tiempo = None
        if slope > 0 and r2 > 0.4:
            tiempo = self._tiempo_a_limite(peor_val, vib_trip * 0.95, slope)

        nivel = self._nivel_riesgo(riesgo)
        nombre = peor_var.replace("vib_", "").replace("_max_mms", "").replace("_", " ").title()

        if nivel in ("CRITICO", "ALERTA"):
            t_str = f" (~{tiempo} min)" if tiempo else ""
            mensaje = f"Vibración {nombre} en {nivel.lower()}{t_str} ({peor_val:.2f} mm/s)."
            accion  = "Verificar balanceo, alineación y torque de pernos."
        elif nivel == "PRECAUCION":
            mensaje = f"Vibración {nombre} elevada ({peor_val:.2f} mm/s). Monitorear."
            accion  = "Programar inspección de cojinetes y lubricación."
        else:
            mensaje = f"Vibraciones en rango normal ({peor_val:.2f} mm/s)."
            accion  = "Sin acción requerida."

        return PrediccionFalla(
            subsistema="Vibraciones",
            riesgo_pct=round(riesgo, 1),
            nivel=nivel,
            tiempo_est_min=tiempo,
            tendencia=tendencia,
            variable_clave=peor_var,
            valor_actual=round(peor_val, 2),
            valor_limite=round(vib_trip * 0.95, 2),
            mensaje=mensaje,
            accion=accion,
        )

    def _predecir_potencia(self, historial: list, data: dict) -> PrediccionFalla:
        pw      = data.get("power_draw_kw", 0)
        pw_max  = self.cfg.get("power_nominal", 6048) * 1.14  # 6886 kW = max real
        serie  = self._extraer_serie(historial, "power_draw_kw")
        slope, r2 = self._tendencia_lineal(serie[-20:]) if len(serie) >= 4 else (0, 0)

        riesgo_base = max(0, (pw - pw_max * 0.85) / (pw_max * 0.15)) * 70
        riesgo_tend = min(30, slope / pw_max * 5000 * r2) if slope > 0 else 0
        riesgo = min(100, riesgo_base + riesgo_tend)

        tendencia = "ESTABLE"
        if slope > pw_max * 0.0003:
            tendencia = "CRECIENTE"
        elif slope < -pw_max * 0.0003:
            tendencia = "DECRECIENTE"

        tiempo = None
        if slope > 0 and r2 > 0.4:
            tiempo = self._tiempo_a_limite(pw, pw_max, slope)

        nivel = self._nivel_riesgo(riesgo)

        if nivel in ("CRITICO", "ALERTA"):
            mensaje = f"Consumo de potencia en {nivel.lower()} ({pw:.0f} kW / límite {pw_max:.0f} kW)."
            accion  = "Reducir feed rate y verificar nivel de carga del molino."
        elif nivel == "PRECAUCION":
            mensaje = f"Potencia elevada ({pw:.0f} kW). Tendencia {tendencia.lower()}."
            accion  = "Monitorear nivel de carga y eficiencia de molienda."
        else:
            mensaje = f"Consumo de potencia normal ({pw:.0f} kW)."
            accion  = "Sin acción requerida."

        return PrediccionFalla(
            subsistema="Sistema Eléctrico",
            riesgo_pct=round(riesgo, 1),
            nivel=nivel,
            tiempo_est_min=tiempo,
            tendencia=tendencia,
            variable_clave="power_draw_kw",
            valor_actual=round(pw, 1),
            valor_limite=round(pw_max, 1),
            mensaje=mensaje,
            accion=accion,
       )

    def _predecir_granulometria(self, historial: list, data: dict) -> PrediccionFalla:
        """Detecta riesgo de mala molienda basado en datos reales."""
        rpm      = data.get("mill_speed_pcs", 0)
        feed     = data.get("feed_rate_th", 0)
        rpm_nom  = self.cfg.get("mill_speed_nominal", 7.95)
        feed_nom = self.cfg.get("feed_rate_nominal", 1527)

        rpm_ratio  = (rpm_nom - rpm) / rpm_nom if rpm > 0 else 0
        feed_ratio = (feed - feed_nom) / feed_nom if feed > 0 else 0

        riesgo = 0
        if rpm_ratio > 0.05 and feed_ratio > 0.02:
            riesgo = min(100, (rpm_ratio + feed_ratio) * 300)
        elif rpm_ratio > 0.10:
            riesgo = min(100, rpm_ratio * 200)

        serie_rpm = self._extraer_serie(historial, "mill_speed_pcs")
        slope, r2 = self._tendencia_lineal(serie_rpm[-20:]) if len(serie_rpm) >= 4 else (0, 0)
        if slope < -0.01 and r2 > 0.4:
            riesgo = min(100, riesgo + 20)

        tendencia = "ESTABLE"
        if slope < -0.01:
            tendencia = "DECRECIENTE"
        elif slope > 0.01:
            tendencia = "CRECIENTE"

        nivel = self._nivel_riesgo(riesgo)

        if nivel in ("CRITICO", "ALERTA"):
            mensaje = f"RPM baja ({rpm:.2f}) con feed alto ({feed:.0f} t/h) — riesgo de sobrecarga."
            accion  = "Reducir feed o aumentar RPM para evitar anomalía de potencia."
        elif nivel == "PRECAUCION":
            mensaje = f"RPM ({rpm:.2f}) por debajo del nominal ({rpm_nom}). Monitorear."
            accion  = "Verificar setpoint de velocidad del molino."
        else:
            mensaje = f"Granulometría y velocidad en rango normal (RPM {rpm:.2f})."
            accion  = "Sin acción requerida."

        return PrediccionFalla(
            subsistema="Granulometría",
            riesgo_pct=round(riesgo, 1),
            nivel=nivel,
            tiempo_est_min=None,
            tendencia=tendencia,
            variable_clave="mill_speed_pcs",
            valor_actual=round(rpm, 2),
            valor_limite=round(rpm_nom * 0.90, 2),
            mensaje=mensaje,
            accion=accion,
        )
    # ── Método principal ───────────────────────────────────────────────────

    def predecir(self, historial: list, data: dict) -> dict:
        """
        Ejecuta todos los modelos predictivos y retorna un resumen consolidado.
        """
        predicciones = [
            self._predecir_cojinete(historial, data),
            self._predecir_temperatura(historial, data),
            self._predecir_vibracion(historial, data),
            self._predecir_potencia(historial, data),
            self._predecir_granulometria(historial, data),
        ]
        pesos = [0.30, 0.25, 0.15, 0.15, 0.15]
        riesgo_global = sum(p.riesgo_pct * w for p, w in zip(predicciones, pesos))

        nivel_global = self._nivel_riesgo(riesgo_global)

        # Próxima falla estimada: la más cercana con tiempo conocido
        tiempos = [(p.tiempo_est_min, p.subsistema)
                   for p in predicciones if p.tiempo_est_min is not None]
        proxima_falla = min(tiempos, key=lambda x: x[0]) if tiempos else None
        ml_result = self.ml_detector.detectar(data)

        return {
            "riesgo_global_pct": round(riesgo_global, 1),
            "nivel_global":      nivel_global,
            "ml_anomalia": {
            "nivel":  ml_result["nivel"],
            "score":  ml_result["score"],
            "riesgo": ml_result["riesgo"],
            },
            "proxima_falla_est": {
                "tiempo_min":  proxima_falla[0],
                "subsistema":  proxima_falla[1],
            } if proxima_falla else None,
            "subsistemas": [
                {
                    "subsistema":     p.subsistema,
                    "riesgo_pct":     p.riesgo_pct,
                    "nivel":          p.nivel,
                    "tendencia":      p.tendencia,
                    "tiempo_est_min": p.tiempo_est_min,
                    "variable_clave": p.variable_clave,
                    "valor_actual":   p.valor_actual,
                    "valor_limite":   p.valor_limite,
                    "mensaje":        p.mensaje,
                    "accion":         p.accion,
                }
                for p in predicciones
            ],
        }
