"""
WHO GHO ETL Pipeline Orchestrator
"""

import logging
import argparse
import sys
import json
import os
from datetime import datetime
from .extractor import WhoGhoExtractor
from .transformer import DataTransformer
from .loader import DataLoader
from .models import GhoDataRecord

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("etl_pipeline.log")
    ]
)
logger = logging.getLogger("ETL_Pipeline")

class ETLPipeline:
    
    def __init__(self):
        self.extractor = WhoGhoExtractor()
        self.transformer = DataTransformer()
        self.loader = DataLoader()
        
    def run(self, indicator_code: str, start_year: int = None, end_year: int = None, force_full: bool = False):
        """
        Run the full ETL process for a specific indicator.
        """
        # Determine incremental logic from DB
        min_updated_at = None
        
        if not force_full and not start_year:
            # Check DB for last scraped date
            try:
                last_run = self.loader.get_last_scraped(indicator_code)
                if last_run:
                    min_updated_at = last_run
                    logger.info(f"Incremental Run: Fetching data updated since {min_updated_at}")
            except Exception as e:
                logger.warning(f"Could not fetch last state from DB: {e}. Running full load.")
        
        term = f"Years: {start_year}-{end_year}" if start_year else f"Incremental: {min_updated_at}"
        logger.info(f"Starting ETL for {indicator_code} ({term})")
        
        try:
            # 1. Extract (Streaming)
            logger.info("--- Phase 1 & 2 & 3: Extract, Transform, Load (Streaming) ---")
            
            total_records = 0
            total_observations = 0
            
            # Use generator to stream pages
            record_stream = self.extractor.get_data_typed_pages(
                indicator_code, 
                start_year=start_year, 
                end_year=end_year,
                min_updated_at=min_updated_at
            )
            
            has_data = False
            
            # We track max date across all batches
            max_date_str = None

            for i, raw_batch in enumerate(record_stream):
                has_data = True
                batch_size = len(raw_batch)
                total_records += batch_size
                logger.info(f"Processing Batch {i+1} ({batch_size} records)...")
                
                # Check for max date in this batch
                for r in raw_batch:
                    if r.last_updated_at:
                        if not max_date_str or r.last_updated_at > max_date_str:
                            max_date_str = r.last_updated_at
                
                # Transform
                transformed_batch = self.transformer.transform(raw_batch)
                
                # Load
                self.loader.load(transformed_batch)
                total_observations += len(transformed_batch['observations'])

            if not has_data:
                logger.warning("No new data found. Pipeline finished.")
                return

            logger.info(f"Total Extracted: {total_records} records.")
            logger.info(f"Total Loaded: {total_observations} observations.")
            
            # Save state on success
            new_state_time = datetime.now()
            if max_date_str:
                try:
                    new_state_time = max_date_str
                except Exception:
                    pass
            
            self.loader.update_last_scraped(indicator_code, new_state_time)
            logger.info(f"Updated last_scraped_at for {indicator_code} to {new_state_time}")
            
            logger.info("ETL Pipeline completed successfully.")
            
        except Exception as e:
            logger.error(f"ETL Pipeline Failed: {e}", exc_info=True)
            raise

    def run_batch(self, start_year: int = None, end_year: int = None, force_full: bool = False):
        """
        Fetch ALL indicators and run ETL for each.
        """
        logger.info("Fetching list of ALL indicators from API...")
        try:
            indicators = self.extractor.get_indicators_typed()
            total = len(indicators)
            logger.info(f"Found {total} indicators. Starting batch processing...")
            
            for i, ind in enumerate(indicators, 1):
                try:
                    logger.info(f"[{i}/{total}] Processing Indicator: {ind.indicator_code} - {ind.indicator_name}")
                    self.run(ind.indicator_code, start_year, end_year, force_full)
                except Exception as e:
                    logger.error(f"Failed to process indicator {ind.indicator_code}: {e}")
                    # Continue to next indicator
                    continue
                    
            logger.info("Batch processing completed.")
            
        except Exception as e:
            logger.error(f"Failed to fetch indicators list: {e}")
            raise

    def refresh_metadata(self):
        """Fetch and load all Metadata (Dimensions & Locations)."""
        logger.info("Refreshing Metadata...")
        try:
            # 1. Dimensions
            logger.info("Fetching Dimensions definitions...")
            dimensions = self.extractor.get_dimensions_typed()
            dim_dicts = [d.dict(by_alias=False) for d in dimensions]
            self.loader.load_metadata(dim_dicts)
            
            # 2. Locations (Spatial Dimensions)
            logger.info("Fetching Location definitions...")
            locations = []
            country_codes = []
            region_codes = []
            
            # We fetch standard spatial dimensions. 
            spatial_dims = ["REGION", "COUNTRY"] 
            
            # Ensure 'OTHER' and 'GLOBAL' exist for fallbacks/standards
            special_locations = [
                {'code': 'OTHER', 'name': 'Other / Unknown', 'type': 'OTHER'},
                {'code': 'GLOBAL', 'name': 'Global', 'type': 'GLOBAL'}
            ]
            
            for loc in special_locations:
                locations.append({
                    'code': loc['code'],
                    'name': loc['name'],
                    'location_type': loc['type'],
                    'parent_code': None
                })
                region_codes.append(loc['code'])
            
            for dim_code in spatial_dims:
                try:
                    vals = self.extractor.get_dimension_values(dim_code)
                    logger.info(f"Loaded {len(vals)} locations for dimension {dim_code}")
                    
                    for v in vals:
                        code = v.get('Code')
                        locations.append({
                            'code': code,
                            'name': v.get('Title'),
                            'location_type': v.get('Dimension', dim_code), 
                            'parent_code': v.get('ParentCode')
                        })
                        
                        if v.get('Dimension', dim_code) == "COUNTRY":
                            country_codes.append(code)
                        elif v.get('Dimension', dim_code) == "REGION":
                            region_codes.append(code)
                            
                except Exception as e:
                    logger.error(f"Error fetching locations for {dim_code}: {e}")
                    
            # Load Locations
            self.loader.load({'locations': locations, 'indicators': [], 'observations': []})
            
            # Update Transformer/Validator with Source of Truth
            self.transformer.set_metadata(country_codes, region_codes)
            logger.info(f"Updated Validator with {len(country_codes)} countries and {len(region_codes)} regions.")
            
            logger.info("Metadata refreshed successfully.")
            
        except Exception as e:
            logger.error(f"Failed to refresh metadata: {e}")
            pass

def main():
    parser = argparse.ArgumentParser(description="WHO GHO ETL Pipeline")
    parser.add_argument("--indicator", type=str, help="Indicator Code (e.g. WHOSIS_000001)")
    parser.add_argument("--all", action="store_true", help="Run for ALL indicators available in API")
    parser.add_argument("--year", type=int, help="Specific year to extract")
    parser.add_argument("--start_year", type=int, help="Start year")
    parser.add_argument("--end_year", type=int, help="End year")
    parser.add_argument("--force", action="store_true", help="Force full extraction (ignore state)")
    
    args = parser.parse_args()
    
    if not args.indicator and not args.all:
        print("Error: Must specify either --indicator or --all")
        parser.print_help()
        sys.exit(1)
    
    # Logic to handle year arguments
    s_year = args.start_year
    e_year = args.end_year
    if args.year:
        s_year = args.year
        e_year = args.year
    
    pipeline = ETLPipeline()
    
    # Always refresh metadata at start
    pipeline.refresh_metadata()
    
    if args.all:
        pipeline.run_batch(start_year=s_year, end_year=e_year, force_full=args.force)
    else:
        pipeline.run(args.indicator, start_year=s_year, end_year=e_year, force_full=args.force)

if __name__ == "__main__":
    main()
