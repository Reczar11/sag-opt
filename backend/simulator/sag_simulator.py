import time
import math
import random
from datetime import datetime


class SAGSimulator:
    """
    Simulador de molino SAG genérico.
    Parámetros configurables para cualquier molino real.
    """

    def __init__(self, config: dict):
        self.cfg = config
        self.feed_rate     = config["feed_rate_nominal"]
        self.water_flow    = config["water_flow_nominal"]
        self.mill_speed    = config["mill_speed_nominal"]
        self.charge_level  = 0.30
        self.bearing_press = config["bearing_press_nominal"]
        self.power_draw    = config["power_nominal"] * 0.82
        self.pulp_density  = 74.0
        self.p80_product   = config["p80_target"]
        self.pebble_flow   = 0.0
        self.temp_trunnion = 42.0
        self.temp_pinion   = 55.0
        self.temp_gear     = 85.0
        self.temp_motor    = 72.0
        self.vib_pinion    = 1.2
        self.vib_reducer   = 0.9
        self.vib_motor     = 1.0
        self.ore_hardness  = config["ore_hardness_nominal"]
        self.state         = 1
        self._t            = 0

    def _noise(self, value, pct=0.01):
        return value * (1 + random.gauss(0, pct))

    def _update_state(self):
        lim = self.cfg["bearing_press_max"]
        ratio = self.bearing_press / lim
        if ratio < 0.80:
            self.state = 1
        elif ratio < 0.90:
            self.state = 2
        elif ratio < 1.00:
            self.state = 3
        else:
            self.state = 4

    def step(self, dt: float = 1.0) -> dict:
        self._t += dt

        # Perturbacion de dureza cada ~20 min
        hardness_wave = 1.0 + 0.15 * math.sin(self._t / 1200)
        effective_hardness = self.ore_hardness * hardness_wave

        # Dinamica de carga
        grind_efficiency = self.mill_speed / self.cfg["mill_speed_nominal"]
        charge_in  = (self.feed_rate / 3600) * dt * 0.001
        charge_out = charge_in * grind_efficiency / (effective_hardness / self.ore_hardness)
        self.charge_level = max(0.10, min(0.55,
            self.charge_level + charge_in - charge_out + random.gauss(0, 0.0003)))

        # Presion de cojinete
        self.bearing_press = self._noise(
            self.cfg["bearing_press_nominal"] +
            (self.charge_level - 0.30) * self.cfg["bearing_press_nominal"] * 2.5
        )

        # Potencia
        optimal_charge = 0.31
        efficiency_curve = 1.0 - 2.5 * (self.charge_level - optimal_charge) ** 2
        self.power_draw = self._noise(
            self.cfg["power_nominal"] * efficiency_curve * grind_efficiency, pct=0.008
        )

        # Densidad de pulpa
        water_ratio = self.water_flow / self.cfg["water_flow_nominal"]
        self.pulp_density = max(60.0, min(85.0,
            self._noise(74.0 / water_ratio, pct=0.005)))

        # P80 producto
        self.p80_product = self._noise(
            self.cfg["p80_target"]
            * (effective_hardness / self.ore_hardness)
            * (self.cfg["feed_rate_nominal"] / max(self.feed_rate, 1))
            * grind_efficiency, pct=0.02
        )

        # Pebbles
        self.pebble_flow = max(0.0, self._noise(
            self.feed_rate * 0.08 * (effective_hardness / self.ore_hardness), pct=0.05
        ))

        self._update_state()
         # Temperaturas — suben con carga y potencia
        carga_factor = self.charge_level / 0.30
        power_factor = self.power_draw / self.cfg["power_nominal"]
        self.temp_trunnion = self._noise(42.0 * carga_factor, 0.01)
        self.temp_pinion   = self._noise(55.0 * power_factor, 0.01)
        self.temp_gear     = self._noise(85.0 * power_factor * carga_factor, 0.01)
        self.temp_motor    = self._noise(72.0 * power_factor, 0.01)

        # Vibraciones — suben con velocidad y carga
        vib_factor = (self.mill_speed / self.cfg["mill_speed_nominal"]) * carga_factor
        self.vib_pinion   = self._noise(1.2 * vib_factor, 0.05)
        self.vib_reducer  = self._noise(0.9 * vib_factor, 0.05)
        self.vib_motor    = self._noise(1.0 * vib_factor, 0.05)
        return {
            "temp_trunnion_max":   round(self.temp_trunnion, 1),
            "temp_pinion_max":     round(self.temp_pinion, 1),
            "temp_gear_max":       round(self.temp_gear, 1),
            "temp_motor_max":      round(self.temp_motor, 1),
            "vib_pinion_max_mms":  round(self.vib_pinion, 3),
            "vib_reducer_max_mms": round(self.vib_reducer, 3),
            "vib_motor_max_mms":   round(self.vib_motor, 3),
            "timestamp":         datetime.utcnow().isoformat(),
            "state":             self.state,
            "feed_rate_th":      round(self._noise(self.feed_rate, 0.005), 1),
            "water_flow_m3h":    round(self._noise(self.water_flow, 0.008), 1),
            "mill_speed_pcs":    round(self._noise(self.mill_speed, 0.002), 2),
            "charge_level_pct":  round(self.charge_level * 100, 2),
            "bearing_press_psi": round(self.bearing_press, 1),
            "power_draw_kw":     round(self.power_draw, 1),
            "pulp_density_pct":  round(self.pulp_density, 2),
            "p80_product_um":    round(self.p80_product, 1),
            "pebble_flow_th":    round(self.pebble_flow, 2),
            "ore_hardness_bwi":  round(effective_hardness, 2),
            "energy_kwh_t":      round(self.power_draw / max(self.feed_rate, 1), 3),
        }

    def set_setpoint(self, variable: str, value: float):
        limits = {
            "feed_rate":  (self.cfg["feed_rate_min"],  self.cfg["feed_rate_max"]),
            "water_flow": (self.cfg["water_flow_min"], self.cfg["water_flow_max"]),
            "mill_speed": (self.cfg["mill_speed_min"], self.cfg["mill_speed_max"]),
        }
        if variable in limits:
            lo, hi = limits[variable]
            setattr(self, variable, max(lo, min(hi, value)))


