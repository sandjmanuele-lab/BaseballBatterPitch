import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, date
import warnings
warnings.filterwarnings('ignore')

from data_loader import DataLoader
from metrics_calculator import MetricsCalculator
from utils import format_number, get_pitch_type_name, validate_date_range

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
st.sidebar.subheader("Season")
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

# Player search
st.sidebar.subheader("Player Selection")

# Batter search
batter_name = st.sidebar.text_input(
    "Batter Name (Last, First)",
    placeholder="e.g., Trout, Mike"
)

# Pitcher search
pitcher_name = st.sidebar.text_input(
    "Pitcher Name (Last, First)",
    placeholder="e.g., Cole, Gerrit"
)

# Analysis type
analysis_type = st.sidebar.radio(
    "Analysis Type",
    ["Batter vs Specific Pitcher", "Batter vs All Pitchers", "Pitcher vs All Batters", "Team vs Specific Pitcher"]
)

# Team search (for team analysis)
team_name = None
if analysis_type == "Team vs Specific Pitcher":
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
if analysis_type != "Pitcher vs All Batters":
    st.sidebar.subheader("Analysis Options")
    use_recent_filter = st.sidebar.checkbox("Limit to Recent At-Bats")
    if use_recent_filter:
        recent_atbats_filter = st.sidebar.selectbox(
            "Number of Recent At-Bats",
            [5, 10, 15, 20, 25, 45],
            index=2  # Default to 15
        )

# Minimum sample size
min_pitches = st.sidebar.slider(
    "Minimum Pitches for Analysis",
    min_value=10,
    max_value=100,
    value=25,
    step=5
)

# Search button
search_clicked = st.sidebar.button("🔍 Analyze Matchup", type="primary")

