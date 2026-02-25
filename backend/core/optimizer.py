from dataclasses import dataclass
from typing import Optional


@dataclass
class Recomendacion:
    variable:    str
    valor_actual: float
    valor_nuevo:  float
    cambio_pct:   float
    prioridad:    int      # 1=crítico 2=importante 3=optimización
    razon:        str
    accion:       str


class SAGOptimizer:
    """
    Optimizador de setpoints para molino SAG.
    Genera recomendaciones basadas en estado actual
    y filosofía de control definida.
    """

    def __init__(self, config: dict):
        self.cfg = config
        self.historial = []   # últimas N lecturas
        self.MAX_HIST  = 10

    def actualizar(self, data: dict):
        """Agrega lectura al historial."""
        self.historial.append(data)
        if len(self.historial) > self.MAX_HIST:
            self.historial.pop(0)

    def _tendencia(self, variable: str) -> float:
        """
        Calcula si una variable está subiendo o bajando.
        Retorna: +1 subiendo, -1 bajando, 0 estable.
        """
        if len(self.historial) < 3:
            return 0
        vals = [d[variable] for d in self.historial[-5:] if variable in d]
        if len(vals) < 2:
            return 0
        delta = vals[-1] - vals[0]
        umbral = vals[0] * 0.01
        if delta > umbral:
            return 1
        elif delta < -umbral:
            return -1
        return 0

    def recomendar(self, data: dict) -> list:
        """
        Evalúa el estado actual y genera recomendaciones
        ordenadas por prioridad.
        """
        self.actualizar(data)
        recomendaciones = []

        bp     = data["bearing_press_psi"]
        bp_max = self.cfg["bearing_press_max"]
        bp_nom = self.cfg["bearing_press_nominal"]
        feed   = data["feed_rate_th"]
        agua   = data["water_flow_m3h"]
        p80    = data["p80_product_um"]
        dens   = data["pulp_density_pct"]
        carga  = data["charge_level_pct"]
        tend_bp = self._tendencia("bearing_press_psi")

        # ── P1: Protección — Sobrecarga crítica ──────────────────────────
        if bp > bp_max * 0.95:
            nuevo_feed = max(self.cfg["feed_rate_min"], feed * 0.80)
            recomendaciones.append(Recomendacion(
                variable="feed_rate",
                valor_actual=feed,
                valor_nuevo=round(nuevo_feed, 0),
                cambio_pct=round((nuevo_feed - feed) / feed * 100, 1),
                prioridad=1,
                razon=f"Presión cojinete CRÍTICA ({bp:.0f} psi = {bp/bp_max*100:.0f}% del límite)",
                accion="Reducir feed rate inmediatamente — riesgo de paro por sobrecarga"
            ))
            nuevo_agua = min(self.cfg["water_flow_max"], agua * 1.15)
            recomendaciones.append(Recomendacion(
                variable="water_flow",
                valor_actual=agua,
                valor_nuevo=round(nuevo_agua, 0),
                cambio_pct=round((nuevo_agua - agua) / agua * 100, 1),
                prioridad=1,
                razon="Aumentar dilución para reducir carga del molino",
                accion="Aumentar agua al molino"
            ))

        # ── P2: Prevención — Borde de sobrecarga ─────────────────────────
        elif bp > bp_max * 0.85:
            if tend_bp >= 0:   # presión subiendo o estable — actuar
                nuevo_feed = max(self.cfg["feed_rate_min"], feed * 0.93)
                recomendaciones.append(Recomendacion(
                    variable="feed_rate",
                    valor_actual=feed,
                    valor_nuevo=round(nuevo_feed, 0),
                    cambio_pct=round((nuevo_feed - feed) / feed * 100, 1),
                    prioridad=2,
                    razon=f"Presión cojinete en zona de precaución ({bp:.0f} psi) con tendencia {'creciente' if tend_bp > 0 else 'estable'}",
                    accion="Reducir feed rate preventivamente"
                ))

        # ── P3: Calidad — P80 fuera de especificación ────────────────────
        p80_target = self.cfg["p80_target"]
        p80_tol    = self.cfg.get("alarm_p80_tolerance", 20)

        if p80 > p80_target + p80_tol:
            nuevo_feed = max(self.cfg["feed_rate_min"], feed * 0.96)
            recomendaciones.append(Recomendacion(
                variable="feed_rate",
                valor_actual=feed,
                valor_nuevo=round(nuevo_feed, 0),
                cambio_pct=round((nuevo_feed - feed) / feed * 100, 1),
                prioridad=2,
                razon=f"P80 producto ({p80:.0f} µm) supera objetivo ({p80_target} ± {p80_tol} µm)",
                accion="Reducir feed para mejorar molienda"
            ))

        # ── P4: Densidad de pulpa ─────────────────────────────────────────
        dens_max = self.cfg.get("alarm_density_max", 79)
        dens_min = self.cfg.get("alarm_density_min", 68)

        if dens > dens_max:
            nuevo_agua = min(self.cfg["water_flow_max"], agua * 1.10)
            recomendaciones.append(Recomendacion(
                variable="water_flow",
                valor_actual=agua,
                valor_nuevo=round(nuevo_agua, 0),
                cambio_pct=round((nuevo_agua - agua) / agua * 100, 1),
                prioridad=2,
                razon=f"Densidad pulpa ({dens:.1f}%) muy alta — riesgo de atasco",
                accion="Aumentar agua para diluir pulpa"
            ))
        elif dens < dens_min:
            nuevo_agua = max(self.cfg["water_flow_min"], agua * 0.92)
            recomendaciones.append(Recomendacion(
                variable="water_flow",
                valor_actual=agua,
                valor_nuevo=round(nuevo_agua, 0),
                cambio_pct=round((nuevo_agua - agua) / agua * 100, 1),
                prioridad=2,
                razon=f"Densidad pulpa ({dens:.1f}%) muy baja — pérdida de eficiencia",
                accion="Reducir agua al molino"
            ))

        # ── P5: Optimización — Aumentar throughput si todo OK ─────────────
        if not recomendaciones and carga < 28 and bp < bp_max * 0.78:
            nuevo_feed = min(self.cfg["feed_rate_max"], feed * 1.04)
            recomendaciones.append(Recomendacion(
                variable="feed_rate",
                valor_actual=feed,
                valor_nuevo=round(nuevo_feed, 0),
                cambio_pct=round((nuevo_feed - feed) / feed * 100, 1),
                prioridad=3,
                razon=f"Molino operando con capacidad disponible (carga {carga:.1f}%, presión {bp:.0f} psi)",
                accion="Oportunidad de aumentar throughput"
            ))

        # Ordenar por prioridad
        recomendaciones.sort(key=lambda r: r.prioridad)
        return recomendaciones


def formato_recomendacion(r: Recomendacion) -> dict:
    """Convierte recomendacion a dict para la API."""
    iconos = {1: "🔴", 2: "🟡", 3: "🟢"}
    return {
        "prioridad":     r.prioridad,
        "icono":         iconos.get(r.prioridad, "⚪"),
        "variable":      r.variable,
        "valor_actual":  r.valor_actual,
        "valor_nuevo":   r.valor_nuevo,
        "cambio_pct":    r.cambio_pct,
        "razon":         r.razon,
        "accion":        r.accion,
    }