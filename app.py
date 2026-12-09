#!/usr/bin/env python3

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_mysqldb import MySQL
import os
from werkzeug.security import check_password_hash, generate_password_hash
import re

load_dotenv()

app = Flask(__name__)

app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = os.getenv("MYSQL_USER")
app.config["MYSQL_PASSWORD"] = os.getenv("MYSQL_PASSWORD")
app.config["MYSQL_DB"] = os.getenv("MYSQL_DB")


app.secret_key = os.getenv("secret_key")


mysql = MySQL(app)


#Rutas Base
@app.route("/")
def index():
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST": # iniciar sesión
        correo = request.form.get("correo", "")
        contraseña = request.form.get("contraseña") or request.form.get("contrasena") or ""
        cursor = mysql.connection.cursor()
        sql = "select u.id, concat(u.nombre, ' ', u.apellido_p, ' ', u.apellido_m) as nombre_completo, u.password_hash, u.id_rol, r.nombre as nombre_rol from usuarios as u inner join roles as r on u.id_rol = r.id_rol where correo = %s"
        cursor.execute(sql, (correo,))
        usuario = cursor.fetchone()
        cursor.close()
        if usuario and contraseña and check_password_hash(usuario[2], contraseña): # si el usuario está registrado
            session["id_usuario"] = usuario[0]
            session["nombre"] = usuario[1]
            session["rol"] = usuario[4]
            match session["rol"]:
                case "administrador":
                    return redirect(url_for("homeAdmin"))
                case "usuario":
                    return redirect(url_for("homeUsuario"))
                case "medico":
                    return redirect(url_for("homeMedico"))
                case _: # si no existe el rol, no hacer nada, se volverá a cargar el login
                    flash("Este usuario no tiene rol asignado.")
        else:
            flash("Correo o contraseña incorrectos.")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nombre = request.form.get("nombre")
        apellido_p = request.form.get("apellido_p")
        apellido_m = request.form.get("apellido_m")
        fecha_nacimiento = request.form.get("fecha_nacimiento")
        correo = request.form.get("correo")
        telefono = request.form.get("telefono")
        contraseña1 = request.form.get("contraseña1")
        contraseña2 = request.form.get("contraseña2")

        # Regular expressions para validar esos campos
        regexSoloLetras = r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]+$"
        regexSoloNumeros = r"^\d+$"
        regexContraseña = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[\W_]).{8,}$"

        # Validar los campos
        # Validar que el nombre y apellidos solo tenga letras
        if not re.search(regexSoloLetras, nombre):
            flash("El nombre solo debe tener letras.")
            return redirect(url_for("register"))
        if not re.search(regexSoloLetras, apellido_p):
            flash("El apellido paterno solo debe tener letras.")
            return redirect(url_for("register"))
        if not re.search(regexSoloLetras, apellido_m):
            flash("El apelido materno solo debe tener letras.")
            return redirect(url_for("register"))

        # Validar el teléfono
        if len(telefono) == 10:
            if not re.search(regexSoloNumeros, telefono):
                flash("Solo se permiten números en el teléfono.")
                return redirect(url_for("register"))
        else:
            flash("El teléfono debe tener exactamente 10 números.")
            return redirect(url_for("register"))
        
        # Validar la contraseña
        if contraseña1 == contraseña2:
            if not re.search(regexContraseña, contraseña1):
                flash("La contraseña debe tener mínimo una mayúscula, una minúscula, un número y un carácter especial.")
                return redirect(url_for("register"))
        else:
            flash("Las contraseñas no coinciden.")
            return redirect(url_for("register"))

        # Si se validaron bien los datos, proceder al registro
        password_hash = generate_password_hash(contraseña1)
        cursor = mysql.connection.cursor()
        sql = "select id from usuarios where correo = %s"
        cursor.execute(sql, (correo,))
        if cursor.fetchone():
            cursor.close()
            flash("Este usuario ya está registrado.")
            return redirect(url_for("register"))
        sql = "insert into usuarios (nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono, password_hash, id_rol) values (%s, %s, %s, %s, %s, %s, %s, %s)"
        params = (nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono, password_hash, 2) # insertar usuario nuevo
        cursor.execute(sql, params)
        mysql.connection.commit()
        cursor.close()
        flash("Usuario registrado exitosamente.")
        return redirect(url_for("login"))

    return render_template("register.html")


#Rutas para el usuario
@app.route("/home/usuario")
def homeUsuario():
    if session.get("id_usuario") and session.get("rol") == "usuario":
        return render_template("HomeUsuario.html")
    return "Acceso denegado.", 403

@app.route("/historialUsuario")
def historialUsuario():
    return render_template("HistorialUsuario.html")
@app.route("/modificarDatos/usuario")
def modificarDatosUsuario():
    return render_template("ModificarDatosUsuario.html")
@app.route("/registrarCita/altruista")
def registrarCitaAltruista():
    return render_template("RegistrarCitaAltruista.html")
