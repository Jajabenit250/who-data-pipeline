"""
ETL Validation Layer for WHO GHO Data
"""

import logging
from typing import List, Dict, Any, Tuple
from collections import defaultdict
from .models import GhoDataRecord

logger = logging.getLogger(__name__)

class DataValidator:
    """
    Validates extracted WHO GHO data records.
    Acts as a quality assurance step in the ETL pipeline.
    """
    
    def __init__(self):
        # Store tuples of (record, affected_column)
        self.invalid_records: Dict[str, List[Tuple[GhoDataRecord, str]]] = defaultdict(list)
        self.stats = {
            'total_processed': 0,
            'valid_records': 0,
            'invalid_records': 0
        }
        self.valid_countries: set = set()
        self.valid_regions: set = set()

    def set_valid_locations(self, countries: List[str], regions: List[str]):
        """Populate valid location codes from metadata."""
        self.valid_countries = set(countries)
        self.valid_regions = set(regions)

    def validate(self, records: List[GhoDataRecord], output_dir: str = "failed_reports") -> Tuple[List[GhoDataRecord], Dict[str, Any]]:
        """
        Validate a list of records. 
        Returns valid records and a summary report.
        """
        valid_records = []
        self._reset_stats()
        
        for record in records:
            is_valid = True
            self.stats['total_processed'] += 1
            
            # 1. Validation: Value Presence
            if record.numeric_value is None and not record.display_string:
                self._log_issue('missing_value', record, 'NumericValue/Value')
                is_valid = False
            
            # 2. Validation: Logic check on Low/High estimates
            if record.low_estimate is not None and record.high_estimate is not None:
                if record.low_estimate > record.high_estimate:
                    self._log_issue('invalid_range_low_gt_high', record, 'Low/High')
                    pass

            # 3. Validation: Year Logic
            if record.year is not None:
                if record.year < 1900 or record.year > 2100:
                    self._log_issue('implausible_year', record, 'TimeDim')
                    is_valid = False

            # 4. Validation: Date Consistency
            if record.period_start_date and record.period_end_date:
                if record.period_start_date > record.period_end_date:
                    self._log_issue('invalid_period_start_gt_end', record, 'TimeDimensionBegin')
                    is_valid = False

            # 5. Validation: Strict Location Checks
            
            # 5a. Numeric Codes (Invalid Data)
            # "others that have numeric codes looks like invalid data"
            if record.location_code and record.location_code.isdigit():
                self._log_issue('invalid_location_numeric', record, 'SpatialDim')
                is_valid = False
                
            # 5b. Valid Types
            valid_types = {'COUNTRY', 'REGION', 'GLOBAL', 'OTHER'}
            if record.location_type not in valid_types:
                self._log_issue('invalid_location_type', record, 'SpatialDimType')
                is_valid = False
            
            # 5c. Country Parent Constraint
            if record.location_type == 'COUNTRY' and not record.parent_location_code:
                 self._log_issue('country_missing_parent', record, 'ParentLocationCode')
                 is_valid = False

            # 5d. Referential Integrity (Relaxed)
            # Log unknown locations for info but do not reject
            if self.valid_countries and record.location_type == 'COUNTRY':
                if record.location_code not in self.valid_countries:
                     self._log_issue('unknown_country_code_warning', record, 'SpatialDim (Auto-Saved)')
            
            if self.valid_regions and record.location_type == 'REGION':
                if record.location_code not in self.valid_regions:
                     self._log_issue('unknown_region_code_warning', record, 'SpatialDim (Auto-Saved)')

            if is_valid:
                valid_records.append(record)
                self.stats['valid_records'] += 1
            else:
                self.stats['invalid_records'] += 1
        
        if self.stats['invalid_records'] > 0:
            self.save_invalid_records(output_dir)
                
        return valid_records, self.get_report()

    def _log_issue(self, issue_type: str, record: GhoDataRecord, column: str = "Unknown"):
        self.invalid_records[issue_type].append((record, column))

    def _reset_stats(self):
        self.invalid_records.clear()
        self.stats = {
            'total_processed': 0,
            'valid_records': 0,
            'invalid_records': 0
        }
    
    def save_invalid_records(self, output_dir: str):
        """
        Save invalid records to timestamped files (JSON + LOG).
        """
        import json
        import os
        from datetime import datetime
        
        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 1. Save JSON dump
        json_filename = f"{timestamp}_failed_records.json"
        json_path = os.path.join(output_dir, json_filename)
        
        output = {}
        for issue_type, items in self.invalid_records.items():
            # items is list of (record, column)
            records_data = []
            for r, col in items:
                try:
                    d = r.model_dump(by_alias=True)
                except AttributeError:
                    d = r.dict(by_alias=True)
                d['_failure_column'] = col
                records_data.append(d)
            output[issue_type] = records_data
            
        with open(json_path, 'w') as f:
            json.dump(output, f, indent=2)
            
        # 2. Save Log file
        log_filename = f"{timestamp}_validation_report.log"
        log_path = os.path.join(output_dir, log_filename)
        
        with open(log_path, 'w') as f:
            f.write(f"Validation Report - {datetime.now().isoformat()}\n")
            f.write("=" * 80 + "\n\n")
            
            f.write("Statistics:\n")
            f.write("-" * 20 + "\n")
            f.write(f"Total Processed: {self.stats['total_processed']}\n")
            f.write(f"Valid Records:   {self.stats['valid_records']}\n")
            f.write(f"Invalid Records: {self.stats['invalid_records']}\n\n")
            
            f.write("Issues Breakdown:\n")
            f.write("-" * 20 + "\n")
            for issue, items in self.invalid_records.items():
                f.write(f"{issue}: {len(items)} records\n")
            f.write("\n")
            
            f.write("Detailed Error Log:\n")
            f.write(f"{'Issue Type':<30} | {'Column':<20} | {'ID':<10} | {'Loc':<8} | {'Value'}\n")
            f.write("-" * 100 + "\n")
            
            for issue, items in self.invalid_records.items():
                for record, col in items:
                    rec_id = getattr(record, 'record_id', 'Unknown')
                    loc = getattr(record, 'location_code', 'Unknown')
                    val = record.display_string or record.numeric_value or "None"
                    
                    f.write(f"{issue:<30} | {col:<20} | {str(rec_id):<10} | {str(loc):<8} | {val}\n")

        logger.info(f"Saved validation output to {output_dir}/ as {timestamp}_*")

    def get_report(self) -> Dict[str, Any]:
        """
        Return a summary of validation results.
        """
        return {
            'statistics': self.stats,
            'issues_breakdown': {k: len(v) for k, v in self.invalid_records.items()},
            # We don't return full invalid records in report to avoid massive dumps, 
            # but they remain in self.invalid_records if needed for debugging
        }
