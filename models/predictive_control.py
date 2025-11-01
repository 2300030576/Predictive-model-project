# models/predictive_control.py
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split

class AdaptivePredictiveController:
    def __init__(self):
        self.model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.weather_encoder = LabelEncoder()
        self.signal_encoder = LabelEncoder()
        # feature column order used for training and prediction
        self.feature_cols = [
            "traffic_volume",
            "vehicle_count_cars",
            "vehicle_count_trucks",
            "vehicle_count_bikes",
            "weather_condition",
            "temperature",
            "humidity",
            "accident_reported",
            "signal_status"
        ]
        self.trained = False

    def train(self, df):
        # Ensure columns exist and cast to strings for categorical encoders
        df2 = df.copy()
        df2["weather_condition"] = df2["weather_condition"].astype(str)
        df2["signal_status"] = df2["signal_status"].astype(str)

        # Fit encoders
        self.weather_encoder.fit(df2["weather_condition"])
        self.signal_encoder.fit(df2["signal_status"])

        # Replace with encoded values for training
        df2["weather_condition"] = self.weather_encoder.transform(df2["weather_condition"])
        df2["signal_status"] = self.signal_encoder.transform(df2["signal_status"])

        # Prepare X, y
        X = df2[self.feature_cols]
        y = df2["avg_vehicle_speed"].astype(float)

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        self.model.fit(X_train, y_train)
        self.trained = True
        print("✅ Model trained successfully!")
        # Optionally print performance
        try:
            from sklearn.metrics import r2_score
            print("R2 (train):", r2_score(y_train, self.model.predict(X_train)))
            print("R2 (test):", r2_score(y_test, self.model.predict(X_test)))
        except Exception:
            pass

    def _encode_safe(self, encoder, value):
        # encoder expects strings; if unseen, map to 0 (safe fallback)
        try:
            val = str(value)
            if val not in encoder.classes_:
                # extend classes_ with unseen label (safe fallback)
                encoder.classes_ = np.append(encoder.classes_, val)
            return encoder.transform([val])[0]
        except Exception:
            return 0

    def predict_speed(self, features):
        """
        features: list or tuple with order:
        [traffic_volume, vehicle_count_cars, vehicle_count_trucks, vehicle_count_bikes,
         weather_condition, temperature, humidity, accident_reported, signal_status]
        Returns predicted speed (float).
        """
        if not self.trained:
            raise RuntimeError("Model not trained. Call train(df) first.")

        # Unpack
        (traffic_volume, cars, trucks, bikes,
         weather, temp, humidity, accident, signal) = features

        # encode category values safely
        weather_e = self._encode_safe(self.weather_encoder, weather)
        signal_e = self._encode_safe(self.signal_encoder, signal)

        # Build DataFrame with exact columns used during training to avoid sklearn warnings
        X = pd.DataFrame([[
            traffic_volume, cars, trucks, bikes,
            weather_e, temp, humidity, accident, signal_e
        ]], columns=self.feature_cols)

        pred = self.model.predict(X)[0]
        # Clip to a reasonable range
        return float(np.clip(pred, 0.0, 200.0))

    def mpc_decision(self, current_speed, target_speed):
        """Simple proportional controller -> acceleration (m/s^2)"""
        error = (target_speed - current_speed)
        a = 0.25 * error - 0.03 * current_speed
        return float(np.clip(a, -4.0, 4.0))
