from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta, date
from sqlalchemy import func
from app import db
from models import StudySession, Task, PerformanceMetric, User

analytics_bp = Blueprint('analytics', __name__)

@analytics_bp.route('/progress', methods=['GET'])
@jwt_required()
def get_progress():
    """Get progress analytics for the current user"""
    try:
        user_id = get_jwt_identity()

        # Get date range (default to last 30 days)
        days = int(request.args.get('days', 30))
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)

        # Get study sessions in date range
        sessions = StudySession.query.filter(
            StudySession.user_id == user_id,
            StudySession.start_time >= start_date,
            StudySession.start_time <= end_date
        ).all()

        # Calculate daily study time
        daily_study_time = {}
        total_time = 0
        total_sessions = len(sessions)
        avg_productivity = 0

        for session in sessions:
            day = session.start_time.date()
            if day not in daily_study_time:
                daily_study_time[day] = 0
            daily_study_time[day] += session.duration or 0
            total_time += session.duration or 0
            if session.productivity_rating:
                avg_productivity += session.productivity_rating

        if sessions:
            avg_productivity /= len(sessions)

        # Get task completion stats
        completed_tasks = Task.query.filter(
            Task.user_id == user_id,
            Task.status == 'completed',
            Task.completed_at >= start_date,
            Task.completed_at <= end_date
        ).count()

        pending_tasks = Task.query.filter(
            Task.user_id == user_id,
            Task.status.in_(['pending', 'in_progress'])
        ).count()

        # Calculate streak
        streak = calculate_streak(user_id)

        # Format daily data for charts
        daily_data = []
        current_date = start_date
        while current_date <= end_date:
            daily_data.append({
                'date': current_date.isoformat(),
                'study_time': daily_study_time.get(current_date, 0),
                'sessions': sum(1 for s in sessions if s.start_time.date() == current_date)
            })
            current_date += timedelta(days=1)

        return jsonify({
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': days
            },
            'summary': {
                'total_study_time': total_time,
                'total_sessions': total_sessions,
                'average_productivity': round(avg_productivity, 2) if avg_productivity else 0,
                'completed_tasks': completed_tasks,
                'pending_tasks': pending_tasks,
                'current_streak': streak
            },
            'daily_data': daily_data
        }), 200

    except Exception as e:
        return jsonify({'error': 'Failed to retrieve analytics', 'details': str(e)}), 500

@analytics_bp.route('/subjects', methods=['GET'])
@jwt_required()
def get_subject_analytics():
    """Get analytics by subject"""
    try:
        user_id = get_jwt_identity()

        days = int(request.args.get('days', 30))
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)

        # Get subject-wise study time
        subject_stats = db.session.query(
            StudySession.subject_id,
            func.sum(StudySession.duration).label('total_time'),
            func.count(StudySession.id).label('session_count'),
            func.avg(StudySession.productivity_rating).label('avg_productivity')
        ).filter(
            StudySession.user_id == user_id,
            StudySession.start_time >= start_date,
            StudySession.start_time <= end_date,
            StudySession.subject_id.isnot(None)
        ).group_by(StudySession.subject_id).all()

        from models import Subject
        subject_data = []
        for stat in subject_stats:
            subject = Subject.query.get(stat.subject_id)
            if subject:
                subject_data.append({
                    'subject': {
                        'id': subject.id,
                        'name': subject.name,
                        'difficulty_level': subject.difficulty_level
                    },
                    'total_time': stat.total_time or 0,
                    'session_count': stat.session_count,
                    'average_productivity': round(stat.avg_productivity, 2) if stat.avg_productivity else 0
                })

        return jsonify({
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': days
            },
            'subject_data': subject_data
        }), 200

    except Exception as e:
        return jsonify({'error': 'Failed to retrieve subject analytics', 'details': str(e)}), 500

def calculate_streak(user_id):
    """Calculate current study streak in days"""
    try:
        # Get all study dates for the user
        study_dates = db.session.query(
            func.date(StudySession.start_time).label('study_date')
        ).filter(
            StudySession.user_id == user_id,
            StudySession.duration > 0
        ).distinct().order_by(func.date(StudySession.start_time).desc()).all()

        if not study_dates:
            return 0

        study_dates = [d.study_date for d in study_dates]
        today = date.today()

        # Check if studied today or yesterday
        if study_dates[0] not in [today, today - timedelta(days=1)]:
            return 0

        streak = 1
        current_date = study_dates[0]

        for study_date in study_dates[1:]:
            if study_date == current_date - timedelta(days=1):
                streak += 1
                current_date = study_date
            else:
                break

        return streak

    except Exception:
        return 0
