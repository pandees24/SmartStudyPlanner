from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
import joblib
import numpy as np
import os
from datetime import datetime

predict_bp = Blueprint('predict', __name__)

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'ml_model', 'study_duration_model.pkl')

def load_model():
    """Load the trained ML model"""
    try:
        if os.path.exists(MODEL_PATH):
            return joblib.load(MODEL_PATH)
        else:
            print("Warning: ML model not found. Using rule-based fallback.")
            return None
    except Exception as e:
        print(f"Warning: Failed to load ML model: {e}. Using rule-based fallback.")
        return None

def rule_based_prediction(subject_difficulty, time_of_day, energy_level, previous_sessions):
    """Fallback rule-based prediction when ML model is unavailable"""
    base_duration = 45  # minutes

    # Adjust based on difficulty (1-5 scale)
    if subject_difficulty <= 2:
        duration = base_duration * 0.8
    elif subject_difficulty <= 4:
        duration = base_duration
    else:
        duration = base_duration * 1.3

    # Adjust based on time of day (0-23)
    if 6 <= time_of_day <= 9:  # Morning
        duration *= 1.1
    elif 10 <= time_of_day <= 14:  # Midday
        duration *= 1.0
    elif 15 <= time_of_day <= 18:  # Afternoon
        duration *= 0.9
    else:  # Evening/Night
        duration *= 0.8

    # Adjust based on energy level (1-5 scale)
    duration *= (energy_level / 3.0)

    # Adjust based on previous sessions (number of sessions today)
    if previous_sessions > 3:
        duration *= 0.8
    elif previous_sessions > 1:
        duration *= 0.9

    return max(15, min(180, duration))  # Cap between 15 minutes and 3 hours

@predict_bp.route('/duration', methods=['POST'])
@jwt_required()
def predict_duration():
    """Predict optimal study duration based on various factors"""
    try:
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        # Validate required fields
        required_fields = ['subject_difficulty', 'time_of_day', 'energy_level']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400

        subject_difficulty = float(data['subject_difficulty'])
        time_of_day = int(data['time_of_day'])
        energy_level = float(data['energy_level'])
        previous_sessions = int(data.get('previous_sessions', 0))

        # Validate ranges
        if not (1 <= subject_difficulty <= 5):
            return jsonify({'error': 'Subject difficulty must be between 1 and 5'}), 400
        if not (0 <= time_of_day <= 23):
            return jsonify({'error': 'Time of day must be between 0 and 23'}), 400
        if not (1 <= energy_level <= 5):
            return jsonify({'error': 'Energy level must be between 1 and 5'}), 400

        # Load model and make prediction
        model = load_model()
        if model:
            # Prepare features for ML model
            features = np.array([[subject_difficulty, time_of_day, energy_level, previous_sessions]])
            predicted_duration = model.predict(features)[0]
            confidence = 0.85  # Placeholder - could be improved with model uncertainty
        else:
            # Use rule-based fallback
            predicted_duration = rule_based_prediction(
                subject_difficulty, time_of_day, energy_level, previous_sessions
            )
            confidence = 0.7

        # Ensure reasonable bounds
        predicted_duration = max(15, min(180, predicted_duration))

        return jsonify({
            'predicted_duration': round(predicted_duration),
            'confidence': confidence,
            'factors_considered': {
                'subject_difficulty': subject_difficulty,
                'time_of_day': time_of_day,
                'energy_level': energy_level,
                'previous_sessions_today': previous_sessions
            },
            'recommendations': {
                'break_frequency': 'every 25-30 minutes',
                'hydration_reminder': 'Drink water every hour',
                'posture_check': 'Adjust posture every 45 minutes'
            }
        }), 200

    except ValueError as e:
        return jsonify({'error': 'Invalid input data types'}), 400
    except Exception as e:
        return jsonify({'error': 'Prediction failed', 'details': str(e)}), 500

@predict_bp.route('/difficulty', methods=['POST'])
@jwt_required()
def assess_difficulty():
    """Assess subject difficulty based on study patterns"""
    try:
        data = request.get_json()

        if not data or 'subject_name' not in data:
            return jsonify({'error': 'Subject name is required'}), 400

        subject_name = data['subject_name'].strip().lower()
        study_history = data.get('study_history', [])

        # Simple rule-based difficulty assessment
        # In a real implementation, this would use ML model trained on user data
        base_difficulty = 3.0

        # Adjust based on subject keywords
        difficult_subjects = ['calculus', 'physics', 'chemistry', 'quantum', 'advanced', 'analysis']
        easy_subjects = ['basic', 'introduction', 'overview', 'review']

        if any(keyword in subject_name for keyword in difficult_subjects):
            difficulty = min(5.0, base_difficulty + 1.0)
        elif any(keyword in subject_name for keyword in easy_subjects):
            difficulty = max(1.0, base_difficulty - 1.0)
        else:
            difficulty = base_difficulty

        # Adjust based on study history if provided
        if study_history:
            avg_sessions_per_week = len(study_history) / max(1, len(set(h.get('week') for h in study_history)))
            if avg_sessions_per_week < 2:
                difficulty += 0.5  # Harder if studied less frequently
            elif avg_sessions_per_week > 5:
                difficulty -= 0.3  # Easier if studied more frequently

        difficulty = max(1.0, min(5.0, difficulty))

        return jsonify({
            'subject': subject_name,
            'assessed_difficulty': round(difficulty, 1),
            'confidence': 0.75,
            'recommendations': {
                'study_frequency': '3-5 sessions per week' if difficulty > 3.5 else '2-3 sessions per week',
                'session_length': '45-60 minutes' if difficulty > 3.5 else '30-45 minutes',
                'resources': 'Consider additional learning materials' if difficulty > 4.0 else 'Standard resources sufficient'
            }
        }), 200

    except Exception as e:
        return jsonify({'error': 'Difficulty assessment failed', 'details': str(e)}), 500
