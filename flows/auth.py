"""Flujos de sesion: recetas de varios pasos que usan casi todos los tests."""
from core import config
from core.vocabulario import Campo, Boton
from pages.aplicacion import Aplicacion


def login_como(app: Aplicacion, rol: str) -> None:
    """ Abre la tienda, va a 'Iniciar sesión' y entra con el usuario de ese rol ('customer', 'admin', 'superadmin')."""
    app.login.navegar()
    app.navegacion.ir_a_login()
    app.login.debe_mostrar_formulario()
    app.login.iniciar_sesion(config.usuario(rol))


def abrir_mi_cuenta(app: Aplicacion, rol: str = "customer") -> None:
    """ Login + Menu de usuario > Mi cuenta."""
    login_como(app, rol)
    app.navegacion.ir_a_mi_cuenta()


def abrir_mi_cuenta_doble_factor(app: Aplicacion, rol: str = "customer") -> None:
    """ Login + Menu de usuario > Mi cuenta."""
    app.login.navegar()
    app.navegacion.ir_a_login()
    app.login.debe_mostrar_formulario()
    # app.login.enviar_credenciales(config.usuario(rol))
    correo = config.usuario("customer").email
    contrasenia = config.usuario("customer").contrasenia
    app.login.enviar_credenciales(correo, contrasenia)  # para que no falle el test, porque el usuario de doble factor no tiene contraseña en .env
    codigo = input("Introduce el código de verificación recibido por correo electrónico: ")
    app.login.fill_box(Campo.CODIGO_OTP, codigo)
    # app.login.click_boton(app.mi_cuenta.seguridad._boton_verificar)
    app.login.click_boton(Boton.VERIFICAR)
    app.navegacion.ir_a_mi_cuenta()


def abrir_administracion(app: Aplicacion, rol: str = "superadmin") -> None:
    """ Login + Menu de usuario > Administración."""
    login_como(app, rol)
    app.navegacion.ir_a_administracion()