# Main content area
if search_clicked:
    # Validation based on analysis type
    if analysis_type == "Batter vs Specific Pitcher":
        if not batter_name:
            st.error("Please enter a batter name")
            st.stop()
        if not pitcher_name:
            st.error("Please enter a pitcher name for specific matchup analysis")
            st.stop()
    elif analysis_type == "Batter vs All Pitchers":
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
    
    # Validate date range
    if not validate_date_range(start_date, end_date):
        st.error("Invalid date range. End date must be after start date.")
        st.stop()
    
    with st.spinner("Loading player data and statistics..."):
        try:
            # Look up player IDs
            batter_info = None
            pitcher_info = None
            
            if batter_name:
                batter_info = data_loader.lookup_player(batter_name)
                if not batter_info:
                    st.error(f"Batter '{batter_name}' not found. Please check spelling and use format 'Last, First'")
                    st.stop()
            
            if pitcher_name:
                pitcher_info = data_loader.lookup_player(pitcher_name)
                if not pitcher_info:
                    st.error(f"Pitcher '{pitcher_name}' not found. Please check spelling and use format 'Last, First'")
                    st.stop()
            
            # Load and analyze data based on analysis type
            if analysis_type == "Batter vs Specific Pitcher":
                # Specific matchup analysis
                if batter_info is None or pitcher_info is None:
                    st.error("Player information not found")
                    st.stop()
                header_text = f"📊 {batter_info['name']} vs {pitcher_info['name']}'s Pitch Mix"
                if recent_atbats_filter:
                    header_text += f" (Last {recent_atbats_filter} At-Bats)"
                st.header(header_text)
                st.subheader(f"Date Range: {start_date} to {end_date}")
                if recent_atbats_filter:
                    st.info(f"Analysis limited to the batter's last {recent_atbats_filter} at-bats against the pitcher's typical arsenal.")
                else:
                    st.info("This analysis shows how the batter performs against the types of pitches this pitcher typically throws.")
                
                # Initialize pitcher_handedness variable
                pitcher_handedness = None
                
                # Load batter vs pitch mix data (with recent filter if specified)
                if recent_atbats_filter:
                    batter_data_temp = data_loader.get_recent_batter_data(
                        batter_info['id'], start_date, end_date, recent_atbats_filter
                    )
                    # Get pitcher's pitch mix from full season data
                    _, pitcher_mix, pitcher_handedness = data_loader.get_batter_vs_pitch_mix(
                        batter_info['id'], pitcher_info['id'], start_date, end_date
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
                        batter_info['id'], pitcher_info['id'], start_date, end_date
                    )
                
                # Display pitcher handedness info after we have the data
                if pitcher_handedness:
                    handedness_text = "Left-handed" if pitcher_handedness == 'L' else "Right-handed"
                    st.info(f"🥎 Analysis filtered to show batter performance vs {handedness_text} pitchers only")
                
                if batter_vs_pitches is None or len(batter_vs_pitches) < min_pitches:
                    st.warning(f"Insufficient data for this analysis. Found {len(batter_vs_pitches) if batter_vs_pitches is not None else 0} pitches against relevant pitch types (minimum: {min_pitches})")
                    st.info("Try expanding the date range or lowering the minimum pitch requirement.")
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
                            batter_handedness = data_loader.get_batter_handedness(batter_info['id'])
                            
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
                            batter_handedness = data_loader.get_batter_handedness(batter_info['id'])
                            if batter_handedness:
                                handedness_text = "Left-handed" if batter_handedness == 'L' else "Right-handed"
                                st.info(f"🥎 {batter_info['name']} is a {handedness_text} batter")
                            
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
                            
                            # Create performance table with home runs
                            display_df = pitch_performance[['pitch_name_with_pct', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR']
                            
                            # Calculate weighted averages for the bottom row
                            total_pitches = display_df['Pitches'].sum()
                            weighted_avg = (display_df['AVG'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            weighted_slg = (display_df['SLG'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            weighted_iso = (display_df['ISO'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            weighted_barrel_rate = (display_df['Barrel Rate'] * display_df['Pitches']).sum() / total_pitches if total_pitches > 0 else 0
                            total_hr = display_df['HR'].sum()
                            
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
                                    
                                    # Add top pitches average row
                                    top_avg_row = {
                                        'Pitch Type': 'VS TOP PITCHES',
                                        'Pitches': top_total_pitches,
                                        'AVG': top_weighted_avg,
                                        'SLG': top_weighted_slg,
                                        'ISO': top_weighted_iso,
                                        'Barrel Rate': top_weighted_barrel_rate,
                                        'HR': top_total_hr
                                    }
                                    display_df = pd.concat([display_df, pd.DataFrame([top_avg_row])], ignore_index=True)
                            
                            # Add overall average row
                            avg_row = {
                                'Pitch Type': 'AVERAGE',
                                'Pitches': total_pitches,
                                'AVG': weighted_avg,
                                'SLG': weighted_slg,
                                'ISO': weighted_iso,
                                'Barrel Rate': weighted_barrel_rate,
                                'HR': total_hr
                            }
                            display_df = pd.concat([display_df, pd.DataFrame([avg_row])], ignore_index=True)
                            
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
                        source_data = data_loader.get_batter_data(batter_info['id'], start_date, end_date)
                    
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
                
                # Analyze each batter on the team with detailed pitch breakdown
                team_results = []
                detailed_pitch_results = []
                
                with st.spinner("Analyzing team batters..."):
                    for player in team_roster:
                        batter_id = player['id']
                        batter_name = player['name']
                        position = player['position']
                        
                        try:
                            # Get batter data against pitcher's handedness
                            batter_data = data_loader.get_batter_data(batter_id, start_date, end_date)
                            
                            if batter_data is not None and not batter_data.empty:
                                # Filter for pitcher handedness and top pitch types
                                filtered_data = batter_data[batter_data['pitch_type'].isin(top_pitches)]
                                if pitcher_handedness and 'p_throws' in filtered_data.columns:
                                    filtered_data = filtered_data[filtered_data['p_throws'] == pitcher_handedness]
                                
                                if len(filtered_data) >= 5:  # Minimum sample size
                                    # Calculate metrics for top pitches only
                                    metrics = metrics_calc.calculate_batter_metrics(filtered_data)
                                    
                                    # Calculate performance by specific pitch type
                                    pitch_performance = metrics_calc.calculate_performance_by_pitch_type(filtered_data)
                                    if not pitch_performance.empty:
                                        # Store individual pitch performance for detailed breakdown
                                        for _, pitch_row in pitch_performance.iterrows():
                                            if pitch_row['pitch_type'] in top_pitches and pitch_row['pitches'] >= 3:
                                                detailed_pitch_results.append({
                                                    'Player': batter_name,
                                                    'Position': position,
                                                    'Pitch Type': get_pitch_type_name(pitch_row['pitch_type']),
                                                    'Pitches': int(pitch_row['pitches']),
                                                    'AVG': pitch_row['avg'],
                                                    'SLG': pitch_row['slg'],
                                                    'ISO': pitch_row['iso'],
                                                    'Barrel Rate': pitch_row['barrel_rate'],
                                                    'HR': int(pitch_row['home_runs']),
                                                    'Exit Velo': pitch_row.get('avg_exit_velocity', 0)
                                                })
                                        
                                        # Calculate weighted averages for summary table
                                        top_pitch_performance = pitch_performance[pitch_performance['pitch_type'].isin(top_pitches)]
                                        
                                        if not top_pitch_performance.empty:
                                            total_pitches = top_pitch_performance['pitches'].sum()
                                            weighted_avg = (top_pitch_performance['avg'] * top_pitch_performance['pitches']).sum() / total_pitches if total_pitches > 0 else 0
                                            weighted_slg = (top_pitch_performance['slg'] * top_pitch_performance['pitches']).sum() / total_pitches if total_pitches > 0 else 0
                                            weighted_iso = (top_pitch_performance['iso'] * top_pitch_performance['pitches']).sum() / total_pitches if total_pitches > 0 else 0
                                            weighted_barrel_rate = (top_pitch_performance['barrel_rate'] * top_pitch_performance['pitches']).sum() / total_pitches if total_pitches > 0 else 0
                                            total_hr = top_pitch_performance['home_runs'].sum()
                                            
                                            # Count how many different pitch types this batter has faced
                                            pitch_types_faced = len(top_pitch_performance)
                                            
                                            team_results.append({
                                                'Player': batter_name,
                                                'Position': position,
                                                'Pitch Types': pitch_types_faced,
                                                'Total Pitches': int(total_pitches),
                                                'AVG': weighted_avg,
                                                'SLG': weighted_slg,
                                                'ISO': weighted_iso,
                                                'Barrel Rate': weighted_barrel_rate,
                                                'HR': int(total_hr)
                                            })
                        except Exception as e:
                            # Skip players with errors (likely no data)
                            continue
                
                # Display results with enhanced pitch mix focus
                if team_results:
                    # Summary table
                    st.subheader(f"⚡ {team_name} Overall Performance vs {pitcher_info['name']}")
                    
                    team_df = pd.DataFrame(team_results)
                    team_df = team_df.sort_values('AVG', ascending=False)
                    
                    # Format the display
                    display_team_df = team_df.copy()
                    display_team_df['AVG'] = display_team_df['AVG'].apply(lambda x: f"**{x:.3f}**" if x > 0.300 else f"{x:.3f}")
                    display_team_df['SLG'] = display_team_df['SLG'].apply(lambda x: f"**{x:.3f}**" if x > 0.500 else f"{x:.3f}")
                    display_team_df['ISO'] = display_team_df['ISO'].apply(lambda x: f"**{x:.3f}**" if x > 0.268 else f"{x:.3f}")
                    display_team_df['Barrel Rate'] = display_team_df['Barrel Rate'].apply(lambda x: f"**{(x * 100):.1f}%**" if (x * 100) > 12.5 else f"{(x * 100):.1f}%")
                    display_team_df['HR'] = display_team_df['HR'].apply(lambda x: f"**{x}**" if x > 2 else str(x))
                    
                    st.dataframe(
                        display_team_df,
                        width='stretch',
                        hide_index=True
                    )
                    
                    # Detailed pitch-by-pitch breakdown
                    if detailed_pitch_results:
                        st.subheader(f"🎯 Detailed Performance by Pitch Type")
                        st.write(f"**Breaking down how each {team_name} batter performs against specific pitch types**")
                        
                        detailed_df = pd.DataFrame(detailed_pitch_results)
                        detailed_df = detailed_df.sort_values(['Player', 'Pitches'], ascending=[True, False])
                        
                        # Format detailed breakdown
                        display_detailed_df = detailed_df.copy()
                        display_detailed_df['AVG'] = display_detailed_df['AVG'].apply(lambda x: f"**{x:.3f}**" if x > 0.300 else f"{x:.3f}")
                        display_detailed_df['SLG'] = display_detailed_df['SLG'].apply(lambda x: f"**{x:.3f}**" if x > 0.500 else f"{x:.3f}")
                        display_detailed_df['ISO'] = display_detailed_df['ISO'].apply(lambda x: f"**{x:.3f}**" if x > 0.268 else f"{x:.3f}")
                        display_detailed_df['Barrel Rate'] = display_detailed_df['Barrel Rate'].apply(lambda x: f"**{(x * 100):.1f}%**" if (x * 100) > 12.5 else f"{(x * 100):.1f}%")
                        display_detailed_df['Exit Velo'] = display_detailed_df['Exit Velo'].apply(lambda x: f"**{x:.1f}**" if x > 95 else f"{x:.1f}" if x > 0 else "N/A")
                        display_detailed_df['HR'] = display_detailed_df['HR'].apply(lambda x: f"**{x}**" if x > 1 else str(x))
                        
                        st.dataframe(
                            display_detailed_df,
                            width='stretch',
                            hide_index=True
                        )
                        
                        # Create performance visualization by pitch type
                        if len(detailed_df) > 0:
                            st.subheader("📊 Team Performance by Pitch Type")
                            
                            # Aggregate performance by pitch type
                            pitch_agg = detailed_df.groupby('Pitch Type').agg({
                                'AVG': 'mean',
                                'SLG': 'mean',
                                'Pitches': 'sum',
                                'HR': 'sum'
                            }).reset_index()
                            
                            col1, col2 = st.columns(2)
                            
                            with col1:
                                # Average performance by pitch type
                                fig_avg = px.bar(
                                    pitch_agg,
                                    x='Pitch Type',
                                    y='AVG',
                                    title=f"{team_name} Batting Average by Pitch Type",
                                    text='AVG'
                                )
                                fig_avg.update_traces(texttemplate='%{text:.3f}', textposition='outside')
                                fig_avg.update_layout(yaxis_title="Batting Average")
                                st.plotly_chart(fig_avg, use_container_width=True)
                            
                            with col2:
                                # Home runs by pitch type
                                fig_hr = px.bar(
                                    pitch_agg,
                                    x='Pitch Type',
                                    y='HR',
                                    title=f"{team_name} Home Runs by Pitch Type",
                                    text='HR'
                                )
                                fig_hr.update_traces(texttemplate='%{text}', textposition='outside')
                                fig_hr.update_layout(yaxis_title="Total Home Runs")
                                st.plotly_chart(fig_hr, use_container_width=True)
                    
                    st.caption(f"📈 **Analysis Summary**: {len(team_results)} batters with sufficient overall data • {len(detailed_pitch_results)} individual pitch type matchups")
                    st.caption("**Bold formatting**: AVG >.300, SLG >.500, ISO >.268, Barrel Rate >12.5%, Exit Velo >95 mph, HR >1-2")
                else:
                    st.warning("No batters found with sufficient data against this pitcher's top pitches")
                    st.info("Try expanding the date range or selecting a different pitcher")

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
