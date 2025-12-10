from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
from app import db
from models import Task, Subject, User

tasks_bp = Blueprint('tasks', __name__)

@tasks_bp.route('', methods=['GET'])
@jwt_required()
def get_tasks():
    """Get all tasks for the current user"""
    try:
        user_id = get_jwt_identity()

        # Get query parameters
        status = request.args.get('status')
        subject_id = request.args.get('subject_id')
        priority = request.args.get('priority')

        query = Task.query.filter_by(user_id=user_id)

        if status:
            query = query.filter_by(status=status)
        if subject_id:
            query = query.filter_by(subject_id=subject_id)
        if priority:
            query = query.filter_by(priority=priority)

        tasks = query.order_by(Task.created_at.desc()).all()

        return jsonify({
            'tasks': [{
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'priority': task.priority,
                'estimated_duration': task.estimated_duration,
                'actual_duration': task.actual_duration,
                'status': task.status,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'subject': {
                    'id': task.subject.id,
                    'name': task.subject.name
                } if task.subject else None,
                'created_at': task.created_at.isoformat(),
                'updated_at': task.updated_at.isoformat()
            } for task in tasks]
        }), 200

    except Exception as e:
        return jsonify({'error': 'Failed to retrieve tasks', 'details': str(e)}), 500

@tasks_bp.route('', methods=['POST'])
@jwt_required()
def create_task():
    """Create a new task"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        if not data or 'title' not in data:
            return jsonify({'error': 'Task title is required'}), 400

        # Validate subject if provided
        subject_id = data.get('subject_id')
        if subject_id:
            subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()
            if not subject:
                return jsonify({'error': 'Subject not found'}), 404

        task = Task(
            title=data['title'].strip(),
            description=data.get('description', '').strip(),
            priority=data.get('priority', 1),
            estimated_duration=data.get('estimated_duration'),
            status=data.get('status', 'pending'),
            due_date=datetime.fromisoformat(data['due_date']) if data.get('due_date') else None,
            user_id=user_id,
            subject_id=subject_id
        )

        db.session.add(task)
        db.session.commit()

        return jsonify({
            'message': 'Task created successfully',
            'task': {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'priority': task.priority,
                'estimated_duration': task.estimated_duration,
                'status': task.status,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'subject': {
                    'id': task.subject.id,
                    'name': task.subject.name
                } if task.subject else None,
                'created_at': task.created_at.isoformat()
            }
        }), 201

    except ValueError as e:
        return jsonify({'error': 'Invalid date format'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to create task', 'details': str(e)}), 500

@tasks_bp.route('/<int:task_id>', methods=['PUT'])
@jwt_required()
def update_task(task_id):
    """Update an existing task"""
    try:
        user_id = get_jwt_identity()
        task = Task.query.filter_by(id=task_id, user_id=user_id).first()

        if not task:
            return jsonify({'error': 'Task not found'}), 404

        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        # Update fields
        if 'title' in data:
            task.title = data['title'].strip()
        if 'description' in data:
            task.description = data['description'].strip()
        if 'priority' in data:
            task.priority = data['priority']
        if 'estimated_duration' in data:
            task.estimated_duration = data['estimated_duration']
        if 'status' in data:
            task.status = data['status']
            if data['status'] == 'completed' and not task.completed_at:
                task.completed_at = datetime.utcnow()
        if 'due_date' in data:
            task.due_date = datetime.fromisoformat(data['due_date']) if data['due_date'] else None
        if 'subject_id' in data:
            subject_id = data['subject_id']
            if subject_id:
                subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()
                if not subject:
                    return jsonify({'error': 'Subject not found'}), 404
            task.subject_id = subject_id

        db.session.commit()

        return jsonify({
            'message': 'Task updated successfully',
            'task': {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'priority': task.priority,
                'estimated_duration': task.estimated_duration,
                'actual_duration': task.actual_duration,
                'status': task.status,
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'subject': {
                    'id': task.subject.id,
                    'name': task.subject.name
                } if task.subject else None,
                'updated_at': task.updated_at.isoformat()
            }
        }), 200

    except ValueError as e:
        return jsonify({'error': 'Invalid date format'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update task', 'details': str(e)}), 500

@tasks_bp.route('/<int:task_id>', methods=['DELETE'])
@jwt_required()
def delete_task(task_id):
    """Delete a task"""
    try:
        user_id = get_jwt_identity()
        task = Task.query.filter_by(id=task_id, user_id=user_id).first()

        if not task:
            return jsonify({'error': 'Task not found'}), 404

        db.session.delete(task)
        db.session.commit()

        return jsonify({'message': 'Task deleted successfully'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete task', 'details': str(e)}), 500
