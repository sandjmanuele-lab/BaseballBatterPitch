import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import date, timedelta, datetime
import warnings
warnings.filterwarnings('ignore')

from data_loader import DataLoader
from metrics_calculator import MetricsCalculator
from utils import format_number, get_pitch_type_name, validate_date_range

def _display_team_lineup(team_name, lineup):
    """Helper function to display a team's starting lineup"""
    st.markdown(f"**🏟️ {team_name}**")
    
    if not lineup:
        st.write("No lineup data available")
        return
    
    # Sort by batting order if available
    sorted_lineup = sorted(lineup, key=lambda x: x.get('order', 99))
    
    # Display in two columns
    col1, col2 = st.columns(2)
    
    # Split lineup into two halves
    mid_point = len(sorted_lineup) // 2
    first_half = sorted_lineup[:mid_point]
    second_half = sorted_lineup[mid_point:]
    
    with col1:
        for player in first_half:
            order = player.get('order', '?')
            name = player.get('name', 'Unknown')
            position = player.get('position', '')
            
            if position and position != 'Unknown':
                st.write(f"**{order}.** {name} ({position})")
            else:
                st.write(f"**{order}.** {name}")
    
    with col2:
        for player in second_half:
            order = player.get('order', '?')
            name = player.get('name', 'Unknown')
            position = player.get('position', '')
            
            if position and position != 'Unknown':
                st.write(f"**{order}.** {name} ({position})")
            else:
                st.write(f"**{order}.** {name}")
    
    st.write("---")

