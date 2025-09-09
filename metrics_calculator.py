import pandas as pd
import numpy as np
import streamlit as st

class MetricsCalculator:
    """
    Calculates advanced baseball metrics from Statcast data
    """
    
    def __init__(self):
        pass
    
    def calculate_batter_metrics(self, data):
        """
        Calculate comprehensive batting metrics
        """
        if data is None or data.empty:
            return self._empty_batter_metrics()
        
        # Filter for at-bats and plate appearances
        at_bats = data[data['at_bat'] == True]
        hits = data[data['hit'] == True]
        contact = data[data['launch_speed'].notna()]
        
        # Basic counting stats
        total_at_bats = len(at_bats)
        total_hits = len(hits)
        singles = len(data[data['events'] == 'single'])
        doubles = len(data[data['events'] == 'double'])
        triples = len(data[data['events'] == 'triple'])
        home_runs = len(data[data['events'] == 'home_run'])
        walks = len(data[data['events'] == 'walk'])
        hit_by_pitch = len(data[data['events'] == 'hit_by_pitch'])
        strikeouts = len(data[data['events'] == 'strikeout'])
        
        # Calculate plate appearances
        plate_appearances = len(data[data['plate_appearance'] == True])
        
        # Calculate basic metrics
        avg = total_hits / total_at_bats if total_at_bats > 0 else 0
        obp = (total_hits + walks + hit_by_pitch) / plate_appearances if plate_appearances > 0 else 0
        
        # Calculate slugging percentage
        total_bases = singles + (2 * doubles) + (3 * triples) + (4 * home_runs)
        slg = total_bases / total_at_bats if total_at_bats > 0 else 0
        
        # Calculate ISO (Isolated Power)
        iso = slg - avg
        
        # Calculate advanced metrics
        barrel_rate = len(data[data['barrel'] == True]) / len(contact) if len(contact) > 0 else 0
        hard_hit_rate = len(data[data['hard_hit'] == True]) / len(contact) if len(contact) > 0 else 0
        
        # Average exit velocity
        avg_exit_velo = contact['launch_speed'].mean() if len(contact) > 0 else 0
        
        # Calculate strikeout rate
        strikeout_rate = strikeouts / plate_appearances if plate_appearances > 0 else 0
        
        return {
            'avg': avg,
            'obp': obp,
            'slg': slg,
            'iso': iso,
            'home_runs': home_runs,
            'strikeouts': strikeouts,
            'strikeout_rate': strikeout_rate,
            'barrel_rate': barrel_rate,
            'hard_hit_rate': hard_hit_rate,
            'avg_exit_velo': avg_exit_velo,
            'at_bats': total_at_bats,
            'hits': total_hits,
            'plate_appearances': plate_appearances
        }
    
    def calculate_pitching_metrics(self, data):
        """
        Calculate pitching metrics from pitcher's perspective
        """
        if data is None or data.empty:
            return self._empty_pitching_metrics()
        
        # Filter for at-bats and plate appearances from pitcher's perspective
        at_bats = data[data['at_bat'] == True]
        hits_allowed = data[data['hit'] == True]
        walks_allowed = len(data[data['events'] == 'walk'])
        strikeouts = len(data[data['events'] == 'strikeout'])
        
        # Calculate opponent batting metrics
        total_at_bats = len(at_bats)
        total_hits_allowed = len(hits_allowed)
        
        opp_avg = total_hits_allowed / total_at_bats if total_at_bats > 0 else 0
        
        # Calculate opponent slugging
        singles_allowed = len(data[data['events'] == 'single'])
        doubles_allowed = len(data[data['events'] == 'double'])
        triples_allowed = len(data[data['events'] == 'triple'])
        home_runs_allowed = len(data[data['events'] == 'home_run'])
        
        total_bases_allowed = singles_allowed + (2 * doubles_allowed) + (3 * triples_allowed) + (4 * home_runs_allowed)
        opp_slg = total_bases_allowed / total_at_bats if total_at_bats > 0 else 0
        
        # Calculate WHIP (Walks + Hits per Inning Pitched)
        # Estimate innings pitched from outs recorded
        outs = len(data[data['events'].isin(['field_out', 'strikeout', 'force_out', 'grounded_into_double_play'])])
        innings_pitched = outs / 3.0
        
        whip = (total_hits_allowed + walks_allowed) / innings_pitched if innings_pitched > 0 else 0
        
        # Calculate K/9
        k_per_9 = (strikeouts * 9) / innings_pitched if innings_pitched > 0 else 0
        
        return {
            'opp_avg': opp_avg,
            'opp_slg': opp_slg,
            'whip': whip,
            'k_per_9': k_per_9,
            'innings_pitched': innings_pitched,
            'strikeouts': strikeouts,
            'walks_allowed': walks_allowed,
            'home_runs_allowed': home_runs_allowed
        }
    
    def calculate_pitch_mix(self, data):
        """
        Calculate pitch type usage percentages
        """
        if data is None or data.empty:
            return pd.DataFrame()
        
        # Count pitches by type
        pitch_counts = data['pitch_type'].value_counts()
        total_pitches = len(data)
        
        # Calculate percentages
        pitch_mix = pd.DataFrame({
            'pitch_type': pitch_counts.index,
            'count': pitch_counts.values,
            'percentage': (pitch_counts.values / total_pitches) * 100
        })
        
        return pitch_mix.sort_values('percentage', ascending=False)
    
    def calculate_performance_by_pitch_type(self, data):
        """
        Calculate batter performance metrics split by pitch type
        """
        if data is None or data.empty:
            return pd.DataFrame()
        
        pitch_types = data['pitch_type'].unique()
        results = []
        
        for pitch_type in pitch_types:
            if pd.isna(pitch_type):
                continue
            
            pitch_data = data[data['pitch_type'] == pitch_type]
            
            if len(pitch_data) < 5:  # Minimum sample size
                continue
            
            metrics = self.calculate_batter_metrics(pitch_data)
            
            results.append({
                'pitch_type': pitch_type,
                'pitches': len(pitch_data),
                'avg': metrics['avg'],
                'slg': metrics['slg'],
                'iso': metrics['iso'],
                'barrel_rate': metrics['barrel_rate'],
                'home_runs': metrics['home_runs'],
                'strikeouts': metrics['strikeouts'],
                'strikeout_rate': metrics['strikeout_rate']
            })
        
        return pd.DataFrame(results)
    
    def calculate_pitch_effectiveness(self, data):
        """
        Calculate pitch effectiveness metrics for pitchers
        """
        if data is None or data.empty:
            return pd.DataFrame()
        
        pitch_types = data['pitch_type'].unique()
        results = []
        
        for pitch_type in pitch_types:
            if pd.isna(pitch_type):
                continue
            
            pitch_data = data[data['pitch_type'] == pitch_type]
            
            if len(pitch_data) < 10:  # Minimum sample size
                continue
            
            # Calculate whiff rate (swings and misses / swings)
            swings = pitch_data[pitch_data['description'].isin([
                'foul', 'hit_into_play', 'swinging_strike', 'swinging_strike_blocked'
            ])]
            whiffs = pitch_data[pitch_data['description'].isin([
                'swinging_strike', 'swinging_strike_blocked'
            ])]
            
            whiff_rate = len(whiffs) / len(swings) if len(swings) > 0 else 0
            
            results.append({
                'pitch_type': pitch_type,
                'pitches': len(pitch_data),
                'whiff_rate': whiff_rate
            })
        
        return pd.DataFrame(results)
    
    def calculate_pitcher_defensive_metrics_by_handedness(self, data):
        """
        Calculate pitcher's defensive metrics split by batter handedness
        Returns metrics for both LHB and RHB
        """
        if data is None or data.empty:
            return {}
        
        results = {}
        
        # Check if handedness data is available
        if 'stand' not in data.columns:
            return {}
        
        # Split by batter handedness
        for handedness in ['L', 'R']:
            handedness_data = data[data['stand'] == handedness]
            
            if handedness_data.empty:
                continue
            
            # Get contact data (where launch_speed is available)
            contact_data = handedness_data[handedness_data['launch_speed'].notna() & (handedness_data['launch_speed'] > 0)]
            
            # Calculate metrics
            metrics = {}
            
            # Barrel rate
            if len(contact_data) > 0:
                metrics['barrel_rate'] = len(contact_data[contact_data['barrel'] == True]) / len(contact_data)
            else:
                metrics['barrel_rate'] = 0
            
            # Average exit velocity
            if len(contact_data) > 0:
                metrics['avg_exit_velo'] = contact_data['launch_speed'].mean()
            else:
                metrics['avg_exit_velo'] = 0
            
            # Hard hit rate
            if len(contact_data) > 0:
                metrics['hard_hit_rate'] = len(contact_data[contact_data['hard_hit'] == True]) / len(contact_data)
            else:
                metrics['hard_hit_rate'] = 0
            
            # Home runs and innings for HR/9 calculation
            home_runs = len(handedness_data[handedness_data['events'] == 'home_run'])
            total_pitches = len(handedness_data)
            # Estimate innings pitched (roughly 15-17 pitches per inning)
            estimated_innings = total_pitches / 16.0 if total_pitches > 0 else 0
            metrics['hr_per_9'] = (home_runs / estimated_innings) * 9 if estimated_innings > 0 else 0
            
            # Flyball data (launch_angle >= 25 degrees typically considered flyball)
            if len(contact_data) > 0:
                flyballs = contact_data[contact_data['launch_angle'] >= 25] if 'launch_angle' in contact_data.columns else pd.DataFrame()
                metrics['flyball_rate'] = len(flyballs) / len(contact_data) if len(contact_data) > 0 else 0
                
                # HR/FB rate (home runs per flyball)
                flyball_hrs = 0
                if not flyballs.empty:
                    flyball_hrs = len(flyballs[flyballs['events'] == 'home_run'])
                metrics['hr_per_fb'] = flyball_hrs / len(flyballs) if len(flyballs) > 0 else 0
            else:
                metrics['flyball_rate'] = 0
                metrics['hr_per_fb'] = 0
            
            # Add sample sizes and home runs for context
            metrics['total_pitches'] = total_pitches
            metrics['contact_events'] = len(contact_data)
            metrics['home_runs'] = home_runs
            
            handedness_key = 'LHB' if handedness == 'L' else 'RHB'
            results[handedness_key] = metrics
        
        return results

    def calculate_detailed_pitch_analysis(self, data):
        """
        Calculate detailed pitch analysis for pitchers
        """
        if data is None or data.empty:
            return pd.DataFrame()
        
        pitch_types = data['pitch_type'].unique()
        total_pitches = len(data)
        results = []
        
        for pitch_type in pitch_types:
            if pd.isna(pitch_type):
                continue
            
            pitch_data = data[data['pitch_type'] == pitch_type]
            
            if len(pitch_data) < 5:  # Minimum sample size
                continue
            
            # Usage percentage
            usage_pct = (len(pitch_data) / total_pitches) * 100
            
            # Average velocity
            avg_velo = pitch_data['release_speed'].mean() if 'release_speed' in pitch_data.columns else 0
            
            # Whiff rate
            swings = pitch_data[pitch_data['description'].isin([
                'foul', 'hit_into_play', 'swinging_strike', 'swinging_strike_blocked'
            ])]
            whiffs = pitch_data[pitch_data['description'].isin([
                'swinging_strike', 'swinging_strike_blocked'
            ])]
            whiff_rate = len(whiffs) / len(swings) if len(swings) > 0 else 0
            
            # Opponent batting average and slugging against this pitch
            pitching_metrics = self.calculate_pitching_metrics(pitch_data)
            
            results.append({
                'pitch_type': pitch_type,
                'pitches': len(pitch_data),
                'usage_pct': usage_pct,
                'avg_velo': avg_velo,
                'whiff_rate': whiff_rate,
                'opp_avg': pitching_metrics['opp_avg'],
                'opp_slg': pitching_metrics['opp_slg']
            })
        
        return pd.DataFrame(results)
    
    def calculate_exit_velocity_by_pitch_type(self, data):
        """
        Calculate exit velocity metrics by pitch type
        """
        if data is None or data.empty:
            return pd.DataFrame()
        
        # Filter for contact only (where launch_speed is available)
        contact_data = data[data['launch_speed'].notna() & (data['launch_speed'] > 0)]
        
        if contact_data.empty:
            return pd.DataFrame()
        
        # Group by pitch type and calculate exit velocity metrics
        exit_velo_stats = []
        
        for pitch_type in contact_data['pitch_type'].unique():
            pitch_data = contact_data[contact_data['pitch_type'] == pitch_type]
            
            if len(pitch_data) >= 3:  # Minimum sample size for exit velocity
                avg_exit_velo = pitch_data['launch_speed'].mean()
                max_exit_velo = pitch_data['launch_speed'].max()
                hard_hit_rate = len(pitch_data[pitch_data['hard_hit'] == True]) / len(pitch_data)
                barrel_rate = len(pitch_data[pitch_data['barrel'] == True]) / len(pitch_data)
                
                exit_velo_stats.append({
                    'pitch_type': pitch_type,
                    'contact_events': len(pitch_data),
                    'avg_exit_velo': avg_exit_velo,
                    'max_exit_velo': max_exit_velo,
                    'hard_hit_rate': hard_hit_rate,
                    'barrel_rate': barrel_rate
                })
        
        if not exit_velo_stats:
            return pd.DataFrame()
        
        return pd.DataFrame(exit_velo_stats).sort_values('avg_exit_velo', ascending=False)
    
    def _empty_batter_metrics(self):
        """Return empty batter metrics dictionary"""
        return {
            'avg': 0, 'obp': 0, 'slg': 0, 'iso': 0, 'home_runs': 0,
            'barrel_rate': 0, 'hard_hit_rate': 0, 'avg_exit_velo': 0,
            'at_bats': 0, 'hits': 0, 'plate_appearances': 0
        }
    
    def _empty_pitching_metrics(self):
        """Return empty pitching metrics dictionary"""
        return {
            'opp_avg': 0, 'opp_slg': 0, 'whip': 0, 'k_per_9': 0,
            'innings_pitched': 0, 'strikeouts': 0, 'walks_allowed': 0,
            'home_runs_allowed': 0
        }
