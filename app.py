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
st.sidebar.subheader("Season/Date Range")
current_year = datetime.now().year
season_option = st.sidebar.selectbox(
    "Select Season or Custom Range",
    ["2024 Season", "2023 Season", "2022 Season", "Custom Date Range"]
)

if season_option == "Custom Date Range":
    start_date = st.sidebar.date_input(
        "Start Date",
        value=date(current_year, 3, 28),
        min_value=date(2008, 1, 1),
        max_value=date.today()
    )
    end_date = st.sidebar.date_input(
        "End Date",
        value=date.today(),
        min_value=date(2008, 1, 1),
        max_value=date.today()
    )
else:
    year = int(season_option.split()[0])
    start_date = date(year, 3, 28)
    end_date = date(year, 10, 31) if year < current_year else date.today()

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

# Team selection (for Team vs Pitcher analysis)
team_abbreviation = None
if analysis_type == "Team vs Pitcher":
    team_abbreviation = st.sidebar.selectbox(
        "Select Team",
        [
            "LAA", "HOU", "OAK", "TOR", "ATL", "MIL", "STL", "CHC", "ARI", "LAD", 
            "SF", "CLE", "SEA", "MIA", "NYM", "WSH", "BAL", "SD", "PHI", "PIT", 
            "TEX", "TB", "BOS", "CIN", "COL", "KC", "DET", "MIN", "CWS", "NYY"
        ],
        index=0
    )

# Analysis type
analysis_type = st.sidebar.radio(
    "Analysis Type",
    ["Batter vs Specific Pitcher", "Batter vs All Pitchers", "Pitcher vs All Batters", "Team vs Pitcher"]
)

