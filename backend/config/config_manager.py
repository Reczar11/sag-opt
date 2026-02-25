import json
from pathlib import Path

DEFAULT_CONFIG = {
    
    "_equipo":           "SAG Mill 34ft x 16.75ft - Norilsk Nickel - Proyecto C.7486",
    "_documento":        "Metso Outotec 900111520-NCD Rev 03",
    "mill_name":         "Molino SAG 01",
    "feed_rate_nominal":     1527,
    "feed_rate_min":         1311,
    "feed_rate_max":         1664,
    "water_flow_nominal":    541,
    "water_flow_min":        459,
    "water_flow_max":        620,
    "mill_speed_nominal":    7.95,
    "mill_speed_min":        6.95,
    "mill_speed_max":        8.61,
    "power_nominal":         6048,
    "bearing_press_nominal": 767,
    "bearing_press_max":     950,
    "p80_target":            250,
    "ore_hardness_nominal":  14.5,
    "alarm_bearing_warning": 0.85,
    "alarm_bearing_critical":0.95,
    "alarm_p80_tolerance":   20,
    "alarm_density_min":     65.0,
    "alarm_density_max":     78.0,
}
CONFIG_PATH = Path(__file__).parent / "default_config.json"


def load_config() -> dict:
    """
    Carga la configuración del cliente.
    Si no existe el archivo, crea uno con valores por defecto.
    """
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        print(f"[CONFIG] Archivo creado con valores por defecto: {CONFIG_PATH}")
        return DEFAULT_CONFIG.copy()

    with open(CONFIG_PATH) as f:
        config = json.load(f)

    # Agrega claves nuevas que no existan en config antigua
    updated = False
    for key, value in DEFAULT_CONFIG.items():
        if key not in config:
            config[key] = value
            updated = True

    if updated:
        save_config(config)
        print("[CONFIG] Configuración actualizada con nuevas claves.")

    return config


def save_config(config: dict):
    """Guarda la configuración en disco."""
    with open(CONFIG_PATH, 'w') as f:
        json.dump(config, f, indent=2)


def validate_config(config: dict) -> list:
    """
    Valida que los rangos de configuración sean coherentes.
    Retorna lista de errores — vacía si todo está OK.
    """
    errors = []

    if config["feed_rate_min"] >= config["feed_rate_max"]:
        errors.append("feed_rate_min debe ser menor que feed_rate_max")

    if config["water_flow_min"] >= config["water_flow_max"]:
        errors.append("water_flow_min debe ser menor que water_flow_max")

    if config["mill_speed_min"] >= config["mill_speed_max"]:
        errors.append("mill_speed_min debe ser menor que mill_speed_max")

    if not (config["feed_rate_min"] <= config["feed_rate_nominal"] <= config["feed_rate_max"]):
        errors.append("feed_rate_nominal debe estar entre min y max")

    if config["bearing_press_nominal"] >= config["bearing_press_max"]:
        errors.append("bearing_press_nominal debe ser menor que bearing_press_max")

    if config["p80_target"] <= 0:
        errors.append("p80_target debe ser mayor que 0")

    if not (0 < config["alarm_bearing_warning"] < config["alarm_bearing_critical"] <= 1.0):
        errors.append("Niveles de alarma de cojinete inválidos")

    return errors


def get_alarm_limits(config: dict) -> dict:
    """
    Calcula los límites de alarma absolutos en unidades reales
    a partir de los porcentajes de configuración.
    """
    return {
        "bearing_warning":  config["bearing_press_max"] * config["alarm_bearing_warning"],
        "bearing_critical": config["bearing_press_max"] * config["alarm_bearing_critical"],
        "p80_high":         config["p80_target"] + config["alarm_p80_tolerance"],
        "p80_low":          config["p80_target"] - config["alarm_p80_tolerance"],
        "density_min":      config["alarm_density_min"],
        "density_max":      config["alarm_density_max"],
    }


if __name__ == "__main__":
    config = load_config()
    errors = validate_config(config)

    print("\n=== Configuración activa ===")
    for k, v in config.items():
        print(f"  {k:<30} {v}")

    print("\n=== Límites de alarma ===")
    limits = get_alarm_limits(config)
    for k, v in limits.items():
        print(f"  {k:<30} {v}")

    if errors:
        print("\n⚠️  ERRORES DE CONFIGURACIÓN:")
        for e in errors:
            print(f"  - {e}")
    else:
        print("\n✅ Configuración válida")