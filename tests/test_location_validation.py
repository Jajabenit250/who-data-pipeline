import unittest
import shutil
import os
from src.validator import DataValidator
from src.models import GhoDataRecord

class TestLocationValidation(unittest.TestCase):
    def setUp(self):
        self.validator = DataValidator()
        self.output_dir = "tests/test_failed_reports"
        
    def tearDown(self):
        if os.path.exists(self.output_dir):
            shutil.rmtree(self.output_dir)

    def test_valid_country(self):
        record = GhoDataRecord(
            Id=1, IndicatorCode="IND1", SpatialDimType="COUNTRY", SpatialDim="KEN",
            ParentLocationCode="AFR", TimeDim=2021, Value="10.0"
        )
        valid, _ = self.validator.validate([record], self.output_dir)
        self.assertEqual(len(valid), 1)

    def test_invalid_numeric_location(self):
        record = GhoDataRecord(
            Id=2, IndicatorCode="IND1", SpatialDimType="COUNTRY", SpatialDim="123",
            ParentLocationCode="AFR", TimeDim=2021, Value="10.0"
        )
        valid, _ = self.validator.validate([record], self.output_dir)
        self.assertEqual(len(valid), 0)
        self.assertIn('invalid_location_numeric', self.validator.invalid_records)
        
        # Check column logging
        failed_item = self.validator.invalid_records['invalid_location_numeric'][0]
        self.assertEqual(failed_item[1], "SpatialDim")

    def test_invalid_country_missing_parent(self):
        record = GhoDataRecord(
            Id=3, IndicatorCode="IND1", SpatialDimType="COUNTRY", SpatialDim="KEN",
            ParentLocationCode=None, TimeDim=2021, Value="10.0"
        )
        valid, _ = self.validator.validate([record], self.output_dir)
        self.assertEqual(len(valid), 0)
        self.assertIn('country_missing_parent', self.validator.invalid_records)
        self.assertEqual(self.validator.invalid_records['country_missing_parent'][0][1], "ParentLocationCode")

    def test_valid_other_types(self):
        # GLOBAL should be valid
        record1 = GhoDataRecord(
            Id=4, IndicatorCode="IND1", SpatialDimType="GLOBAL", SpatialDim="GLOBAL",
            TimeDim=2021, Value="10.0"
        )
        # OTHER should be valid
        record2 = GhoDataRecord(
            Id=5, IndicatorCode="IND1", SpatialDimType="OTHER", SpatialDim="SOME_GROUP",
            TimeDim=2021, Value="10.0"
        )
        
        valid, _ = self.validator.validate([record1, record2], self.output_dir)
        self.assertEqual(len(valid), 2)
        self.assertNotIn('invalid_location_type', self.validator.invalid_records)

    def test_referential_integrity_relaxed(self):
        # Set "official" metadata
        self.validator.set_valid_locations(['KEN', 'UGA'], ['AFR'])
        
        # Valid Country (In Metadata)
        record1 = GhoDataRecord(Id=5, IndicatorCode="I", SpatialDimType="COUNTRY", SpatialDim="KEN", ParentLocationCode="AFR", Value="1")
        
        # Unknown Country (Not in Metadata) -> Should now be VALID (Auto-saved)
        record2 = GhoDataRecord(Id=6, IndicatorCode="I", SpatialDimType="COUNTRY", SpatialDim="USA", ParentLocationCode="AMR", Value="1")
        
        # Unknown Region -> Should now be VALID (Auto-saved)
        record3 = GhoDataRecord(Id=7, IndicatorCode="I", SpatialDimType="REGION", SpatialDim="EUR", Value="1")
        
        valid, _ = self.validator.validate([record1, record2, record3], self.output_dir)
        
        self.assertEqual(len(valid), 3) # ALL 3 should be valid now
        
        # Check that warnings were logged
        self.assertIn('unknown_country_code_warning', self.validator.invalid_records)
        self.assertIn('unknown_region_code_warning', self.validator.invalid_records)

    def test_report_generation(self):
        # Create a mixed batch
        records = [
            GhoDataRecord(Id=1, IndicatorCode="I", SpatialDimType="COUNTRY", SpatialDim="123", Value="1"), # Fail
            GhoDataRecord(Id=2, IndicatorCode="I", SpatialDimType="COUNTRY", SpatialDim="KEN", ParentLocationCode="AFR", Value="1") # Pass
        ]
        self.validator.validate(records, self.output_dir)
        
        # Check if file exists
        files = os.listdir(self.output_dir)
        self.assertTrue(any(f.endswith(".log") for f in files))
        self.assertTrue(any(f.endswith(".json") for f in files))
        
        # Read log file content to verify "Column" header
        log_file = [f for f in files if f.endswith(".log")][0]
        with open(os.path.join(self.output_dir, log_file), 'r') as f:
            content = f.read()
            self.assertIn("Column", content)
            self.assertIn("SpatialDim", content)

if __name__ == '__main__':
    unittest.main()
