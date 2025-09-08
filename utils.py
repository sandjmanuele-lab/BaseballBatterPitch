import pandas as pd
import numpy as np
from datetime import datetime, date

def format_number(value, decimals=2):
    """
    Format a number with specified decimal places, handling NaN values
    """
    if pd.isna(value) or np.isnan(value):
        return "-.---"
    if decimals == 0:
        return f"{value:.0f}"
    elif decimals == 1:
        return f"{value:.1f}"
    elif decimals == 2:
        return f"{value:.2f}"
    elif decimals == 3:
        return f"{value:.3f}"
    else:
        return f"{value:.{decimals}f}"

def get_pitch_type_name(pitch_code):
    """
    Convert pitch type code to readable name
    """
    pitch_names = {
        'FF': 'Four-Seam Fastball',
        'SI': 'Sinker',
        'FC': 'Cutter',
        'SL': 'Slider',
        'CH': 'Changeup',
        'CU': 'Curveball',
        'KC': 'Knuckle Curve',
        'FS': 'Splitter',
        'KN': 'Knuckleball',
        'EP': 'Eephus',
        'PO': 'Pitch Out',
        'IN': 'Intentional Ball',
        'AB': 'Automatic Ball',
        'AS': 'Automatic Strike',
        'UN': 'Unknown'
    }
    
    return pitch_names.get(pitch_code, pitch_code)

def validate_date_range(start_date, end_date):
    """
    Validate that the date range is logical
    """
    if not isinstance(start_date, date) or not isinstance(end_date, date):
        return False
    
    if start_date >= end_date:
        return False
    
    # Check if date range is too large (more than 2 years)
    if (end_date - start_date).days > 730:
        return False
    
    # Check if start date is too old (before 2008 when Statcast started being more reliable)
    if start_date.year < 2008:
        return False
    
    # Check if end date is in the future
    if end_date > date.today():
        return False
    
    return True

def calculate_percentile(value, data_series):
    """
    Calculate the percentile rank of a value within a data series
    """
    if pd.isna(value) or data_series.empty:
        return 0
    
    percentile = (data_series < value).sum() / len(data_series) * 100
    return round(percentile, 1)

def format_stat_comparison(value, league_avg, higher_is_better=True):
    """
    Format a stat with comparison to league average
    """
    if pd.isna(value) or pd.isna(league_avg):
        return format_number(value, 3)
    
    diff = value - league_avg
    
    if higher_is_better:
        if diff > 0:
            return f"{format_number(value, 3)} (+{format_number(diff, 3)})"
        else:
            return f"{format_number(value, 3)} ({format_number(diff, 3)})"
    else:
        if diff < 0:
            return f"{format_number(value, 3)} ({format_number(diff, 3)})"
        else:
            return f"{format_number(value, 3)} (+{format_number(diff, 3)})"

def get_season_date_range(year):
    """
    Get typical season start and end dates for a given year
    """
    # MLB season typically starts late March/early April and ends in October
    start_date = date(year, 3, 28)
    
    if year == datetime.now().year:
        # Current season - use today's date
        end_date = date.today()
    else:
        # Past season - use October 31st
        end_date = date(year, 10, 31)
    
    return start_date, end_date

def clean_player_name(name_input):
    """
    Clean and standardize player name input
    """
    if not name_input:
        return None
    
    # Remove extra whitespace
    name_input = name_input.strip()
    
    # Handle different name formats
    if ',' in name_input:
        # "Last, First" format
        parts = name_input.split(',')
        if len(parts) == 2:
            last_name = parts[0].strip().title()
            first_name = parts[1].strip().title()
            return f"{last_name}, {first_name}"
    else:
        # "First Last" format
        parts = name_input.split()
        if len(parts) >= 2:
            first_name = parts[0].title()
            last_name = ' '.join(parts[1:]).title()
            return f"{last_name}, {first_name}"
    
    return name_input.title()

def create_metric_tooltip(metric_name, value, description):
    """
    Create a tooltip-style description for metrics
    """
    return f"**{metric_name}**: {value}\n\n{description}"

def export_data_to_csv(data, filename):
    """
    Export DataFrame to CSV format for download
    """
    if data is None or data.empty:
        return None
    
    return data.to_csv(index=False)

def get_metric_color(value, good_threshold, great_threshold, higher_is_better=True):
    """
    Get color coding for metrics based on performance thresholds
    """
    if pd.isna(value):
        return 'gray'
    
    if higher_is_better:
        if value >= great_threshold:
            return 'green'
        elif value >= good_threshold:
            return 'orange'
        else:
            return 'red'
    else:
        if value <= great_threshold:
            return 'green'
        elif value <= good_threshold:
            return 'orange'
        else:
            return 'red'