# ── Configuracion de ejemplo ───────────────────────────────────────────────
DEFAULT_CONFIG = {
    "feed_rate_nominal":     1800,
    "feed_rate_min":         800,
    "feed_rate_max":         2400,
    "water_flow_nominal":    350,
    "water_flow_min":        200,
    "water_flow_max":        500,
    "mill_speed_nominal":    75.5,
    "mill_speed_min":        71.0,
    "mill_speed_max":        79.0,
    "power_nominal":         16000,
    "bearing_press_nominal": 1050,
    "bearing_press_max":     1400,
    "p80_target":            250,
    "ore_hardness_nominal":  14.5,
}


if __name__ == "__main__":
    sim = SAGSimulator(DEFAULT_CONFIG)
    estados = {1: "NORMAL", 2: "BORDE", 3: "SOBRECARGA", 4: "PARADO"}

    print("=" * 65)
    print("  SAG-OPT  |  Simulador de Molino SAG")
    print("=" * 65)

    for i in range(30):
        data = sim.step(dt=30)
        estado = estados[data["state"]]
        print(
            f"[{i*30:>4}s] {estado:<11} | "
            f"Feed: {data['feed_rate_th']:>7} t/h | "
            f"Presion: {data['bearing_press_psi']:>7} psi | "
            f"Potencia: {data['power_draw_kw']:>8} kW | "
            f"P80: {data['p80_product_um']:>6} um"
        )
        time.sleep(0.3)

    print("=" * 65)
    print("Simulacion completada.")