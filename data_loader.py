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

try:
    import trafilatura
    import re
except ImportError:
    st.warning("Web scraping functionality not available. Using fallback roster data.")
    trafilatura = None

class DataLoader:
    """
    Handles loading and caching of MLB data from Baseball Savant and MLB Stats API
    """
    
    def __init__(self):
        self.player_cache = {}
        self.data_cache = {}
    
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
            return None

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
            name_input: String in format "Last, First", "Last, F" (first initial), or "First Last"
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
            
            # Check if first name is just an initial (single letter)
            is_first_initial = len(first_name) == 1
            
            # Try pybaseball lookup first
            try:
                if is_first_initial:
                    # For first initial, search broader and filter results
                    # Search with wildcard-like behavior by trying common names starting with that letter
                    all_matches = pyb.playerid_lookup(last_name, first_name)
                    
                    if all_matches.empty:
                        # Try a broader search - get players with the last name and filter by first initial
                        broader_search = pyb.playerid_lookup(last_name, "")
                        if not broader_search.empty:
                            # Filter by first initial
                            matches = broader_search[broader_search['name_first'].str.upper().str.startswith(first_name.upper())]
                            all_matches = matches
                    
                    if not all_matches.empty:
                        # Get most recent active player matching the criteria
                        active_players = all_matches.dropna(subset=['key_mlbam'])
                        if not active_players.empty:
                            # Sort by most recent year played and get the top match
                            most_recent = active_players.loc[active_players['mlb_played_last'].idxmax()]
                            return {
                                'id': int(most_recent['key_mlbam']),
                                'name': f"{most_recent['name_first']} {most_recent['name_last']}",
                                'birth_year': most_recent.get('birth_year', ''),
                                'mlb_debut': most_recent.get('mlb_played_first', ''),
                                'last_year': most_recent.get('mlb_played_last', '')
                            }
                else:
                    # Full first name search (original logic)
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
                pass  # Continue to MLB Stats API fallback
            
            # Fallback to MLB Stats API
            try:
                if is_first_initial:
                    # For first initial, try to search and match
                    search_results = mlb.lookup_player(last_name)
                    if search_results:
                        # Filter results by first initial
                        for player in search_results:
                            player_first_name = player.get('fullName', '').split()[0] if player.get('fullName') else ''
                            if player_first_name.upper().startswith(first_name.upper()):
                                return {
                                    'id': player['id'],
                                    'name': player['fullName'],
                                    'birth_year': player.get('birthDate', '')[:4] if player.get('birthDate') else '',
                                    'mlb_debut': '',
                                    'last_year': ''
                                }
                else:
                    # Full name search (original logic)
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
                pass  # Continue to return None
            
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
    
    @st.cache_data(ttl=1800)  # Cache for 30 minutes (lineups change daily)
    def get_daily_lineups(_self):
        """
        Scrape daily MLB lineups from rotowire.com
        Returns:
            Dict with team names as keys and lineup data as values
        """
        if not trafilatura:
            return {}
        
        try:
            url = "https://www.rotowire.com/baseball/daily-lineups.php"
            
            # Download and extract content
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                return {}
            
            text_content = trafilatura.extract(downloaded)
            if not text_content:
                return {}
            
            # Parse daily lineups from the content using the actual rotowire format
            lineups = {}
            
            # Look for lineup patterns in the HTML-extracted text
            lines = text_content.split('\n')
            
            # Team abbreviation mapping
            team_mapping = {
                'ARI': 'Arizona Diamondbacks', 'ATL': 'Atlanta Braves', 'BAL': 'Baltimore Orioles',
                'BOS': 'Boston Red Sox', 'CHC': 'Chicago Cubs', 'CWS': 'Chicago White Sox',
                'CIN': 'Cincinnati Reds', 'CLE': 'Cleveland Guardians', 'COL': 'Colorado Rockies',
                'DET': 'Detroit Tigers', 'HOU': 'Houston Astros', 'KC': 'Kansas City Royals',
                'LAA': 'Los Angeles Angels', 'LAD': 'Los Angeles Dodgers', 'MIA': 'Miami Marlins',
                'MIL': 'Milwaukee Brewers', 'MIN': 'Minnesota Twins', 'NYM': 'New York Mets',
                'NYY': 'New York Yankees', 'OAK': 'Oakland Athletics', 'PHI': 'Philadelphia Phillies',
                'PIT': 'Pittsburgh Pirates', 'SD': 'San Diego Padres', 'SF': 'San Francisco Giants',
                'SEA': 'Seattle Mariners', 'STL': 'St. Louis Cardinals', 'TB': 'Tampa Bay Rays',
                'TEX': 'Texas Rangers', 'TOR': 'Toronto Blue Jays', 'WSH': 'Washington Nationals'
            }
            
            # Track current game state
            current_teams = []
            current_lineups = {}
            
            # Common positions that indicate lineup entries
            positions = ['LF', 'CF', 'RF', 'DH', '1B', '2B', '3B', 'SS', 'C']
            
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # Look for team abbreviations (isolated lines)
                if line in team_mapping:
                    if line not in current_teams:
                        current_teams.append(line)
                        current_lineups[line] = []
                
                # Look for player names with brackets (rotowire format: [Player Name])
                if '[' in line and ']' in line:
                    # Extract player name from brackets
                    import re
                    name_match = re.search(r'\[([^\]]+)\]', line)
                    if name_match:
                        player_name = name_match.group(1)
                        
                        # Clean up the name
                        if '(' in player_name:
                            player_name = player_name.split('(')[0].strip()
                        
                        # Look for position in the previous few lines
                        found_position = None
                        for j in range(max(0, i-3), i):
                            prev_line = lines[j].strip()
                            for pos in positions:
                                if prev_line == pos or prev_line == f'- {pos}':
                                    found_position = pos
                                    break
                            if found_position:
                                break
                        
                        # If we found a valid player name and position
                        if (found_position and 
                            len(player_name) >= 3 and 
                            len(player_name) <= 30 and 
                            not player_name.lower().startswith('http')):
                            
                            # Find which team to assign this player to
                            # Use the most recent team that doesn't have a full lineup yet
                            for team_abbrev in reversed(current_teams):
                                if len(current_lineups[team_abbrev]) < 9:
                                    # Check for duplicates
                                    if not any(p['name'] == player_name for p in current_lineups[team_abbrev]):
                                        current_lineups[team_abbrev].append({
                                            'name': player_name,
                                            'position': found_position,
                                            'order': len(current_lineups[team_abbrev]) + 1
                                        })
                                    break
            
            # Convert to final format using full team names
            for team_abbrev, lineup in current_lineups.items():
                if lineup and len(lineup) >= 3:  # Only include teams with reasonable lineup data
                    full_team_name = team_mapping[team_abbrev]
                    lineups[full_team_name] = lineup
            
            return lineups
            
        except Exception as e:
            st.warning(f"Could not scrape daily lineups from rotowire: {str(e)}")
            return {}

    @st.cache_data(ttl=3600)  # Cache for 1 hour
    def get_rotowire_roster(_self, team_name):
        """
        Scrape team roster from rotowire.com
        Args:
            team_name: Full team name (e.g., "New York Yankees")
        Returns:
            List of player dictionaries with id, name, and position
        """
        if not trafilatura:
            return []
        
        try:
            # Team name to rotowire URL mapping
            team_url_map = {
                "Arizona Diamondbacks": "arizona-diamondbacks-ari",
                "Atlanta Braves": "atlanta-braves-atl",
                "Baltimore Orioles": "baltimore-orioles-bal",
                "Boston Red Sox": "boston-red-sox-bos",
                "Chicago Cubs": "chicago-cubs-chc",
                "Chicago White Sox": "chicago-white-sox-cws",
                "Cincinnati Reds": "cincinnati-reds-cin",
                "Cleveland Guardians": "cleveland-guardians-cle",
                "Colorado Rockies": "colorado-rockies-col",
                "Detroit Tigers": "detroit-tigers-det",
                "Houston Astros": "houston-astros-hou",
                "Kansas City Royals": "kansas-city-royals-kc",
                "Los Angeles Angels": "los-angeles-angels-laa",
                "Los Angeles Dodgers": "los-angeles-dodgers-lad",
                "Miami Marlins": "miami-marlins-mia",
                "Milwaukee Brewers": "milwaukee-brewers-mil",
                "Minnesota Twins": "minnesota-twins-min",
                "New York Mets": "new-york-mets-nym",
                "New York Yankees": "new-york-yankees-nyy",
                "Oakland Athletics": "oakland-athletics-oak",
                "Philadelphia Phillies": "philadelphia-phillies-phi",
                "Pittsburgh Pirates": "pittsburgh-pirates-pit",
                "San Diego Padres": "san-diego-padres-sd",
                "San Francisco Giants": "san-francisco-giants-sf",
                "Seattle Mariners": "seattle-mariners-sea",
                "St. Louis Cardinals": "st-louis-cardinals-stl",
                "Tampa Bay Rays": "tampa-bay-rays-tb",
                "Texas Rangers": "texas-rangers-tex",
                "Toronto Blue Jays": "toronto-blue-jays-tor",
                "Washington Nationals": "washington-nationals-was"
            }
            
            team_slug = team_url_map.get(team_name)
            if not team_slug:
                return []
            
            # Construct rotowire URL
            url = f"https://www.rotowire.com/baseball/team/{team_slug}"
            
            # Download and extract content
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                return []
            
            text_content = trafilatura.extract(downloaded)
            if not text_content:
                return []
            
            # Parse player names from the content more intelligently
            players = []
            
            # Common MLB first names to help identify real players
            common_first_names = {
                'aaron', 'adam', 'adrian', 'albert', 'alex', 'andrew', 'anthony', 'austin', 'brandon', 
                'brian', 'carlos', 'christian', 'christopher', 'corey', 'daniel', 'david', 'derek',
                'dominic', 'eduardo', 'edwin', 'eric', 'fernando', 'francisco', 'garrett', 'george',
                'giovanni', 'hunter', 'jacob', 'jake', 'james', 'jason', 'jesus', 'joey', 'john',
                'jonathan', 'jordan', 'jose', 'josh', 'juan', 'justin', 'kevin', 'kyle', 'luis',
                'marcus', 'mark', 'martin', 'matt', 'matthew', 'max', 'michael', 'miguel', 'mike',
                'nathan', 'nelson', 'nick', 'omar', 'paul', 'pedro', 'rafael', 'richard', 'roberto',
                'ronald', 'ryan', 'salvador', 'samuel', 'scott', 'steven', 'thomas', 'tim', 'tony',
                'tyler', 'victor', 'vladimir', 'william', 'mookie', 'ozzie', 'yordan', 'gleyber',
                'giancarlo', 'freddie', 'ronald', 'francisco', 'jazz', 'chas', 'kyle', 'bryce'
            }
            
            lines = text_content.split('\n')
            positions = ['C', '1B', '2B', '3B', 'SS', 'LF', 'CF', 'RF', 'DH', 'OF', 'IF']
            
            player_count = 0
            for line in lines:
                line = line.strip()
                if len(line) < 8 or len(line) > 50:  # Reasonable length for player name + position
                    continue
                
                # Look for lines with position indicators
                words = line.split()
                if len(words) >= 2:
                    # Check if any position is mentioned
                    has_position = any(pos in line for pos in positions)
                    
                    if has_position:
                        # Extract name (usually first 2-3 words before position)
                        name_words = []
                        for i, word in enumerate(words):
                            clean_word = word.replace(',', '').replace('.', '').replace('(', '').replace(')', '')
                            
                            # Stop if we hit a position or other indicators
                            if (clean_word in positions or 
                                clean_word.lower() in ['news', 'update', 'injury', 'status', 'report', 'latest'] or
                                len(clean_word) < 2):
                                break
                                
                            # Only include words that look like names
                            if clean_word.isalpha() and len(clean_word) >= 2:
                                name_words.append(clean_word)
                                
                            # Limit to 3 words max (first, middle, last)
                            if len(name_words) >= 3:
                                break
                        
                        # Validate the name
                        if (len(name_words) >= 2 and 
                            name_words[0].lower() in common_first_names):
                            
                            full_name = ' '.join(name_words)
                            
                            # Check for duplicates and reasonable name length
                            if (full_name not in [p['name'] for p in players] and 
                                6 <= len(full_name) <= 25):
                                
                                # Determine position from the line
                                detected_pos = 'IF'  # Default
                                for pos in positions:
                                    if pos in line:
                                        detected_pos = pos
                                        break
                                
                                players.append({
                                    'id': 999000 + player_count,
                                    'name': full_name,
                                    'position': detected_pos
                                })
                                player_count += 1
                                
                                if len(players) >= 12:  # Reasonable roster size
                                    break
            
            return players
            
        except Exception as e:
            st.warning(f"Could not scrape roster from rotowire: {str(e)}")
            return []

    @st.cache_data(ttl=1800)  # Cache for 30 minutes - shorter to allow updates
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
                {"id": 621020, "name": "Juan Soto", "position": "LF"},
                {"id": 666158, "name": "Anthony Volpe", "position": "SS"},
                {"id": 606132, "name": "Jose Trevino", "position": "C"},
                {"id": 572044, "name": "DJ LeMahieu", "position": "3B"}
            ],
            "Los Angeles Dodgers": [
                {"id": 605141, "name": "Mookie Betts", "position": "RF"},
                {"id": 518692, "name": "Freddie Freeman", "position": "1B"},
                {"id": 571771, "name": "Max Muncy", "position": "3B"},
                {"id": 608369, "name": "Will Smith", "position": "C"},
                {"id": 660670, "name": "Shohei Ohtani", "position": "DH"},
                {"id": 665487, "name": "Teoscar Hernandez", "position": "LF"},
                {"id": 592450, "name": "Chris Taylor", "position": "CF"}
            ],
            "Houston Astros": [
                {"id": 514888, "name": "Jose Altuve", "position": "2B"},
                {"id": 621043, "name": "Alex Bregman", "position": "3B"},
                {"id": 665489, "name": "Yordan Alvarez", "position": "DH"},
                {"id": 621112, "name": "Kyle Tucker", "position": "RF"},
                {"id": 663656, "name": "Jeremy Pena", "position": "SS"},
                {"id": 665742, "name": "Yainer Diaz", "position": "C"},
                {"id": 663538, "name": "Chas McCormick", "position": "LF"}
            ],
            "Atlanta Braves": [
                {"id": 640449, "name": "Ronald Acuna Jr.", "position": "OF"},
                {"id": 645277, "name": "Ozzie Albies", "position": "2B"},
                {"id": 663656, "name": "Austin Riley", "position": "3B"},
                {"id": 592518, "name": "Matt Olson", "position": "1B"},
                {"id": 669701, "name": "Michael Harris II", "position": "CF"},
                {"id": 669720, "name": "Spencer Strider", "position": "P"},
                {"id": 641487, "name": "Sean Murphy", "position": "C"}
            ],
            "Boston Red Sox": [
                {"id": 664702, "name": "Rafael Devers", "position": "3B"},
                {"id": 676442, "name": "Jarren Duran", "position": "CF"},
                {"id": 571431, "name": "Trevor Story", "position": "SS"},
                {"id": 666971, "name": "Masataka Yoshida", "position": "LF"},
                {"id": 665161, "name": "Tyler O'Neill", "position": "RF"}
            ],
            "Philadelphia Phillies": [
                {"id": 571448, "name": "Bryce Harper", "position": "1B"},
                {"id": 592833, "name": "Trea Turner", "position": "SS"},
                {"id": 596847, "name": "Nick Castellanos", "position": "RF"},
                {"id": 663656, "name": "Kyle Schwarber", "position": "LF"},
                {"id": 592789, "name": "Alec Bohm", "position": "3B"}
            ]
        }
        
        # Try scraping from rotowire as secondary option
        rotowire_roster = _self.get_rotowire_roster(team_name)
        
        # If rotowire found some players, combine with fallback data for a more complete roster
        if rotowire_roster and len(rotowire_roster) >= 3:
            if team_name in fallback_rosters:
                # Combine rotowire data with known stars, avoiding duplicates
                combined_roster = list(rotowire_roster)
                for star_player in fallback_rosters[team_name]:
                    if not any(star_player['name'] in player['name'] or player['name'] in star_player['name'] 
                             for player in combined_roster):
                        combined_roster.append(star_player)
                
                st.info(f"Using combined roster data from rotowire.com and known stars for {team_name}")
                return combined_roster[:15]  # Limit to 15 players
            else:
                st.info(f"Using roster data from rotowire.com for {team_name}")
                return rotowire_roster
        
        # Use fallback roster if available
        if team_name in fallback_rosters:
            if rotowire_roster:
                # If rotowire found some players but not enough, add them to fallback
                combined_roster = list(fallback_rosters[team_name])
                for web_player in rotowire_roster:
                    if not any(web_player['name'] in player['name'] or player['name'] in web_player['name'] 
                             for player in combined_roster):
                        combined_roster.append(web_player)
                
                st.info(f"Using known stars plus {len(rotowire_roster)} additional players from rotowire.com for {team_name}")
                return combined_roster
            else:
                st.info(f"Using known star players for {team_name} (API and web data limited)")
                return fallback_rosters[team_name]
        else:
            # For teams not in fallback, use rotowire data or generic
            if rotowire_roster:
                st.info(f"Using {len(rotowire_roster)} players from rotowire.com for {team_name}")
                return rotowire_roster
            else:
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