# Recent at-bats filter (only for batter analysis)
recent_atbats_filter = None
if analysis_type not in ["Pitcher vs All Batters", "Team vs Pitcher"]:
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
    if not batter_name and analysis_type not in ["Pitcher vs All Batters", "Team vs Pitcher"]:
        st.error("Please enter a batter name")
        st.stop()
    
    if not pitcher_name and analysis_type == "Batter vs Specific Pitcher":
        st.error("Please enter a pitcher name for specific matchup analysis")
        st.stop()
    
    if not pitcher_name and analysis_type in ["Pitcher vs All Batters", "Team vs Pitcher"]:
        st.error("Please enter a pitcher name")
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
                
                # Load batter vs pitch mix data (with recent filter if specified)
                if recent_atbats_filter:
                    batter_data_temp = data_loader.get_recent_batter_data(
                        batter_info['id'], start_date, end_date, recent_atbats_filter
                    )
                    # Get pitcher's pitch mix from full season data
                    _, pitcher_mix = data_loader.get_batter_vs_pitch_mix(
                        batter_info['id'], pitcher_info['id'], start_date, end_date
                    )
                    # Filter batter's recent data to pitcher's significant pitch types
                    if pitcher_mix is not None and not pitcher_mix.empty and batter_data_temp is not None:
                        significant_pitches = pitcher_mix[pitcher_mix['percentage'] >= 5.0]['pitch_type'].tolist()
                        batter_vs_pitches = batter_data_temp[batter_data_temp['pitch_type'].isin(significant_pitches)]
                    else:
                        batter_vs_pitches = None
                else:
                    batter_vs_pitches, pitcher_mix = data_loader.get_batter_vs_pitch_mix(
                        batter_info['id'], pitcher_info['id'], start_date, end_date
                    )
                
                if batter_vs_pitches is None or len(batter_vs_pitches) < min_pitches:
                    st.warning(f"Insufficient data for this analysis. Found {len(batter_vs_pitches) if batter_vs_pitches is not None else 0} pitches against relevant pitch types (minimum: {min_pitches})")
                    st.info("Try expanding the date range or lowering the minimum pitch requirement.")
                else:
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
                        st.subheader("🎯 Pitcher's Typical Arsenal")
                        if pitcher_mix is not None and not pitcher_mix.empty:
                            fig = px.pie(
                                values=pitcher_mix['percentage'],
                                names=[get_pitch_type_name(pt) for pt in pitcher_mix['pitch_type']],
                                title="Pitcher's Arsenal Usage"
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
                            
                            # Create performance table with home runs
                            display_df = pitch_performance[['pitch_name', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR']
                            
                            # Format barrel rate as percentage
                            display_df['Barrel Rate'] = (display_df['Barrel Rate'] * 100).round(1)
                            
                            # Apply conditional formatting with green highlighting
                            def highlight_excellent_stats(row):
                                styles = [''] * len(row)
                                # ISO > 0.268
                                if row['ISO'] > 0.268:
                                    styles[4] = 'background-color: lightgreen'
                                # Barrel Rate > 12.5%
                                if row['Barrel Rate'] > 12.5:
                                    styles[5] = 'background-color: lightgreen'
                                # HR > 4
                                if row['HR'] > 4:
                                    styles[6] = 'background-color: lightgreen'
                                return styles
                            
                            # Format barrel rate back to string after highlighting check
                            display_df['Barrel Rate'] = display_df['Barrel Rate'].astype(str) + '%'
                            
                            st.dataframe(
                                display_df.style.apply(highlight_excellent_stats, axis=1),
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
                            # Exit velocity table with highlighting
                            display_exit_df = exit_velo_data[['pitch_name', 'contact_events', 'avg_exit_velo', 'max_exit_velo', 'hard_hit_rate']].copy()
                            display_exit_df.columns = ['Pitch Type', 'Contact', 'Avg EV', 'Max EV', 'Hard Hit %']
                            display_exit_df['Avg EV'] = display_exit_df['Avg EV'].round(1)
                            display_exit_df['Max EV'] = display_exit_df['Max EV'].round(1)
                            display_exit_df['Hard Hit %'] = (display_exit_df['Hard Hit %'] * 100).round(1)
                            
                            # Apply conditional formatting for exit velocity
                            def highlight_exit_velo_1(row):
                                styles = [''] * len(row)
                                # Avg Exit Velocity > 100 mph
                                if row['Avg EV'] > 100:
                                    styles[2] = 'background-color: lightgreen'
                                # Max Exit Velocity > 100 mph
                                if row['Max EV'] > 100:
                                    styles[3] = 'background-color: lightgreen'
                                return styles
                            
                            # Format hard hit % back to string after highlighting check
                            display_exit_df['Hard Hit %'] = display_exit_df['Hard Hit %'].astype(str) + '%'
                            
                            st.dataframe(
                                display_exit_df.style.apply(highlight_exit_velo_1, axis=1),
                                width='stretch',
                                hide_index=True
                            )
                    else:
                        st.info("No exit velocity data available for contact events")
            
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
                            
                            # Performance table with highlighting
                            display_df = pitch_performance[['pitch_name', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR']
                            
                            # Format barrel rate as percentage
                            display_df['Barrel Rate'] = (display_df['Barrel Rate'] * 100).round(1)
                            
                            # Apply conditional formatting with green highlighting
                            def highlight_excellent_stats_2(row):
                                styles = [''] * len(row)
                                # ISO > 0.268
                                if row['ISO'] > 0.268:
                                    styles[4] = 'background-color: lightgreen'
                                # Barrel Rate > 12.5%
                                if row['Barrel Rate'] > 12.5:
                                    styles[5] = 'background-color: lightgreen'
                                # HR > 4
                                if row['HR'] > 4:
                                    styles[6] = 'background-color: lightgreen'
                                return styles
                            
                            # Format barrel rate back to string after highlighting check
                            display_df['Barrel Rate'] = display_df['Barrel Rate'].astype(str) + '%'
                            
                            st.dataframe(
                                display_df.style.apply(highlight_excellent_stats_2, axis=1),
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
                            # Exit velocity table with highlighting
                            display_exit_df = exit_velo_data[['pitch_name', 'contact_events', 'avg_exit_velo', 'max_exit_velo', 'hard_hit_rate']].copy()
                            display_exit_df.columns = ['Pitch Type', 'Contact', 'Avg EV', 'Max EV', 'Hard Hit %']
                            display_exit_df['Avg EV'] = display_exit_df['Avg EV'].round(1)
                            display_exit_df['Max EV'] = display_exit_df['Max EV'].round(1)
                            display_exit_df['Hard Hit %'] = (display_exit_df['Hard Hit %'] * 100).round(1)
                            
                            # Apply conditional formatting for exit velocity
                            def highlight_exit_velo_2(row):
                                styles = [''] * len(row)
                                # Avg Exit Velocity > 100 mph
                                if row['Avg EV'] > 100:
                                    styles[2] = 'background-color: lightgreen'
                                # Max Exit Velocity > 100 mph
                                if row['Max EV'] > 100:
                                    styles[3] = 'background-color: lightgreen'
                                return styles
                            
                            # Format hard hit % back to string after highlighting check
                            display_exit_df['Hard Hit %'] = display_exit_df['Hard Hit %'].astype(str) + '%'
                            
                            st.dataframe(
                                display_exit_df.style.apply(highlight_exit_velo_2, axis=1),
                                width='stretch',
                                hide_index=True
                            )
                    else:
                        st.info("No exit velocity data available for contact events")
            
            elif analysis_type == "Team vs Pitcher":
                if pitcher_info is None:
                    st.error("Pitcher information not found")
                    st.stop()
                
                st.header(f"🏟️ {team_abbreviation} vs {pitcher_info['name']}")
                st.subheader(f"Date Range: {start_date} to {end_date}")
                
                # Load team vs pitcher data
                team_data = data_loader.get_team_vs_pitcher_data(team_abbreviation, pitcher_info['id'], start_date, end_date)
                
                if team_data is None or len(team_data) == 0:
                    st.warning(f"No data found for {team_abbreviation} vs {pitcher_info['name']} in the specified date range.")
                else:
                    # Overall team metrics vs this pitcher
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.subheader("⚾ Team Performance")
                        team_metrics = metrics_calc.calculate_batting_metrics(team_data)
                        
                        st.metric("Team AVG", format_number(team_metrics['avg'], 3))
                        st.metric("Team SLG", format_number(team_metrics['slg'], 3))
                        st.metric("Team ISO", format_number(team_metrics['iso'], 3))
                        st.metric("Team OPS", format_number(team_metrics['ops'], 3))
                    
                    with col2:
                        st.subheader("📊 Contact Quality")
                        st.metric("Barrel Rate", f"{team_metrics['barrel_rate']*100:.1f}%")
                        st.metric("Hard Hit %", f"{team_metrics['hard_hit_rate']*100:.1f}%")
                        st.metric("Home Runs", int(team_metrics['home_runs']))
                        
                        if 'avg_exit_velocity' in team_metrics:
                            st.metric("Avg Exit Velo", f"{team_metrics['avg_exit_velocity']:.1f} mph")
                    
                    with col3:
                        st.subheader("📈 Sample Size")
                        st.metric("Total At-Bats", len(team_data[team_data['events'].notna()]))
                        st.metric("Total Pitches", len(team_data))
                        st.metric("Contact Events", len(team_data[team_data['launch_speed'].notna()]))
                    
                    # Individual player performance against this pitcher
                    st.subheader(f"👥 Individual Batters vs {pitcher_info['name']}")
                    
                    # Get individual batter stats
                    individual_stats = []
                    for batter_id in team_data['batter'].unique():
                        batter_data = team_data[team_data['batter'] == batter_id]
                        if len(batter_data[batter_data['events'].notna()]) >= 3:  # Minimum 3 plate appearances
                            batter_metrics = metrics_calc.calculate_batting_metrics(batter_data)
                            
                            # Get batter name
                            batter_name = "Unknown"
                            if not batter_data.empty and 'player_name' in batter_data.columns:
                                batter_name = batter_data['player_name'].iloc[0]
                            
                            individual_stats.append({
                                'Player': batter_name,
                                'PA': len(batter_data[batter_data['events'].notna()]),
                                'AVG': batter_metrics['avg'],
                                'SLG': batter_metrics['slg'],
                                'ISO': batter_metrics['iso'],
                                'Barrel Rate': batter_metrics['barrel_rate'],
                                'HR': int(batter_metrics['home_runs'])
                            })
                    
                    if individual_stats:
                        import pandas as pd
                        individual_df = pd.DataFrame(individual_stats)
                        individual_df = individual_df.sort_values('PA', ascending=False)
                        
                        # Format and highlight individual stats
                        display_individual = individual_df.copy()
                        display_individual['Barrel Rate'] = (display_individual['Barrel Rate'] * 100).round(1)
                        
                        # Apply highlighting to individual stats
                        def highlight_individual_stats(row):
                            styles = [''] * len(row)
                            # ISO > 0.268
                            if row['ISO'] > 0.268:
                                styles[4] = 'background-color: lightgreen'
                            # Barrel Rate > 12.5%
                            if row['Barrel Rate'] > 12.5:
                                styles[5] = 'background-color: lightgreen'
                            # HR > 4
                            if row['HR'] > 4:
                                styles[6] = 'background-color: lightgreen'
                            return styles
                        
                        # Format barrel rate back to string
                        display_individual['Barrel Rate'] = display_individual['Barrel Rate'].astype(str) + '%'
                        
                        st.dataframe(
                            display_individual.style.apply(highlight_individual_stats, axis=1),
                            width='stretch',
                            hide_index=True
                        )
                    else:
                        st.info("No individual batters with sufficient plate appearances (minimum 3)")
                    
                    # Pitch type analysis for team
                    st.subheader(f"⚾ {team_abbreviation} vs Pitch Types")
                    pitch_performance = metrics_calc.calculate_performance_by_pitch_type(team_data, min_pitches)
                    
                    if not pitch_performance.empty:
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            # Performance chart
                            pitch_performance['pitch_name'] = pitch_performance['pitch_type'].apply(get_pitch_type_name)
                            
                            fig = make_subplots(
                                rows=2, cols=2,
                                subplot_titles=('Batting Average', 'Slugging %', 'ISO Power', 'Barrel Rate %'),
                                specs=[[{"secondary_y": False}, {"secondary_y": False}],
                                       [{"secondary_y": False}, {"secondary_y": False}]]
                            )
                            
                            for i, (metric, title) in enumerate([('avg', 'AVG'), ('slg', 'SLG'), ('iso', 'ISO'), ('barrel_rate', 'Barrel %')]):
                                row = (i // 2) + 1
                                col = (i % 2) + 1
                                
                                y_data = pitch_performance[metric] * 100 if metric == 'barrel_rate' else pitch_performance[metric]
                                
                                fig.add_trace(
                                    go.Bar(x=pitch_performance['pitch_name'], y=y_data, name=title, showlegend=False),
                                    row=row, col=col
                                )
                            
                            fig.update_layout(height=600, showlegend=False)
                            st.plotly_chart(fig, width='stretch')
                        
                        with col2:
                            # Performance table with highlighting
                            display_df = pitch_performance[['pitch_name', 'pitches', 'avg', 'slg', 'iso', 'barrel_rate', 'home_runs']].copy()
                            display_df.columns = ['Pitch Type', 'Pitches', 'AVG', 'SLG', 'ISO', 'Barrel Rate', 'HR']
                            
                            # Format barrel rate as percentage
                            display_df['Barrel Rate'] = (display_df['Barrel Rate'] * 100).round(1)
                            
                            # Apply conditional formatting with green highlighting
                            def highlight_excellent_stats_3(row):
                                styles = [''] * len(row)
                                # ISO > 0.268
                                if row['ISO'] > 0.268:
                                    styles[4] = 'background-color: lightgreen'
                                # Barrel Rate > 12.5%
                                if row['Barrel Rate'] > 12.5:
                                    styles[5] = 'background-color: lightgreen'
                                # HR > 4
                                if row['HR'] > 4:
                                    styles[6] = 'background-color: lightgreen'
                                return styles
                            
                            # Format barrel rate back to string after highlighting check
                            display_df['Barrel Rate'] = display_df['Barrel Rate'].astype(str) + '%'
                            
                            st.dataframe(
                                display_df.style.apply(highlight_excellent_stats_3, axis=1),
                                width='stretch',
                                hide_index=True
                            )
                    else:
                        st.info("No pitch types with sufficient sample size for analysis")
            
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
