"""
Calculador de variables derivadas.
Cuando el PLC no manda una variable directamente,
este módulo la calcula desde las variables disponibles.
"""

class Calculador:

    def __init__(self, config: dict):
        self.cfg = config

    def procesar(self, data: dict) -> dict:
        """
        Recibe datos crudos del PLC/simulador y agrega
        variables calculadas si no vienen del PLC.
        """
        d = data.copy()

        # ── Máximos de temperatura (si vienen puntos individuales) ────
        d = self._calcular_max_trunnion(d)
        d = self._calcular_max_pinion(d)
        d = self._calcular_max_gear(d)
        d = self._calcular_max_motor(d)
        d = self._calcular_max_vibracion(d)

        # ── Variables de proceso derivadas ────────────────────────────
        d = self._calcular_energia_especifica(d)
        d = self._calcular_estado(d)
        d = self._calcular_bearing_press_kpa(d)

        return d

    def _calcular_max_trunnion(self, d: dict) -> dict:
        """Calcula temp máxima trunnion desde puntos individuales."""
        if "temp_trunnion_max" in d and d["temp_trunnion_max"] is not None:
            return d
        puntos = [
            d.get("temp_trunnion_feed_inboard"),
            d.get("temp_trunnion_feed_center"),
            d.get("temp_trunnion_feed_outboard"),
            d.get("temp_trunnion_feed_thrust"),
            d.get("temp_trunnion_disch_inboard"),
            d.get("temp_trunnion_disch_center"),
            d.get("temp_trunnion_disch_outboard"),
        ]
        validos = [p for p in puntos if p is not None]
        if validos:
            d["temp_trunnion_max"] = round(max(validos), 1)
        return d

    def _calcular_max_pinion(self, d: dict) -> dict:
        if "temp_pinion_max" in d and d["temp_pinion_max"] is not None:
            return d
        puntos = [
            d.get("temp_pinion_l_drive"),
            d.get("temp_pinion_l_nondrive"),
            d.get("temp_pinion_r_drive"),
            d.get("temp_pinion_r_nondrive"),
        ]
        validos = [p for p in puntos if p is not None]
        if validos:
            d["temp_pinion_max"] = round(max(validos), 1)
        return d

    def _calcular_max_gear(self, d: dict) -> dict:
        if "temp_gear_max" in d and d["temp_gear_max"] is not None:
            return d
        puntos = [
            d.get("temp_gear_l_inboard"),
            d.get("temp_gear_l_center"),
            d.get("temp_gear_l_outboard"),
            d.get("temp_gear_r_inboard"),
            d.get("temp_gear_r_center"),
            d.get("temp_gear_r_outboard"),
        ]
        validos = [p for p in puntos if p is not None]
        if validos:
            d["temp_gear_max"] = round(max(validos), 1)
        return d

    def _calcular_max_motor(self, d: dict) -> dict:
        if "temp_motor_max" in d and d["temp_motor_max"] is not None:
            return d
        puntos = [
            d.get("temp_motor_l_drive"),
            d.get("temp_motor_l_nondrive"),
            d.get("temp_motor_r_drive"),
            d.get("temp_motor_r_nondrive"),
        ]
        validos = [p for p in puntos if p is not None]
        if validos:
            d["temp_motor_max"] = round(max(validos), 1)
        return d

    def _calcular_max_vibracion(self, d: dict) -> dict:
        """Si no vienen los máximos, los estima desde los disponibles."""
        for clave in ["vib_pinion_max_mms", "vib_reducer_max_mms", "vib_motor_max_mms"]:
            if d.get(clave) is None:
                d[clave] = 0.0
        return d

    def _calcular_energia_especifica(self, d: dict) -> dict:
        """kWh/t = Potencia / Feed rate."""
        if "specific_energy_kwht" not in d or d.get("specific_energy_kwht") is None:
            power = d.get("power_draw_kw", 0)
            feed  = d.get("feed_rate_th", 0)
            if feed and feed > 0:
                d["specific_energy_kwht"] = round(power / feed, 3)
            else:
                d["specific_energy_kwht"] = 0.0
        return d

    def _calcular_estado(self, d: dict) -> dict:
        """Calcula estado operacional 1-4 desde variables de proceso."""
        if "state" in d and d["state"] is not None:
            return d
        bp  = d.get("bearing_press_kpa", 0)
        cfg = self.cfg
        bp_max = cfg.get("bearing_press_max_kpa", 5000)
        if bp < cfg.get("oil_press_trunnion_trip_kpa", 2758):
            d["state"] = 4  # PARO
        elif bp > bp_max * 0.92:
            d["state"] = 3  # SOBRECARGA
        elif bp > bp_max * 0.80:
            d["state"] = 2  # BORDE
        else:
            d["state"] = 1  # NORMAL
        return d

    def _calcular_bearing_press_kpa(self, d: dict) -> dict:
        """Convierte PSI a kPa si solo viene PSI."""
        if d.get("bearing_press_kpa") is None and d.get("bearing_press_psi") is not None:
            d["bearing_press_kpa"] = round(d["bearing_press_psi"] * 6.89476, 1)
        if d.get("bearing_press_psi") is None and d.get("bearing_press_kpa") is not None:
            d["bearing_press_psi"] = round(d["bearing_press_kpa"] * 0.14504, 1)
        return d