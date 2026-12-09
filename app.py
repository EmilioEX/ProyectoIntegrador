#!/usr/bin/env python3

from datetime import date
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

def _tiene_datos_biomedicos(cursor, id_usuario):
    cursor.execute("SELECT 1 FROM datos_biomedicos_usuario WHERE id_usuario = %s", (id_usuario,))
    return cursor.fetchone() is not None


def _obtener_lugares(cursor):
    cursor.execute("SELECT id_lugar, nombre FROM lugares WHERE estado='activo' ORDER BY nombre ASC")
    return [{"id_lugar": fila[0], "nombre": fila[1]} for fila in cursor.fetchall()]


def _parse_float_opcional(valor, nombre_campo):
    texto = (valor or "").strip()
    if not texto:
        return None, None
    try:
        return float(texto), None
    except ValueError:
        return None, f"El campo {nombre_campo} debe ser un número válido."


@app.route("/historialUsuario")
def historialUsuario():
    if not (session.get("id_usuario") and session.get("rol") == "usuario"):
        return "Acceso denegado.", 403

    cursor = mysql.connection.cursor()
    citas = _obtener_citas_usuario(cursor, session["id_usuario"])
    cursor.close()

    return render_template(
        "HistorialUsuario.html",
        citas=citas,
        nombre_historial=session.get("nombre"),
        url_regresar=url_for("homeUsuario"),
    )


