from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
from app import db
from models import StudySession, Task, Subject

sessions_bp = Blueprint('sessions', __name__)

@sessions_bp.route('', methods=['GET'])
@jwt_required()
def get_sessions():
    """Get study sessions for the current user"""
    try:
        user_id = get_jwt_identity()

        # Get query parameters
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        subject_id = request.args.get('subject_id')
        task_id = request.args.get('task_id')

        query = StudySession.query.filter_by(user_id=user_id)

        if start_date:
            query = query.filter(StudySession.start_time >= datetime.fromisoformat(start_date))
        if end_date:
            query = query.filter(StudySession.start_time <= datetime.fromisoformat(end_date))
        if subject_id:
            query = query.filter_by(subject_id=subject_id)
        if task_id:
            query = query.filter_by(task_id=task_id)

        sessions = query.order_by(StudySession.start_time.desc()).all()

        return jsonify({
            'sessions': [{
                'id': session.id,
                'start_time': session.start_time.isoformat(),
                'end_time': session.end_time.isoformat() if session.end_time else None,
                'duration': session.duration,
                'notes': session.notes,
                'productivity_rating': session.productivity_rating,
                'subject': {
                    'id': session.subject.id,
                    'name': session.subject.name
                } if session.subject else None,
                'task': {
                    'id': session.task.id,
                    'title': session.task.title
                } if session.task else None,
                'created_at': session.created_at.isoformat()
            } for session in sessions]
        }), 200

    except ValueError as e:
        return jsonify({'error': 'Invalid date format'}), 400
    except Exception as e:
        return jsonify({'error': 'Failed to retrieve sessions', 'details': str(e)}), 500

@sessions_bp.route('', methods=['POST'])
@jwt_required()
def create_session():
    """Create a new study session"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        if not data or 'start_time' not in data:
            return jsonify({'error': 'Start time is required'}), 400

        # Validate task and subject if provided
        task_id = data.get('task_id')
        subject_id = data.get('subject_id')

        if task_id:
            task = Task.query.filter_by(id=task_id, user_id=user_id).first()
            if not task:
                return jsonify({'error': 'Task not found'}), 404
            # If task has subject, use it
            if task.subject_id and not subject_id:
                subject_id = task.subject_id

        if subject_id:
            subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()
            if not subject:
                return jsonify({'error': 'Subject not found'}), 404

        start_time = datetime.fromisoformat(data['start_time'])
        end_time = datetime.fromisoformat(data['end_time']) if data.get('end_time') else None

        # Calculate duration if end_time is provided
        duration = data.get('duration')
        if not duration and end_time:
            duration = int((end_time - start_time).total_seconds() / 60)

        session = StudySession(
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            notes=data.get('notes', '').strip(),
            productivity_rating=data.get('productivity_rating'),
            user_id=user_id,
            task_id=task_id,
            subject_id=subject_id
        )

        db.session.add(session)
        db.session.commit()

        return jsonify({
            'message': 'Study session logged successfully',
            'session': {
                'id': session.id,
                'start_time': session.start_time.isoformat(),
                'end_time': session.end_time.isoformat() if session.end_time else None,
                'duration': session.duration,
                'notes': session.notes,
                'productivity_rating': session.productivity_rating,
                'subject': {
                    'id': session.subject.id,
                    'name': session.subject.name
                } if session.subject else None,
                'task': {
                    'id': session.task.id,
                    'title': session.task.title
                } if session.task else None,
                'created_at': session.created_at.isoformat()
            }
        }), 201

    except ValueError as e:
        return jsonify({'error': 'Invalid date format'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to create session', 'details': str(e)}), 500

@sessions_bp.route('/<int:session_id>', methods=['PUT'])
@jwt_required()
def update_session(session_id):
    """Update an existing study session"""
    try:
        user_id = get_jwt_identity()
        session = StudySession.query.filter_by(id=session_id, user_id=user_id).first()

        if not session:
            return jsonify({'error': 'Study session not found'}), 404

        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        # Update fields
        if 'start_time' in data:
            session.start_time = datetime.fromisoformat(data['start_time'])
        if 'end_time' in data:
            session.end_time = datetime.fromisoformat(data['end_time']) if data['end_time'] else None
        if 'duration' in data:
            session.duration = data['duration']
        if 'notes' in data:
            session.notes = data['notes'].strip()
        if 'productivity_rating' in data:
            session.productivity_rating = data['productivity_rating']
        if 'task_id' in data:
            task_id = data['task_id']
            if task_id:
                task = Task.query.filter_by(id=task_id, user_id=user_id).first()
                if not task:
                    return jsonify({'error': 'Task not found'}), 404
            session.task_id = task_id
        if 'subject_id' in data:
            subject_id = data['subject_id']
            if subject_id:
                subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()
                if not subject:
                    return jsonify({'error': 'Subject not found'}), 404
            session.subject_id = subject_id

        # Recalculate duration if times changed
        if session.end_time and not session.duration:
            session.duration = int((session.end_time - session.start_time).total_seconds() / 60)

        db.session.commit()

        return jsonify({
            'message': 'Study session updated successfully',
            'session': {
                'id': session.id,
                'start_time': session.start_time.isoformat(),
                'end_time': session.end_time.isoformat() if session.end_time else None,
                'duration': session.duration,
                'notes': session.notes,
                'productivity_rating': session.productivity_rating,
                'subject': {
                    'id': session.subject.id,
                    'name': session.subject.name
                } if session.subject else None,
                'task': {
                    'id': session.task.id,
                    'title': session.task.title
                } if session.task else None,
                'created_at': session.created_at.isoformat()
            }
        }), 200

    except ValueError as e:
        return jsonify({'error': 'Invalid date format'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update session', 'details': str(e)}), 500

@sessions_bp.route('/<int:session_id>', methods=['DELETE'])
@jwt_required()
def delete_session(session_id):
    """Delete a study session"""
    try:
        user_id = get_jwt_identity()
        session = StudySession.query.filter_by(id=session_id, user_id=user_id).first()

        if not session:
            return jsonify({'error': 'Study session not found'}), 404

        db.session.delete(session)
        db.session.commit()

        return jsonify({'message': 'Study session deleted successfully'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete session', 'details': str(e)}), 500
