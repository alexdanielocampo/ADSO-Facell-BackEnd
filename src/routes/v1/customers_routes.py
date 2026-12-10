from flask import Blueprint, jsonify, request
from src.models.customers import Customers
from src.models.users import Role
from src.utils.auth import token_required, role_required

customers_bp = Blueprint('customers_v1', __name__, url_prefix='/api/v1')

def customer_to_dict(customer):
    return {
        'id': customer.id,
        'document': customer.document,
        'name': customer.name,
        'email': customer.email,
        'phone': customer.phone,
        'address': customer.address,
        'active': customer.active
    }

@customers_bp.route('/customers', methods=['POST'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def post_customers():
    data = request.get_json()
    document = data.get('document')
    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone')
    address = data.get('address')

    errors = {}
    if not document:
        errors['document'] = 'document is required'
    elif Customers.get_by_document(document):
        errors['document'] = 'document must be unique'
    if not name:
        errors['name'] = 'name is required'
    if errors:
        return jsonify({'success': False,
                        'message': 'Errors in data validation',
                        'validation-errors': errors}), 400

    new_customer = Customers(document=document, name=name, email=email, phone=phone, address=address)
    new_customer.save()
    return jsonify(customer_to_dict(new_customer)), 201

@customers_bp.route('/customers', methods=['GET'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def get_customers():
    page = request.args.get('page', default=1, type=int)
    per_page = request.args.get('per_page', default=3, type=int)
    customers, total_customers = Customers.get_paginated(page=page, per_page=per_page)
    total_pages = (total_customers + per_page - 1) // per_page
    return jsonify({
        'data': [customer_to_dict(customer) for customer in customers],
        'meta': {
            'page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'total_customers': total_customers,
            'has_next': page < total_pages,
            'has_prev': page > 1
        }
    }), 200

@customers_bp.route('/customers/<int:customer_id>', methods=['GET'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def get_customer_by_id(customer_id):
    customer = Customers.get_by_id(customer_id)
    if not customer:
        return jsonify({'success': False, 'message': 'Customer not found'}), 404
    return jsonify(customer_to_dict(customer)), 200

@customers_bp.route('/customers/<int:customer_id>', methods=['PUT'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def put_customers(customer_id):
    customer = Customers.get_by_id(customer_id)
    if not customer:
        return jsonify({'success': False, 'message': 'Customer not found'}), 404

    data = request.get_json()
    document = data.get('document')
    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone')
    address = data.get('address')

    errors = {}
    if document is not None and document != customer.document:
        if Customers.get_by_document(document):
            errors['document'] = 'document must be unique'
    if errors:
        return jsonify({'success': False,
                        'message': 'Errors in data validation',
                        'validation-errors': errors}), 400

    if document is not None:
        customer.document = document
    if name is not None:
        customer.name = name
    if email is not None:
        customer.email = email
    if phone is not None:
        customer.phone = phone
    if address is not None:
        customer.address = address

    customer.update()
    return jsonify(customer_to_dict(customer)), 200

