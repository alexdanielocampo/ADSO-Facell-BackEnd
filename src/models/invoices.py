from datetime import datetime

from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, func
from src.models import Base, session
from src.models.invoice_details import InvoiceDetails


class Invoices(Base):
    __tablename__ = 'invoices'

    id = Column(Integer, primary_key=True)  # el id funciona como número de factura
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)  # el vendedor que hizo la factura
    date = Column(DateTime, default=datetime.now, nullable=False)
    subtotal = Column(Float, default=0)  # suma de los subtotales del detalle
    tax = Column(Float, default=0)  # valor del impuesto (IVA)
    total = Column(Float, default=0)  # subtotal + tax
    active = Column(Integer, default=1)  # 1 for active, 0 for canceled (anulada)

    def __init__(self, customer_id, user_id):
        self.customer_id = customer_id
        self.user_id = user_id
        self.subtotal = 0
        self.tax = 0
        self.total = 0

    def __repr__(self):
        return f"<Invoice(id={self.id}, customer_id={self.customer_id}, user_id={self.user_id}, total={self.total}, active={self.active})>"

    def calculate_totals(self, details, tax_rate=0):
        # details: lista de InvoiceDetails; tax_rate: porcentaje de IVA (ej. 0.19 para 19%)
        self.subtotal = round(sum(detail.subtotal for detail in details), 2)
        self.tax = round(self.subtotal * tax_rate, 2)
        self.total = round(self.subtotal + self.tax, 2)

    def get_paginated(page, per_page):
        total_invoices = session.query(func.count(Invoices.id)).scalar()
        invoices = session.query(Invoices).offset((page - 1) * per_page).limit(per_page).all()
        return invoices, total_invoices

    def get_by_id(invoice_id):
        invoice = session.query(Invoices).filter_by(id=invoice_id).first()
        return invoice

    def get_by_customer(customer_id):
        invoices = session.query(Invoices).filter_by(customer_id=customer_id).all()
        return invoices

    def save(self):
        session.add(self)
        session.commit()

    def save_with_details(self, items, tax_rate=0):
        # items: lista de tuplas (producto, cantidad)
        # Guarda la factura, sus detalles y descuenta el stock en UNA sola transacción:
        # o se guarda todo, o no se guarda nada.
        try:
            session.add(self)
            session.flush()  # genera self.id sin cerrar la transacción
            details = []
            for product, quantity in items:
                detail = InvoiceDetails(self.id, product.id, quantity, product.price)
                session.add(detail)
                details.append(detail)
                product.stock = product.stock - quantity  # descontamos el stock
            self.calculate_totals(details, tax_rate)
            session.commit()  # aquí se guarda todo junto
        except Exception:
            session.rollback()  # si algo falla, se deshace todo
            raise

    def update(self):
        session.commit()
