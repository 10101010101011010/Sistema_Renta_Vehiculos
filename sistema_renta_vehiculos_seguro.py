import psycopg2
from datetime import datetime
import os

# ==========================================
# 1. CONEXION A POSTGRESQL
# ==========================================

def conectar():
    try:
        conexion = psycopg2.connect(
            host="localhost",
            database="renta_vehiculos",
            user="postgres",
            password=os.getenv("DB_PASSWORD"),
            port="5432"
        )
        return conexion

    except Exception as error:
        print("Error de conexion:", error)
        return None


# ==========================================
# 2. MOSTRAR VEHICULOS DISPONIBLES
# ==========================================

def mostrar_vehiculos_disponibles():
    conexion = conectar()

    if conexion is None:
        return

    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT id_vehiculo, marca, modelo, anio,
                       placas, precio_diario
                FROM vehiculos
                WHERE disponibilidad = 'Disponible'
                ORDER BY marca;
            """)

            vehiculos = cursor.fetchall()

            print("\n--- VEHICULOS DISPONIBLES ---")

            if not vehiculos:
                print("No hay vehiculos disponibles.")
            else:
                for v in vehiculos:
                    print(
                        f"ID: {v[0]} | Marca: {v[1]} | "
                        f"Modelo: {v[2]} | Año: {v[3]} | "
                        f"Placas: {v[4]} | "
                        f"Precio diario: ${v[5]}"
                    )

    except Exception as error:
        print("Error:", error)

    finally:
        conexion.close()


# ==========================================
# 3. MOSTRAR CATALOGO DE CLIENTES
# ==========================================

def mostrar_clientes():
    conexion = conectar()

    if conexion is None:
        return

    try:
        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT id_cliente, nombre, correo, telefono
                FROM clientes
                ORDER BY nombre;
            """)

            clientes = cursor.fetchall()

            print("\n--- CATALOGO DE CLIENTES ---")

            if not clientes:
                print("No hay clientes registrados.")
            else:
                for c in clientes:
                    print(
                        f"ID: {c[0]} | Nombre: {c[1]} | "
                        f"Correo: {c[2]} | Telefono: {c[3]}"
                    )

    except Exception as error:
        print("Error:", error)

    finally:
        conexion.close()


# ==========================================
# 4. REGISTRAR UNA RESERVACION NUEVA
# ==========================================

def registrar_reservacion():
    conexion = conectar()

    if conexion is None:
        return

    try:
        id_cliente = int(input("ID del cliente: "))
        id_vehiculo = int(input("ID del vehiculo: "))

        fecha_inicio = datetime.strptime(
            input("Fecha de inicio (AAAA-MM-DD): "),
            "%Y-%m-%d"
        ).date()

        fecha_devolucion = datetime.strptime(
            input("Fecha de devolucion (AAAA-MM-DD): "),
            "%Y-%m-%d"
        ).date()

        if fecha_devolucion <= fecha_inicio:
            print("Error: la devolucion debe ser posterior al inicio.")
            return

        with conexion:
            with conexion.cursor() as cursor:

                # Comprobar que el cliente existe
                cursor.execute("""
                    SELECT id_cliente
                    FROM clientes
                    WHERE id_cliente = %s;
                """, (id_cliente,))

                if cursor.fetchone() is None:
                    print("El cliente no existe.")
                    return

                # Comprobar disponibilidad del vehiculo
                cursor.execute("""
                    SELECT id_vehiculo, precio_diario
                    FROM vehiculos
                    WHERE id_vehiculo = %s
                    AND disponibilidad = 'Disponible'
                    FOR UPDATE;
                """, (id_vehiculo,))

                vehiculo = cursor.fetchone()

                if vehiculo is None:
                    print("El vehiculo no existe o no esta disponible.")
                    return

                precio = vehiculo[1]

                # Registrar reservacion
                cursor.execute("""
                    INSERT INTO reservaciones
                    (id_cliente, fecha_inicio, fecha_devolucion,
                     estado, fecha_registro)
                    VALUES (%s, %s, %s, %s, CURRENT_DATE)
                    RETURNING id_reservacion;
                """, (
                    id_cliente,
                    fecha_inicio,
                    fecha_devolucion,
                    "Confirmada"
                ))

                id_reservacion = cursor.fetchone()[0]

                # Registrar detalle de reservacion
                cursor.execute("""
                    INSERT INTO detalle_reservacion
                    (id_reservacion, id_vehiculo, precio_acordado)
                    VALUES (%s, %s, %s);
                """, (
                    id_reservacion,
                    id_vehiculo,
                    precio
                ))

                # Actualizar disponibilidad
                cursor.execute("""
                    UPDATE vehiculos
                    SET disponibilidad = 'No disponible'
                    WHERE id_vehiculo = %s;
                """, (id_vehiculo,))

        print("\n¡Reservacion registrada correctamente!")
        print("Numero de reservacion:", id_reservacion)

    except ValueError:
        print("Error: revisa los numeros y el formato de las fechas.")
    except Exception as error:
        print("Error al registrar la reservacion:", error)

    finally:
        conexion.close()


