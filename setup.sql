-- WHO GHO Database Schema
-- Optimized for UUIDs and strict typing.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- -----------------------------------------------------------------------------
-- Cleanup
-- -----------------------------------------------------------------------------
DROP TABLE IF EXISTS observations CASCADE;
DROP TABLE IF EXISTS locations CASCADE;
DROP TABLE IF EXISTS indicators CASCADE;
DROP TABLE IF EXISTS dimensions CASCADE;
DROP TYPE IF EXISTS sex_enum CASCADE;

-- -----------------------------------------------------------------------------
-- Type Definitions
-- -----------------------------------------------------------------------------
CREATE TYPE sex_enum AS ENUM (
    'MLE',  -- Male
    'FMLE', -- Female
    'BTSX', -- Both sexes
    'UNK'   -- Unknown
);

-- -----------------------------------------------------------------------------
-- Tables
-- -----------------------------------------------------------------------------

-- 1. Locations (Spatial Dimension)
CREATE TABLE locations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    location_type VARCHAR(50),      -- e.g., 'COUNTRY', 'REGION'
    parent_id UUID REFERENCES locations(id),
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Indicators (Metadata)
CREATE TABLE indicators (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    indicator_code VARCHAR(50) NOT NULL UNIQUE,
    indicator_name VARCHAR(500) NOT NULL,
    last_scraped_at TIMESTAMP,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Dimensions (Generic Metadata)
CREATE TABLE dimensions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code VARCHAR(50) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Observations (Fact Table)
CREATE TABLE observations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- Relationships
    indicator_id UUID REFERENCES indicators(id) NOT NULL,
    location_id UUID REFERENCES locations(id) NOT NULL,
    
    -- Denormalized Codes (for debugging/query convenience)
    indicator_code VARCHAR(50) NOT NULL,
    location_code VARCHAR(50) NOT NULL,
    
    -- Time Dimension
    year INTEGER,
    period_start_date DATE,
    period_end_date DATE,
    
    -- Disaggregation
    sex sex_enum,
    
    -- Dynamic Dimensions
    category_1_id UUID REFERENCES dimensions(id),
    category_1 VARCHAR(50),       -- e.g., "AGEGROUP"
    category_1_value VARCHAR(50), -- e.g., "AGRP0-4"
    
    category_2_id UUID REFERENCES dimensions(id),
    category_2 VARCHAR(50),       -- e.g., "RESIDENCE"
    category_2_value VARCHAR(50), -- e.g., "RURAL"
    
    -- Metrics
    numeric_value NUMERIC(20, 10),
    low NUMERIC(20, 10),
    high NUMERIC(20, 10),
    display_value VARCHAR(100), 
    
    comment TEXT,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    UNIQUE(indicator_id, location_id, year, sex, category_1_value, category_2_value)
);

-- -----------------------------------------------------------------------------
-- Indexes
-- -----------------------------------------------------------------------------
CREATE INDEX idx_locations_code ON locations(code);
CREATE INDEX idx_indicators_code ON indicators(indicator_code);

CREATE INDEX idx_observations_indicator_id ON observations(indicator_id);
CREATE INDEX idx_observations_location_id ON observations(location_id);
CREATE INDEX idx_observations_year ON observations(year);

-- Speed up duplicate checks
CREATE INDEX idx_observations_dedup ON observations(indicator_id, location_id, year);
