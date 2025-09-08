# MLB Batter vs Pitcher Analytics

## Overview

This is a Streamlit web application that provides comprehensive MLB matchup analytics between batters and pitchers. The application leverages Baseball Savant data (via pybaseball) and MLB Stats API to deliver detailed performance metrics, pitch analysis, and advanced offensive statistics. 

The app offers three analysis modes:
- **Batter vs Specific Pitcher's Arsenal**: Shows how a batter performs against the types of pitches a specific pitcher typically throws (rather than direct head-to-head matchups)
- **Batter vs All Pitchers**: Comprehensive season analysis for a batter against all opponents  
- **Pitcher vs All Batters**: Pitching performance analysis showing results against all batters faced

Users can search for specific players, analyze pitch mix data, and explore batting/pitching performance with visual charts and statistical breakdowns.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: Streamlit web framework for rapid dashboard development
- **Layout**: Wide layout with expandable sidebar for parameter selection
- **Visualization**: Plotly Express and Plotly Graph Objects for interactive charts and subplots
- **State Management**: Streamlit's native session state and caching mechanisms

### Application Structure
- **Modular Design**: Separated into distinct modules for data loading, metrics calculation, and utilities
- **Caching Strategy**: Uses `@st.cache_resource` for class instances and `@st.cache_data` with TTL for API responses
- **Error Handling**: Graceful degradation with user-friendly error messages for missing dependencies

### Data Processing Pipeline
- **Data Sources**: Baseball Savant Statcast data and MLB Stats API
- **Player Lookup**: Flexible name parsing supporting "Last, First" and "First Last" formats
- **Metrics Engine**: Advanced baseball statistics calculation including ISO, barrel rate, and Statcast metrics
- **Data Validation**: Date range validation and data integrity checks

### Performance Optimization
- **Caching Layers**: Multi-level caching for API responses (1 hour TTL) and resource initialization
- **Lazy Loading**: Data fetched only when needed based on user selections
- **Warning Suppression**: Filtered warnings to maintain clean user interface

## External Dependencies

### Core Libraries
- **streamlit**: Web application framework and UI components
- **pandas**: Data manipulation and analysis
- **numpy**: Numerical computing and array operations
- **plotly**: Interactive visualization library (both express and graph_objects)

### Baseball Data APIs
- **pybaseball**: Python wrapper for Baseball Savant and FanGraphs data
- **statsapi (MLB-StatsAPI)**: Official MLB statistics API wrapper

### Utilities
- **datetime**: Date and time handling for season/range selection
- **warnings**: Error message filtering for cleaner user experience

### Data Sources
- **Baseball Savant**: Statcast pitch-by-pitch data including launch angle, exit velocity, and barrel metrics
- **MLB Stats API**: Official player information, team data, and game statistics