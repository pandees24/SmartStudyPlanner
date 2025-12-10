from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from models import Subject

subjects_bp = Blueprint('subjects', __name__)

@subjects_bp.route('', methods=['GET'])
@jwt_required()
def get_subjects():
    """Get all subjects for the current user"""
    try:
        user_id = get_jwt_identity()
        subjects = Subject.query.filter_by(user_id=user_id).order_by(Subject.name).all()

        return jsonify({
            'subjects': [{
                'id': subject.id,
                'name': subject.name,
                'description': subject.description,
                'difficulty_level': subject.difficulty_level,
                'created_at': subject.created_at.isoformat()
            } for subject in subjects]
        }), 200

    except Exception as e:
        return jsonify({'error': 'Failed to retrieve subjects', 'details': str(e)}), 500

@subjects_bp.route('', methods=['POST'])
@jwt_required()
def create_subject():
    """Create a new subject"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        if not data or 'name' not in data:
            return jsonify({'error': 'Subject name is required'}), 400

        name = data['name'].strip()

        # Check if subject already exists for this user
        existing = Subject.query.filter_by(name=name, user_id=user_id).first()
        if existing:
            return jsonify({'error': 'Subject with this name already exists'}), 409

        subject = Subject(
            name=name,
            description=data.get('description', '').strip(),
            difficulty_level=data.get('difficulty_level', 1.0),
            user_id=user_id
        )

        db.session.add(subject)
        db.session.commit()

        return jsonify({
            'message': 'Subject created successfully',
            'subject': {
                'id': subject.id,
                'name': subject.name,
                'description': subject.description,
                'difficulty_level': subject.difficulty_level,
                'created_at': subject.created_at.isoformat()
            }
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to create subject', 'details': str(e)}), 500

@subjects_bp.route('/<int:subject_id>', methods=['PUT'])
@jwt_required()
def update_subject(subject_id):
    """Update an existing subject"""
    try:
        user_id = get_jwt_identity()
        subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()

        if not subject:
            return jsonify({'error': 'Subject not found'}), 404

        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        # Check name uniqueness if being changed
        if 'name' in data:
            name = data['name'].strip()
            existing = Subject.query.filter_by(name=name, user_id=user_id).first()
            if existing and existing.id != subject_id:
                return jsonify({'error': 'Subject with this name already exists'}), 409
            subject.name = name

        if 'description' in data:
            subject.description = data['description'].strip()
        if 'difficulty_level' in data:
            subject.difficulty_level = data['difficulty_level']

        db.session.commit()

        return jsonify({
            'message': 'Subject updated successfully',
            'subject': {
                'id': subject.id,
                'name': subject.name,
                'description': subject.description,
                'difficulty_level': subject.difficulty_level,
                'created_at': subject.created_at.isoformat()
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update subject', 'details': str(e)}), 500

@subjects_bp.route('/<int:subject_id>', methods=['DELETE'])
@jwt_required()
def delete_subject(subject_id):
    """Delete a subject"""
    try:
        user_id = get_jwt_identity()
        subject = Subject.query.filter_by(id=subject_id, user_id=user_id).first()

        if not subject:
            return jsonify({'error': 'Subject not found'}), 404

        # Check if subject has associated tasks
        if subject.tasks:
            return jsonify({'error': 'Cannot delete subject with associated tasks'}), 409

        db.session.delete(subject)
        db.session.commit()

        return jsonify({'message': 'Subject deleted successfully'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete subject', 'details': str(e)}), 500
