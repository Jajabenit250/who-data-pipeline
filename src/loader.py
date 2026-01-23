"""
Data Loader
Loads transformed data into PostgreSQL.
"""

import logging
import psycopg2
from psycopg2.extras import execute_batch
from typing import Dict, List, Any
from .config import config

logger = logging.getLogger(__name__)

class DataLoader:
    """Load data into PostgreSQL database"""
    
    # Default Config from config module
    DB_CONFIG = config.db_config
    
    def __init__(self, db_config: Dict[str, Any] = None):
        if db_config:
            self.DB_CONFIG.update(db_config)
        self.conn = None
    
    def _get_connection(self):
        """Get database connection"""
        if self.conn is None or self.conn.closed:
            try:
                self.conn = psycopg2.connect(**self.DB_CONFIG)
                self.conn.autocommit = False
            except Exception as e:
                logger.error(f"DB Connection failed: {e}")
                raise
        return self.conn
    
    def load(self, data: Dict[str, List[Dict[str, Any]]]):
        """
        Load transformed data into database.
        Arg: data dict with keys: 'locations', 'indicators', 'observations'
        """
        logger.info("Starting data load...")
        conn = self._get_connection()
        
        try:
            # 1. Load Dimensions
            self._upsert_locations(conn, data['locations'])
            self._upsert_indicators(conn, data['indicators'])
            
            # 2. Load Facts
            self._upsert_observations(conn, data['observations'])
            
            conn.commit()
            logger.info("Data load committed successfully.")
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Data load failed: {e}")
            raise
    
    def _upsert_locations(self, conn, locations: List[Dict]):
        if not locations: 
            return
        
        # Sort locations to ensure REGION/GLOBAL inserted before COUNTRY to satisfy self-referential FKs
        def sort_key(loc):
             t = loc.get('location_type', '').upper()
             if t == 'GLOBAL': return 0
             if t == 'REGION': return 1
             return 2 
             
        locations.sort(key=sort_key)


        query = """
            INSERT INTO locations (code, name, location_type)
            VALUES (%s, %s, %s)
            ON CONFLICT (code) 
            DO UPDATE SET 
                name = CASE 
                        WHEN EXCLUDED.name != EXCLUDED.code THEN EXCLUDED.name 
                        ELSE locations.name 
                       END,
                location_type = COALESCE(EXCLUDED.location_type, locations.location_type),
                updated_at = CURRENT_TIMESTAMP
        """
        # First Upsert: Ensure records exist (ignore parent_id for now)
        tuples = [(l['code'], l['name'], l.get('location_type')) for l in locations]
        
        cursor = conn.cursor()
        execute_batch(cursor, query, tuples)
        
        # Second Pass: Update Parent IDs
        update_query = """
            UPDATE locations 
            SET parent_id = (SELECT id FROM locations WHERE code = %s)
            WHERE code = %s AND %s IS NOT NULL
        """
        update_tuples = [(l.get('parent_code'), l['code'], l.get('parent_code')) for l in locations if l.get('parent_code')]
        
        if update_tuples:
            execute_batch(cursor, update_query, update_tuples)
            
        logger.info(f"Upserted {len(tuples)} locations.")
        cursor.close()

    def _upsert_indicators(self, conn, indicators: List[Dict]):
        if not indicators:
            return

        query = """
            INSERT INTO indicators (indicator_code, indicator_name)
            VALUES (%s, %s)
            ON CONFLICT (indicator_code) 
            DO UPDATE SET indicator_name = EXCLUDED.indicator_name, updated_at = CURRENT_TIMESTAMP
        """
        tuples = [(i['indicator_code'], i['indicator_name']) for i in indicators]
        
        cursor = conn.cursor()
        execute_batch(cursor, query, tuples)
        logger.info(f"Upserted {len(tuples)} indicators.")
        cursor.close()

    def _upsert_observations(self, conn, observations: List[Dict]):
        if not observations:
            return

    def load_metadata(self, dimensions: List[Dict]):
        """Load metadata (dimensions) into DB."""
        conn = self._get_connection()
        try:
            self._upsert_dimensions(conn, dimensions)
            conn.commit()
            logger.info("Metadata loaded successfully.")
        except Exception as e:
            conn.rollback()
            logger.error(f"Metadata load failed: {e}")
            raise

    def _upsert_dimensions(self, conn, dimensions: List[Dict]):
        if not dimensions:
            return

        query = """
            INSERT INTO dimensions (code, title)
            VALUES (%s, %s)
            ON CONFLICT (code) 
            DO UPDATE SET title = EXCLUDED.title, updated_at = CURRENT_TIMESTAMP
        """
        tuples = [(d['code'], d['title']) for d in dimensions]
        
        cursor = conn.cursor()
        execute_batch(cursor, query, tuples)
        logger.info(f"Upserted {len(tuples)} unique dimensions.")
        cursor.close()

    def _upsert_observations(self, conn, observations: List[Dict]):
        if not observations:
            return

        # We look up the UUIDs for location, indicator, and dimensions
        query = """
            INSERT INTO observations 
            (
                indicator_id, location_id,
                indicator_code, location_code, year, 
                period_start_date, period_end_date,
                sex, 
                category_1_id, category_1, category_1_value, 
                category_2_id, category_2, category_2_value,
                numeric_value, low, high, display_value, 
                comment
            )
            VALUES (
                (SELECT id FROM indicators WHERE indicator_code = %s),
                (SELECT id FROM locations WHERE code = %s),
                %s, %s, %s, %s, %s, %s, 
                (SELECT id FROM dimensions WHERE code = %s), %s, %s,
                (SELECT id FROM dimensions WHERE code = %s), %s, %s,
                %s, %s, %s, %s, %s
            )
            ON CONFLICT (indicator_id, location_id, year, sex, category_1_value, category_2_value)
            DO UPDATE SET 
                numeric_value = EXCLUDED.numeric_value,
                low = EXCLUDED.low,
                high = EXCLUDED.high,
                display_value = EXCLUDED.display_value,
                comment = EXCLUDED.comment,
                updated_at = CURRENT_TIMESTAMP
        """
        tuples = [
            (
                o['indicator_code'], # For Indicator Lookup
                o['location_code'],  # For Location Lookup
                o['indicator_code'], 
                o['location_code'],   
                o['year'], 
                o.get('period_start_date'),
                o.get('period_end_date'),
                o.get('sex', 'UNK'),
                 
                o.get('category_1'), # For Dim1 Lookup
                o.get('category_1'),
                o.get('category_1_value'),
                
                o.get('category_2'), # For Dim2 Lookup
                o.get('category_2'),
                o.get('category_2_value'),
                
                o['numeric_value'], 
                o['low'], 
                o['high'], 
                o['display_value'],
                o['comment']
            ) 
            for o in observations
        ]
        
        cursor = conn.cursor()
        execute_batch(cursor, query, tuples, page_size=1000)
        logger.info(f"Upserted {len(tuples)} observations with UUID resolution.")
        cursor.close()

    def get_last_scraped(self, indicator_code: str):
        """Get the last scraped timestamp for an indicator."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT last_scraped_at FROM indicators WHERE indicator_code = %s", (indicator_code,))
        row = cursor.fetchone()
        cursor.close()
        return row[0] if row else None

    def update_last_scraped(self, indicator_code: str, timestamp):
        """Update the last scraped timestamp."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE indicators SET last_scraped_at = %s WHERE indicator_code = %s",
            (timestamp, indicator_code)
        )
        conn.commit()
        cursor.close()
    
    def __del__(self):
        if self.conn and not self.conn.closed:
            self.conn.close()
