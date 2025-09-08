import pandas as pd
import numpy as np
from datetime import datetime, date
import streamlit as st
import os

try:
    import pybaseball as pyb
    pyb.cache.enable()
except ImportError:
    st.error("pybaseball library not found. Please install it to use this application.")
    st.stop()

try:
    import statsapi as mlb
except ImportError:
    st.error("MLB-StatsAPI library not found. Please install it to use this application.")
    st.stop()

class DataLoader:
    """
    Handles loading and caching of MLB data from Baseball Savant and MLB Stats API
    """
    
    def __init__(self):
        self.player_cache = {}
        self.data_cache = {}
    
    @st.cache_data(ttl=3600)  # Cache for 1 hour
    def lookup_player(_self, name_input):
        """
        Look up player ID and basic information
        Args:
            name_input: String in format "Last, First" or "First Last"
        Returns:
            Dict with player info or None if not found
        """
        try:
            # Parse name input
            if ',' in name_input:
                last_name, first_name = [n.strip() for n in name_input.split(',')]
            else:
                parts = name_input.strip().split()
                if len(parts) >= 2:
                    first_name = parts[0]
                    last_name = ' '.join(parts[1:])
                else:
                    raise ValueError("Invalid name format")
            
            # Try pybaseball lookup first
            try:
                players = pyb.playerid_lookup(last_name, first_name)
                if not players.empty:
                    # Get most recent player (highest mlb_played_last)
                    active_players = players.dropna(subset=['key_mlbam'])
                    if not active_players.empty:
                        most_recent = active_players.loc[active_players['mlb_played_last'].idxmax()]
                        return {
                            'id': int(most_recent['key_mlbam']),
                            'name': f"{most_recent['name_first']} {most_recent['name_last']}",
                            'birth_year': most_recent.get('birth_year', ''),
                            'mlb_debut': most_recent.get('mlb_played_first', ''),
                            'last_year': most_recent.get('mlb_played_last', '')
                        }
            except Exception as e:
                st.warning(f"pybaseball lookup failed: {str(e)}")
            
            # Fallback to MLB Stats API
            try:
                search_results = mlb.lookup_player(f"{first_name} {last_name}")
                if search_results:
                    player = search_results[0]  # Take first result
                    return {
                        'id': player['id'],
                        'name': player['fullName'],
                        'birth_year': player.get('birthDate', '')[:4] if player.get('birthDate') else '',
                        'mlb_debut': '',
                        'last_year': ''
                    }
            except Exception as e:
                st.warning(f"MLB Stats API lookup failed: {str(e)}")
            
            return None
            
        except Exception as e:
            st.error(f"Error looking up player '{name_input}': {str(e)}")
            return None
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_batter_data(_self, player_id, start_date, end_date):
        """
        Get all batting data for a player in date range
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            data = pyb.statcast_batter(start_str, end_str, player_id)
            
            if data is None or data.empty:
                return None
            
            # Clean and process data
            data = _self._clean_statcast_data(data)
            return data
            
        except Exception as e:
            st.error(f"Error loading batter data: {str(e)}")
            return None
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_pitcher_data(_self, player_id, start_date, end_date):
        """
        Get all pitching data for a player in date range
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            data = pyb.statcast_pitcher(start_str, end_str, player_id)
            
            if data is None or data.empty:
                return None
            
            # Clean and process data
            data = _self._clean_statcast_data(data)
            return data
            
        except Exception as e:
            st.error(f"Error loading pitcher data: {str(e)}")
            return None
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_batter_pitcher_matchup(_self, batter_id, pitcher_id, start_date, end_date):
        """
        Get specific batter vs pitcher matchup data
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Get batter data and filter for specific pitcher
            batter_data = pyb.statcast_batter(start_str, end_str, batter_id)
            
            if batter_data is None or batter_data.empty:
                return None
            
            # Filter for specific pitcher
            matchup_data = batter_data[batter_data['pitcher'] == pitcher_id].copy()
            
            if matchup_data.empty:
                return None
            
            # Clean and process data
            matchup_data = _self._clean_statcast_data(matchup_data)
            return matchup_data
            
        except Exception as e:
            st.error(f"Error loading matchup data: {str(e)}")
            return None
    
    def _clean_statcast_data(self, data):
        """
        Clean and standardize Statcast data
        """
        if data is None or data.empty:
            return data
        
        # Convert data types
        numeric_columns = [
            'release_speed', 'release_spin', 'launch_speed', 'launch_angle',
            'hit_distance_sc', 'pfx_x', 'pfx_z', 'plate_x', 'plate_z'
        ]
        
        for col in numeric_columns:
            if col in data.columns:
                data[col] = pd.to_numeric(data[col], errors='coerce')
        
        # Create plate appearance indicator
        data['plate_appearance'] = data['events'].notna() | data['description'].isin([
            'hit_by_pitch', 'walk', 'intentional_walk'
        ])
        
        # Create at-bat indicator (excludes walks, HBP, sac flies, etc.)
        data['at_bat'] = data['events'].isin([
            'single', 'double', 'triple', 'home_run', 'field_out', 'grounded_into_double_play',
            'fielders_choice', 'force_out', 'strikeout', 'strikeout_double_play', 'field_error'
        ])
        
        # Create hit indicator
        data['hit'] = data['events'].isin(['single', 'double', 'triple', 'home_run'])
        
        # Calculate barrel indicator (exit velocity >= 98 mph and optimal launch angle)
        if 'launch_speed' in data.columns and 'launch_angle' in data.columns:
            data['barrel'] = (
                (data['launch_speed'] >= 98) & 
                (data['launch_angle'] >= 26) & 
                (data['launch_angle'] <= 30)
            ) | (
                (data['launch_speed'] >= 98) & 
                (data['launch_angle'] >= 8) & 
                (data['launch_angle'] <= 50) &
                (data['launch_speed'] + data['launch_angle'] >= 124) &
                (data['launch_speed'] - data['launch_angle'] >= 68)
            )
        else:
            data['barrel'] = False
        
        # Calculate hard hit (exit velocity >= 95 mph)
        if 'launch_speed' in data.columns:
            data['hard_hit'] = data['launch_speed'] >= 95
        else:
            data['hard_hit'] = False
        
        # Clean pitch types
        if 'pitch_type' in data.columns:
            data['pitch_type'] = data['pitch_type'].fillna('UN')
        
        return data
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_batter_vs_pitch_mix(_self, batter_id, pitcher_id, start_date, end_date):
        """
        Get batter's performance against the pitcher's typical pitch mix
        Returns batter performance vs each pitch type that the pitcher throws
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Get pitcher's pitch mix first
            pitcher_data = pyb.statcast_pitcher(start_str, end_str, pitcher_id)
            if pitcher_data is None or pitcher_data.empty:
                return None, None
            
            # Get batter's overall data
            batter_data = pyb.statcast_batter(start_str, end_str, batter_id)
            if batter_data is None or batter_data.empty:
                return None, None
            
            # Clean both datasets
            pitcher_data = _self._clean_statcast_data(pitcher_data)
            batter_data = _self._clean_statcast_data(batter_data)
            
            # Calculate pitcher's pitch mix
            pitch_mix = pitcher_data.groupby('pitch_type').size().reset_index(name='count')
            pitch_mix['percentage'] = (pitch_mix['count'] / len(pitcher_data)) * 100
            pitch_mix = pitch_mix.sort_values('percentage', ascending=False)
            
            # Filter for pitch types that represent at least 5% of pitcher's arsenal
            significant_pitches = pitch_mix[pitch_mix['percentage'] >= 5.0]['pitch_type'].tolist()
            
            # Get batter's performance against these pitch types
            batter_vs_pitches = batter_data[batter_data['pitch_type'].isin(significant_pitches)]
            
            return batter_vs_pitches, pitch_mix
            
        except Exception as e:
            st.error(f"Error loading batter vs pitch mix data: {str(e)}")
            return None, None
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_recent_batter_data(_self, player_id, start_date, end_date, last_n_atbats=None):
        """
        Get recent at-bats for a batter, optionally limiting to last N at-bats
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            data = pyb.statcast_batter(start_str, end_str, player_id)
            
            if data is None or data.empty:
                return None
            
            # Clean and process data
            data = _self._clean_statcast_data(data)
            
            # If limiting to recent at-bats, filter by plate appearances
            if last_n_atbats:
                # Sort by game date and get most recent plate appearances
                data = data.sort_values(['game_date'], ascending=False)
                plate_appearances = data[data['plate_appearance'] == True]
                
                if len(plate_appearances) > last_n_atbats:
                    # Get the game dates of the last N plate appearances
                    recent_pa = plate_appearances.head(last_n_atbats)
                    # Include all pitches from those plate appearances
                    recent_game_dates = recent_pa['game_date'].unique()
                    recent_ab_indices = recent_pa.index
                    
                    # Filter to only recent at-bats
                    data = data[data.index.isin(recent_ab_indices)]
            
            return data
            
        except Exception as e:
            st.error(f"Error loading recent batter data: {str(e)}")
            return None
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_team_vs_pitcher_data(_self, team_abbreviation, pitcher_id, start_date, end_date):
        """
        Get team batting data against a specific pitcher
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Get pitcher data to find which games they pitched in
            pitcher_data = pyb.statcast_pitcher(start_str, end_str, pitcher_id)
            
            if pitcher_data is None or pitcher_data.empty:
                return None
            
            # Get unique game dates when this pitcher pitched
            game_dates = pitcher_data['game_date'].unique()
            
            # Get all team batting data for those specific games
            team_data_list = []
            for game_date in game_dates:
                # Get game data for this date involving the team
                daily_data = pyb.statcast(game_date.strftime('%Y-%m-%d'), game_date.strftime('%Y-%m-%d'))
                
                if daily_data is not None and not daily_data.empty:
                    # Filter for team batting against this specific pitcher
                    team_vs_pitcher = daily_data[
                        (daily_data['home_team'] == team_abbreviation) | 
                        (daily_data['away_team'] == team_abbreviation)
                    ]
                    team_vs_pitcher = team_vs_pitcher[team_vs_pitcher['pitcher'] == pitcher_id]
                    
                    if not team_vs_pitcher.empty:
                        team_data_list.append(team_vs_pitcher)
            
            if not team_data_list:
                return None
            
            # Combine all team data
            import pandas as pd
            team_data = pd.concat(team_data_list, ignore_index=True)
            
            # Clean and process data
            team_data = _self._clean_statcast_data(team_data)
            return team_data
            
        except Exception as e:
            st.error(f"Error loading team vs pitcher data: {str(e)}")
            return None