@app.route("/cancelarCita", methods=["GET"])
def cancelarCita():
    if not (session.get("id_usuario") and session.get("rol") == "usuario"):
        return "Acceso denegado.", 403

    id_cita = request.args.get("id_cita", type=int)
    if not id_cita:
        flash("No se especificó una cita válida para cancelar.")
        return redirect(url_for("historialUsuario"))

    cursor = mysql.connection.cursor()
    sql = """
        UPDATE citas
        SET estado = 'cancelada'
        WHERE id_cita = %s AND id_usuario = %s AND estado = 'programada'
    """
    cursor.execute(sql, (id_cita, session["id_usuario"]))
    cancelada = cursor.rowcount > 0
    if cancelada:
        mysql.connection.commit()
    cursor.close()

    if cancelada:
        flash("Cita cancelada exitosamente.")
    else:
        flash("No se pudo cancelar la cita o ya no se encuentra programada.")

    return redirect(url_for("historialUsuario"))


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

        tipo_sangre = (request.form.get("tipo_sangre") or "").strip()
        factor_rh = (request.form.get("factor_rh") or "").strip()
        estatura_raw = request.form.get("estatura")
        peso_raw = request.form.get("peso")
        presion_arterial = (request.form.get("presion_arterial") or "").strip() or None
        temperatura_raw = request.form.get("temperatura")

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

        guardar_biomedicos = any([tipo_sangre, factor_rh, (estatura_raw or "").strip(), (peso_raw or "").strip(), presion_arterial, (temperatura_raw or "").strip()])
        estatura = peso = temperatura = None
        if guardar_biomedicos:
            if tipo_sangre not in ("A", "B", "AB", "O"):
                flash("Selecciona un tipo de sangre válido (A, B, AB u O).")
                return redirect(url_for("modificarDatosUsuario"))
            if factor_rh not in ("+", "-"):
                flash("Selecciona un factor Rh válido (+ o -).")
                return redirect(url_for("modificarDatosUsuario"))

            estatura, err = _parse_float_opcional(estatura_raw, "estatura")
            if err:
                flash(err)
                return redirect(url_for("modificarDatosUsuario"))
            peso, err = _parse_float_opcional(peso_raw, "peso")
            if err:
                flash(err)
                return redirect(url_for("modificarDatosUsuario"))
            temperatura, err = _parse_float_opcional(temperatura_raw, "temperatura")
            if err:
                flash(err)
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

        if guardar_biomedicos:
            sql_bio = """
                INSERT INTO datos_biomedicos_usuario
                    (id_usuario, tipo_sangre, factor_rh, estatura, peso, presion_arterial, temperatura)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    tipo_sangre = VALUES(tipo_sangre),
                    factor_rh = VALUES(factor_rh),
                    estatura = VALUES(estatura),
                    peso = VALUES(peso),
                    presion_arterial = VALUES(presion_arterial),
                    temperatura = VALUES(temperatura)
            """
            cursor.execute(sql_bio, (id_usuario, tipo_sangre, factor_rh, estatura, peso, presion_arterial, temperatura))

        mysql.connection.commit()
        cursor.close()

        session["nombre"] = f"{nombre} {apellido_p} {apellido_m}"
        flash("Datos actualizados exitosamente.")
        return redirect(url_for("modificarDatosUsuario"))

    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT u.nombre, u.apellido_p, u.apellido_m, u.fecha_nacimiento, u.correo, u.telefono,
               b.tipo_sangre, b.factor_rh, b.estatura, b.peso, b.presion_arterial, b.temperatura
        FROM usuarios AS u
        LEFT JOIN datos_biomedicos_usuario AS b ON u.id = b.id_usuario
        WHERE u.id = %s
        """,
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
        "tipo_sangre": fila[6] or "",
        "factor_rh": fila[7] or "",
        "estatura": "" if fila[8] is None else str(fila[8]),
        "peso": "" if fila[9] is None else str(fila[9]),
        "presion_arterial": fila[10] or "",
        "temperatura": "" if fila[11] is None else str(fila[11]),
    }
    return render_template("ModificarDatosUsuario.html", usuario=usuario)


@app.route("/registrarCita/altruista", methods=["GET", "POST"])
def registrarCitaAltruista():
    if not (session.get("id_usuario") and session.get("rol") == "usuario"):
        return "Acceso denegado.", 403

    id_usuario = session["id_usuario"]
    cursor = mysql.connection.cursor()

    if not _tiene_datos_biomedicos(cursor, id_usuario):
        cursor.close()
        flash("Completa y guarda tus datos biomédicos antes de agendar tu primera cita.")
        return redirect(url_for("modificarDatosUsuario"))

    if request.method == "POST":
        fecha_cita = (request.form.get("fecha") or "").strip()
        hora_cita = (request.form.get("hora") or "").strip()
        id_lugar = (request.form.get("id_lugar") or "").strip()
        tipo = (request.form.get("tipo") or "").strip()
        observaciones = (request.form.get("observaciones") or "").strip() or None

        if not all([fecha_cita, hora_cita, id_lugar, tipo]):
            cursor.close()
            flash("Por favor completa todos los campos obligatorios de la cita.")
            return redirect(url_for("registrarCitaAltruista"))

        if fecha_cita < date.today().isoformat():
            cursor.close()
            flash("La fecha de la cita no puede ser anterior al día de hoy.")
            return redirect(url_for("registrarCitaAltruista"))

        sql = """
            INSERT INTO citas (id_usuario, id_lugar, modalidad, fecha, hora, tipo, observaciones)
            VALUES (%s, %s, 'altruista', %s, %s, %s, %s)
        """
        cursor.execute(sql, (id_usuario, id_lugar, fecha_cita, hora_cita, tipo, observaciones))
        mysql.connection.commit()
        cursor.close()

        flash("Cita para donación altruista registrada exitosamente.")
        return redirect(url_for("historialUsuario"))

    lugares = _obtener_lugares(cursor)
    cursor.close()
    return render_template("RegistrarCitaAltruista.html", lugares=lugares, fecha_minima=date.today().isoformat())


@app.route("/registrarCita/familiar", methods=["GET", "POST"])
def registrarCitaFamiliar():
    if not (session.get("id_usuario") and session.get("rol") == "usuario"):
        return "Acceso denegado.", 403

    id_usuario = session["id_usuario"]
    cursor = mysql.connection.cursor()

    if not _tiene_datos_biomedicos(cursor, id_usuario):
        cursor.close()
        flash("Completa y guarda tus datos biomédicos antes de agendar tu primera cita.")
        return redirect(url_for("modificarDatosUsuario"))

    if request.method == "POST":
        fam_nombre = (request.form.get("fam_nombre") or "").strip()
        fam_apellido_p = (request.form.get("fam_apellido_p") or "").strip()
        fam_apellido_m = (request.form.get("fam_apellido_m") or "").strip()
        fam_fecha_nacimiento = (request.form.get("fam_fecha_nacimiento") or "").strip()
        fam_correo = (request.form.get("fam_correo") or "").strip() or None
        fam_telefono = (request.form.get("fam_telefono") or "").strip() or None
        fam_tipo_sangre = (request.form.get("fam_tipo_sangre") or "").strip()
        fam_factor_rh = (request.form.get("fam_factor_rh") or "").strip()
        fam_presion = (request.form.get("fam_presion_arterial") or "").strip() or None

        fecha_cita = (request.form.get("fecha") or "").strip()
        hora_cita = (request.form.get("hora") or "").strip()
        id_lugar = (request.form.get("id_lugar") or "").strip()

        regexSoloLetras = r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]+$"
        regexSoloNumeros = r"^\d{10}$"

        if not re.search(regexSoloLetras, fam_nombre):
            cursor.close()
            flash("El nombre del familiar solo debe tener letras.")
            return redirect(url_for("registrarCitaFamiliar"))
        if not re.search(regexSoloLetras, fam_apellido_p):
            cursor.close()
            flash("El apellido paterno del familiar solo debe tener letras.")
            return redirect(url_for("registrarCitaFamiliar"))
        if not re.search(regexSoloLetras, fam_apellido_m):
            cursor.close()
            flash("El apellido materno del familiar solo debe tener letras.")
            return redirect(url_for("registrarCitaFamiliar"))
        if fam_telefono and not re.search(regexSoloNumeros, fam_telefono):
            cursor.close()
            flash("El teléfono del familiar debe tener exactamente 10 números.")
            return redirect(url_for("registrarCitaFamiliar"))
        if fam_tipo_sangre not in ("A", "B", "AB", "O") or fam_factor_rh not in ("+", "-"):
            cursor.close()
            flash("Selecciona un tipo de sangre y factor Rh válidos para el familiar.")
            return redirect(url_for("registrarCitaFamiliar"))
        if not all([fam_fecha_nacimiento, fecha_cita, hora_cita, id_lugar]):
            cursor.close()
            flash("Completa los datos obligatorios del familiar y de la cita.")
            return redirect(url_for("registrarCitaFamiliar"))
        if fecha_cita < date.today().isoformat():
            cursor.close()
            flash("La fecha de la cita no puede ser anterior al día de hoy.")
            return redirect(url_for("registrarCitaFamiliar"))

        fam_estatura, err = _parse_float_opcional(request.form.get("fam_estatura"), "estatura del familiar")
        if err:
            cursor.close()
            flash(err)
            return redirect(url_for("registrarCitaFamiliar"))
        fam_peso, err = _parse_float_opcional(request.form.get("fam_peso"), "peso del familiar")
        if err:
            cursor.close()
            flash(err)
            return redirect(url_for("registrarCitaFamiliar"))
        fam_temperatura, err = _parse_float_opcional(request.form.get("fam_temperatura"), "temperatura del familiar")
        if err:
            cursor.close()
            flash(err)
            return redirect(url_for("registrarCitaFamiliar"))

        sql_cita = """
            INSERT INTO citas (id_usuario, id_lugar, modalidad, fecha, hora, tipo, observaciones)
            VALUES (%s, %s, 'familiar', %s, %s, %s, %s)
        """
        cursor.execute(sql_cita, (id_usuario, id_lugar, fecha_cita, hora_cita, "Donación familiar", None))
        id_cita = cursor.lastrowid

        sql_familiar = """
            INSERT INTO familiares_cita
                (id_cita, nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono,
                 tipo_sangre, factor_rh, estatura, peso, presion_arterial, temperatura)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(sql_familiar, (
            id_cita, fam_nombre, fam_apellido_p, fam_apellido_m, fam_fecha_nacimiento,
            fam_correo, fam_telefono, fam_tipo_sangre, fam_factor_rh,
            fam_estatura, fam_peso, fam_presion, fam_temperatura
        ))

        mysql.connection.commit()
        cursor.close()

        flash("Cita para donación familiar registrada exitosamente.")
        return redirect(url_for("historialUsuario"))

    lugares = _obtener_lugares(cursor)
    cursor.close()
    return render_template("RegistrarCitaFamiliar.html", lugares=lugares, fecha_minima=date.today().isoformat())