# ==========================================
# 5. BUSCAR RESERVACIONES POR CLIENTE
# ==========================================

def buscar_reservaciones_cliente():
    conexion = conectar()

    if conexion is None:
        return

    try:
        nombre = input("Escribe el nombre o parte del nombre: ")

        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT r.id_reservacion, c.nombre,
                       r.fecha_inicio, r.fecha_devolucion,
                       r.estado
                FROM reservaciones r
                INNER JOIN clientes c
                ON r.id_cliente = c.id_cliente
                WHERE c.nombre ILIKE %s
                ORDER BY r.id_reservacion;
            """, ('%' + nombre + '%',))

            resultados = cursor.fetchall()

            print("\n--- RESERVACIONES DEL CLIENTE ---")

            if not resultados:
                print("No se encontraron reservaciones.")
            else:
                for r in resultados:
                    print(
                        f"Reservacion: {r[0]} | Cliente: {r[1]} | "
                        f"Inicio: {r[2]} | Devolucion: {r[3]} | "
                        f"Estado: {r[4]}"
                    )

    except Exception as error:
        print("Error:", error)

    finally:
        conexion.close()


# ==========================================
# 6. CONSULTAR DETALLE DE RESERVACION
# ==========================================

def consultar_detalle_reservacion():
    conexion = conectar()

    if conexion is None:
        return

    try:
        id_reservacion = int(
            input("Ingresa el ID de la reservacion: ")
        )

        with conexion.cursor() as cursor:
            cursor.execute("""
                SELECT
                    r.id_reservacion,
                    c.nombre,
                    v.marca,
                    v.modelo,
                    r.fecha_inicio,
                    r.fecha_devolucion,
                    r.estado,
                    GREATEST(
                        r.fecha_devolucion - r.fecha_inicio, 1
                    ) AS dias,
                    d.precio_acordado
                FROM reservaciones r
                INNER JOIN clientes c
                    ON r.id_cliente = c.id_cliente
                INNER JOIN detalle_reservacion d
                    ON r.id_reservacion = d.id_reservacion
                INNER JOIN vehiculos v
                    ON d.id_vehiculo = v.id_vehiculo
                WHERE r.id_reservacion = %s;
            """, (id_reservacion,))

            resultado = cursor.fetchall()

            print("\n--- DETALLE DE RESERVACION ---")

            if not resultado:
                print("No se encontro esa reservacion.")
            else:
                for r in resultado:
                    dias = r[7]
                    precio = r[8]
                    importe = dias * precio

                    print("ID reservacion:", r[0])
                    print("Cliente:", r[1])
                    print("Vehiculo:", r[2], r[3])
                    print("Fecha de inicio:", r[4])
                    print("Fecha de devolucion:", r[5])
                    print("Estado:", r[6])
                    print("Dias de renta:", dias)
                    print("Precio acordado:", precio)
                    print("Importe estimado:", importe)
                    print("-----------------------------")

    except ValueError:
        print("Debes escribir un ID numerico.")
    except Exception as error:
        print("Error:", error)

    finally:
        conexion.close()


# ==========================================
# 7. MENU PRINCIPAL
# ==========================================

def menu():
    while True:
        print("\n================================")
        print(" SISTEMA DE RENTA DE VEHICULOS")
        print("================================")
        print("1. Mostrar vehiculos disponibles")
        print("2. Mostrar catalogo de clientes")
        print("3. Registrar una reservacion nueva")
        print("4. Buscar reservaciones por cliente")
        print("5. Consultar detalle de una reservacion")
        print("6. Salir")
        print("================================")

        opcion = input("Selecciona una opcion: ")

        if opcion == "1":
            mostrar_vehiculos_disponibles()

        elif opcion == "2":
            mostrar_clientes()

        elif opcion == "3":
            registrar_reservacion()

        elif opcion == "4":
            buscar_reservaciones_cliente()

        elif opcion == "5":
            consultar_detalle_reservacion()

        elif opcion == "6":
            print("Gracias por utilizar el sistema.")
            break

        else:
            print("Opcion no valida. Intenta nuevamente.")


# ==========================================
# INICIO DEL PROGRAMA
# ==========================================

if __name__ == "__main__":
    menu()
   
