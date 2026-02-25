"""
core/ml_detector.py
Detector de anomalías basado en Machine Learning (Isolation Forest)
entrenado con datos reales del molino SAG.
"""
import joblib
import numpy as np
from pathlib import Path

MODEL_DIR = Path(__file__).parent.parent / "models"

class MLDetector:
    def __init__(self):
        self.model    = joblib.load(MODEL_DIR / "anomaly_model.pkl")
        self.scaler   = joblib.load(MODEL_DIR / "scaler.pkl")
        self.features = joblib.load(MODEL_DIR / "features.pkl")
        self.loaded   = True

    def _map_data(self, data: dict) -> list:
        """Mapea variables del simulador a las del modelo."""
        return [
            data.get("feed_rate_th", 0),
            data.get("water_flow_m3h", 0),
            data.get("mill_speed_pcs", 0),
            data.get("power_draw_kw", 0),
            data.get("pulp_density_pct", 0),
        ]

    def detectar(self, data: dict) -> dict:
        """
        Evalúa el estado actual y retorna score  anomalía.
        score > -0.1  → normal
        score < -0.1  → precaución
        score < -0.15 → anomalía
        """
        try:
            X = np.array([self._map_data(data)])
            X_scaled = self.scaler.transform(X)
            score = self.model.score_samples(X_scaled)[0]
            pred  = self.model.predict(X_scaled)[0]

            if pred == -1:
                nivel = "ANOMALIA"
                riesgo = min(100, abs(score) * 400)
            elif score < -0.1:
                nivel = "PRECAUCION"
                riesgo = min(60, abs(score) * 250)
            else:
                nivel = "NORMAL"
                riesgo = max(0, abs(score) * 100)

            return {
                "nivel":  nivel,
                "score":  round(float(score), 4),
                "riesgo": round(riesgo, 1),
                "loaded": True,
            }
        except Exception as e:
            return {"nivel": "ERROR", "score": 0, "riesgo": 0, "loaded": False, "error": str(e)}