@app.route("/registrarCita/familiar")
def registrarCitaFamiliar():
    return render_template("RegistrarCitaFamiliar.html")


#Rutas para el médico
@app.route("/home/medico")
def homeMedico():
    if session.get("id_usuario") and session.get("rol") == "medico":
        return render_template("HomeMedico.html")
    return "Acceso denegado.", 403
    
@app.route("/actualizarPaciente")
def actualizarPaciente():
    return render_template("ActualizarPaciente.html")
@app.route("/verCitas/medico")
def verCitasMedico():
    return render_template("VerCitasMedico.html")
@app.route("/modificarDatos/medico")
def modificarDatosMedico():
    return render_template("ModificarDatosMedico.html")


# Rutas para el admin
@app.route("/home/admin")
def homeAdmin():
    if session.get("id_usuario") and session.get("rol") == "administrador":
        return render_template("HomeAdmin.html")
    return "Acceso denegado.", 403
    
@app.route("/historialGeneral")#Admin?
def historialGeneral():
    return render_template("HistorialGeneral.html")
@app.route("/historialUsuario/admin")
def historialUsuarioAdmin():
    if not session.get("id_usuario") or session.get("rol") != "administrador":
        return "Acceso denegado.", 403

    cursor = mysql.connection.cursor()
    sql = """
        SELECT
            u.id,
            u.nombre,
            u.apellido_p,
            u.apellido_m,
            u.correo,
            u.telefono,
            r.nombre AS rol,
            u.estado
        FROM usuarios u
        INNER JOIN roles r ON u.id_rol = r.id_rol
        ORDER BY u.id DESC
    """
    cursor.execute(sql)
    list_users = cursor.fetchall()
    cursor.close()

    return render_template("HistorialUsuarioAdmin.html", listUsers=list_users)

@app.route("/historialUsuario/admin/estado", methods=["POST"])
def actualizarEstadoUsuario():
    if not session.get("id_usuario") or session.get("rol") != "administrador":
        return "Acceso denegado.", 403

    id_raw = request.form.get("id_usuario", "").strip()
    nuevo_estado = request.form.get("nuevo_estado", "").strip().lower()

    if not id_raw.isdigit():
        flash("Identificador de usuario no válido.")
        return redirect(url_for("historialUsuarioAdmin"))

    if nuevo_estado not in ("activo", "congelada"):
        flash("Estado de cuenta no permitido.")
        return redirect(url_for("historialUsuarioAdmin"))

    id_usuario = int(id_raw)

    try:
        cursor = mysql.connection.cursor()
        sql = "UPDATE usuarios SET estado = %s WHERE id = %s"
        cursor.execute(sql, (nuevo_estado, id_usuario))
        mysql.connection.commit()
        actualizados = cursor.rowcount
        cursor.close()

        if actualizados > 0:
            flash(f"Estado de la cuenta #{id_usuario} actualizado a '{nuevo_estado}'.")
        else:
            flash("No se encontró el usuario indicado.")
    except Exception:
        mysql.connection.rollback()
        flash("Ocurrió un error al actualizar el estado de la cuenta.")

    return redirect(url_for("historialUsuarioAdmin"))
@app.route("/historialUsuario/admin/rol", methods=["POST"])
def actualizarRolUsuario():
    if not session.get("id_usuario") or session.get("rol") != "administrador":
        return "Acceso denegado.", 403

    id_raw = request.form.get("id_usuario", "").strip()
    nuevo_rol = request.form.get("nuevo_rol", "").strip().lower()

    if not id_raw.isdigit():
        flash("Identificador de usuario no válido.")
        return redirect(url_for("historialUsuarioAdmin"))

    if nuevo_rol not in ("administrador", "medico", "usuario"):
        flash("Rol de cuenta no permitido.")
        return redirect(url_for("historialUsuarioAdmin"))

    id_usuario = int(id_raw)

    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT id_rol FROM roles WHERE nombre = %s", (nuevo_rol,))
        rol_fila = cursor.fetchone()

        if not rol_fila:
            cursor.close()
            flash("El rol seleccionado no existe en el sistema.")
            return redirect(url_for("historialUsuarioAdmin"))

        id_rol_nuevo = rol_fila[0]
        cursor.execute(
            "UPDATE usuarios SET id_rol = %s WHERE id = %s",
            (id_rol_nuevo, id_usuario)
        )
        mysql.connection.commit()
        actualizados = cursor.rowcount
        cursor.close()

        if actualizados > 0:
            flash(f"Rol de la cuenta #{id_usuario} actualizado a '{nuevo_rol}'.")
        else:
            flash("No se encontró el usuario indicado.")
    except Exception:
        mysql.connection.rollback()
        flash("Ocurrió un error al actualizar el rol de la cuenta.")

    return redirect(url_for("historialUsuarioAdmin"))
@app.route("/modificarDatos/admin")
def modificarDatosAdmin():
    return render_template("ModificarDatosAdmin.html")






# ruta de cerrar sesión
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))





if __name__ == "__main__":
    app.run(port=5000)
