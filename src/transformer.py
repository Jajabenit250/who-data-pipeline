"""
Data Transformer
Transform and validate WHO data for loading.
"""

import logging
from typing import List, Dict, Any, Tuple
from .models import GhoDataRecord
from .validator import DataValidator

logger = logging.getLogger(__name__)

class DataTransformer:
    """
    Transforms raw WHO GHO data into a structured format for loading.
    """
    
    WHO_REGION_CODES = {'AFR', 'AMR', 'SEAR', 'EUR', 'EMR', 'WPR', 'GLOBAL', 'OTHER'}

    def __init__(self):
        self.validator = DataValidator()

    def set_metadata(self, countries: List[str], regions: List[str]):
        """Pass valid location codes to validator."""
        self.validator.set_valid_locations(countries, regions)
        
    def transform(self, records: List[GhoDataRecord]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Transform raw records into database-ready structures.
        """
        logger.info(f"Transforming {len(records)} records...")
        
        # 1. Validate
        valid_records, report = self.validator.validate(records)
        
        if not valid_records:
            return {'locations': [], 'indicators': [], 'observations': []}

        locations_map = {}
        indicators_map = {}
        observations = []
        
        for record in valid_records:
            # --- 1. Map Enums & Dimensions ---
            
            # Sex Mapping
            sex_enum = 'UNK'
            if record.dimension_1_type == 'SEX':
                sex_enum = self._map_sex(record.dimension_1_code)
                
            # --- Location Recovery Logic ---
            # 1. Force Region if recognized code
            if record.location_code in self.WHO_REGION_CODES:
                record.location_type = 'REGION'
            elif record.location_code == 'GLOBAL':
                record.location_type = 'GLOBAL'
                
            # 2. Normalize / Default Location Type
            valid_types = {'COUNTRY', 'REGION', 'GLOBAL', 'OTHER'}
            if record.location_type not in valid_types:
                 record.location_type = 'OTHER'

            # 3. Handle Parent for Countries
            parent = record.parent_location_code
            if record.location_type == 'COUNTRY' and not parent:
                parent = 'OTHER'
            
            # --- 2. Build Objects ---
            
            # Location Dimension (SpatialDim)
            if record.location_code and record.location_code not in locations_map:
                locations_map[record.location_code] = {
                    'code': record.location_code,
                    'name': record.location_code, # Placeholder
                    'location_type': record.location_type,
                    'parent_code': parent
                }
            
            # Indicator Dimension
            if record.indicator_code not in indicators_map:
                indicators_map[record.indicator_code] = {
                    'indicator_code': record.indicator_code,
                    'indicator_name': record.indicator_code
                }
            
            # Observation Fact
            obs = {
                'indicator_code': record.indicator_code,
                'location_code': record.location_code,
                
                # Time
                'year': record.year,
                'period_start_date': record.period_start_date.split('T')[0] if record.period_start_date else None,
                'period_end_date': record.period_end_date.split('T')[0] if record.period_end_date else None,
                
                # Dimensions
                'sex': sex_enum,
                'category_1': record.dimension_1_type,
                'category_1_value': record.dimension_1_code,
                'category_2': record.dimension_2_type,
                'category_2_value': record.dimension_2_code,
                
                # Metrics
                'numeric_value': record.numeric_value,
                'low': record.low_estimate,
                'high': record.high_estimate,
                'display_value': record.display_string,
                
                'comment': record.comments
            }
            observations.append(obs)
            
        logger.info(f"Transformation produced: {len(locations_map)} locations, {len(observations)} observations.")
        
        return {
            'locations': list(locations_map.values()),
            'indicators': list(indicators_map.values()),
            'observations': observations
        }

    def _map_region(self, code: str) -> str:
        """Map API region codes to DB Enum."""
        if not code: return 'OTHER'
        return code if code in self.WHO_REGION_CODES else 'OTHER'

    def _map_sex(self, code: str) -> str:
        """Map API sex codes to DB Enum."""
        if not code: return 'UNK'
        mapping = {
            'SEX_MLE': 'MLE',
            'MLE': 'MLE',
            'SEX_FMLE': 'FMLE',
            'FMLE': 'FMLE',
            'SEX_BTSX': 'BTSX',
            'BTSX': 'BTSX'
        }
        return mapping.get(code, 'UNK')
