#!/usr/bin/env python3

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_mysqldb import MySQL
import os
from werkzeug.security import check_password_hash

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
<<<<<<< HEAD
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
=======
    return redirect(url_for("homeAdmin"))
@app.route("/login")
>>>>>>> main
def login():
    if request.method == "POST": # iniciar sesión
        correo = request.form.get("correo")
        contraseña = request.form.get("comtraseña")
        cursor = mysql.connection.cursor()
        sql = "select u.id_usuario, concat(u.nombre, ' ', u.apellido_p, ' ', u.apellido_m) as nombre_completo, u.password_hash, u.id_rol, r.nombre as nombre_rol from usuarios as u inner join roles as r on u.id_rol = r.id_rol where correo = %s"
        cursor.execute(sql, (correo,))
        usuario = cursor.fetchone()
        if usuario and check_password_hash(usuario[5], contraseña): # si el usuario está registrado
            session["id_usuario"] = usuario[0]
            session["nombre"] = usuario[1]
            session["rol"] = usuario[4]
            match session["rol"]:
                case "Administrador":
                    return redirect(url_for("admin"))
                case "Paciente":
                    return redirect(url_for("homeUsuario"))
                case "Médico":
                    return redirect(url_for("homeMedico"))
                case _: # si no existe el rol, no hacer nada, se volverá a cargar el login
                    flash("Este usuario no tiene u")
                    pass
    return render_template("login.html")

@app.route("/register")
def register():
    return render_template("register.html")


#Rutas para el usuario
@app.route("/home/usuario")
def homeUsuario():
    if session.get("id_usuario") and session.get("rol") == "Paciente":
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
    if session.get("id_usuario") and session.get("rol") == "Médico":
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
    if session.get("id_usuario") and session.get("rol") == "Administrador":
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
