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
    def get_batter_handedness(_self, batter_id):
        """
        Get batter's handedness information
        Args:
            batter_id: MLB player ID
        Returns:
            String: 'L' for left-handed, 'R' for right-handed, or None if not found
        """
        try:
            player_info = mlb.get('people', {'personIds': batter_id})
            if player_info and 'people' in player_info and len(player_info['people']) > 0:
                batter = player_info['people'][0]
                if 'batSide' in batter and 'code' in batter['batSide']:
                    return batter['batSide']['code']
            return None
        except Exception as e:
            st.warning(f"Could not retrieve batter handedness: {str(e)}")
            return None

    @st.cache_data(ttl=3600)  # Cache for 1 hour
    def get_pitcher_handedness(_self, pitcher_id):
        """
        Get pitcher's handedness information
        Args:
            pitcher_id: MLB player ID
        Returns:
            String: 'L' for left-handed, 'R' for right-handed, or None if not found
        """
        try:
            player_info = mlb.get('people', {'personIds': pitcher_id})
            if player_info and 'people' in player_info and len(player_info['people']) > 0:
                pitcher = player_info['people'][0]
                if 'pitchHand' in pitcher and 'code' in pitcher['pitchHand']:
                    return pitcher['pitchHand']['code']
            return None
        except Exception as e:
            st.warning(f"Could not retrieve pitcher handedness: {str(e)}")
            return None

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
    
    @st.cache_data(ttl=3600)  # Cache for 1 hour
    def get_team_roster(_self, team_name, year=None):
        """
        Get team roster with API fallback to known players
        Args:
            team_name: Full team name (e.g., "New York Yankees")
            year: Season year (if None, tries current year then falls back to 2024)
        Returns:
            List of player dictionaries with id, name, and position
        """
        # First try API approach
        try:
            team_ids = {
                "Arizona Diamondbacks": 109, "Atlanta Braves": 144, "Baltimore Orioles": 110,
                "Boston Red Sox": 111, "Chicago Cubs": 112, "Chicago White Sox": 145,
                "Cincinnati Reds": 113, "Cleveland Guardians": 114, "Colorado Rockies": 115,
                "Detroit Tigers": 116, "Houston Astros": 117, "Kansas City Royals": 118,
                "Los Angeles Angels": 108, "Los Angeles Dodgers": 119, "Miami Marlins": 146,
                "Milwaukee Brewers": 158, "Minnesota Twins": 142, "New York Mets": 121,
                "New York Yankees": 147, "Oakland Athletics": 133, "Philadelphia Phillies": 143,
                "Pittsburgh Pirates": 134, "San Diego Padres": 135, "San Francisco Giants": 137,
                "Seattle Mariners": 136, "St. Louis Cardinals": 138, "Tampa Bay Rays": 139,
                "Texas Rangers": 140, "Toronto Blue Jays": 141, "Washington Nationals": 120
            }
            
            team_id = team_ids.get(team_name)
            if team_id:
                years_to_try = [year] if year else [2024, 2023]  # Use 2024 as primary
                
                for try_year in years_to_try:
                    try:
                        roster = mlb.get(f'teams/{team_id}/roster', {'rosterType': 'fullSeason', 'season': try_year})
                        
                        if roster and 'roster' in roster and roster['roster']:
                            players = []
                            for player_data in roster['roster']:
                                player = player_data.get('person', {})
                                position = player_data.get('position', {})
                                
                                position_type = position.get('type', '')
                                position_abbr = position.get('abbreviation', '')
                                
                                if (position_type == 'Hitter' or 
                                    position_abbr in ['C', '1B', '2B', '3B', 'SS', 'LF', 'CF', 'RF', 'DH', 'OF', 'IF'] or
                                    position_type in ['Infielder', 'Outfielder']):
                                    
                                    players.append({
                                        'id': player.get('id'),
                                        'name': player.get('fullName', ''),
                                        'position': position_abbr or 'Unknown'
                                    })
                            
                            if players:
                                return players
                    except:
                        continue
        except:
            pass
        
        # Fallback to known star players for each team
        fallback_rosters = {
            "New York Yankees": [
                {"id": 592450, "name": "Aaron Judge", "position": "RF"},
                {"id": 596059, "name": "Giancarlo Stanton", "position": "DH"},
                {"id": 608324, "name": "Anthony Rizzo", "position": "1B"},
                {"id": 596146, "name": "Gleyber Torres", "position": "2B"},
                {"id": 621020, "name": "Juan Soto", "position": "LF"}
            ],
            "Los Angeles Dodgers": [
                {"id": 605141, "name": "Mookie Betts", "position": "RF"},
                {"id": 518692, "name": "Freddie Freeman", "position": "1B"},
                {"id": 571771, "name": "Max Muncy", "position": "3B"},
                {"id": 518886, "name": "Justin Turner", "position": "DH"},
                {"id": 608369, "name": "Will Smith", "position": "C"}
            ],
            "Houston Astros": [
                {"id": 514888, "name": "Jose Altuve", "position": "2B"},
                {"id": 621043, "name": "Alex Bregman", "position": "3B"},
                {"id": 665489, "name": "Yordan Alvarez", "position": "DH"},
                {"id": 621112, "name": "Kyle Tucker", "position": "RF"},
                {"id": 663656, "name": "Jeremy Pena", "position": "SS"}
            ],
            "Atlanta Braves": [
                {"id": 640449, "name": "Ronald Acuna Jr.", "position": "OF"},
                {"id": 571448, "name": "Freddie Freeman", "position": "1B"},
                {"id": 596115, "name": "Ozzie Albies", "position": "2B"},
                {"id": 676059, "name": "Austin Riley", "position": "3B"},
                {"id": 592518, "name": "Matt Olson", "position": "1B"}
            ]
        }
        
        # Use fallback roster if available
        if team_name in fallback_rosters:
            st.info(f"Using known star players for {team_name} (API roster unavailable)")
            return fallback_rosters[team_name]
        else:
            # Create a generic roster using player search for other teams
            st.warning(f"Limited roster data available for {team_name}")
            return [
                {"id": 999999, "name": "Team Player 1", "position": "OF"},
                {"id": 999998, "name": "Team Player 2", "position": "IF"},
                {"id": 999997, "name": "Team Player 3", "position": "C"}
            ]

    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_pitcher_pitch_mix(_self, pitcher_id, start_date, end_date):
        """
        Get pitcher's overall pitch mix (without requiring batter ID)
        Args:
            pitcher_id: MLB player ID for pitcher
            start_date: Start date for analysis
            end_date: End date for analysis
        Returns:
            Tuple: (pitch_mix_dataframe, pitcher_handedness)
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Get pitcher's data
            pitcher_data = pyb.statcast_pitcher(start_str, end_str, pitcher_id)
            if pitcher_data is None or pitcher_data.empty:
                return None, None
            
            # Clean the data
            pitcher_data = _self._clean_statcast_data(pitcher_data)
            
            # Calculate pitch mix
            pitch_mix = pitcher_data.groupby('pitch_type').size().reset_index(name='count')
            pitch_mix['percentage'] = (pitch_mix['count'] / len(pitcher_data)) * 100
            pitch_mix = pitch_mix.sort_values('percentage', ascending=False)
            
            # Get pitcher handedness
            pitcher_handedness = None
            if 'p_throws' in pitcher_data.columns:
                pitcher_handedness = pitcher_data['p_throws'].iloc[0] if len(pitcher_data) > 0 else None
            
            return pitch_mix, pitcher_handedness
            
        except Exception as e:
            st.error(f"Error loading pitcher pitch mix: {str(e)}")
            return None, None

    @st.cache_data(ttl=1800)  # Cache for 30 minutes
    def get_pitcher_vs_batter_handedness(_self, pitcher_id, start_date, end_date):
        """
        Get pitcher's performance split by batter handedness (LHB vs RHB)
        Returns pitcher's pitch mix and performance vs left-handed and right-handed batters
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Get pitcher's data
            pitcher_data = pyb.statcast_pitcher(start_str, end_str, pitcher_id)
            if pitcher_data is None or pitcher_data.empty:
                return None, None
            
            # Clean the data
            pitcher_data = _self._clean_statcast_data(pitcher_data)
            
            # Split by batter handedness if available
            results = {}
            if 'stand' in pitcher_data.columns:
                # Get LHB (left-handed batters) data
                lhb_data = pitcher_data[pitcher_data['stand'] == 'L']
                if not lhb_data.empty:
                    lhb_mix = lhb_data.groupby('pitch_type').size().reset_index(name='count')
                    lhb_mix['percentage'] = (lhb_mix['count'] / len(lhb_data)) * 100
                    lhb_mix = lhb_mix.sort_values('percentage', ascending=False)
                    results['LHB'] = lhb_mix
                
                # Get RHB (right-handed batters) data  
                rhb_data = pitcher_data[pitcher_data['stand'] == 'R']
                if not rhb_data.empty:
                    rhb_mix = rhb_data.groupby('pitch_type').size().reset_index(name='count')
                    rhb_mix['percentage'] = (rhb_mix['count'] / len(rhb_data)) * 100
                    rhb_mix = rhb_mix.sort_values('percentage', ascending=False)
                    results['RHB'] = rhb_mix
                
                return results, pitcher_data
            else:
                # No handedness data available
                return None, pitcher_data
                
        except Exception as e:
            st.error(f"Error loading pitcher vs batter handedness data: {str(e)}")
            return None, None

    def get_batter_vs_pitch_mix(_self, batter_id, pitcher_id, start_date, end_date):
        """
        Get batter's performance against the pitcher's typical pitch mix
        Filters batter data to only include at-bats vs pitchers of same handedness
        Returns batter performance vs each pitch type that the pitcher throws
        """
        try:
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # Get pitcher's pitch mix first
            pitcher_data = pyb.statcast_pitcher(start_str, end_str, pitcher_id)
            if pitcher_data is None or pitcher_data.empty:
                return None, None, None
            
            # Get pitcher handedness
            pitcher_handedness = _self.get_pitcher_handedness(pitcher_id)
            if not pitcher_handedness:
                st.warning(f"Could not determine pitcher handedness. Showing all data.")
            
            # Get batter's overall data
            batter_data = pyb.statcast_batter(start_str, end_str, batter_id)
            if batter_data is None or batter_data.empty:
                return None, None, None
            
            # Clean both datasets
            pitcher_data = _self._clean_statcast_data(pitcher_data)
            batter_data = _self._clean_statcast_data(batter_data)
            
            # Filter batter data by pitcher handedness
            if pitcher_handedness and 'p_throws' in batter_data.columns:
                original_count = len(batter_data)
                batter_data = batter_data[batter_data['p_throws'] == pitcher_handedness]
                filtered_count = len(batter_data)
                st.info(f"Filtered to {filtered_count} pitches vs {pitcher_handedness}H pitchers (from {original_count} total)")
            elif pitcher_handedness:
                st.warning("Pitcher handedness data not available in batter dataset. Showing all data.")
            
            # Calculate pitcher's pitch mix
            pitch_mix = pitcher_data.groupby('pitch_type').size().reset_index(name='count')
            pitch_mix['percentage'] = (pitch_mix['count'] / len(pitcher_data)) * 100
            pitch_mix = pitch_mix.sort_values('percentage', ascending=False)
            
            # Filter for pitch types that represent at least 5% of pitcher's arsenal
            significant_pitches = pitch_mix[pitch_mix['percentage'] >= 5.0]['pitch_type'].tolist()
            
            # Get batter's performance against these pitch types
            batter_vs_pitches = batter_data[batter_data['pitch_type'].isin(significant_pitches)]
            
            return batter_vs_pitches, pitch_mix, pitcher_handedness
            
        except Exception as e:
            st.error(f"Error loading batter vs pitch mix data: {str(e)}")
            return None, None, None
    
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
    def get_last_10_atbats(_self, batter_data, pitcher_handedness=None):
        """
        Get the last 10 at-bats with exit velocity data, pitch type, and results
        Args:
            batter_data: DataFrame with batter's plate appearance data
            pitcher_handedness: Optional filter for pitcher handedness
        Returns:
            DataFrame with last 10 at-bats including exit velocity, pitch type, and results
        """
        if batter_data is None or batter_data.empty:
            return pd.DataFrame()
        
        try:
            # Filter for at-bats with contact events (where we have exit velocity data)
            contact_data = batter_data[
                (batter_data['events'].notna()) & 
                (batter_data['launch_speed'].notna()) &
                (batter_data['at_bat'] == True)
            ].copy()
            
            # Apply pitcher handedness filter if specified
            if pitcher_handedness and 'p_throws' in contact_data.columns:
                contact_data = contact_data[contact_data['p_throws'] == pitcher_handedness]
            
            if contact_data.empty:
                return pd.DataFrame()
            
            # Sort by game date and time to get most recent
            if 'game_date' in contact_data.columns:
                contact_data = contact_data.sort_values(['game_date'], ascending=False)
            
            # Get last 10 at-bats
            last_10 = contact_data.head(10).copy()
            
            # Select and format relevant columns
            if not last_10.empty:
                result_columns = []
                if 'game_date' in last_10.columns:
                    result_columns.append('game_date')
                if 'pitch_type' in last_10.columns:
                    result_columns.append('pitch_type')
                if 'launch_speed' in last_10.columns:
                    result_columns.append('launch_speed')
                if 'launch_angle' in last_10.columns:
                    result_columns.append('launch_angle')
                if 'events' in last_10.columns:
                    result_columns.append('events')
                if 'hit_distance_sc' in last_10.columns:
                    result_columns.append('hit_distance_sc')
                if 'p_throws' in last_10.columns:
                    result_columns.append('p_throws')
                
                return last_10[result_columns].reset_index(drop=True)
            
            return pd.DataFrame()
            
        except Exception as e:
            st.warning(f"Error getting last 10 at-bats: {str(e)}")
            return pd.DataFrame()
