import json
import csv
from pathlib import Path
from datetime import datetime
from collections import deque


class Historian:
    """
    Guarda historial de datos del proceso en disco.
    Mantiene los últimos N registros en memoria y
    escribe a CSV para análisis posterior.
    """

    def __init__(self, data_path: str, max_memory: int = 500):
        self.path       = Path(data_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.memoria    = deque(maxlen=max_memory)
        self.csv_path   = self.path / f"historial_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self._headers   = None
        self._contador  = 0

    def registrar(self, data: dict):
        """Guarda un registro en memoria y en CSV."""
        self.memoria.append(data)
        self._contador += 1

        # Inicializar CSV con headers en primer registro
        if self._headers is None:
            self._headers = list(data.keys())
            with open(self.csv_path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=self._headers)
                writer.writeheader()

        # Escribir a CSV cada 5 registros para no saturar disco
        if self._contador % 5 == 0:
            with open(self.csv_path, 'a', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=self._headers)
                # Solo escribir campos conocidos
                row = {k: data.get(k, '') for k in self._headers}
                writer.writerow(row)

    def ultimos(self, n: int = 60) -> list:
        """Retorna los últimos N registros en memoria."""
        datos = list(self.memoria)
        return datos[-n:] if len(datos) >= n else datos

    def estadisticas(self) -> dict:
        """Calcula estadísticas básicas del historial en memoria."""
        if not self.memoria:
            return {}

        datos = list(self.memoria)
        variables = [
            "feed_rate_th", "bearing_press_psi", "power_draw_kw",
            "p80_product_um", "pulp_density_pct", "charge_level_pct"
        ]

        stats = {}
        for var in variables:
            vals = [d[var] for d in datos if var in d]
            if vals:
                stats[var] = {
                    "min":    round(min(vals), 2),
                    "max":    round(max(vals), 2),
                    "avg":    round(sum(vals) / len(vals), 2),
                    "ultimo": round(vals[-1], 2),
                    "n":      len(vals)
                }
        return stats

    def resumen_turno(self) -> dict:
        """Genera resumen del turno actual."""
        stats = self.estadisticas()
        datos = list(self.memoria)
        if not datos:
            return {}

        inicio = datos[0].get("timestamp", "")
        fin    = datos[-1].get("timestamp", "")

        return {
            "inicio":          inicio,
            "fin":             fin,
            "registros":       len(datos),
            "archivo_csv":     str(self.csv_path),
            "estadisticas":    stats,
        }