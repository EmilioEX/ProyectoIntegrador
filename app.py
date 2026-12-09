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
    if not (session.get("id_usuario") and session.get("rol") == "usuario"):
        return "Acceso denegado.", 403

    cursor = mysql.connection.cursor()
    sql = """
        SELECT
            c.id_cita,
            CONCAT(u.nombre, ' ', u.apellido_p, ' ', u.apellido_m) AS nombre_usuario,
            c.fecha,
            c.hora,
            c.tipo,
            l.nombre AS lugar,
            c.estado,
            COALESCE(CONCAT(m.nombre, ' ', m.apellido_p, ' ', m.apellido_m), 'Sin asignar') AS nombre_medico,
            COALESCE(c.observaciones, 'Sin observaciones') AS observaciones,
            c.fecha_creacion
        FROM citas AS c
        INNER JOIN usuarios AS u ON c.id_usuario = u.id
        INNER JOIN lugares AS l ON c.id_lugar = l.id_lugar
        LEFT JOIN usuarios AS m ON c.id_medico = m.id
        WHERE c.id_usuario = %s
        ORDER BY c.fecha DESC, c.hora DESC
    """
    cursor.execute(sql, (session["id_usuario"],))
    filas = cursor.fetchall()
    cursor.close()

    citas = []
    for fila in filas:
        hora_val = fila[3]
        if hasattr(hora_val, "total_seconds"):
            total_min = int(hora_val.total_seconds()) // 60
            horas, minutos = divmod(total_min, 60)
            hora_str = f"{horas:02d}:{minutos:02d}"
        else:
            hora_str = str(hora_val)[:5] if hora_val else ""

        citas.append({
            "id_cita": fila[0],
            "nombre_usuario": fila[1],
            "fecha": fila[2].strftime("%d/%m/%Y") if hasattr(fila[2], "strftime") else str(fila[2]),
            "hora": hora_str,
            "tipo": fila[4],
            "lugar": fila[5],
            "estado": fila[6],
            "medico": fila[7],
            "observaciones": fila[8],
            "fecha_creacion": fila[9].strftime("%d/%m/%Y %H:%M") if hasattr(fila[9], "strftime") else str(fila[9]),
        })

    return render_template("HistorialUsuario.html", citas=citas)
@app.route("/modificarDatos/usuario", methods=["GET", "POST"])
def modificarDatosUsuario():
    if not (session.get("id_usuario") and session.get("rol") == "usuario"):
        return "Acceso denegado.", 403

    id_usuario = session["id_usuario"]

    if request.method == "POST":
        nombre = (request.form.get("nombre") or "").strip()
        apellido_p = (request.form.get("apellido_p") or "").strip()
        apellido_m = (request.form.get("apellido_m") or "").strip()
        fecha_nacimiento = (request.form.get("fecha_nacimiento") or "").strip()
        correo = (request.form.get("correo") or "").strip()
        telefono = (request.form.get("telefono") or "").strip()
        contraseña1 = request.form.get("contraseña1") or ""
        contraseña2 = request.form.get("contraseña2") or ""

        regexSoloLetras = r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]+$"
        regexSoloNumeros = r"^\d+$"
        regexContraseña = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[\W_]).{8,}$"

        if not re.search(regexSoloLetras, nombre):
            flash("El nombre solo debe tener letras.")
            return redirect(url_for("modificarDatosUsuario"))
        if not re.search(regexSoloLetras, apellido_p):
            flash("El apellido paterno solo debe tener letras.")
            return redirect(url_for("modificarDatosUsuario"))
        if not re.search(regexSoloLetras, apellido_m):
            flash("El apellido materno solo debe tener letras.")
            return redirect(url_for("modificarDatosUsuario"))

        if len(telefono) == 10:
            if not re.search(regexSoloNumeros, telefono):
                flash("Solo se permiten números en el teléfono.")
                return redirect(url_for("modificarDatosUsuario"))
        else:
            flash("El teléfono debe tener exactamente 10 números.")
            return redirect(url_for("modificarDatosUsuario"))

        cambiar_password = bool(contraseña1 or contraseña2)
        if cambiar_password:
            if contraseña1 != contraseña2:
                flash("Las contraseñas no coinciden.")
                return redirect(url_for("modificarDatosUsuario"))
            if not re.search(regexContraseña, contraseña1):
                flash("La contraseña debe tener mínimo una mayúscula, una minúscula, un número y un carácter especial.")
                return redirect(url_for("modificarDatosUsuario"))

        cursor = mysql.connection.cursor()
        cursor.execute("SELECT id FROM usuarios WHERE correo = %s AND id != %s", (correo, id_usuario))
        if cursor.fetchone():
            cursor.close()
            flash("Ese correo ya está registrado por otro usuario.")
            return redirect(url_for("modificarDatosUsuario"))

        if cambiar_password:
            password_hash = generate_password_hash(contraseña1)
            sql = """
                UPDATE usuarios
                SET nombre = %s, apellido_p = %s, apellido_m = %s,
                    fecha_nacimiento = %s, correo = %s, telefono = %s,
                    password_hash = %s
                WHERE id = %s
            """
            params = (nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono, password_hash, id_usuario)
        else:
            sql = """
                UPDATE usuarios
                SET nombre = %s, apellido_p = %s, apellido_m = %s,
                    fecha_nacimiento = %s, correo = %s, telefono = %s
                WHERE id = %s
            """
            params = (nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono, id_usuario)

        cursor.execute(sql, params)
        mysql.connection.commit()
        cursor.close()

        session["nombre"] = f"{nombre} {apellido_p} {apellido_m}"
        flash("Datos actualizados exitosamente.")
        return redirect(url_for("modificarDatosUsuario"))

    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono FROM usuarios WHERE id = %s",
        (id_usuario,)
    )
    fila = cursor.fetchone()
    cursor.close()

    if not fila:
        flash("No se encontró el usuario.")
        return redirect(url_for("homeUsuario"))

    usuario = {
        "nombre": fila[0] or "",
        "apellido_p": fila[1] or "",
        "apellido_m": fila[2] or "",
        "fecha_nacimiento": fila[3].strftime("%Y-%m-%d") if hasattr(fila[3], "strftime") else str(fila[3] or ""),
        "correo": fila[4] or "",
        "telefono": fila[5] or "",
    }
    return render_template("ModificarDatosUsuario.html", usuario=usuario)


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
    return render_template("HistorialUsuarioAdmin.html")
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
