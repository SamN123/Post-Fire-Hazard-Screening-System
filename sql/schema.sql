
-- Senior Design: Post-Fire Hazard Screening System
-- Includes Client Password Authentication (advanced features)

CREATE DATABASE IF NOT EXISTS senior_design;
USE senior_design;


-- ==========================================
-- 1. Client Table
-- ==========================================

CREATE TABLE Client (
    client_id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    organization VARCHAR(100),
    email VARCHAR(150) NOT NULL UNIQUE,

    -- Password authentication
    password_hash VARCHAR(255) NOT NULL
);


-- ==========================================
-- 2. Wildfire Table
-- ==========================================

CREATE TABLE Wildfire (
    wildfire_id INT AUTO_INCREMENT PRIMARY KEY,
    fire_name VARCHAR(100) NOT NULL,
    fire_year SMALLINT UNSIGNED NOT NULL,
    location VARCHAR(150),

    CONSTRAINT chk_fire_year
        CHECK (fire_year BETWEEN 1900 AND 2100)
);


-- ==========================================
-- 3. Analysis Table
-- ==========================================

CREATE TABLE Analysis (
    analysis_id INT AUTO_INCREMENT PRIMARY KEY,
    client_id INT NOT NULL,
    wildfire_id INT NOT NULL,

    analysis_date DATETIME NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    status ENUM('Pending', 'Completed', 'Failed')
        NOT NULL DEFAULT 'Pending',

    -- Input files
    burn_raster_path VARCHAR(500),
    elevation_raster_path VARCHAR(500),

    -- Analysis parameters
    slope_threshold DECIMAL(5,2) NOT NULL DEFAULT 23.00,
    burn_severity_classes VARCHAR(50)
        NOT NULL DEFAULT '3,4',

    -- Results
    analyzed_acres DECIMAL(15,3),
    hotspot_acres DECIMAL(15,3),
    hotspot_percentage DECIMAL(6,3),
    average_hotspot_slope DECIMAL(5,2),
    maximum_hotspot_slope DECIMAL(5,2),
    cluster_count INT UNSIGNED,
    largest_cluster_acres DECIMAL(15,3),

    -- Output location
    output_directory VARCHAR(500),

    -- Foreign key relationships
    CONSTRAINT fk_analysis_client
        FOREIGN KEY (client_id)
        REFERENCES Client(client_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    CONSTRAINT fk_analysis_wildfire
        FOREIGN KEY (wildfire_id)
        REFERENCES Wildfire(wildfire_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,

    -- Data validation
    CONSTRAINT chk_slope_threshold
        CHECK (slope_threshold BETWEEN 0 AND 90),

    CONSTRAINT chk_hotspot_percentage
        CHECK (hotspot_percentage BETWEEN 0 AND 100),

    CONSTRAINT chk_analyzed_acres
        CHECK (analyzed_acres >= 0),

    CONSTRAINT chk_hotspot_acres
        CHECK (hotspot_acres >= 0),

    CONSTRAINT chk_largest_cluster
        CHECK (largest_cluster_acres >= 0),

    CONSTRAINT chk_average_slope
        CHECK (average_hotspot_slope BETWEEN 0 AND 90),

    CONSTRAINT chk_maximum_slope
        CHECK (maximum_hotspot_slope BETWEEN 0 AND 90),

    -- Secondary indexes
    INDEX idx_analysis_client (client_id),
    INDEX idx_analysis_wildfire (wildfire_id),
    INDEX idx_analysis_date (analysis_date)
);


-- ==========================================
-- Verify database structure
-- ==========================================

SHOW TABLES;

DESCRIBE Client;
DESCRIBE Wildfire;
DESCRIBE Analysis;
