"""
Módulo de conexión al PLC/DCS de planta.
Soporta OPC-UA y Modbus TCP.
Cuando no hay conexión real, cae back al simulador.
"""
import time
import json
from pathlib import Path


class PLCConnector:
    """
    Conector genérico al PLC/DCS.
    En modo simulación usa el SAGSimulator.
    En modo real lee tags del DCS via OPC-UA o Modbus.
    """

    def __init__(self, config: dict, simulator=None):
        self.cfg        = config
        self.simulator  = simulator
        self.modo       = config.get("plc_modo", "simulacion")
        self.connected  = False
        self.last_error = None

        # Mapa de tags — se llena desde config del cliente
        self.tag_map = config.get("plc_tag_map", {})

    def conectar(self) -> bool:
        """Intenta conectar al PLC/DCS."""
        if self.modo == "simulacion":
            self.connected = True
            return True

        if self.modo == "opcua":
            return self._conectar_opcua()

        if self.modo == "modbus":
            return self._conectar_modbus()

        return False

    

    def _conectar_modbus(self) -> bool:
        """Conecta via Modbus TCP."""
        try:
            from pymodbus.client import ModbusTcpClient
            host = self.cfg.get("plc_host", "192.168.1.100")
            port = self.cfg.get("plc_port", 502)
            self.client = ModbusTcpClient(host, port=port)
            self.connected = self.client.connect()
            if self.connected:
                print(f"✅ Modbus conectado a {host}:{port}")
            return self.connected
        except ImportError:
            self.last_error = "pymodbus no instalado — ejecutar: pip install pymodbus"
            print(f" {self.last_error}")
            return False
        except Exception as e:
            self.last_error = str(e)
            print(f" Modbus error: {e}")
            return False

    def leer(self) -> dict:
        """
        Lee datos del PLC o simulador.
        Retorna siempre el mismo formato independiente de la fuente.
        """
        if self.modo == "simulacion" or not self.connected:
            return self.simulator.step(dt=2)

        try:
            if self.modo == "opcua":
                return self._leer_opcua()
            if self.modo == "modbus":
                return self._leer_modbus()
        except Exception as e:
            self.last_error = str(e)
            print(f" Error leyendo PLC: {e} — usando simulador")
            return self.simulator.step(dt=2)

        return self.simulator.step(dt=2)

    def _conectar_opcua(self) -> bool:
        """Conecta via OPC-UA usando asyncua.sync."""
        try:
            from asyncua.sync import Client
            url = self.cfg.get("plc_url", "opc.tcp://localhost:4840")
            self.client = Client(url=url)
            user = self.cfg.get("plc_user")
            password = self.cfg.get("plc_password")
            if user and password:
                self.client.set_user(user)
                self.client.set_password(password)
            self.client.connect()
            self.connected = True
            print(f" OPC-UA conectado a {url}")
            return True
        except Exception as e:
            self.last_error = str(e)
            print(f" OPC-UA error: {e}")
            self.connected = False
            return False

    def _leer_opcua(self) -> dict:
        """Lee tags OPC-UA usando asyncua.sync."""
        try:
            data = {}
            for variable, node_id in self.tag_map.items():
                try:
                    node = self.client.get_node(node_id)
                    value = node.read_value()
                    if isinstance(value, bool):
                        data[variable] = 1.0 if value else 0.0
                    elif isinstance(value, (int, float)):
                        data[variable] = round(float(value), 3)
                    else:
                        data[variable] = round(float(str(value)), 3)
                    print(f"OK {variable}: {data[variable]}")
                except ValueError:
                    print(f"WARN {variable}: valor no numerico")
                    data[variable] = None
                except Exception as e:
                    print(f"WARN No se pudo leer {variable} ({node_id}): {e}")
                    data[variable] = None
            sim_data = self.simulator.step(dt=2)
            for key, val in sim_data.items():
                if key not in data or data[key] is None:
                    data[key] = val
            data["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S") + "Z"
            data["fuente"] = "opcua"
            return data
        except Exception as e:
            print(f"Error leyendo OPC-UA: {e}")
            self.connected = False
            print("Intentando reconectar...")
            try:
                self.client.disconnect()
            except:
                pass
            try:
                self.client.connect()
                self.connected = True
                print("Reconectado exitosamente")
            except Exception as e2:
                print(f"Reconexion fallida: {e2}")
            return self.simulator.step(dt=2)
    def _leer_modbus(self) -> dict:
        """
        Lee registros Modbus y los mapea al formato del sistema.
        El tag_map viene del config del cliente:
        {
          "feed_rate_th":      {"registro": 100, "escala": 0.1},
          "bearing_press_kpa": {"registro": 101, "escala": 1.0},
          ...
        }
        """
        data = {}
        for variable, cfg_tag in self.tag_map.items():
            try:
                reg    = cfg_tag.get("registro", 0)
                escala = cfg_tag.get("escala", 1.0)
                offset = cfg_tag.get("offset", 0.0)
                result = self.client.read_holding_registers(reg, 1)
                if not result.isError():
                    data[variable] = round(result.registers[0] * escala + offset, 3)
                else:
                    data[variable] = None
            except Exception as e:
                print(f" No se pudo leer {variable}: {e}")
                data[variable] = None

        data["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%S") + "Z"
        data["fuente"]    = "modbus"
        return data

    def estado(self) -> dict:
        """Retorna estado de la conexión."""
        return {
            "modo":       self.modo,
            "conectado":  self.connected,
            "ultimo_error": self.last_error,
            "tags_configurados": len(self.tag_map)
        }

    def desconectar(self):
        """Cierra la conexión al PLC."""
        try:
            if hasattr(self, 'client') and self.connected:
                self.client.disconnect()
                self.connected = False
                print(" PLC desconectado")
        except Exception as e:
            print(f"  Error desconectando: {e}")