#Rutas para el médico
@app.route("/home/medico")
def homeMedico():
    if session.get("id_usuario") and session.get("rol") == "medico":
        return render_template("HomeMedico.html")
    return "Acceso denegado.", 403
    
@app.route("/verCitas/medico")
def verCitasMedico():
    if not (session.get("id_usuario") and session.get("rol") == "medico"):
        return "Acceso denegado.", 403

    cursor = mysql.connection.cursor()
    citas = _obtener_citas_generales(cursor)
    lugares = _obtener_lugares(cursor)
    cursor.close()

    return render_template("VerCitasMedico.html", citas=citas, lugares=lugares)


@app.route("/aceptarCita/medico/<int:id_cita>", methods=["POST"])
def aceptarCitaMedico(id_cita):
    if not (session.get("id_usuario") and session.get("rol") == "medico"):
        return "Acceso denegado.", 403

    id_medico = session["id_usuario"]
    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        UPDATE citas
        SET id_medico = %s
        WHERE id_cita = %s
          AND id_medico IS NULL
          AND estado = 'programada'
        """,
        (id_medico, id_cita),
    )
    actualizadas = cursor.rowcount
    mysql.connection.commit()
    cursor.close()

    if actualizadas > 0:
        flash("Cita aceptada y asignada exitosamente.")
    else:
        flash("No se pudo aceptar la cita; ya cuenta con un médico o no está programada.")

    return redirect(url_for("verCitasMedico"))


@app.route("/misCitas/medico")
def misCitasMedico():
    if not (session.get("id_usuario") and session.get("rol") == "medico"):
        return "Acceso denegado.", 403

    id_medico = session["id_usuario"]

    cursor = mysql.connection.cursor()

    sql = """
        SELECT
            c.id_cita,
            c.fecha,
            c.hora,
            c.tipo,
            c.modalidad,
            l.nombre AS lugar,
            CONCAT(u.nombre, ' ', u.apellido_p, ' ', u.apellido_m) AS paciente,
            CONCAT(f.nombre, ' ', f.apellido_p, ' ', f.apellido_m) AS familiar
        FROM citas AS c
        INNER JOIN usuarios AS u ON c.id_usuario = u.id
        INNER JOIN lugares AS l ON c.id_lugar = l.id_lugar
        LEFT JOIN familiares_cita AS f ON c.id_cita = f.id_cita
        WHERE c.id_medico = %s
        ORDER BY c.fecha ASC, c.hora ASC
    """

    cursor.execute(sql, (id_medico,))
    resultados = cursor.fetchall()

    citas = []

    for fila in resultados:
        if fila[4] == "familiar" and fila[7]:
            nombre_paciente = fila[7]
        else:
            nombre_paciente = fila[6]

        fecha = fila[1].strftime("%d/%m/%Y") if hasattr(fila[1], "strftime") else str(fila[1])
        hora = str(fila[2])[:5]

        citas.append({
            "id_cita": fila[0],
            "fecha": fecha,
            "hora": hora,
            "tipo": fila[3],
            "modalidad": fila[4],
            "lugar": fila[5],
            "paciente": nombre_paciente
        })

    cursor.close()

    return render_template(
        "MisCitasMedico.html",
        citas=citas
    )

@app.route("/actualizarPaciente/<int:id_cita>", methods=["GET", "POST"])
def actualizarPaciente(id_cita):

    if "id_usuario" not in session or session["rol"] != "medico":
        return redirect(url_for("login"))

    id_medico = session["id_usuario"]

    cursor = mysql.connection.cursor()

    cursor.execute("""
        SELECT
            c.id_cita,
            c.id_usuario,
            c.fecha,
            c.hora,
            c.modalidad,

            u.nombre,
            u.apellido_p,
            u.apellido_m,
            u.fecha_nacimiento,
            u.correo,
            u.telefono,

            f.nombre,
            f.apellido_p,
            f.apellido_m,
            f.fecha_nacimiento,
            f.correo,
            f.telefono,
            f.tipo_sangre,
            f.factor_rh,
            f.estatura,
            f.peso,
            f.presion_arterial,
            f.temperatura,

            b.tipo_sangre,
            b.factor_rh,
            b.estatura,
            b.peso,
            b.presion_arterial,
            b.temperatura

        FROM citas c
        INNER JOIN usuarios u ON c.id_usuario = u.id
        LEFT JOIN familiares_cita f ON c.id_cita = f.id_cita
        LEFT JOIN datos_biomedicos_usuario b ON c.id_usuario = b.id_usuario

        WHERE c.id_cita = %s AND c.id_medico = %s
    """, (id_cita, id_medico))

    fila = cursor.fetchone()

    if fila is None:
        cursor.close()
        flash("No se encontró la cita o no está asignada a tu usuario.", "error")
        return redirect(url_for("misCitasMedico"))

    id_usuario = fila[1]
    modalidad = fila[4]

    if modalidad == "familiar":

        paciente = {
            "nombre": fila[11],
            "apellido_p": fila[12],
            "apellido_m": fila[13],
            "fecha_nacimiento": fila[14],
            "correo": fila[15],
            "telefono": fila[16],
            "tipo_sangre": fila[17],
            "factor_rh": fila[18],
            "estatura": fila[19],
            "peso": fila[20],
            "presion_arterial": fila[21],
            "temperatura": fila[22]
        }

    else:

        paciente = {
            "nombre": fila[5],
            "apellido_p": fila[6],
            "apellido_m": fila[7],
            "fecha_nacimiento": fila[8],
            "correo": fila[9],
            "telefono": fila[10],
            "tipo_sangre": fila[23],
            "factor_rh": fila[24],
            "estatura": fila[25],
            "peso": fila[26],
            "presion_arterial": fila[27],
            "temperatura": fila[28]
        }

    fecha_cita = fila[2].strftime("%Y-%m-%d")

    hora = fila[3]

    if hasattr(hora, "total_seconds"):
        minutos_totales = int(hora.total_seconds()) // 60
        horas, minutos = divmod(minutos_totales, 60)
        hora_cita = f"{horas:02d}:{minutos:02d}"
    else:
        hora_cita = str(hora)[:5]

    if request.method == "POST":

        nueva_fecha = request.form["fecha_cita"]
        nueva_hora = request.form["hora_cita"]

        tipo_sangre = request.form["tipo_sangre"]
        factor_rh = request.form["factor_rh"]

        estatura = request.form["estatura"].strip()
        peso = request.form["peso"].strip()
        presion = request.form["presion_arterial"].strip()
        temperatura = request.form["temperatura"].strip()

        # Validar campos obligatorios
        if not nueva_fecha or not nueva_hora or not tipo_sangre or not factor_rh:
            flash("Completa la fecha, hora, tipo de sangre y factor RH.", "error")
            cursor.close()
            return redirect(url_for("actualizarPaciente", id_cita=id_cita))

        # Validar tipo de sangre y factor RH
        if tipo_sangre not in ["A", "B", "AB", "O"] or factor_rh not in ["+", "-"]:
            flash("El tipo de sangre o el factor RH no son válidos.", "error")
            cursor.close()
            return redirect(url_for("actualizarPaciente", id_cita=id_cita))

        # Validar campos numéricos
        valores = [estatura, peso, temperatura]

        for valor in valores:
            if valor and not re.match(r"^\d+(\.\d{1,2})?$", valor):
                flash("Los datos numéricos deben tener un formato válido.", "error")
                cursor.close()
                return redirect(url_for("actualizarPaciente", id_cita=id_cita))

        estatura = float(estatura) if estatura else None
        peso = float(peso) if peso else None
        temperatura = float(temperatura) if temperatura else None
        presion = presion if presion else None

        # Actualizar fecha y hora de la cita
        cursor.execute("""
            UPDATE citas
            SET fecha = %s,
                hora = %s
            WHERE id_cita = %s AND id_medico = %s
        """, (nueva_fecha, nueva_hora, id_cita, id_medico))

        if modalidad == "familiar":

            # Actualizar datos biomédicos del familiar
            cursor.execute("""
                UPDATE familiares_cita
                SET tipo_sangre = %s,
                    factor_rh = %s,
                    estatura = %s,
                    peso = %s,
                    presion_arterial = %s,
                    temperatura = %s
                WHERE id_cita = %s
            """, (
                tipo_sangre,
                factor_rh,
                estatura,
                peso,
                presion,
                temperatura,
                id_cita
            ))

        else:

            # Insertar o actualizar datos biomédicos del usuario
            cursor.execute("""
                INSERT INTO datos_biomedicos_usuario
                (
                    id_usuario,
                    tipo_sangre,
                    factor_rh,
                    estatura,
                    peso,
                    presion_arterial,
                    temperatura
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)

                ON DUPLICATE KEY UPDATE
                    tipo_sangre = VALUES(tipo_sangre),
                    factor_rh = VALUES(factor_rh),
                    estatura = VALUES(estatura),
                    peso = VALUES(peso),
                    presion_arterial = VALUES(presion_arterial),
                    temperatura = VALUES(temperatura)
            """, (
                id_usuario,
                tipo_sangre,
                factor_rh,
                estatura,
                peso,
                presion,
                temperatura
            ))

        mysql.connection.commit()
        cursor.close()

        flash("Los datos del paciente se actualizaron correctamente.", "success")

        return redirect(url_for("actualizarPaciente", id_cita=id_cita))

    cursor.close()

    return render_template(
        "ActualizarPaciente.html",
        paciente=paciente,
        id_cita=id_cita,
        fecha_cita=fecha_cita,
        hora_cita=hora_cita
    )


@app.route("/modificarDatos/medico", methods=["GET", "POST"])
def modificarDatosMedico():

    # Verificar que haya una sesión iniciada como médico
    if not (session.get("id_usuario") and session.get("rol") == "medico"):
        return "Acceso denegado.", 403

    id_usuario = session["id_usuario"]

    if request.method == "POST":

        # Obtener los datos del formulario
        nombre = (request.form.get("nombre") or "").strip()
        apellido_p = (request.form.get("apellido_p") or "").strip()
        apellido_m = (request.form.get("apellido_m") or "").strip()
        fecha_nacimiento = (request.form.get("fecha_nacimiento") or "").strip()
        correo = (request.form.get("correo") or "").strip()
        telefono = (request.form.get("telefono") or "").strip()
        contraseña1 = request.form.get("contraseña1") or ""
        contraseña2 = request.form.get("contraseña2") or ""

        # Expresiones regulares
        regexSoloLetras = r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]+$"
        regexSoloNumeros = r"^\d+$"
        regexContraseña = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[\W_]).{8,}$"

        # Validar nombre y apellidos
        if not re.fullmatch(regexSoloLetras, nombre):
            flash("El nombre solo debe contener letras.")
            return redirect(url_for("modificarDatosMedico"))

        if not re.fullmatch(regexSoloLetras, apellido_p):
            flash("El apellido paterno solo debe contener letras.")
            return redirect(url_for("modificarDatosMedico"))

        if not re.fullmatch(regexSoloLetras, apellido_m):
            flash("El apellido materno solo debe contener letras.")
            return redirect(url_for("modificarDatosMedico"))

        # Validar fecha de nacimiento
        try:
            fecha_nacimiento = date.fromisoformat(fecha_nacimiento)
            if fecha_nacimiento >= date.today():
                flash("La fecha de nacimiento debe ser anterior a la fecha actual.")
                return redirect(url_for("modificarDatosMedico"))
        except ValueError:
            flash("Selecciona una fecha de nacimiento válida.")
            return redirect(url_for("modificarDatosMedico"))

        # Validar correo
        if not correo:
            flash("El correo electrónico es obligatorio.")
            return redirect(url_for("modificarDatosMedico"))

        # Validar teléfono
        if not re.fullmatch(regexSoloNumeros, telefono) or len(telefono) != 10:
            flash("El teléfono debe contener exactamente 10 números.")
            return redirect(url_for("modificarDatosMedico"))

        # Validar contraseña solamente si desea cambiarla
        cambiar_password = bool(contraseña1 or contraseña2)

        if cambiar_password:

            if contraseña1 != contraseña2:
                flash("Las contraseñas no coinciden.")
                return redirect(url_for("modificarDatosMedico"))

            if not re.fullmatch(regexContraseña, contraseña1):
                flash("La contraseña debe tener mínimo 8 caracteres, una mayúscula, una minúscula, un número y un carácter especial.")
                return redirect(url_for("modificarDatosMedico"))

        cursor = mysql.connection.cursor()

        # Comprobar que el correo no pertenezca a otro usuario
        cursor.execute(
            "SELECT id FROM usuarios WHERE correo = %s AND id != %s",
            (correo, id_usuario)
        )

        if cursor.fetchone():
            cursor.close()
            flash("Este correo ya está registrado por otro usuario.")
            return redirect(url_for("modificarDatosMedico"))

        # Actualizar datos personales
        if cambiar_password:

            password_hash = generate_password_hash(contraseña1)

            sql = """
                UPDATE usuarios
                SET nombre = %s,
                    apellido_p = %s,
                    apellido_m = %s,
                    fecha_nacimiento = %s,
                    correo = %s,
                    telefono = %s,
                    password_hash = %s
                WHERE id = %s
                AND id_rol = (
                    SELECT id_rol FROM roles WHERE nombre = 'medico'
                )
            """

            parametros = (
                nombre,
                apellido_p,
                apellido_m,
                fecha_nacimiento,
                correo,
                telefono,
                password_hash,
                id_usuario
            )

        else:

            sql = """
                UPDATE usuarios
                SET nombre = %s,
                    apellido_p = %s,
                    apellido_m = %s,
                    fecha_nacimiento = %s,
                    correo = %s,
                    telefono = %s
                WHERE id = %s
                AND id_rol = (
                    SELECT id_rol FROM roles WHERE nombre = 'medico'
                )
            """

            parametros = (
                nombre,
                apellido_p,
                apellido_m,
                fecha_nacimiento,
                correo,
                telefono,
                id_usuario
            )

        cursor.execute(sql, parametros)

        mysql.connection.commit()
        cursor.close()

        # Actualizar el nombre almacenado en la sesión
        session["nombre"] = f"{nombre} {apellido_p} {apellido_m}"

        flash("Tus datos personales se actualizaron correctamente.")

        return redirect(url_for("modificarDatosMedico"))

    # CONSULTAR DATOS ACTUALES DEL MÉDICO
    cursor = mysql.connection.cursor()

    cursor.execute("""
        SELECT
            u.nombre,
            u.apellido_p,
            u.apellido_m,
            u.fecha_nacimiento,
            u.correo,
            u.telefono
        FROM usuarios AS u
        INNER JOIN roles AS r ON u.id_rol = r.id_rol
        WHERE u.id = %s
        AND r.nombre = 'medico'
    """, (id_usuario,))

    fila = cursor.fetchone()
    cursor.close()

    if not fila:
        session.clear()
        return "No se encontró la cuenta del médico.", 404

    usuario = {
        "nombre": fila[0],
        "apellido_p": fila[1],
        "apellido_m": fila[2],
        "fecha_nacimiento": fila[3].isoformat() if fila[3] else "",
        "correo": fila[4],
        "telefono": fila[5] or ""
    }

    return render_template(
        "ModificarDatosMedico.html",
        usuario=usuario
    )



# Rutas para el admin
@app.route("/home/admin")
def homeAdmin():
    if session.get("id_usuario") and session.get("rol") == "administrador":
        return render_template("HomeAdmin.html")
    return "Acceso denegado.", 403
    
def _obtener_citas_generales(cursor):
    """Obtiene el listado general de citas con datos del paciente, lugar y médico asignado."""
    sql_citas = """
        SELECT
            c.id_cita,
            u.nombre AS pac_nombre,
            u.apellido_p AS pac_ap_p,
            u.apellido_m AS pac_ap_m,
            u.correo AS pac_correo,
            u.telefono AS pac_telefono,
            c.fecha,
            c.hora,
            c.tipo,
            l.nombre AS lugar,
            c.id_medico,
            m.nombre AS med_nombre,
            m.apellido_p AS med_ap_p,
            m.apellido_m AS med_ap_m,
            m.correo AS med_correo,
            m.telefono AS med_telefono,
            c.estado
        FROM citas AS c
        INNER JOIN usuarios AS u ON c.id_usuario = u.id
        INNER JOIN lugares AS l ON c.id_lugar = l.id_lugar
        LEFT JOIN usuarios AS m ON c.id_medico = m.id
        ORDER BY c.id_cita DESC
    """
    cursor.execute(sql_citas)
    filas = cursor.fetchall()

    citas = []
    for fila in filas:
        hora_val = fila[7]
        if hasattr(hora_val, "total_seconds"):
            total_min = int(hora_val.total_seconds()) // 60
            horas, minutos = divmod(total_min, 60)
            hora_str = f"{horas:02d}:{minutos:02d}"
        else:
            hora_str = str(hora_val)[:5] if hora_val else ""

        pac_nombre = fila[1] or ""
        pac_ap_p = fila[2] or ""
        pac_ap_m = fila[3] or ""
        pac_nombre_completo = " ".join(parte for parte in (pac_nombre, pac_ap_p, pac_ap_m) if parte).strip()

        tiene_medico = fila[10] is not None
        med_nombre = fila[11] or ""
        med_ap_p = fila[12] or ""
        med_ap_m = fila[13] or ""
        med_nombre_completo = (
            " ".join(parte for parte in (med_nombre, med_ap_p, med_ap_m) if parte).strip()
            if tiene_medico
            else ""
        )

        citas.append({
            "id_cita": fila[0],
            "paciente_nombre_completo": pac_nombre_completo,
            "paciente": {
                "nombre": pac_nombre or "Sin registrar",
                "apellido_p": pac_ap_p or "Sin registrar",
                "apellido_m": pac_ap_m or "Sin registrar",
                "correo": fila[4] or "Sin registrar",
                "telefono": fila[5] or "Sin registrar",
            },
            "fecha": fila[6].strftime("%d/%m/%Y") if hasattr(fila[6], "strftime") else str(fila[6]),
            "hora": hora_str,
            "tipo": fila[8],
            "lugar": fila[9],
            "id_medico": fila[10],
            "tiene_medico": tiene_medico,
            "medico_nombre_completo": med_nombre_completo,
            "medico": {
                "nombre": med_nombre or "Sin registrar",
                "apellido_p": med_ap_p or "Sin registrar",
                "apellido_m": med_ap_m or "Sin registrar",
                "correo": fila[14] or "Sin registrar",
                "telefono": fila[15] or "Sin registrar",
            } if tiene_medico else None,
            "estado": fila[16] or "programada",
        })

    return citas


@app.route("/historialGeneral")
def historialGeneral():
    if not (session.get("id_usuario") and session.get("rol") == "administrador"):
        return "Acceso denegado.", 403

    cursor = mysql.connection.cursor()
    citas = _obtener_citas_generales(cursor)
    lugares = _obtener_lugares(cursor)
    cursor.close()

    return render_template("HistorialGeneral.html", citas=citas, lugares=lugares)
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
def _obtener_citas_usuario(cursor, id_usuario):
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
            c.fecha_creacion,
            c.modalidad,
            CONCAT(f.nombre, ' ', f.apellido_p, ' ', f.apellido_m) AS nombre_familiar,
            CONCAT(f.tipo_sangre, f.factor_rh) AS sangre_familiar
        FROM citas AS c
        INNER JOIN usuarios AS u ON c.id_usuario = u.id
        INNER JOIN lugares AS l ON c.id_lugar = l.id_lugar
        LEFT JOIN usuarios AS m ON c.id_medico = m.id
        LEFT JOIN familiares_cita AS f ON c.id_cita = f.id_cita
        WHERE c.id_usuario = %s
        ORDER BY c.fecha DESC, c.hora DESC
    """
    cursor.execute(sql, (id_usuario,))
    filas = cursor.fetchall()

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
            "modalidad": fila[10] or "altruista",
            "familiar_nombre": fila[11],
            "familiar_sangre": fila[12],
        })
    return citas

