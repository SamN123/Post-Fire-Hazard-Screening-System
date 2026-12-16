# Connects the wildfire analysis pipeline to the MySQL database
from src.database import (
    connect_database,
    create_analysis,
    complete_analysis,
    fail_analysis,
)

from src.pipeline_select import run_analysis


def execute_analysis(
    client_id,
    wildfire_id,
    wildfire_file,
    elevation_file,
    output_dir,
    wildfire_name,
    slope_threshold=23
):
    
    connection = connect_database()
    analysis_id = None

    try:
        
        analysis_id = create_analysis(
            connection,
            client_id,
            wildfire_id,
            str(wildfire_file),
            str(elevation_file)
        )

        
        results = run_analysis(
            wildfire_file,
            elevation_file,
            output_dir,
            wildfire_name,
            slope_threshold
        )

        # Rename hotspot_percent to match the database column
        database_stats = results["statistics"].copy()
        database_stats["hotspot_percentage"] = database_stats.pop(
            "hotspot_percent"
        )

        # Store results and mark the analysis completed
        complete_analysis(
            connection,
            analysis_id,
            database_stats,
            str(output_dir)
        )

        results["analysis_id"] = analysis_id
        return results

    except Exception:
        if analysis_id is not None:
            try:
                fail_analysis(connection, analysis_id)
            except Exception:
                pass
        raise

    finally:
        connection.close()
