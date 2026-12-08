"""
Datos que un test pide a mano (un codigo recibido por correo, un OTP...) con input().

- Desde la terminal (python run.py), input() funciona como siempre: escribes en la consola.
- Desde el banco de pruebas, el motor carga este modulo como plugin de pytest (-p core.entrada) con BANCO_UI=1.
  Entonces input() avisa al banco con una linea especial, el banco te abre un dialogo, y lo que escribes
  llega al test por su entrada estandar. Los tests no cambian: siguen usando input().
"""
import builtins
import json
import os
import sys

MARCA = "@@BANCO-PREGUNTA@@"
_preguntas = 0


def pedir_dato(mensaje: object = "") -> str:
    global _preguntas
    _preguntas += 1
    print(f"{MARCA}{json.dumps({'id': _preguntas, 'mensaje': str(mensaje).strip()}, ensure_ascii=False)}", flush=True)
    linea = sys.stdin.readline()
    if not linea:        # el banco cerro la entrada: el usuario cancelo el dialogo
        raise EOFError("Cancelaste el dato en el banco de pruebas, así que el test no puede seguir.")
    return linea.rstrip("\r\n")


if os.environ.get("BANCO_UI") == "1":
    builtins.input = pedir_dato
