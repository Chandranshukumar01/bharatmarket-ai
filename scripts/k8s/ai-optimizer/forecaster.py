"""
BharatMarket AI Optimizer — Traffic Forecaster (Layer 2)
==========================================================
Implements simple Exponential Smoothing (Holt-Winters logic) 
to predict traffic spikes 15-30 minutes into the future based on
recent Prometheus data, allowing proactive scaling.
"""

import logging
from typing import List, Optional
from collections import deque
from config import ForecastConfig

logger = logging.getLogger("Optimizer.Forecaster")

class TrafficForecaster:
    def __init__(self, config: ForecastConfig):
        self.config = config
        # Retain history in memory. In a fully robust prod system,
        # we would pull this history directly from Prometheus rather than
        # holding it in RAM, but this works for the RL loop.
        self.history = deque(maxlen=config.min_history_points * 2)
        
        # Holt-Winters state
        self.level = 0.0
        self.trend = 0.0

    def add_data_point(self, rps: float):
        """Feed a new RPS observation into the model."""
        self.history.append(rps)
        
        # Initialize level and trend if we have enough points
        if len(self.history) >= 2:
            if self.level == 0.0:
                self.level = self.history[-2]
                self.trend = self.history[-1] - self.history[-2]
            else:
                # Update exponential smoothing state
                last_level = self.level
                self.level = self.config.alpha * rps + (1 - self.config.alpha) * (self.level + self.trend)
                self.trend = self.config.beta * (self.level - last_level) + (1 - self.config.beta) * self.trend

    def predict_spike(self) -> bool:
        """
        Boolean indicator: does the model foresee a massive spike?
        If yes, the agent can bypass the slow RL layer and trigger a pre-emptive scale.
        """
        if len(self.history) < self.config.min_history_points:
            return False # Not enough data
            
        current_avg = sum(list(self.history)[-5:]) / 5.0
        if current_avg < 10.0:
            return False # Ignore noise at low traffic
            
        # Forecast N steps into the future
        forecast = self.level + (self.config.forecast_horizon * self.trend)
        
        # If predicted traffic is SpikeThreshold X higher than current average
        if forecast > (current_avg * self.config.spike_threshold):
            logger.warning(f"SPIKE PREDICTED! Current avg RPS: {current_avg:.1f}, Forecast: {forecast:.1f}")
            return True
            
        return False
        
    def get_forecast(self, steps_ahead: int = 1) -> float:
        """Get raw numerical forecast."""
        if len(self.history) < 2:
            return self.history[-1] if self.history else 0.0
        return max(0.0, self.level + (steps_ahead * self.trend))
