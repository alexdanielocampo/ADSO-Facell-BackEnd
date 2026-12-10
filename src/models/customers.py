from sqlalchemy import Column, Integer, String, func
from src.models import Base, session

class Customers(Base):
    __tablename__ = 'customers'

    id = Column(Integer, primary_key=True)
    document = Column(String(30), unique=True, nullable=False)  # cédula o NIT
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=True)
    phone = Column(String(30), nullable=True)
    address = Column(String(255), nullable=True)
    active = Column(Integer, default=1)  # 1 activo, 0 inactivo

    def __init__(self, document, name, email=None, phone=None, address=None):
        self.document = document
        self.name = name
        self.email = email
        self.phone = phone
        self.address = address

    def __repr__(self):
        return f"<Customer(id={self.id}, document='{self.document}', name='{self.name}', active={self.active})>"

    def get_paginated(page, per_page):
        total_customers = session.query(func.count(Customers.id)).scalar()
        customers = session.query(Customers).offset((page - 1) * per_page).limit(per_page).all()
        return customers, total_customers

    def get_by_id(customer_id):
        customer = session.query(Customers).filter_by(id=customer_id).first()
        return customer

    def get_by_document(document):
        customer = session.query(Customers).filter_by(document=document).first()
        return customer

    def save(self):
        session.add(self)
        session.commit()

    def update(self):
        session.commit()