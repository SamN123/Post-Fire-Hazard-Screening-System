
#MySQL operations for the wildfire application.

import mysql.connector
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from src.app_config import load_database_password, load_database_settings

_PASSWORDS = PasswordHasher()  # Argon2id default


def connect_database():
    settings = load_database_settings()
    password = load_database_password(settings)
    return mysql.connector.connect(**settings, password=password, connection_timeout=8)


def test_database_connection(settings, password):
    """Used only on the separate database configuration screen."""
    connection = mysql.connector.connect(**settings, password=password, connection_timeout=8)
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        finally:
            cursor.close()
    finally:
        connection.close()


def password_hash(password: str) -> str:
    if len(password) < 10:
        raise ValueError("Use a password with at least 10 characters.")
    if len(password) > 256:
        raise ValueError("Password is too long (maximum 256 characters).")
    return _PASSWORDS.hash(password)


def add_client(connection, first_name, last_name, organization, email, password):
    email = email.strip().lower()
    hashed = password_hash(password)
    cursor = connection.cursor()
    try:
        cursor.execute("""
            INSERT INTO Client (first_name, last_name, organization, email, password_hash)
            VALUES (%s, %s, %s, %s, %s)
        """, (first_name.strip(), last_name.strip(), organization.strip(), email, hashed))
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


def authenticate_client(connection, email, password):
    """Authenticate with email + password; returns non-sensitive client fields."""
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT client_id, first_name, last_name, organization, email, password_hash
            FROM Client WHERE email = %s LIMIT 1
        """, (email.strip().lower(),))
        record = cursor.fetchone()
    finally:
        cursor.close()

    if not record or not record.get("password_hash"):
        return None
    try:
        valid = _PASSWORDS.verify(record["password_hash"], password)
    except (VerificationError, InvalidHashError):
        return None
    if not valid:
        return None
    record.pop("password_hash", None)
    return record


def get_clients(connection):
    """Non-sensitive directory fields only (kept for backward compatibility)."""
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("SELECT client_id, first_name, last_name, organization, email FROM Client")
        return cursor.fetchall()
    finally:
        cursor.close()


# CREATE WILDFIRE OPERATION
def add_wildfire(connection, fire_name, fire_year, location):
    cursor = connection.cursor()

    query = """
        INSERT INTO Wildfire (fire_name, fire_year, location)
        VALUES (%s, %s, %s)
    """

    try:
        cursor.execute(query, (fire_name, fire_year, location))
        connection.commit()
        return cursor.lastrowid

    except mysql.connector.Error:
        connection.rollback()
        raise

    finally:
        cursor.close()


# READ OPERATION FOR WILDFIRES
def get_wildfires(connection):
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM Wildfire")
        return cursor.fetchall()
    finally:
        cursor.close()


# CREATE OPERATION FOR ANALYSIS
def create_analysis(connection, client_id, wildfire_id,
                    burn_raster_path, elevation_raster_path):

    cursor = connection.cursor()

    query = """
        INSERT INTO Analysis (
            client_id,
            wildfire_id,
            burn_raster_path,
            elevation_raster_path
        )
        VALUES (%s, %s, %s, %s)
    """

    values = (
        client_id,
        wildfire_id,
        burn_raster_path,
        elevation_raster_path
    )

    try:
        cursor.execute(query, values)
        connection.commit()
        return cursor.lastrowid

    except mysql.connector.Error:
        connection.rollback()
        raise

    finally:
        cursor.close()


# READ ANALYSIS FROM DATABASE
def get_analyses(connection, client_id):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT * FROM Analysis
            WHERE client_id = %s
            ORDER BY analysis_date DESC
        """, (client_id,))
        return cursor.fetchall()
    finally:
        cursor.close()


# UPDATE ANALYSIS STATUS OPERATION
def complete_analysis(connection, analysis_id, stats, output_directory):
    cursor = connection.cursor()

    query = """
        UPDATE Analysis
        SET status = 'Completed',
            analyzed_acres = %s,
            hotspot_acres = %s,
            hotspot_percentage = %s,
            average_hotspot_slope = %s,
            maximum_hotspot_slope = %s,
            cluster_count = %s,
            largest_cluster_acres = %s,
            output_directory = %s
        WHERE analysis_id = %s AND status = 'Pending'
    """

    values = (
        stats["analyzed_acres"],
        stats["hotspot_acres"],
        stats["hotspot_percentage"],
        stats["average_hotspot_slope"],
        stats["maximum_hotspot_slope"],
        stats["cluster_count"],
        stats["largest_cluster_acres"],
        output_directory,
        analysis_id
    )

    try:
        cursor.execute(query, values)

        if cursor.rowcount != 1:
            raise ValueError("Pending analysis record not found.")

        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


# UPDATE ANALYSIS FAIL OPERATION
def fail_analysis(connection, analysis_id):
    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE Analysis
            SET status = 'Failed'
            WHERE analysis_id = %s
              AND status = 'Pending'
        """, (analysis_id,))

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()


# DELETE ANALYSIS OPERATION
def delete_analysis(connection, analysis_id, client_id):
    """Delete a saved analysis belonging to the signed-in client."""
    cursor = connection.cursor()

    try:
        cursor.execute("""
            DELETE FROM Analysis
            WHERE analysis_id = %s
              AND client_id = %s
              AND status IN ('Completed', 'Failed')
        """, (analysis_id, client_id))

        deleted = cursor.rowcount == 1
        connection.commit()
        return deleted

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()