@app.route("/historialUsuario/admin/<int:id_usuario>")
def verHistorialUsuarioAdmin(id_usuario):
    if not (session.get("id_usuario") and session.get("rol") == "administrador"):
        return "Acceso denegado.", 403

    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT CONCAT(nombre, ' ', apellido_p, ' ', apellido_m) FROM usuarios WHERE id = %s",
        (id_usuario,),
    )
    usuario_fila = cursor.fetchone()
    if not usuario_fila:
        cursor.close()
        flash("No se encontró el usuario solicitado.")
        return redirect(url_for("historialUsuarioAdmin"))

    citas = _obtener_citas_usuario(cursor, id_usuario)
    cursor.close()

    return render_template(
        "HistorialUsuario.html",
        citas=citas,
        nombre_historial=usuario_fila[0],
        url_regresar=url_for("historialUsuarioAdmin"),
    )

@app.route("/modificarDatos/admin", methods=["GET", "POST"])
def modificarDatosAdmin():
    if not (session.get("id_usuario") and session.get("rol") == "administrador"):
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
            return redirect(url_for("modificarDatosAdmin"))
        if not re.search(regexSoloLetras, apellido_p):
            flash("El apellido paterno solo debe tener letras.")
            return redirect(url_for("modificarDatosAdmin"))
        if not re.search(regexSoloLetras, apellido_m):
            flash("El apellido materno solo debe tener letras.")
            return redirect(url_for("modificarDatosAdmin"))

        if len(telefono) == 10:
            if not re.search(regexSoloNumeros, telefono):
                flash("Solo se permiten números en el teléfono.")
                return redirect(url_for("modificarDatosAdmin"))
        else:
            flash("El teléfono debe tener exactamente 10 números.")
            return redirect(url_for("modificarDatosAdmin"))

        cambiar_password = bool(contraseña1 or contraseña2)
        if cambiar_password:
            if contraseña1 != contraseña2:
                flash("Las contraseñas no coinciden.")
                return redirect(url_for("modificarDatosAdmin"))
            if not re.search(regexContraseña, contraseña1):
                flash("La contraseña debe tener mínimo una mayúscula, una minúscula, un número y un carácter especial.")
                return redirect(url_for("modificarDatosAdmin"))

        cursor = mysql.connection.cursor()
        cursor.execute("SELECT id FROM usuarios WHERE correo = %s AND id != %s", (correo, id_usuario))
        if cursor.fetchone():
            cursor.close()
            flash("Ese correo ya está registrado por otro usuario.")
            return redirect(url_for("modificarDatosAdmin"))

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
        return redirect(url_for("modificarDatosAdmin"))

    cursor = mysql.connection.cursor()
    cursor.execute(
        """
        SELECT nombre, apellido_p, apellido_m, fecha_nacimiento, correo, telefono
        FROM usuarios
        WHERE id = %s
        """,
        (id_usuario,)
    )
    fila = cursor.fetchone()
    cursor.close()

    if not fila:
        flash("No se encontró el administrador.")
        return redirect(url_for("homeAdmin"))

    admin = {
        "nombre": fila[0] or "",
        "apellido_p": fila[1] or "",
        "apellido_m": fila[2] or "",
        "fecha_nacimiento": fila[3].strftime("%Y-%m-%d") if hasattr(fila[3], "strftime") else str(fila[3] or ""),
        "correo": fila[4] or "",
        "telefono": fila[5] or "",
    }
    return render_template("ModificarDatosAdmin.html", usuario=admin)

