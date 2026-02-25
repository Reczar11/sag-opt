"""
core/historian_db.py
Historiador de datos con SQLite.
Guarda todas las variables del proceso con timestamp
y permite consultas por rango de fechas y variables.
"""
import sqlite3
import json
from pathlib import Path
from datetime import datetime
from collections import deque

DB_PATH = Path(__file__).parent.parent / "data" / "historian.db"

VARIABLES = [
    "feed_rate_th",
    "water_flow_m3h",
    "mill_speed_pcs",
    "bearing_press_psi",
    "power_draw_kw",
    "pulp_density_pct",
    "charge_level_pct",
    "p80_product_um",
    "energy_kwh_t",
    "temp_trunnion_max",
    "temp_pinion_max",
    "temp_gear_max",
    "temp_motor_max",
    "vib_pinion_max_mms",
    "vib_reducer_max_mms",
    "vib_motor_max_mms",
    "pebble_flow_th",
    "ore_hardness_bwi",
]

class HistorianDB:
    def __init__(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self.memoria = deque(maxlen=500)
        self._crear_tablas()

    def _crear_tablas(self):
        cur = self.conn.cursor()
        cols = ", ".join([f"{v} REAL" for v in VARIABLES])
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS proceso (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                state     INTEGER,
                {cols}
            )
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON proceso(timestamp)
        """)
        self.conn.commit()

    def registrar(self, data: dict):
        """Guarda un registro en SQLite y en memoria."""
        self.memoria.append(data)
        cur = self.conn.cursor()
        ts = data.get("timestamp", datetime.utcnow().isoformat())
        vals = [data.get(v) for v in VARIABLES]
        placeholders = ", ".join(["?" for _ in VARIABLES])
        col_names    = ", ".join(VARIABLES)
        cur.execute(
            f"INSERT INTO proceso (timestamp, state, {col_names}) VALUES (?, ?, {placeholders})",
            [ts, data.get("state")] + vals
        )
        self.conn.commit()

    def ultimos(self, n: int = 60) -> list:
        """Retorna los últimos N registros en memoria."""
        datos = list(self.memoria)
        return datos[-n:] if len(datos) >= n else datos

    def consultar(self, variable: str, desde: str, hasta: str) -> list:
        """
        Consulta datos de una variable en un rango de fechas.
        desde/hasta formato: 'YYYY-MM-DD HH:MM:SS'
        """
        if variable not in VARIABLES:
            return []
        cur = self.conn.cursor()
        cur.execute(f"""
            SELECT timestamp, {variable}
            FROM proceso
            WHERE timestamp BETWEEN ? AND ?
            ORDER BY timestamp ASC
        """, [desde, hasta])
        return [{"timestamp": r[0], "value": r[1]} for r in cur.fetchall()]

    def consultar_multiples(self, variables: list, desde: str, hasta: str) -> list:
        """Consulta mltiples variables en un rango de fechas."""
        vars_validas = [v for v in variables if v in VARIABLES]
        if not vars_validas:
            return []
        cols = ", ".join(vars_validas)
        cur = self.conn.cursor()
        desde_full = desde if 'T' in desde else desde + 'T00:00:00'
        hasta_full  = hasta if 'T' in hasta else hasta + 'T23:59:59'
        cur.execute(f"""
            SELECT timestamp, {cols}
            FROM proceso
            WHERE timestamp BETWEEN ? AND ?
            ORDER BY timestamp ASC
        """, [desde_full, hasta_full])
        rows = cur.fetchall()
        return [
            {"timestamp": r[0], **{v: r[i+1] for i, v in enumerate(vars_validas)}}
            for r in rows
        ]

    def resumen_turno(self, desde: str = None, hasta: str = None) -> dict:
        """Genera resumen estadístico del período."""
        cur = self.conn.cursor()
        if desde and hasta:
            where = f"WHERE timestamp BETWEEN '{desde}' AND '{hasta}'"
        else:
            where = ""
        stats = {}
        for v in VARIABLES:
            cur.execute(f"""
                SELECT MIN({v}), MAX({v}), AVG({v}), COUNT({v})
                FROM proceso {where}
            """)
            row = cur.fetchone()
            if row and row[3] > 0:
                stats[v] = {
                    "min":  round(row[0], 3) if row[0] else None,
                    "max":  round(row[1], 3) if row[1] else None,
                    "avg":  round(row[2], 3) if row[2] else None,
                    "n":    row[3],
                }
        return stats

    def variables_disponibles(self) -> list:
        """Retorna lista de variables disponibles."""
        return VARIABLES

    def rango_fechas(self) -> dict:
        """Retorna el rango de fechas disponible en la base de datos."""
        cur = self.conn.cursor()
        cur.execute("SELECT MIN(timestamp), MAX(timestamp), COUNT(*) FROM proceso")
        row = cur.fetchone()
        return {
            "desde":    row[0],
            "hasta":    row[1],
            "registros": row[2],
        }
