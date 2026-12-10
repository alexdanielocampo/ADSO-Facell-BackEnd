from flask import Blueprint, jsonify, request, g
from src.models.invoices import Invoices
from src.models.invoice_details import InvoiceDetails
from src.models.customers import Customers
from src.models.products import Products
from src.models.users import Role
from src.utils.auth import token_required, role_required

invoices_bp = Blueprint('invoices_v1', __name__, url_prefix='/api/v1')

TAX_RATE = 0.19  # IVA del 19%. Si el profe pide otro valor, se cambia solo aquí.


# Convierte una factura (y opcionalmente sus detalles) en diccionario para el JSON
def invoice_to_dict(invoice, details=None):
    data = {
        'id': invoice.id,
        'customer_id': invoice.customer_id,
        'user_id': invoice.user_id,
        'date': invoice.date.isoformat(),
        'subtotal': invoice.subtotal,
        'tax': invoice.tax,
        'total': invoice.total,
        'active': invoice.active
    }
    if details is not None:
        data['items'] = [{
            'product_id': d.product_id,
            'quantity': d.quantity,
            'unit_price': d.unit_price,
            'subtotal': d.subtotal
        } for d in details]
    return data


# ---------- LISTAR (GET /api/v1/invoices) ----------
@invoices_bp.route('/invoices', methods=['GET'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def get_invoices():
    page = request.args.get('page', default=1, type=int)
    per_page = request.args.get('per_page', default=3, type=int)
    invoices, total_invoices = Invoices.get_paginated(page=page, per_page=per_page)
    total_pages = (total_invoices + per_page - 1) // per_page
    return jsonify({
        'data': [invoice_to_dict(invoice) for invoice in invoices],
        'meta': {
            'page': page,
            'per_page': per_page,
            'total_pages': total_pages,
            'total_invoices': total_invoices,
            'has_next': page < total_pages,
            'has_prev': page > 1
        }
    }), 200


# ---------- VER UNA (GET /api/v1/invoices/<id>) ----------
@invoices_bp.route('/invoices/<int:invoice_id>', methods=['GET'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def get_invoice_by_id(invoice_id):
    invoice = Invoices.get_by_id(invoice_id)
    if not invoice:
        return jsonify({'success': False, 'message': 'Invoice not found'}), 404
    details = InvoiceDetails.get_by_invoice(invoice.id)
    return jsonify(invoice_to_dict(invoice, details)), 200


# ---------- CREAR (POST /api/v1/invoices) ----------
# Body: {"customer_id": 1, "items": [{"product_id": 1, "quantity": 2}, ...]}
@invoices_bp.route('/invoices', methods=['POST'])
@token_required
@role_required(Role.ADMIN, Role.SELLER)
def post_invoices():
    data = request.get_json(silent=True) or {}
    customer_id = data.get('customer_id')
    items = data.get('items')

    errors = {}

    # 1. Validar el cliente
    if not customer_id:
        errors['customer_id'] = 'customer_id is required'
    else:
        customer = Customers.get_by_id(customer_id)
        if not customer:
            errors['customer_id'] = 'customer not found'
        elif customer.active != 1:
            errors['customer_id'] = 'customer is inactive'

    # 2. Validar que items sea una lista con al menos un producto
    if not isinstance(items, list) or len(items) == 0:
        errors['items'] = 'items must be a non-empty list'
        items = []

    # 3. Juntar cantidades por producto (si el mismo producto viene 2 veces, se suman)
    requested = {}  # {product_id: cantidad total}
    item_errors = []
    for item in items:
        product_id = item.get('product_id') if isinstance(item, dict) else None
        quantity = item.get('quantity') if isinstance(item, dict) else None
        try:
            quantity = float(quantity)
        except (TypeError, ValueError):
            quantity = 0
        if not product_id or quantity <= 0:
            item_errors.append('each item needs product_id and a quantity greater than 0')
            continue
        requested[product_id] = requested.get(product_id, 0) + quantity

    # 4. Validar cada producto: que exista, esté activo y alcance el stock
    products_to_sell = []  # lista de (producto, cantidad)
    for product_id, quantity in requested.items():
        product = Products.get_by_id(product_id)
        if not product:
            item_errors.append(f'product {product_id} not found')
        elif product.active != 1:
            item_errors.append(f'product {product_id} is inactive')
        elif product.stock < quantity:
            item_errors.append(f'product {product_id} has not enough stock (available: {product.stock})')
        else:
            products_to_sell.append((product, quantity))
    if item_errors:
        errors['items'] = item_errors

    # 5. Si algo falló, respondemos 400 y NO se guarda nada
    if errors:
        return jsonify({'success': False,
                        'message': 'Errors in data validation',
                        'validation-errors': errors}), 400

    # 6. Todo está bien: creamos la factura. El vendedor es el usuario del token.
    new_invoice = Invoices(customer_id=customer_id, user_id=g.current_user.id)
    new_invoice.save_with_details(products_to_sell, tax_rate=TAX_RATE)

    details = InvoiceDetails.get_by_invoice(new_invoice.id)
    return jsonify(invoice_to_dict(new_invoice, details)), 201
