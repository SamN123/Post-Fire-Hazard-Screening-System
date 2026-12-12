from pathlib import Path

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
    slope_threshold=23,
    database_password=None
):
    connection = connect_database(password=database_password)
    analysis_id = None

    try:
        # Create a Pending record before processing begins.
        analysis_id = create_analysis(
            connection,
            client_id,
            wildfire_id,
            str(wildfire_file),
            str(elevation_file)
        )

        # Run the existing GIS pipeline.
        results = run_analysis(
            wildfire_file,
            elevation_file,
            output_dir,
            wildfire_name,
            slope_threshold
        )

        # Match the pipeline's statistics to the database interface.
        database_stats = results["statistics"].copy()
        database_stats["hotspot_percentage"] = database_stats.pop(
            "hotspot_percent"
        )

        # Store the results and mark the analysis Completed.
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