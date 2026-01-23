"""
Data Models for WHO GHO OData API Responses
Refactored with explanatory field names.
"""

from typing import Optional, Any
from pydantic import BaseModel, Field

class GhoDimension(BaseModel):
    """
    Model for WHO GHO Dimension.
    Endpoint: /api/Dimension
    """
    code: str = Field(..., alias='Code')
    title: str = Field(..., alias='Title')
    
    class Config:
        extra = "ignore"
        populate_by_name = True

class GhoDimensionValue(BaseModel):
    """
    Model for WHO GHO Dimension Value.
    Endpoint: /api/DIMENSION/{code}/DimensionValues
    """
    code: str = Field(..., alias='Code')
    title: str = Field(..., alias='Title')
    dimension_code: str = Field(..., alias='Dimension')
    parent_dimension: Optional[str] = Field(None, alias='ParentDimension')
    parent_code: Optional[str] = Field(None, alias='ParentCode')
    parent_title: Optional[str] = Field(None, alias='ParentTitle')
    
    class Config:
        extra = "ignore"
        populate_by_name = True

class GhoIndicator(BaseModel):
    """
    Model for WHO GHO Indicator.
    Endpoint: /api/Indicator
    """
    indicator_code: str = Field(..., alias='IndicatorCode')
    indicator_name: str = Field(..., alias='IndicatorName')
    language: str = Field(..., alias='Language')
    
    class Config:
        extra = "ignore"
        populate_by_name = True

class GhoDataRecord(BaseModel):
    """
    Model for WHO GHO Data Record.
    Endpoint: /api/{indicator_code}
    """
    record_id: int = Field(..., alias='Id')
    indicator_code: str = Field(..., alias='IndicatorCode')
    
    # Spatial / Location Dimensions
    location_type: str = Field(..., alias='SpatialDimType')
    location_code: str = Field(..., alias='SpatialDim')
    parent_location_code: Optional[str] = Field(None, alias='ParentLocationCode')
    parent_location_name: Optional[str] = Field(None, alias='ParentLocation')
    
    # Time Dimensions
    time_period_type: Optional[str] = Field(None, alias='TimeDimType')
    year: Optional[int] = Field(None, alias='TimeDim')
    time_period_string: Optional[str] = Field(None, alias='TimeDimensionValue')
    period_start_date: Optional[str] = Field(None, alias='TimeDimensionBegin')
    period_end_date: Optional[str] = Field(None, alias='TimeDimensionEnd')
    
    # Disaggregation Dimensions (e.g. Sex, Age Group)
    dimension_1_type: Optional[str] = Field(None, alias='Dim1Type')
    dimension_1_code: Optional[str] = Field(None, alias='Dim1')
    dimension_2_type: Optional[str] = Field(None, alias='Dim2Type')
    dimension_2_code: Optional[str] = Field(None, alias='Dim2')
    dimension_3_type: Optional[str] = Field(None, alias='Dim3Type')
    dimension_3_code: Optional[str] = Field(None, alias='Dim3')
    
    # Data Values
    display_string: Optional[str] = Field(None, alias='Value') # e.g. "64.3 [62.8-65.4]"
    numeric_value: Optional[float] = Field(None, alias='NumericValue')
    low_estimate: Optional[float] = Field(None, alias='Low')
    high_estimate: Optional[float] = Field(None, alias='High')
    
    comments: Optional[str] = Field(None, alias='Comments')
    last_updated_at: Optional[str] = Field(None, alias='Date')
    
    class Config:
        extra = "ignore"
        populate_by_name = True