# Page configuration
st.set_page_config(
    page_title="MLB Batter vs Pitcher Analytics",
    page_icon="⚾",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize data loader and metrics calculator
@st.cache_resource
def init_data_loader():
    return DataLoader()

@st.cache_resource
def init_metrics_calculator():
    return MetricsCalculator()

data_loader = init_data_loader()
metrics_calc = init_metrics_calculator()

# Main title
st.title("⚾ MLB Batter vs Pitcher Analytics")
st.markdown("Analyze detailed matchup data with pitch mix and advanced offensive metrics")

# Sidebar for user inputs
st.sidebar.header("Search Parameters")

# Date range selection
st.sidebar.subheader("Date Range")

# Recent days filter option
use_recent_days = st.sidebar.checkbox(
    "🕒 Use Recent Days Filter",
    value=False,
    help="Override season selection with recent X days of data"
)

if use_recent_days:
    recent_days = st.sidebar.selectbox(
        "Show Last X Days",
        [5, 10, 20, 25, 45],
        index=2  # Default to 20 days
    )
    # Calculate dates based on recent days
    end_date = date.today()
    start_date = end_date - timedelta(days=recent_days)
    
    st.sidebar.info(f"📅 Analyzing data from {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')} ({recent_days} days)")
    
else:
    # Season selection for date ranges
    current_year = datetime.now().year
    season_option = st.sidebar.selectbox(
        "Select Season",
        ["Current Season (2025)", "Last Season (2024)"],
        index=0  # Default to current season
    )

    # Set dates based on season selection
    if "2025" in season_option:
        start_date = date(2025, 3, 27)  # 2025 MLB season start
        end_date = date.today()
    else:  # 2024 season
        start_date = date(2024, 3, 28)
        end_date = date(2024, 10, 31)

# Initialize search history in session state
if 'batter_history' not in st.session_state:
    st.session_state.batter_history = []
if 'pitcher_history' not in st.session_state:
    st.session_state.pitcher_history = []

# Player search
st.sidebar.subheader("Player Selection")

# Multi-batter search option
multi_batter_mode = st.sidebar.checkbox(
    "🔢 Multiple Batters Mode",
    value=False,
    help="Search multiple batters at once for comparison"
)

if multi_batter_mode:
    # Multi-batter input
    batter_names_input = st.sidebar.text_area(
        "Enter Batter Names (one per line)",
        placeholder="Trout, Mike\nJudge, A\nBetts, Mookie",
        height=100,
        help="Enter each batter name on a separate line using 'Last, First' or 'Last, F' (first initial) format"
    )
    
    # Parse multiple batter names
    if batter_names_input:
        batter_names_list = [name.strip() for name in batter_names_input.split('\n') if name.strip()]
        st.sidebar.info(f"Will analyze {len(batter_names_list)} batters")
    else:
        batter_names_list = []
    
    batter_name = None  # Single batter mode disabled
else:
    # Single batter search with history
    batter_options = ["Enter new batter name..."] + st.session_state.batter_history
    batter_selection = st.sidebar.selectbox(
        "Batter Name",
        options=batter_options,
        key="batter_select"
    )

    if batter_selection == "Enter new batter name...":
        batter_name = st.sidebar.text_input(
            "Enter Batter (Last, First)",
            placeholder="e.g., Trout, Mike or Judge, A",
            key="batter_input"
        )
    else:
        batter_name = batter_selection
        # Show the selected name in a disabled input for clarity
        st.sidebar.text_input(
            "Selected Batter",
            value=batter_name,
            disabled=True,
            key="batter_display"
        )
    
    batter_names_list = []  # Multi-batter mode disabled

# Pitcher search with history
pitcher_options = ["Enter new pitcher name..."] + st.session_state.pitcher_history
pitcher_selection = st.sidebar.selectbox(
    "Pitcher Name", 
    options=pitcher_options,
    key="pitcher_select"
)

if pitcher_selection == "Enter new pitcher name...":
    pitcher_name = st.sidebar.text_input(
        "Enter Pitcher (Last, First)",
        placeholder="e.g., Cole, G or Cole, Gerrit",
        key="pitcher_input"
    )
else:
    pitcher_name = pitcher_selection
    # Show the selected name in a disabled input for clarity
    st.sidebar.text_input(
        "Selected Pitcher",
        value=pitcher_name,
        disabled=True,
        key="pitcher_display"
    )

# Analysis type
analysis_type = st.sidebar.radio(
    "Analysis Type",
    ["Batter vs Specific Pitcher", "Batter vs All Pitchers", "Pitcher vs All Batters", "Team vs Specific Pitcher", "Team Batting Roster", "Team Batting Roster vs Starting Pitcher", "Daily Lineups"]
)

# Team search (for team analysis)
team_name = None
if analysis_type in ["Team vs Specific Pitcher", "Team Batting Roster", "Team Batting Roster vs Starting Pitcher"]:
    team_name = st.sidebar.selectbox(
        "Select Team",
        ["Arizona Diamondbacks", "Atlanta Braves", "Baltimore Orioles", "Boston Red Sox", 
         "Chicago Cubs", "Chicago White Sox", "Cincinnati Reds", "Cleveland Guardians",
         "Colorado Rockies", "Detroit Tigers", "Houston Astros", "Kansas City Royals",
         "Los Angeles Angels", "Los Angeles Dodgers", "Miami Marlins", "Milwaukee Brewers",
         "Minnesota Twins", "New York Mets", "New York Yankees", "Oakland Athletics",
         "Philadelphia Phillies", "Pittsburgh Pirates", "San Diego Padres", "San Francisco Giants",
         "Seattle Mariners", "St. Louis Cardinals", "Tampa Bay Rays", "Texas Rangers",
         "Toronto Blue Jays", "Washington Nationals"]
    )

# Recent at-bats filter (only for batter analysis)
recent_atbats_filter = None
if analysis_type not in ["Pitcher vs All Batters", "Team Batting Roster", "Daily Lineups"]:
    st.sidebar.subheader("Analysis Options")
    use_recent_filter = st.sidebar.checkbox("Limit to Recent At-Bats")
    if use_recent_filter:
        recent_atbats_filter = st.sidebar.selectbox(
            "Number of Recent At-Bats",
            [5, 10, 15, 20, 25, 45],
            index=2  # Default to 15
        )

# Minimum sample size (not needed for roster display)
min_pitches = None
if analysis_type not in ["Team Batting Roster", "Daily Lineups"]:
    use_min_pitches = st.sidebar.checkbox(
        "Enable Minimum Pitches Filter", 
        value=True,
        help="Filter out players/matchups with insufficient sample size"
    )
    
    if use_min_pitches:
        min_pitches = st.sidebar.slider(
            "Minimum Pitches for Analysis",
            min_value=5,
            max_value=100,
            value=25,
            step=5
        )
    else:
        min_pitches = 1  # Set to 1 to include almost all data when disabled
        st.sidebar.info("ℹ️ Minimum pitches filter disabled - showing all available data")

# Clear history buttons (only show if there's history to clear)
if st.session_state.batter_history or st.session_state.pitcher_history:
    st.sidebar.subheader("Search History")
    col1, col2 = st.sidebar.columns(2)
    
    with col1:
        if st.button("Clear Batter History", key="clear_batter"):
            st.session_state.batter_history = []
            st.rerun()
    
    with col2:
        if st.button("Clear Pitcher History", key="clear_pitcher"):
            st.session_state.pitcher_history = []
            st.rerun()

# Search button
search_clicked = st.sidebar.button("🔍 Analyze Matchup", type="primary")

# Main content area
if search_clicked:
    # Validation based on analysis type
    if analysis_type == "Batter vs Specific Pitcher":
        if multi_batter_mode:
            if not batter_names_list:
                st.error("Please enter batter names (one per line)")
                st.stop()
        else:
            if not batter_name:
                st.error("Please enter a batter name")
                st.stop()
        if not pitcher_name:
            st.error("Please enter a pitcher name for specific matchup analysis")
            st.stop()
    elif analysis_type == "Batter vs All Pitchers":
        if multi_batter_mode:
            if not batter_names_list:
                st.error("Please enter batter names (one per line)")
                st.stop()
        else:
            if not batter_name:
                st.error("Please enter a batter name")
                st.stop()
    elif analysis_type == "Pitcher vs All Batters":
        if not pitcher_name:
            st.error("Please enter a pitcher name")
            st.stop()
    elif analysis_type == "Team vs Specific Pitcher":
        if not pitcher_name:
            st.error("Please enter a pitcher name")
            st.stop()
        if not team_name:
            st.error("Please select a team")
            st.stop()
    elif analysis_type == "Team Batting Roster":
        if not team_name:
            st.error("Please select a team")
            st.stop()
    elif analysis_type == "Team Batting Roster vs Starting Pitcher":
        if not team_name:
            st.error("Please select a team")
            st.stop()
        if not pitcher_name:
            st.error("Please enter a pitcher name")
            st.stop()
    elif analysis_type == "Daily Lineups":
        # No validation needed for daily lineups
        pass
    
    # Validate date range
    if not validate_date_range(start_date, end_date):
        st.error("Invalid date range. End date must be after start date.")
        st.stop()
    
    with st.spinner("Loading player data and statistics..."):
        try:
            # Look up player IDs
            batter_info = None
            batter_infos = []  # For multi-batter mode
            pitcher_info = None
            
            # Handle single or multiple batter lookups
            if multi_batter_mode and batter_names_list:
                # Look up multiple batters
                for batter_name_item in batter_names_list:
                    batter_info_item = data_loader.lookup_player(batter_name_item)
                    if batter_info_item:
                        batter_infos.append(batter_info_item)
                        # Add to search history
                        if batter_name_item not in st.session_state.batter_history:
                            st.session_state.batter_history.insert(0, batter_name_item)
                            st.session_state.batter_history = st.session_state.batter_history[:10]
                    else:
                        st.warning(f"Batter '{batter_name_item}' not found. Skipping...")
                
                if not batter_infos:
                    st.error("No valid batters found. Please check spelling and use format 'Last, First'")
                    st.stop()
                    
            elif batter_name:
                # Single batter lookup
                batter_info = data_loader.lookup_player(batter_name)
                if not batter_info:
                    st.error(f"Batter '{batter_name}' not found. Please check spelling and use format 'Last, First'")
                    st.stop()
                else:
                    # Add to search history if not already there
                    if batter_name not in st.session_state.batter_history:
                        st.session_state.batter_history.insert(0, batter_name)
                        # Keep only the last 10 searches
                        st.session_state.batter_history = st.session_state.batter_history[:10]
            
            if pitcher_name:
                pitcher_info = data_loader.lookup_player(pitcher_name)
                if not pitcher_info:
                    st.error(f"Pitcher '{pitcher_name}' not found. Please check spelling and use format 'Last, First'")
                    st.stop()
                else:
                    # Add to search history if not already there
                    if pitcher_name not in st.session_state.pitcher_history:
                        st.session_state.pitcher_history.insert(0, pitcher_name)
                        # Keep only the last 10 searches
                        st.session_state.pitcher_history = st.session_state.pitcher_history[:10]
            
            # Load and analyze data based on analysis type
            if analysis_type == "Batter vs Specific Pitcher":
                # Handle multi-batter or single batter analysis
                batters_to_analyze = batter_infos if multi_batter_mode and batter_infos else [batter_info] if batter_info else []
                
                if not batters_to_analyze or pitcher_info is None:
                    st.error("Player information not found")
                    st.stop()
                
                # Display header for single or multiple batters
                if multi_batter_mode:
                    batter_names_str = ", ".join([b['name'] for b in batters_to_analyze])
                    st.header(f"📊 Multiple Batters vs {pitcher_info['name']}'s Pitch Mix")
                    st.subheader(f"Analyzing: {batter_names_str}")
                else:
                    header_text = f"📊 {batters_to_analyze[0]['name']} vs {pitcher_info['name']}'s Pitch Mix"
                    if recent_atbats_filter:
                        header_text += f" (Last {recent_atbats_filter} At-Bats)"
                    st.header(header_text)
                
                st.subheader(f"Date Range: {start_date} to {end_date}")
                
                # Process each batter
                for i, current_batter_info in enumerate(batters_to_analyze):
                    if multi_batter_mode:
                        st.markdown(f"## 🔸 {current_batter_info['name']}")
                    
                    if recent_atbats_filter and not multi_batter_mode:
                        st.info(f"Analysis limited to the batter's last {recent_atbats_filter} at-bats against the pitcher's typical arsenal.")
                    elif not multi_batter_mode:
                        st.info("This analysis shows how the batter performs against the types of pitches this pitcher typically throws.")
                    
                    # Get direct head-to-head home run count
                    direct_hr_data = data_loader.get_batter_pitcher_matchup(current_batter_info['id'], pitcher_info['id'], start_date, end_date)
                    direct_hr_count = 0
                    total_direct_abs = 0
                    
                    if direct_hr_data is not None and not direct_hr_data.empty:
                        # Count home runs in direct head-to-head matchups
                        home_runs = direct_hr_data[direct_hr_data['events'] == 'home_run']
                        direct_hr_count = len(home_runs)
                        # Count total at-bats (events that aren't nulls)
                        total_direct_abs = len(direct_hr_data[direct_hr_data['events'].notna()])
                    
                    # Display prominent home run line
                    if direct_hr_count > 0:
                        st.markdown(f"### 💥 **{current_batter_info['name']} has hit {direct_hr_count} home run{'s' if direct_hr_count != 1 else ''} against {pitcher_info['name']} in {total_direct_abs} career at-bats**")
                    else:
                        st.markdown(f"### 💥 **{current_batter_info['name']} has hit 0 home runs against {pitcher_info['name']} in {total_direct_abs} career at-bats**")
                    
                    # Initialize pitcher_handedness variable for this batter
                    pitcher_handedness = None
                
                    # Load batter vs pitch mix data (with recent filter if specified)
                    if recent_atbats_filter and not multi_batter_mode:
                        batter_data_temp = data_loader.get_recent_batter_data(
                            current_batter_info['id'], start_date, end_date, recent_atbats_filter
                        )
                        # Get pitcher's pitch mix from full season data
                        _, pitcher_mix, pitcher_handedness = data_loader.get_batter_vs_pitch_mix(
                            current_batter_info['id'], pitcher_info['id'], start_date, end_date
                        )
                        # Filter batter's recent data to pitcher's significant pitch types and handedness
                        if pitcher_mix is not None and not pitcher_mix.empty and batter_data_temp is not None:
                            significant_pitches = pitcher_mix[pitcher_mix['percentage'] >= 5.0]['pitch_type'].tolist()
                            batter_vs_pitches = batter_data_temp[batter_data_temp['pitch_type'].isin(significant_pitches)]
                            # Also filter by pitcher handedness if available
                            if pitcher_handedness and 'p_throws' in batter_vs_pitches.columns:
                                original_count = len(batter_vs_pitches)
                                batter_vs_pitches = batter_vs_pitches[batter_vs_pitches['p_throws'] == pitcher_handedness]
                                filtered_count = len(batter_vs_pitches)
                                st.info(f"Filtered to {filtered_count} recent pitches vs {pitcher_handedness}H pitchers (from {original_count} total)")
                        else:
                            batter_vs_pitches = None
                    else:
                        batter_vs_pitches, pitcher_mix, pitcher_handedness = data_loader.get_batter_vs_pitch_mix(
                            current_batter_info['id'], pitcher_info['id'], start_date, end_date
                        )
                
                # Display pitcher handedness info after we have the data
                if pitcher_handedness:
                    handedness_text = "Left-handed" if pitcher_handedness == 'L' else "Right-handed"
                    st.info(f"🥎 Analysis filtered to show batter performance vs {handedness_text} pitchers only")
                
                if batter_vs_pitches is None or len(batter_vs_pitches) < min_pitches:
                    data_count = len(batter_vs_pitches) if batter_vs_pitches is not None else 0
                    if min_pitches > 1:
                        st.warning(f"Insufficient data for this analysis. Found {data_count} pitches against relevant pitch types (minimum: {min_pitches})")
                        st.info("Try expanding the date range, lowering the minimum pitch requirement, or disabling the minimum pitches filter.")
                    else:
                        st.warning(f"No data found for this analysis. Found {data_count} pitches against relevant pitch types.")
                        st.info("Try expanding the date range or selecting different players.")
                else:
                    # Pitcher defensive metrics by batter handedness
                    st.subheader("🛡️ Pitcher's Defensive Performance by Batter Handedness")
                    
                    # Get pitcher's raw data for defensive metrics calculation
                    handedness_split, pitcher_raw_data = data_loader.get_pitcher_vs_batter_handedness(
                        pitcher_info['id'], start_date, end_date
                    )
                    
                    if pitcher_raw_data is not None and not pitcher_raw_data.empty:
                        defensive_metrics = metrics_calc.calculate_pitcher_defensive_metrics_by_handedness(pitcher_raw_data)
                        
                        if defensive_metrics and len(defensive_metrics) > 0:
                            # Get batter handedness for highlighting
                            batter_handedness = data_loader.get_batter_handedness(current_batter_info['id'])
                            
                            # Display metrics in columns
                            def_col1, def_col2 = st.columns(2)
                            
                            # Left-handed batters metrics
                            with def_col1:
                                st.markdown("**vs Left-Handed Batters**")
                                if 'LHB' in defensive_metrics:
                                    lhb_metrics = defensive_metrics['LHB']
                                    
                                    # Highlight this section if the current batter is left-handed
                                    if batter_handedness == 'L':
                                        st.markdown("🎯 *Current batter matchup*")
                                    
                                    metric_col1, metric_col2 = st.columns(2)
                                    with metric_col1:
                                        barrel_val = f"{(lhb_metrics['barrel_rate'] * 100):.1f}%"
                                        if lhb_metrics['barrel_rate'] * 100 > 12.5:
                                            barrel_val = f"**{barrel_val}**"
                                        st.metric("Barrel Rate", barrel_val)
                                        
                                        ev_val = f"{lhb_metrics['avg_exit_velo']:.1f} mph"
                                        if lhb_metrics['avg_exit_velo'] > 90:
                                            ev_val = f"**{ev_val}**"
                                        st.metric("Avg Exit Velocity", ev_val)
                                        
                                        hr_val = f"{int(lhb_metrics['home_runs'])}"
                                        if lhb_metrics['home_runs'] > 4:
                                            hr_val = f"**{hr_val}**"
                                        st.metric("Home Runs Given Up", hr_val)
                                        
                                        hr9_val = f"{lhb_metrics['hr_per_9']:.2f}"
                                        if lhb_metrics['hr_per_9'] > 1.5:
                                            hr9_val = f"**{hr9_val}**"
                                        st.metric("HR/9", hr9_val)
                                    
                                    with metric_col2:
                                        hard_hit_val = f"{(lhb_metrics['hard_hit_rate'] * 100):.1f}%"
                                        if lhb_metrics['hard_hit_rate'] * 100 > 40:
                                            hard_hit_val = f"**{hard_hit_val}**"
                                        st.metric("Hard Hit Rate", hard_hit_val)
                                        
                                        fb_val = f"{(lhb_metrics['flyball_rate'] * 100):.1f}%"
                                        st.metric("Flyball Rate", fb_val)
                                        
                                        hrfb_val = f"{(lhb_metrics['hr_per_fb'] * 100):.1f}%"
                                        if lhb_metrics['hr_per_fb'] * 100 > 15:
                                            hrfb_val = f"**{hrfb_val}**"
                                        st.metric("HR/FB Rate", hrfb_val)
                                    
                                    st.caption(f"Sample: {lhb_metrics['total_pitches']} pitches, {lhb_metrics['contact_events']} contact events")
                                else:
                                    st.info("No data available vs left-handed batters")
                            
                            # Right-handed batters metrics
                            with def_col2:
                                st.markdown("**vs Right-Handed Batters**")
                                if 'RHB' in defensive_metrics:
                                    rhb_metrics = defensive_metrics['RHB']
                                    
                                    # Highlight this section if the current batter is right-handed
                                    if batter_handedness == 'R':
                                        st.markdown("🎯 *Current batter matchup*")
                                    
                                    metric_col1, metric_col2 = st.columns(2)
                                    with metric_col1:
                                        barrel_val = f"{(rhb_metrics['barrel_rate'] * 100):.1f}%"
                                        if rhb_metrics['barrel_rate'] * 100 > 12.5:
                                            barrel_val = f"**{barrel_val}**"
                                        st.metric("Barrel Rate", barrel_val)
                                        
                                        ev_val = f"{rhb_metrics['avg_exit_velo']:.1f} mph"
                                        if rhb_metrics['avg_exit_velo'] > 90:
                                            ev_val = f"**{ev_val}**"
                                        st.metric("Avg Exit Velocity", ev_val)
                                        
                                        hr_val = f"{int(rhb_metrics['home_runs'])}"
                                        if rhb_metrics['home_runs'] > 4:
                                            hr_val = f"**{hr_val}**"
                                        st.metric("Home Runs Given Up", hr_val)
                                        
                                        hr9_val = f"{rhb_metrics['hr_per_9']:.2f}"
                                        if rhb_metrics['hr_per_9'] > 1.5:
                                            hr9_val = f"**{hr9_val}**"
                                        st.metric("HR/9", hr9_val)
                                    
                                    with metric_col2:
                                        hard_hit_val = f"{(rhb_metrics['hard_hit_rate'] * 100):.1f}%"
                                        if rhb_metrics['hard_hit_rate'] * 100 > 40:
                                            hard_hit_val = f"**{hard_hit_val}**"
                                        st.metric("Hard Hit Rate", hard_hit_val)
                                        
                                        fb_val = f"{(rhb_metrics['flyball_rate'] * 100):.1f}%"
                                        st.metric("Flyball Rate", fb_val)
                                        
                                        hrfb_val = f"{(rhb_metrics['hr_per_fb'] * 100):.1f}%"
                                        if rhb_metrics['hr_per_fb'] * 100 > 15:
                                            hrfb_val = f"**{hrfb_val}**"
                                        st.metric("HR/FB Rate", hrfb_val)
                                    
                                    st.caption(f"Sample: {rhb_metrics['total_pitches']} pitches, {rhb_metrics['contact_events']} contact events")
                                else:
                                    st.info("No data available vs right-handed batters")
                        else:
                            st.info("Insufficient data for defensive metrics analysis")
                    else:
                        st.info("No pitcher data available for defensive metrics")
                    
                    st.markdown("---")
                    
                    # Display pitch mix analysis
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.subheader("📈 Batter vs Pitch Mix")
                        metrics = metrics_calc.calculate_batter_metrics(batter_vs_pitches)
                        
                        metric_col1, metric_col2 = st.columns(2)
                        with metric_col1:
                            st.metric("Batting Average", format_number(metrics['avg'], 3))
                            st.metric("Slugging %", format_number(metrics['slg'], 3))
                            st.metric("ISO Power", format_number(metrics['iso'], 3))
                        
                        with metric_col2:
                            st.metric("Home Runs", int(metrics['home_runs']))
                            st.metric("Barrel Rate", f"{format_number(metrics['barrel_rate'] * 100, 1)}%")
                            st.metric("Total Pitches", len(batter_vs_pitches))
                    
                    with col2:
                        st.subheader("🎯 Pitcher's Arsenal vs Batter Handedness")
                        
                        # Get pitcher's performance split by batter handedness
                        handedness_split, _ = data_loader.get_pitcher_vs_batter_handedness(
                            pitcher_info['id'], start_date, end_date
                        )
                        
                        if handedness_split and len(handedness_split) > 0:
                            # Get batter handedness for context
                            batter_handedness = data_loader.get_batter_handedness(current_batter_info['id'])
                            if batter_handedness:
                                handedness_text = "Left-handed" if batter_handedness == 'L' else "Right-handed"
                                st.info(f"🥎 {current_batter_info['name']} is a {handedness_text} batter")
                            
                            # Create subplots for LHB vs RHB
                            if 'LHB' in handedness_split and 'RHB' in handedness_split:
                                fig = make_subplots(
                                    rows=1, cols=2,
                                    specs=[[{"type": "pie"}, {"type": "pie"}]],
                                    subplot_titles=("vs Left-Handed Batters", "vs Right-Handed Batters")
                                )
                                
                                # LHB pie chart
                                lhb_data = handedness_split['LHB']
                                if not lhb_data.empty:
                                    fig.add_trace(
                                        go.Pie(
                                            values=lhb_data['percentage'],
                                            labels=[get_pitch_type_name(pt) for pt in lhb_data['pitch_type']],
                                            textposition='inside',
                                            textinfo='percent+label',
                                            name="vs LHB"
                                        ),
                                        row=1, col=1
                                    )
                                
                                # RHB pie chart
                                rhb_data = handedness_split['RHB']
                                if not rhb_data.empty:
                                    fig.add_trace(
                                        go.Pie(
                                            values=rhb_data['percentage'],
                                            labels=[get_pitch_type_name(pt) for pt in rhb_data['pitch_type']],
                                            textposition='inside',
                                            textinfo='percent+label',
                                            name="vs RHB"
                                        ),
                                        row=1, col=2
                                    )
                                
                                fig.update_layout(height=400, showlegend=False)
                                st.plotly_chart(fig, width='stretch')
                            
                            elif 'LHB' in handedness_split or 'RHB' in handedness_split:
                                # Show single chart if only one handedness available
                                handedness_key = 'LHB' if 'LHB' in handedness_split else 'RHB'
                                handedness_label = "Left-Handed" if handedness_key == 'LHB' else "Right-Handed"
                                data = handedness_split[handedness_key]
                                
                                fig = px.pie(
                                    values=data['percentage'],
                                    names=[get_pitch_type_name(pt) for pt in data['pitch_type']],
                                    title=f"vs {handedness_label} Batters Only"
                                )
                                fig.update_traces(textposition='inside', textinfo='percent+label')
                                st.plotly_chart(fig, width='stretch')
                        
                        elif pitcher_mix is not None and not pitcher_mix.empty:
                            # Fallback to original display if handedness split not available
                            st.info("Batter handedness data not available - showing overall arsenal")
                            fig = px.pie(
                                values=pitcher_mix['percentage'],
                                names=[get_pitch_type_name(pt) for pt in pitcher_mix['pitch_type']],
                                title="Pitcher's Overall Arsenal"
                            )
                            fig.update_traces(textposition='inside', textinfo='percent+label')
                            st.plotly_chart(fig, width='stretch')
                        else:
                            st.info("No pitcher arsenal data available")
                    
                    # Performance by pitch type
                    st.subheader("⚡ Batter Performance vs Pitcher's Arsenal")
                    pitch_performance = metrics_calc.calculate_performance_by_pitch_type(batter_vs_pitches)
                    
                    if not pitch_performance.empty:
                        # Filter for pitches with minimum sample size
                        pitch_performance = pitch_performance[pitch_performance['pitches'] >= 5]
                        
                        if not pitch_performance.empty:
                            pitch_performance['pitch_name'] = pitch_performance['pitch_type'].apply(get_pitch_type_name)
                            
                            # Add pitch usage percentages from pitcher_mix
                            if pitcher_mix is not None and not pitcher_mix.empty:
                                # Create a mapping of pitch_type to percentage
                                pitch_pct_map = dict(zip(pitcher_mix['pitch_type'], pitcher_mix['percentage']))
                                
                                # Add percentages to pitch names
                                pitch_performance['pitch_name_with_pct'] = pitch_performance.apply(
                                    lambda row: f"{row['pitch_name']} ({pitch_pct_map.get(row['pitch_type'], 0):.1f}%)", 
                                    axis=1
                                )
                            else:
                                pitch_performance['pitch_name_with_pct'] = pitch_performance['pitch_name']
                            
                            
                            # Create performance table with home runs, strikeouts, and strikeout rate
                            display_df = pitch_performance[['pitch_name_with_pct', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs', 'strikeouts', 'strikeout_rate']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR', 'K', 'K%']
                            
                            # Calculate weighted averages using pitcher usage percentages
                            total_pitches = display_df['Pitches'].sum()
                            sample_weighted_avg = (display_df['AVG'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            sample_weighted_slg = (display_df['SLG'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            sample_weighted_iso = (display_df['ISO'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            sample_weighted_barrel_rate = (display_df['Barrel Rate'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            total_hr = display_df['HR'].sum()
                            total_k = pitch_performance['strikeouts'].sum()
                            avg_k_rate = pitch_performance['strikeout_rate'].mean() if len(pitch_performance) > 0 else 0
                            
                            # Calculate weighted averages using pitcher's usage percentages
                            usage_weighted_stats = None
                            if pitcher_mix is not None and not pitcher_mix.empty:
                                # Merge pitch performance with pitcher percentages for weighting
                                pitch_with_weights = pitch_performance.merge(
                                    pitcher_mix[['pitch_type', 'percentage']], 
                                    on='pitch_type', 
                                    how='inner'
                                )
                                
                                if not pitch_with_weights.empty:
                                    total_weight = pitch_with_weights['percentage'].sum()
                                    
                                    if total_weight > 0:
                                        usage_weighted_avg = (pitch_with_weights['avg'] * pitch_with_weights['percentage']).sum() / total_weight
                                        usage_weighted_slg = (pitch_with_weights['slg'] * pitch_with_weights['percentage']).sum() / total_weight
                                        usage_weighted_iso = (pitch_with_weights['iso'] * pitch_with_weights['percentage']).sum() / total_weight
                                        usage_weighted_barrel_rate = (pitch_with_weights['barrel_rate'] * pitch_with_weights['percentage']).sum() / total_weight
                                        usage_weighted_hr = (pitch_with_weights['home_runs'] * pitch_with_weights['percentage']).sum() / total_weight
                                        usage_weighted_k = (pitch_with_weights['strikeouts'] * pitch_with_weights['percentage']).sum() / total_weight
                                        usage_weighted_k_rate = (pitch_with_weights['strikeout_rate'] * pitch_with_weights['percentage']).sum() / total_weight
                                        
                                        usage_weighted_stats = {
                                            'Pitch Type': f'WEIGHTED BY USAGE ({total_weight:.1f}%)',
                                            'Pitches': 0,  # Use 0 to avoid dataframe serialization issues
                                            'AVG': usage_weighted_avg,
                                            'SLG': usage_weighted_slg,
                                            'ISO': usage_weighted_iso,
                                            'Barrel Rate': usage_weighted_barrel_rate,
                                            'HR': usage_weighted_hr,
                                            'K': usage_weighted_k,
                                            'K%': usage_weighted_k_rate
                                        }
                            
                            # Calculate averages for pitches thrown over 20% of the time
                            if pitcher_mix is not None and not pitcher_mix.empty:
                                top_pitches = pitcher_mix[pitcher_mix['percentage'] > 20]['pitch_type'].tolist()
                                top_pitch_performance = pitch_performance[pitch_performance['pitch_type'].isin(top_pitches)]
                                
                                if not top_pitch_performance.empty:
                                    top_total_pitches = top_pitch_performance['pitches'].sum()
                                    top_weighted_avg = (top_pitch_performance['avg'] * top_pitch_performance['pitches']).sum() / top_total_pitches if top_total_pitches > 0 else 0
                                    top_weighted_slg = (top_pitch_performance['slg'] * top_pitch_performance['pitches']).sum() / top_total_pitches if top_total_pitches > 0 else 0
                                    top_weighted_iso = (top_pitch_performance['iso'] * top_pitch_performance['pitches']).sum() / top_total_pitches if top_total_pitches > 0 else 0
                                    top_weighted_barrel_rate = (top_pitch_performance['barrel_rate'] * top_pitch_performance['pitches']).sum() / top_total_pitches if top_total_pitches > 0 else 0
                                    top_total_hr = top_pitch_performance['home_runs'].sum()
                                    top_total_k = top_pitch_performance['strikeouts'].sum()
                                    top_avg_k_rate = top_pitch_performance['strikeout_rate'].mean() if len(top_pitch_performance) > 0 else 0
                                    
                                    # Add top pitches average row
                                    top_avg_row = {
                                        'Pitch Type': 'VS TOP PITCHES',
                                        'Pitches': top_total_pitches,
                                        'AVG': top_weighted_avg,
                                        'SLG': top_weighted_slg,
                                        'ISO': top_weighted_iso,
                                        'Barrel Rate': top_weighted_barrel_rate,
                                        'HR': top_total_hr,
                                        'K': top_total_k,
                                        'K%': top_avg_k_rate
                                    }
                                    display_df = pd.concat([display_df, pd.DataFrame([top_avg_row])], ignore_index=True)
                            
                            # Add weighted by usage percentage row (if available)
                            if usage_weighted_stats:
                                display_df = pd.concat([display_df, pd.DataFrame([usage_weighted_stats])], ignore_index=True)
                            
                            # Add sample-weighted average row
                            avg_row = {
                                'Pitch Type': 'SAMPLE AVERAGE',
                                'Pitches': total_pitches,
                                'AVG': sample_weighted_avg,
                                'SLG': sample_weighted_slg,
                                'ISO': sample_weighted_iso,
                                'Barrel Rate': sample_weighted_barrel_rate,
                                'HR': total_hr,
                                'K': total_k,
                                'K%': avg_k_rate
                            }
                            display_df = pd.concat([display_df, pd.DataFrame([avg_row])], ignore_index=True)
                            
                            # Format numeric columns with bold highlighting for exceptional stats
                            def format_avg(x): 
                                if isinstance(x, str): return x
                                return f"{x:.3f}"
                            def format_slg(x):
                                if isinstance(x, str): return x 
                                return f"{x:.3f}"
                            def format_iso(x): 
                                if isinstance(x, str): return x
                                return f"**{x:.3f}**" if x > 0.268 else f"{x:.3f}"
                            def format_barrel(x): 
                                if isinstance(x, str): return x
                                return f"**{(x * 100):.1f}%**" if (x * 100) > 12.5 else f"{(x * 100):.1f}%"
                            def format_hr(x): 
                                if isinstance(x, str): return x
                                return f"**{int(x)}**" if x > 4 else str(int(x))
                            def format_k(x): 
                                if isinstance(x, str): return x
                                return f"**{int(x)}**" if x > 8 else str(int(x))
                            def format_k_pct(x): 
                                if isinstance(x, str): return x
                                return f"**{x * 100:.1f}%**" if (x * 100) > 25.0 else f"{x * 100:.1f}%"
                                
                            display_df['AVG'] = display_df['AVG'].apply(format_avg)
                            display_df['SLG'] = display_df['SLG'].apply(format_slg)
                            display_df['ISO'] = display_df['ISO'].apply(format_iso)
                            display_df['Barrel Rate'] = display_df['Barrel Rate'].apply(format_barrel)
                            display_df['HR'] = display_df['HR'].apply(format_hr)
                            display_df['K'] = display_df['K'].apply(format_k)
                            display_df['K%'] = display_df['K%'].apply(format_k_pct)
                            
                            st.dataframe(
                                display_df,
                                width='stretch',
                                hide_index=True
                            )
                        else:
                            st.info("No pitch types with sufficient sample size (minimum 5 pitches)")
                    
                    # Exit velocity analysis
                    st.subheader("⚡ Exit Velocity vs Pitcher's Arsenal")
                    exit_velo_data = metrics_calc.calculate_exit_velocity_by_pitch_type(batter_vs_pitches)
                    
                    if not exit_velo_data.empty:
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            # Exit velocity chart
                            exit_velo_data['pitch_name'] = exit_velo_data['pitch_type'].apply(get_pitch_type_name)
                            fig = px.bar(
                                exit_velo_data,
                                x='pitch_name',
                                y='avg_exit_velo',
                                title='Average Exit Velocity by Pitch Type',
                                labels={'avg_exit_velo': 'Avg Exit Velocity (mph)', 'pitch_name': 'Pitch Type'}
                            )
                            fig.update_layout(showlegend=False)
                            st.plotly_chart(fig, width='stretch')
                        
                        with col2:
                            # Exit velocity table with bold formatting
                            display_exit_df = exit_velo_data[['pitch_name', 'contact_events', 'avg_exit_velo', 'max_exit_velo', 'hard_hit_rate']].copy()
                            display_exit_df.columns = ['Pitch Type', 'Contact', 'Avg EV', 'Max EV', 'Hard Hit %']
                            
                            # Apply bold formatting for exit velocity over 100mph
                            def format_exit_velo(val, column):
                                if column == 'Avg EV' and val > 100:
                                    return f"**{val:.1f}**"
                                elif column == 'Max EV' and val > 100:
                                    return f"**{val:.1f}**"
                                elif column == 'Avg EV' or column == 'Max EV':
                                    return f"{val:.1f}"
                                elif column == 'Hard Hit %':
                                    return f"{(val * 100):.1f}%"
                                else:
                                    return val
                            
                            # Format the dataframe
                            for col in ['Avg EV', 'Max EV', 'Hard Hit %']:
                                if col in display_exit_df.columns:
                                    display_exit_df[col] = display_exit_df[col].apply(lambda x: format_exit_velo(x, col))
                            
                            st.dataframe(
                                display_exit_df,
                                width='stretch',
                                hide_index=True
                            )
                    else:
                        st.info("No exit velocity data available for contact events")
                    
                    # Last 10 At-Bats section
                    st.subheader("📋 Last 10 At-Bats vs Pitcher's Arsenal")
                    
                    # Get the source data for last 10 at-bats
                    source_data = None
                    if recent_atbats_filter and 'batter_data_temp' in locals():
                        source_data = batter_data_temp
                    else:
                        # Get full season data for this analysis
                        source_data = data_loader.get_batter_data(current_batter_info['id'], start_date, end_date)
                    
                    if source_data is not None and not source_data.empty:
                        last_10_atbats = data_loader.get_last_10_atbats(source_data, pitcher_handedness)
                        
                        if not last_10_atbats.empty and len(last_10_atbats) > 0:
                            # Format the display data
                            display_atbats = last_10_atbats.copy()
                            
                            # Format columns for display
                            if 'pitch_type' in display_atbats.columns:
                                display_atbats['Pitch Type'] = display_atbats['pitch_type'].apply(get_pitch_type_name)
                            
                            if 'launch_speed' in display_atbats.columns:
                                display_atbats['Exit Velo'] = display_atbats['launch_speed'].apply(lambda x: f"**{x:.1f}**" if x > 100 else f"{x:.1f}")
                            
                            if 'launch_angle' in display_atbats.columns:
                                display_atbats['Launch Angle'] = display_atbats['launch_angle'].apply(lambda x: f"{x:.1f}°")
                            
                            if 'events' in display_atbats.columns:
                                display_atbats['Result'] = display_atbats['events'].apply(lambda x: x.replace('_', ' ').title())
                            
                            if 'hit_distance_sc' in display_atbats.columns:
                                display_atbats['Distance'] = display_atbats['hit_distance_sc'].apply(lambda x: f"{int(x)} ft" if pd.notna(x) else "N/A")
                            
                            if 'game_date' in display_atbats.columns:
                                display_atbats['Date'] = pd.to_datetime(display_atbats['game_date']).dt.strftime('%m/%d')
                            
                            if 'p_throws' in display_atbats.columns:
                                display_atbats['vs'] = display_atbats['p_throws'].apply(lambda x: f"{x}HP")
                            
                            # Select columns for display
                            display_columns = []
                            column_mapping = {
                                'Date': 'Date',
                                'Pitch Type': 'Pitch Type', 
                                'Exit Velo': 'Exit Velo (mph)',
                                'Launch Angle': 'Launch Angle',
                                'Distance': 'Distance',
                                'Result': 'Result',
                                'vs': 'vs'
                            }
                            
                            for col, display_name in column_mapping.items():
                                if col in display_atbats.columns:
                                    display_columns.append(col)
                            
                            final_display = display_atbats[display_columns].copy()
                            final_display.columns = [column_mapping.get(col, col) for col in display_columns]
                            
                            st.dataframe(
                                final_display,
                                width='stretch',
                                hide_index=True
                            )
                            
                            # Summary stats for the last 10
                            if 'launch_speed' in last_10_atbats.columns:
                                avg_exit_velo = last_10_atbats['launch_speed'].mean()
                                max_exit_velo = last_10_atbats['launch_speed'].max()
                                hard_hits = (last_10_atbats['launch_speed'] >= 95).sum()
                                
                                col1, col2, col3 = st.columns(3)
                                with col1:
                                    st.metric("Avg Exit Velo", f"{avg_exit_velo:.1f} mph")
                                with col2:
                                    st.metric("Max Exit Velo", f"{max_exit_velo:.1f} mph") 
                                with col3:
                                    st.metric("Hard Hits", f"{hard_hits}/{len(last_10_atbats)}")
                        else:
                            st.info("No recent at-bats with exit velocity data found for this analysis")
                    else:
                        st.info("No data available for last 10 at-bats analysis")
                    
                    # Add separator between batters in multi-batter mode
                    if multi_batter_mode and i < len(batters_to_analyze) - 1:
                        st.markdown("---")
                        st.markdown("")  # Add some spacing
            
            elif analysis_type == "Batter vs All Pitchers":
                # Batter analysis against all pitchers
                if batter_info is None:
                    st.error("Batter information not found")
                    st.stop()
                header_text = f"📊 {batter_info['name']} - Season Analysis"
                if recent_atbats_filter:
                    header_text += f" (Last {recent_atbats_filter} At-Bats)"
                st.header(header_text)
                st.subheader(f"Date Range: {start_date} to {end_date}")
                
                # Load batter data (with recent filter if specified)
                if recent_atbats_filter:
                    batter_data = data_loader.get_recent_batter_data(
                        batter_info['id'], start_date, end_date, recent_atbats_filter
                    )
                    st.info(f"Analysis limited to the batter's last {recent_atbats_filter} at-bats.")
                else:
                    batter_data = data_loader.get_batter_data(batter_info['id'], start_date, end_date)
                
                if batter_data is None or len(batter_data) == 0:
                    st.warning("No data found for this batter in the specified date range.")
                else:
                    # Overall metrics
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.subheader("📈 Overall Stats")
                        overall_metrics = metrics_calc.calculate_batter_metrics(batter_data)
                        
                        st.metric("Batting Average", format_number(overall_metrics['avg'], 3))
                        st.metric("Slugging %", format_number(overall_metrics['slg'], 3))
                        st.metric("ISO Power", format_number(overall_metrics['iso'], 3))
                        st.metric("OPS", format_number(overall_metrics['slg'] + overall_metrics['obp'], 3))
                    
                    with col2:
                        st.subheader("💪 Power Metrics")
                        st.metric("Home Runs", int(overall_metrics['home_runs']))
                        st.metric("Barrel Rate", f"{format_number(overall_metrics['barrel_rate'] * 100, 1)}%")
                        st.metric("Hard Hit Rate", f"{format_number(overall_metrics['hard_hit_rate'] * 100, 1)}%")
                        st.metric("Avg Exit Velocity", f"{format_number(overall_metrics['avg_exit_velo'], 1)} mph")
                    
                    with col3:
                        st.subheader("📊 Sample Size")
                        st.metric("Total Pitches", len(batter_data))
                        st.metric("Plate Appearances", batter_data['plate_appearance'].sum())
                        st.metric("At Bats", len(batter_data[batter_data['events'].notna()]))
                        st.metric("Date Range", f"{(end_date - start_date).days} days")
                    
                    # Performance by pitch type
                    st.subheader("⚡ Performance vs Different Pitch Types")
                    pitch_performance = metrics_calc.calculate_performance_by_pitch_type(batter_data)
                    
                    if not pitch_performance.empty:
                        pitch_performance = pitch_performance[pitch_performance['pitches'] >= min_pitches]
                        
                        if not pitch_performance.empty:
                            pitch_performance['pitch_name'] = pitch_performance['pitch_type'].apply(get_pitch_type_name)
                            
                            # Create bar chart
                            fig = make_subplots(
                                rows=2, cols=2,
                                subplot_titles=('Batting Average', 'Slugging %', 'ISO Power', 'Barrel Rate'),
                                specs=[[{"secondary_y": False}, {"secondary_y": False}],
                                       [{"secondary_y": False}, {"secondary_y": False}]]
                            )
                            
                            fig.add_trace(
                                go.Bar(x=pitch_performance['pitch_name'], y=pitch_performance['avg'], name='AVG'),
                                row=1, col=1
                            )
                            fig.add_trace(
                                go.Bar(x=pitch_performance['pitch_name'], y=pitch_performance['slg'], name='SLG'),
                                row=1, col=2
                            )
                            fig.add_trace(
                                go.Bar(x=pitch_performance['pitch_name'], y=pitch_performance['iso'], name='ISO'),
                                row=2, col=1
                            )
                            fig.add_trace(
                                go.Bar(x=pitch_performance['pitch_name'], y=pitch_performance['barrel_rate'], name='Barrel Rate'),
                                row=2, col=2
                            )
                            
                            fig.update_layout(height=600, showlegend=False)
                            st.plotly_chart(fig, width='stretch')
                            
                            # Performance table with bold formatting
                            display_df = pitch_performance[['pitch_name', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR']
                            
                            # Format numeric columns with bold highlighting for exceptional stats
                            display_df['AVG'] = display_df['AVG'].apply(lambda x: f"{x:.3f}")
                            display_df['SLG'] = display_df['SLG'].apply(lambda x: f"{x:.3f}")
                            display_df['ISO'] = display_df['ISO'].apply(lambda x: f"**{x:.3f}**" if x > 0.268 else f"{x:.3f}")
                            display_df['Barrel Rate'] = display_df['Barrel Rate'].apply(lambda x: f"**{(x * 100):.1f}%**" if (x * 100) > 12.5 else f"{(x * 100):.1f}%")
                            display_df['HR'] = display_df['HR'].apply(lambda x: f"**{int(x)}**" if x > 4 else str(int(x)))
                            
                            st.dataframe(
                                display_df,
                                width='stretch',
                                hide_index=True
                            )
                        else:
                            st.info("No pitch types with sufficient sample size for analysis")
                    
                    # Exit velocity analysis for all pitchers
                    st.subheader("⚡ Exit Velocity vs All Pitch Types")
                    exit_velo_data = metrics_calc.calculate_exit_velocity_by_pitch_type(batter_data)
                    
                    if not exit_velo_data.empty:
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            # Exit velocity chart
                            exit_velo_data['pitch_name'] = exit_velo_data['pitch_type'].apply(get_pitch_type_name)
                            fig = px.bar(
                                exit_velo_data,
                                x='pitch_name',
                                y='avg_exit_velo',
                                title='Average Exit Velocity by Pitch Type',
                                labels={'avg_exit_velo': 'Avg Exit Velocity (mph)', 'pitch_name': 'Pitch Type'}
                            )
                            fig.update_layout(showlegend=False)
                            st.plotly_chart(fig, width='stretch')
                        
                        with col2:
                            # Exit velocity table with bold formatting
                            display_exit_df = exit_velo_data[['pitch_name', 'contact_events', 'avg_exit_velo', 'max_exit_velo', 'hard_hit_rate']].copy()
                            display_exit_df.columns = ['Pitch Type', 'Contact', 'Avg EV', 'Max EV', 'Hard Hit %']
                            
                            # Apply bold formatting for exit velocity over 100mph
                            def format_exit_velo(val, column):
                                if column == 'Avg EV' and val > 100:
                                    return f"**{val:.1f}**"
                                elif column == 'Max EV' and val > 100:
                                    return f"**{val:.1f}**"
                                elif column == 'Avg EV' or column == 'Max EV':
                                    return f"{val:.1f}"
                                elif column == 'Hard Hit %':
                                    return f"{(val * 100):.1f}%"
                                else:
                                    return val
                            
                            # Format the dataframe
                            for col in ['Avg EV', 'Max EV', 'Hard Hit %']:
                                if col in display_exit_df.columns:
                                    display_exit_df[col] = display_exit_df[col].apply(lambda x: format_exit_velo(x, col))
                            
                            st.dataframe(
                                display_exit_df,
                                width='stretch',
                                hide_index=True
                            )
                    else:
                        st.info("No exit velocity data available for contact events")
            
            elif analysis_type == "Team vs Specific Pitcher":
                # Team vs Pitcher analysis
                if pitcher_info is None or team_name is None:
                    if pitcher_info is None:
                        st.error("Pitcher information not found")
                    if team_name is None:
                        st.error("Please select a team")
                    st.stop()
                
                st.header(f"📊 {team_name} vs {pitcher_info['name']}")
                st.subheader(f"Date Range: {start_date} to {end_date}")
                st.info("Analysis shows how each team batter performs against the pitcher's most frequently used pitches (>20% usage)")
                
                # Get team roster
                team_roster = data_loader.get_team_roster(team_name)
                if not team_roster:
                    st.error("Could not load team roster")
                    st.stop()
                
                # Get pitcher's top pitches (>20% usage)
                pitcher_mix, pitcher_handedness = data_loader.get_pitcher_pitch_mix(
                    pitcher_info['id'], start_date, end_date
                )
                
                if pitcher_mix is None or pitcher_mix.empty:
                    st.error("Could not load pitcher's pitch mix data")
                    st.stop()
                
                top_pitches = pitcher_mix[pitcher_mix['percentage'] > 20]['pitch_type'].tolist()
                if not top_pitches:
                    st.warning("No pitches found with >20% usage. Using all pitcher's pitches.")
                    top_pitches = pitcher_mix['pitch_type'].tolist()
                
                # Display detailed pitcher pitch mix analysis
                st.subheader(f"🎯 {pitcher_info['name']}'s Pitch Arsenal")
                
                col1, col2 = st.columns([1, 2])
                
                with col1:
                    st.write("**Pitch Mix Breakdown:**")
                    for _, row in pitcher_mix.iterrows():
                        pitch_name = get_pitch_type_name(row['pitch_type'])
                        percentage = row['percentage']
                        is_top_pitch = row['pitch_type'] in top_pitches
                        
                        if is_top_pitch:
                            st.write(f"⭐ **{pitch_name}**: {percentage:.1f}% ({row['count']} pitches)")
                        else:
                            st.write(f"• {pitch_name}: {percentage:.1f}% ({row['count']} pitches)")
                    
                    st.caption("⭐ indicates pitches used >20% of the time")
                
                with col2:
                    # Create pitch mix pie chart
                    if len(pitcher_mix) > 0:
                        fig_pie = px.pie(
                            pitcher_mix.head(6),  # Show top 6 pitches
                            values='percentage',
                            names=pitcher_mix.head(6)['pitch_type'].apply(get_pitch_type_name),
                            title=f"{pitcher_info['name']}'s Pitch Usage"
                        )
                        fig_pie.update_traces(textposition='inside', textinfo='percent+label')
                        fig_pie.update_layout(height=400)
                        st.plotly_chart(fig_pie, use_container_width=True)
                
                st.info(f"📊 **Focus Analysis**: How {team_name} batters perform against {', '.join([get_pitch_type_name(pt) for pt in top_pitches])}")
                
                # Analyze each batter on the team vs pitcher's specific pitch arsenal (from all opposing pitchers)
                team_results = []
                
                # Get all pitch types that this pitcher throws
                pitcher_pitch_types = pitcher_mix['pitch_type'].tolist()
                
                with st.spinner(f"Analyzing team batters vs {pitcher_info['name']}'s pitch arsenal from all opposing pitchers..."):
                    for player in team_roster:
                        batter_id = player['id']
                        batter_name = player['name']
                        position = player['position']
                        
                        try:
                            # Get batter's overall data from the season (vs all pitchers)
                            batter_data = data_loader.get_batter_data(batter_id, start_date, end_date)
                            
                            if batter_data is not None and not batter_data.empty:
                                # Filter to only include the pitch types that the selected pitcher throws
                                filtered_data = batter_data[batter_data['pitch_type'].isin(pitcher_pitch_types)]
                                
                                # Also filter by pitcher handedness if available
                                if pitcher_handedness and 'p_throws' in filtered_data.columns:
                                    filtered_data = filtered_data[filtered_data['p_throws'] == pitcher_handedness]
                                
                                if len(filtered_data) >= min_pitches:  # Minimum sample size
                                    # Calculate overall metrics against this pitcher's pitch arsenal
                                    overall_metrics = metrics_calc.calculate_batter_metrics(filtered_data)
                                    
                                    # Calculate performance by specific pitch type
                                    pitch_performance = metrics_calc.calculate_performance_by_pitch_type(filtered_data)
                                    
                                    # Filter pitch performance to only include the pitcher's arsenal
                                    pitch_performance = pitch_performance[pitch_performance['pitch_type'].isin(pitcher_pitch_types)]
                                    
                                    # Store results with expanded sample size
                                    team_results.append({
                                        'Player': batter_name,
                                        'Position': position,
                                        'Pitches': len(filtered_data),
                                        'AVG': overall_metrics['avg'],
                                        'SLG': overall_metrics['slg'],
                                        'ISO': overall_metrics['iso'],
                                        'OBP': overall_metrics['obp'],
                                        'OPS': overall_metrics['slg'] + overall_metrics['obp'],
                                        'Barrel Rate': overall_metrics['barrel_rate'],
                                        'HR': int(overall_metrics['home_runs']),
                                        'Hard Hit Rate': overall_metrics['hard_hit_rate'],
                                        'Avg Exit Velo': overall_metrics['avg_exit_velo'],
                                        'pitch_performance': pitch_performance  # Store for detailed breakdown
                                    })
                        except Exception as e:
                            # Skip players with errors (likely no data)
                            continue
                
                # Display results with expanded pitch arsenal analysis
                if team_results:
                    st.subheader(f"⚡ {team_name} vs {pitcher_info['name']}'s Pitch Arsenal")
                    st.info(f"Showing how each {team_name} batter performs vs {pitcher_info['name']}'s pitch types from ALL opposing pitchers (expanded sample size)")
                    
                    # Prepare main summary table (excluding pitch_performance column for display)
                    team_df = pd.DataFrame(team_results)
                    display_columns = ['Player', 'Position', 'Pitches', 'AVG', 'SLG', 'ISO', 'OBP', 'OPS', 'Barrel Rate', 'HR', 'Hard Hit Rate', 'Avg Exit Velo']
                    main_display_df = team_df[display_columns].copy()
                    main_display_df = main_display_df.sort_values('OPS', ascending=False)
                    
                    # Format the display with bold highlighting
                    main_display_df['AVG'] = main_display_df['AVG'].apply(lambda x: f"**{x:.3f}**" if x > 0.300 else f"{x:.3f}")
                    main_display_df['SLG'] = main_display_df['SLG'].apply(lambda x: f"**{x:.3f}**" if x > 0.500 else f"{x:.3f}")
                    main_display_df['ISO'] = main_display_df['ISO'].apply(lambda x: f"**{x:.3f}**" if x > 0.268 else f"{x:.3f}")
                    main_display_df['OBP'] = main_display_df['OBP'].apply(lambda x: f"**{x:.3f}**" if x > 0.350 else f"{x:.3f}")
                    main_display_df['OPS'] = main_display_df['OPS'].apply(lambda x: f"**{x:.3f}**" if x > 0.850 else f"{x:.3f}")
                    main_display_df['Barrel Rate'] = main_display_df['Barrel Rate'].apply(lambda x: f"**{(x * 100):.1f}%**" if (x * 100) > 12.5 else f"{(x * 100):.1f}%")
                    main_display_df['HR'] = main_display_df['HR'].apply(lambda x: f"**{x}**" if x > 1 else str(x))
                    main_display_df['Hard Hit Rate'] = main_display_df['Hard Hit Rate'].apply(lambda x: f"**{(x * 100):.1f}%**" if (x * 100) > 40 else f"{(x * 100):.1f}%")
                    main_display_df['Avg Exit Velo'] = main_display_df['Avg Exit Velo'].apply(lambda x: f"**{x:.1f}**" if x > 90 else f"{x:.1f}" if x > 0 else "N/A")
                    
                    st.dataframe(
                        main_display_df,
                        width='stretch',
                        hide_index=True
                    )
                    
                    # Show detailed pitch type breakdown for players with multiple pitch types faced
                    players_with_pitch_data = [result for result in team_results if not result['pitch_performance'].empty]
                    
                    if players_with_pitch_data:
                        st.subheader(f"🎯 Performance vs {pitcher_info['name']}'s Pitch Arsenal by Type")
                        
                        # Create expandable sections for each player
                        for result in players_with_pitch_data:
                            player_name = result['Player']
                            pitch_performance = result['pitch_performance']
                            
                            # Only show if they faced multiple pitch types or significant data
                            if len(pitch_performance) > 1 or pitch_performance['pitches'].sum() >= min_pitches:
                                with st.expander(f"📊 {player_name} vs {pitcher_info['name']}'s Arsenal - Pitch Breakdown"):
                                    # Format pitch performance similar to individual analysis
                                    display_pitch_df = pitch_performance[['pitch_type', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs']].copy()
                                    display_pitch_df['pitch_type'] = display_pitch_df['pitch_type'].apply(get_pitch_type_name)
                                    display_pitch_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR']
                                    
                                    # Add weighted average row
                                    total_pitches = display_pitch_df['Pitches'].sum()
                                    if total_pitches > 0:
                                        weighted_avg = (display_pitch_df['AVG'] * display_pitch_df['Pitches']).sum() / total_pitches
                                        weighted_slg = (display_pitch_df['SLG'] * display_pitch_df['Pitches']).sum() / total_pitches
                                        weighted_iso = (display_pitch_df['ISO'] * display_pitch_df['Pitches']).sum() / total_pitches
                                        weighted_barrel_rate = (display_pitch_df['Barrel Rate'] * display_pitch_df['Pitches']).sum() / total_pitches
                                        total_hr = display_pitch_df['HR'].sum()
                                        
                                        avg_row = {
                                            'Pitch Type': 'OVERALL',
                                            'Pitches': total_pitches,
                                            'AVG': weighted_avg,
                                            'SLG': weighted_slg,
                                            'ISO': weighted_iso,
                                            'Barrel Rate': weighted_barrel_rate,
                                            'HR': total_hr
                                        }
                                        display_pitch_df = pd.concat([display_pitch_df, pd.DataFrame([avg_row])], ignore_index=True)
                                    
                                    # Format with highlighting
                                    display_pitch_df['AVG'] = display_pitch_df['AVG'].apply(lambda x: f"**{x:.3f}**" if x > 0.300 else f"{x:.3f}")
                                    display_pitch_df['SLG'] = display_pitch_df['SLG'].apply(lambda x: f"**{x:.3f}**" if x > 0.500 else f"{x:.3f}")
                                    display_pitch_df['ISO'] = display_pitch_df['ISO'].apply(lambda x: f"**{x:.3f}**" if x > 0.268 else f"{x:.3f}")
                                    display_pitch_df['Barrel Rate'] = display_pitch_df['Barrel Rate'].apply(lambda x: f"**{(x * 100):.1f}%**" if (x * 100) > 12.5 else f"{(x * 100):.1f}%")
                                    display_pitch_df['HR'] = display_pitch_df['HR'].apply(lambda x: f"**{int(x)}**" if x > 2 else str(int(x)))
                                    
                                    st.dataframe(
                                        display_pitch_df,
                                        width='stretch',
                                        hide_index=True
                                    )
                    
                    st.caption(f"📈 **Pitch Arsenal Analysis**: {len(team_results)} batters vs {pitcher_info['name']}'s pitch types from all opposing pitchers (minimum 10 pitches)")
                    st.caption("**Bold formatting**: AVG >.300, SLG >.500, ISO >.268, OBP >.350, OPS >.850, Barrel Rate >12.5%, Hard Hit >40%, Exit Velo >90 mph")
                    
                    # Show analysis context
                    total_pitches_analyzed = sum([result['Pitches'] for result in team_results])
                    st.info(f"📊 **Analysis includes {total_pitches_analyzed:,} total pitches** from all opposing {pitcher_handedness or 'LHP/RHP'} pitchers throwing {', '.join([get_pitch_type_name(pt) for pt in pitcher_pitch_types])}")
                else:
                    st.warning(f"No {team_name} batters found with sufficient data against {pitcher_info['name']}'s pitch arsenal")
                    st.info(f"Looking for batters who have faced {', '.join([get_pitch_type_name(pt) for pt in pitcher_pitch_types])} from {pitcher_handedness or 'any handedness'} pitchers in the selected date range.")
                    st.info("Try expanding the date range or selecting a different pitcher.")

            elif analysis_type == "Team Batting Roster":
                # Team Roster Display
                if team_name is None:
                    st.error("Please select a team")
                    st.stop()
                
                st.header(f"📋 {team_name} - Batting Roster")
                st.info("Current roster information from multiple data sources")
                
                # Get team roster
                with st.spinner("Loading team roster..."):
                    team_roster = data_loader.get_team_roster(team_name)
                    
                if not team_roster:
                    st.error("Could not load team roster")
                    st.stop()
                
                # Display roster in a clean format
                st.subheader(f"🏟️ {team_name} Players")
                
                # Convert roster to DataFrame for better display
                roster_df = pd.DataFrame(team_roster)
                
                # Group by position for better organization
                position_order = ['C', '1B', '2B', '3B', 'SS', 'LF', 'CF', 'RF', 'DH', 'OF', 'IF', 'P', 'SP', 'RP']
                
                # Create columns for different position groups
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.markdown("**🧤 Infielders & Catchers**")
                    infield_positions = ['C', '1B', '2B', '3B', 'SS', 'IF']
                    infield_players = roster_df[roster_df['position'].isin(infield_positions)]
                    
                    if not infield_players.empty:
                        for _, player in infield_players.iterrows():
                            st.write(f"• **{player['name']}** ({player['position']})")
                    else:
                        st.write("No infield players found")
                
                with col2:
                    st.markdown("**🏃 Outfielders**")
                    outfield_positions = ['LF', 'CF', 'RF', 'OF', 'DH']
                    outfield_players = roster_df[roster_df['position'].isin(outfield_positions)]
                    
                    if not outfield_players.empty:
                        for _, player in outfield_players.iterrows():
                            st.write(f"• **{player['name']}** ({player['position']})")
                    else:
                        st.write("No outfield players found")
                
                with col3:
                    st.markdown("**⚾ Pitchers**")
                    pitcher_positions = ['P', 'SP', 'RP']
                    pitcher_players = roster_df[roster_df['position'].isin(pitcher_positions)]
                    
                    if not pitcher_players.empty:
                        for _, player in pitcher_players.iterrows():
                            st.write(f"• **{player['name']}** ({player['position']})")
                    else:
                        st.write("No pitchers found")
                
                # Summary statistics
                st.subheader("📊 Roster Summary")
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    total_players = len(roster_df)
                    st.metric("Total Players", total_players)
                
                with col2:
                    position_counts = roster_df['position'].value_counts()
                    most_common_pos = position_counts.index[0] if not position_counts.empty else "N/A"
                    st.metric("Most Common Position", most_common_pos)
                
                with col3:
                    infield_count = len(roster_df[roster_df['position'].isin(['C', '1B', '2B', '3B', 'SS', 'IF'])])
                    st.metric("Infielders", infield_count)
                
                with col4:
                    outfield_count = len(roster_df[roster_df['position'].isin(['LF', 'CF', 'RF', 'OF', 'DH'])])
                    st.metric("Outfielders", outfield_count)
                
                # Full roster table
                st.subheader("📋 Complete Roster Table")
                
                # Clean up the display DataFrame
                display_roster = roster_df.copy()
                display_roster = display_roster.rename(columns={
                    'name': 'Player Name',
                    'position': 'Position',
                    'id': 'Player ID'
                })
                
                # Sort by position using custom order
                def position_sort_key(pos):
                    try:
                        return position_order.index(pos)
                    except ValueError:
                        return len(position_order)
                
                display_roster['sort_key'] = display_roster['Position'].apply(position_sort_key)
                display_roster = display_roster.sort_values('sort_key').drop('sort_key', axis=1)
                
                st.dataframe(
                    display_roster[['Player Name', 'Position']],
                    width='stretch',
                    hide_index=True
                )
                
                st.caption(f"📈 **Roster loaded from**: Multiple sources including MLB API, rotowire.com, and known star players")

            elif analysis_type == "Daily Lineups":
                # Daily Lineups Display
                st.header("📅 Today's MLB Starting Lineups")
                st.info("Live starting lineups scraped from rotowire.com daily lineups page")
                
                # Get daily lineups
                with st.spinner("Loading today's lineups..."):
                    daily_lineups = data_loader.get_daily_lineups()
                    
                if not daily_lineups:
                    st.warning("Could not load today's lineups. The page may not have lineup data available yet.")
                    st.info("Lineups are typically posted 2-3 hours before game time.")
                    st.stop()
                
                # Display lineups
                st.subheader(f"🏟️ Starting Lineups for Today")
                st.info(f"Found lineups for {len(daily_lineups)} teams")
                
                # Create tabs for each team if multiple teams have lineups
                if len(daily_lineups) > 1:
                    team_names = list(daily_lineups.keys())
                    tabs = st.tabs(team_names)
                    
                    for tab, team in zip(tabs, team_names):
                        with tab:
                            lineup = daily_lineups[team]
                            _display_team_lineup(team, lineup)
                else:
                    # Single team display
                    for team, lineup in daily_lineups.items():
                        _display_team_lineup(team, lineup)
                
                # Summary section
                st.subheader("📊 Lineup Summary")
                
                total_players = sum(len(lineup) for lineup in daily_lineups.values())
                teams_with_lineups = len(daily_lineups)
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.metric("Teams with Lineups", teams_with_lineups)
                
                with col2:
                    st.metric("Total Players Listed", total_players)
                
                with col3:
                    avg_lineup_size = total_players / teams_with_lineups if teams_with_lineups > 0 else 0
                    st.metric("Average Lineup Size", f"{avg_lineup_size:.1f}")
                
                st.caption("📅 **Data source**: rotowire.com daily lineups page - updated throughout the day")

            elif analysis_type == "Team Batting Roster vs Starting Pitcher":
                # Team Roster vs Starting Pitcher Analysis
                if team_name is None or pitcher_info is None:
                    if team_name is None:
                        st.error("Please select a team")
                    if pitcher_info is None:
                        st.error("Pitcher information not found")
                    st.stop()
                
                st.header(f"📊 {team_name} Roster vs {pitcher_info['name']}")
                st.subheader(f"Date Range: {start_date} to {end_date}")
                st.info("Individual batter performance analysis for each team member against the selected pitcher")
                
                # Get team roster
                with st.spinner("Loading team roster..."):
                    team_roster = data_loader.get_team_roster(team_name)
                    
                if not team_roster:
                    st.error("Could not load team roster")
                    st.stop()
                
                # Get pitcher's pitch mix first
                pitcher_mix, pitcher_handedness = data_loader.get_pitcher_pitch_mix(
                    pitcher_info['id'], start_date, end_date
                )
                
                # Display pitcher handedness info
                if pitcher_handedness:
                    handedness_text = "Left-handed" if pitcher_handedness == 'L' else "Right-handed"
                    st.info(f"🥎 Pitcher Profile: {pitcher_info['name']} ({handedness_text})")
                
                if pitcher_mix is None or pitcher_mix.empty:
                    st.error("Could not load pitcher's pitch mix data")
                    st.stop()
                
                # Get pitcher's significant pitch types (>10% usage)
                significant_pitches = pitcher_mix[pitcher_mix['percentage'] >= 10]['pitch_type'].tolist()
                if not significant_pitches:
                    st.warning("No pitches found with >10% usage. Using all pitcher's pitches.")
                    significant_pitches = pitcher_mix['pitch_type'].tolist()
                
                pitch_type_names = [get_pitch_type_name(pt) for pt in significant_pitches]
                handedness_note = f" from {pitcher_handedness}H pitchers" if pitcher_handedness else ""
                st.info(f"🎯 Analyzing each batter vs {pitcher_info['name']}'s pitch arsenal: {', '.join(pitch_type_names)}{handedness_note}")
                
                # Analyze each batter vs the pitcher's pitch types (from all opposing pitchers)
                roster_results = []
                
                with st.spinner("Analyzing each batter vs pitcher's pitch types..."):
                    for player in team_roster:
                        player_name = player['name']
                        player_id = player['id']
                        
                        try:
                            # Get batter's performance against pitcher's pitch types from ALL opposing pitchers
                            batter_data = data_loader.get_batter_data(player_id, start_date, end_date)
                            
                            if batter_data is not None and not batter_data.empty:
                                # Filter to significant pitch types only
                                filtered_data = batter_data[batter_data['pitch_type'].isin(significant_pitches)]
                                
                                # Also filter by pitcher handedness to match the selected pitcher's throwing style
                                if pitcher_handedness and 'p_throws' in filtered_data.columns:
                                    filtered_data = filtered_data[filtered_data['p_throws'] == pitcher_handedness]
                                
                                if len(filtered_data) >= min_pitches:  # Minimum sample size
                                    # Calculate comprehensive stats
                                    total_pitches = len(filtered_data)
                                    batting_metrics = metrics_calc.calculate_batting_metrics(filtered_data)
                                    
                                    # Get advanced metrics
                                    avg_exit_velo = filtered_data['launch_speed'].mean() if 'launch_speed' in filtered_data.columns else 0
                                    avg_launch_angle = filtered_data['launch_angle'].mean() if 'launch_angle' in filtered_data.columns else 0
                                    
                                    # Barrel rate calculation
                                    barrel_rate = 0
                                    hard_hit_rate = 0
                                    if 'launch_speed' in filtered_data.columns and 'launch_angle' in filtered_data.columns:
                                        barrel_rate = len(filtered_data[
                                            (filtered_data['launch_speed'] >= 98) & 
                                            (filtered_data['launch_angle'] >= 26) & 
                                            (filtered_data['launch_angle'] <= 30)
                                        ]) / total_pitches if total_pitches > 0 else 0
                                        
                                        hard_hit_rate = len(filtered_data[
                                            filtered_data['launch_speed'] >= 95
                                        ]) / total_pitches if total_pitches > 0 else 0
                                    
                                    roster_results.append({
                                        'Player': player_name,
                                        'Position': player.get('position', ''),
                                        'AB': batting_metrics['at_bats'],
                                        'H': batting_metrics['hits'],
                                        'AVG': batting_metrics['avg'],
                                        'OBP': batting_metrics['obp'],
                                        'SLG': batting_metrics['slg'],
                                        'OPS': batting_metrics['ops'],
                                        'ISO': batting_metrics['iso'],
                                        'HR': batting_metrics['home_runs'],
                                        'RBI': batting_metrics['rbis'],
                                        'K': batting_metrics['strikeouts'],
                                        'BB': batting_metrics['walks'],
                                        'Pitches': total_pitches,
                                        'Exit Velo': avg_exit_velo,
                                        'Launch Angle': avg_launch_angle,
                                        'Barrel Rate': barrel_rate,
                                        'Hard Hit Rate': hard_hit_rate
                                    })
                        except Exception as e:
                            # Skip players with no data or errors
                            continue
                
                if roster_results:
                    st.subheader(f"📈 Roster Performance vs {pitcher_info['name']}'s Pitch Types")
                    
                    # Convert to DataFrame for display
                    results_df = pd.DataFrame(roster_results)
                    
                    # Sort by OPS descending
                    results_df = results_df.sort_values('OPS', ascending=False)
                    
                    # Format the display DataFrame for better readability
                    display_df = results_df.copy()
                    
                    # Round numeric columns appropriately
                    display_df['AVG'] = display_df['AVG'].round(3)
                    display_df['OBP'] = display_df['OBP'].round(3)
                    display_df['SLG'] = display_df['SLG'].round(3)
                    display_df['OPS'] = display_df['OPS'].round(3)
                    display_df['ISO'] = display_df['ISO'].round(3)
                    display_df['Exit Velo'] = display_df['Exit Velo'].round(1)
                    display_df['Launch Angle'] = display_df['Launch Angle'].round(1)
                    display_df['Barrel Rate'] = (display_df['Barrel Rate'] * 100).round(1)
                    display_df['Hard Hit Rate'] = (display_df['Hard Hit Rate'] * 100).round(1)
                    
                    # Add percentage signs to rate columns
                    display_df['Barrel Rate'] = display_df['Barrel Rate'].astype(str) + '%'
                    display_df['Hard Hit Rate'] = display_df['Hard Hit Rate'].astype(str) + '%'
                    
                    # Display the results table
                    st.dataframe(
                        display_df,
                        width='stretch',
                        hide_index=True
                    )
                    
                    # Summary statistics
                    st.subheader("📊 Team Summary vs Pitcher")
                    col1, col2, col3, col4 = st.columns(4)
                    
                    with col1:
                        total_players = len(results_df)
                        st.metric("Players with Data", total_players)
                    
                    with col2:
                        team_avg = results_df['AVG'].mean()
                        st.metric("Team AVG", f"{team_avg:.3f}")
                    
                    with col3:
                        team_ops = results_df['OPS'].mean()
                        st.metric("Team OPS", f"{team_ops:.3f}")
                    
                    with col4:
                        total_hrs = results_df['HR'].sum()
                        st.metric("Total HRs", int(total_hrs))
                    
                    st.caption(f"📈 **Analysis includes {len(results_df)} players** with at least 10 pitches faced against {pitcher_info['name']}'s pitch types from all opposing pitchers")
                    st.caption("**Columns**: AB=At Bats, H=Hits, AVG=Batting Average, OBP=On-Base %, SLG=Slugging %, OPS=On-base Plus Slugging, ISO=Isolated Power, HR=Home Runs, RBI=Runs Batted In, K=Strikeouts, BB=Walks")
                
                else:
                    st.warning(f"No {team_name} batters found with sufficient data (minimum 10 pitches) against {pitcher_info['name']}'s pitch types")
                    st.info("Try expanding the date range or selecting a different pitcher.")

            else:  # Pitcher vs All Batters
                if pitcher_info is None:
                    st.error("Pitcher information not found")
                    st.stop()
                st.header(f"📊 {pitcher_info['name']} - Pitching Analysis")
                st.subheader(f"Date Range: {start_date} to {end_date}")
                
                # Load pitcher data
                pitcher_data = data_loader.get_pitcher_data(pitcher_info['id'], start_date, end_date)
                
                if pitcher_data is None or len(pitcher_data) == 0:
                    st.warning("No data found for this pitcher in the specified date range.")
                else:
                    # Overall pitching metrics
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.subheader("🎯 Pitch Arsenal")
                        pitch_mix = metrics_calc.calculate_pitch_mix(pitcher_data)
                        
                        if not pitch_mix.empty:
                            for _, row in pitch_mix.iterrows():
                                st.metric(
                                    get_pitch_type_name(row['pitch_type']),
                                    f"{row['percentage']:.1f}%"
                                )
                    
                    with col2:
                        st.subheader("📈 Results Against")
                        pitching_metrics = metrics_calc.calculate_pitching_metrics(pitcher_data)
                        
                        st.metric("Opponent AVG", format_number(pitching_metrics['opp_avg'], 3))
                        st.metric("Opponent SLG", format_number(pitching_metrics['opp_slg'], 3))
                        st.metric("WHIP", format_number(pitching_metrics['whip'], 2))
                        st.metric("K/9", format_number(pitching_metrics['k_per_9'], 1))
                    
                    with col3:
                        st.subheader("📊 Sample Size")
                        st.metric("Total Pitches", len(pitcher_data))
                        st.metric("Innings Pitched", format_number(pitching_metrics['innings_pitched'], 1))
                        st.metric("Batters Faced", len(pitcher_data[pitcher_data['events'].notna()]))
                        st.metric("Strikeouts", int(pitching_metrics['strikeouts']))
                    
                    # Pitch mix visualization
                    st.subheader("🎯 Pitch Mix Breakdown")
                    
                    if not pitch_mix.empty:
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            fig = px.pie(
                                values=pitch_mix['percentage'],
                                names=[get_pitch_type_name(pt) for pt in pitch_mix['pitch_type']],
                                title="Pitch Usage %"
                            )
                            fig.update_traces(textposition='inside', textinfo='percent+label')
                            st.plotly_chart(fig, width='stretch')
                        
                        with col2:
                            # Pitch effectiveness
                            pitch_effectiveness = metrics_calc.calculate_pitch_effectiveness(pitcher_data)
                            
                            if not pitch_effectiveness.empty:
                                pitch_effectiveness['pitch_name'] = pitch_effectiveness['pitch_type'].apply(get_pitch_type_name)
                                
                                fig = px.bar(
                                    pitch_effectiveness,
                                    x='pitch_name',
                                    y='whiff_rate',
                                    title="Whiff Rate by Pitch Type"
                                )
                                fig.update_yaxis(title="Whiff Rate")
                                fig.update_xaxis(title="Pitch Type")
                                st.plotly_chart(fig, width='stretch')
                    
                    # Detailed pitch analysis table
                    st.subheader("⚡ Pitch Type Analysis")
                    pitch_analysis = metrics_calc.calculate_detailed_pitch_analysis(pitcher_data)
                    
                    if not pitch_analysis.empty:
                        pitch_analysis = pitch_analysis[pitch_analysis['pitches'] >= 10]
                        
                        if not pitch_analysis.empty:
                            pitch_analysis['pitch_name'] = pitch_analysis['pitch_type'].apply(get_pitch_type_name)
                            
                            display_df = pitch_analysis[['pitch_name', 'pitches', 'usage_pct', 'avg_velo', 'whiff_rate', 'opp_avg', 'opp_slg']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'Usage %', 'Avg Velo', 'Whiff Rate', 'Opp AVG', 'Opp SLG']
                            display_df['Usage %'] = display_df['Usage %'].round(1).astype(str) + '%'
                            display_df['Whiff Rate'] = (display_df['Whiff Rate'] * 100).round(1).astype(str) + '%'
                            display_df['Avg Velo'] = display_df['Avg Velo'].round(1).astype(str) + ' mph'
                            
                            st.dataframe(
                                display_df,
                                width='stretch',
                                hide_index=True
                            )
        
        except Exception as e:
            st.error(f"An error occurred while loading data: {str(e)}")
            st.info("Please try again or contact support if the issue persists.")

else:
    # Welcome screen
    st.markdown("""
    ## Welcome to MLB Batter vs Pitcher Analytics
    
    This application provides comprehensive analysis of MLB batter vs pitcher matchups using real Statcast data.
    
    ### Features:
    - **Detailed Matchup Analysis**: Compare specific batter vs pitcher performance
    - **Advanced Metrics**: ISO, barrel rate, hard hit rate, and more
    - **Pitch Mix Analysis**: See what pitches are thrown and how batters perform against them
    - **Interactive Visualizations**: Charts and graphs to understand performance trends
    - **Flexible Date Ranges**: Analyze full seasons or custom date ranges
    
    ### How to Use:
    1. **Select your analysis type** in the sidebar
    2. **Enter player names** (use format: "Last, First")
    3. **Choose your date range** (2024, 2023, 2022, or custom)
    4. **Set minimum sample size** for meaningful analysis
    5. **Click "Analyze Matchup"** to see detailed results
    
    ### Data Source:
    - **Baseball Savant**: Official MLB Statcast data
    - **MLB Stats API**: Player information and basic statistics
    
    *Start by entering player names in the sidebar and clicking "Analyze Matchup"*
    """)
    
    # Sample players for demonstration
    st.subheader("💡 Example Players to Try:")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        **Popular Batters:**
        - Trout, Mike
        - Judge, Aaron
        - Betts, Mookie
        - Freeman, Freddie
        - Soto, Juan
        """)
    
    with col2:
        st.markdown("""
        **Popular Pitchers:**
        - Cole, Gerrit
        - deGrom, Jacob
        - Scherzer, Max
        - Verlander, Justin
        - Burnes, Corbin
        """)

# Footer
st.markdown("---")
st.markdown("*Data provided by MLB Baseball Savant and MLB Stats API*")
