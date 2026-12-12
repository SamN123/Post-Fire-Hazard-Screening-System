import mysql.connector
from getpass import getpass

def connect_database(password=None):
    if password is None:
        password = getpass("Enter MySQL password: ")

    connection = mysql.connector.connect(
        host="localhost",
        port=3307,
        user="root",
        password=password,
        database="senior_design"
    )
    return connection

# CREATE CLIENT OPERATION 
def add_client(connection, first_name, last_name, organization, email):
    cursor = connection.cursor()

    query = """
        INSERT INTO Client (first_name, last_name, organization, email)
        VALUES (%s, %s, %s, %s)
    """

    values = (first_name, last_name, organization, email)

    try:
        cursor.execute(query, values)
        connection.commit()

        print("Client added successfully!")
        return cursor.lastrowid

    except mysql.connector.Error:
        connection.rollback()
        raise

    finally:
        cursor.close()

#READ OPERATION FOR CLIENTS 
def get_clients(connection):
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM Client")
        return cursor.fetchall()
    finally:
        cursor.close()

#CREATE WILDFIRE OPERATION 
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

#READ OPERATION FOR WILDFIRES 
def get_wildfires(connection):
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM Wildfire")
        return cursor.fetchall()
    finally:
        cursor.close()

#CREATE OPERATION FOR ANALYSIS  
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

#READ ANALYSIS FROM DATABASE 
def get_analyses(connection):
    cursor = connection.cursor(dictionary=True)

    try:
        query = """
            SELECT *
            FROM Analysis
            ORDER BY analysis_date DESC
        """

        cursor.execute(query)
        return cursor.fetchall()

    finally:
        cursor.close()

#UPDATE ANALYSIS STATUS OPERATION 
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

#UPDATE ANALYSIS FAIL OPERATION 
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


# if __name__ == "__main__":
#     try:
#         db = connect_database()

#         if db.is_connected():
#             print("Successfully connected to MySQL!")

#             cursor = db.cursor()
#             cursor.execute("SHOW TABLES")

#             print("\nExisting tables:")
#             for table in cursor:
#                 print(table[0])

#             cursor.close()

#         db.close()

#     except mysql.connector.Error as error:
#         print("Database connection failed:", error)


#CRUD TEST OPERATION 
if __name__ == "__main__":
    db = connect_database()

    sample_stats = {
        "analyzed_acres": 1484.49,
        "hotspot_acres": 66.27,
        "hotspot_percentage": 4.4644,
        "average_hotspot_slope": 31.868,
        "maximum_hotspot_slope": 43.105,
        "cluster_count": 14,
        "largest_cluster_acres": 47.5925
    }

    complete_analysis(
        db,
        analysis_id=1,
        stats=sample_stats,
        output_directory="Results/Garden"
    )

    print("Analysis updated successfully!")
    db.close()