@app.route("/lugares/admin", methods=["GET", "POST"])
def administracionLugares():
    if not (session.get("id_usuario") and session.get("rol") == "administrador"):
        return "Acceso denegado.", 403

    if request.method == "POST":
        nombre_lugar = (request.form.get("nombre") or "").strip()

        if not nombre_lugar:
            flash("Ingresa el nombre del lugar.")
            return redirect(url_for("administracionLugares"))

        if len(nombre_lugar) > 120:
            flash("El nombre del lugar no puede superar los 120 caracteres.")
            return redirect(url_for("administracionLugares"))

        try:
            cursor = mysql.connection.cursor()
            cursor.execute(
                "SELECT id_lugar FROM lugares WHERE LOWER(TRIM(nombre)) = LOWER(%s)",
                (nombre_lugar,),
            )
            if cursor.fetchone():
                cursor.close()
                flash("Ese lugar ya se encuentra registrado.")
                return redirect(url_for("administracionLugares"))

            cursor.execute(
                "INSERT INTO lugares (nombre, estado) VALUES (%s, 'activo')",
                (nombre_lugar,),
            )
            mysql.connection.commit()
            cursor.close()
            flash(f"Lugar '{nombre_lugar}' registrado exitosamente.")
        except Exception:
            mysql.connection.rollback()
            flash("Ocurrió un error al registrar el lugar.")

        return redirect(url_for("administracionLugares"))

    cursor = mysql.connection.cursor()
    cursor.execute(
        "SELECT id_lugar, nombre, estado FROM lugares ORDER BY id_lugar DESC"
    )
    lugares = cursor.fetchall()
    cursor.close()

    return render_template("AdministracionLugares.html", lugares=lugares)


@app.route("/lugares/editar", methods=["POST"])
def editarLugar():
    if not (session.get("id_usuario") and session.get("rol") == "administrador"):
        return "Acceso denegado.", 403

    id_lugar = (request.form.get("id_lugar") or "").strip()
    nuevo_nombre = (request.form.get("nombre") or "").strip()

    if not id_lugar.isdigit():
        flash("Identificador de lugar inválido.")
        return redirect(url_for("administracionLugares"))

    if not nuevo_nombre:
        flash("El nombre del lugar no puede estar vacío.")
        return redirect(url_for("administracionLugares"))

    if len(nuevo_nombre) > 120:
        flash("El nombre del lugar no puede superar los 120 caracteres.")
        return redirect(url_for("administracionLugares"))

    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            """
            SELECT id_lugar FROM lugares
            WHERE LOWER(TRIM(nombre)) = LOWER(%s) AND id_lugar != %s
            """,
            (nuevo_nombre, int(id_lugar)),
        )
        if cursor.fetchone():
            cursor.close()
            flash("Ya existe otro lugar registrado con ese nombre.")
            return redirect(url_for("administracionLugares"))

        cursor.execute(
            "UPDATE lugares SET nombre = %s WHERE id_lugar = %s",
            (nuevo_nombre, int(id_lugar)),
        )
        mysql.connection.commit()
        cursor.close()
        flash("Nombre del lugar actualizado correctamente.")
    except Exception:
        mysql.connection.rollback()
        flash("Ocurrió un error al actualizar el nombre del lugar.")

    return redirect(url_for("administracionLugares"))


@app.route("/lugares/estado", methods=["POST"])
def cambiarEstadoLugar():
    if not (session.get("id_usuario") and session.get("rol") == "administrador"):
        return "Acceso denegado.", 403

    id_lugar = (request.form.get("id_lugar") or "").strip()
    nuevo_estado = (request.form.get("nuevo_estado") or "").strip().lower()

    if not id_lugar.isdigit() or nuevo_estado not in ("activo", "inactivo"):
        flash("Datos inválidos para actualizar el estado del lugar.")
        return redirect(url_for("administracionLugares"))

    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "UPDATE lugares SET estado = %s WHERE id_lugar = %s",
            (nuevo_estado, int(id_lugar)),
        )
        mysql.connection.commit()
        cursor.close()
        flash(f"Estado del lugar actualizado a '{nuevo_estado}'.")
    except Exception:
        mysql.connection.rollback()
        flash("Ocurrió un error al cambiar el estado del lugar.")

    return redirect(url_for("administracionLugares"))




# ruta de cerrar sesión
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))





if __name__ == "__main__":
    app.run(port=5000)
