from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


account_warehouses = db.Table('account_warehouses',
    db.Column('account_id', db.Integer, db.ForeignKey('accounts.id'), primary_key=True),
    db.Column('warehouse_id', db.Integer, db.ForeignKey('warehouses.id'), primary_key=True)
)

class Account(db.Model):
    __tablename__ = 'accounts'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(250), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    
    warehouses = db.relationship('Warehouse', secondary=account_warehouses, backref='staff')

class Warehouse(db.Model):
    __tablename__ = 'warehouses'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)

class Item(db.Model):
    __tablename__ = 'items'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    unit = db.Column(db.String(20))
    user_id = db.Column(db.Integer, db.ForeignKey('accounts.id'))

class Inventory(db.Model):
    __tablename__ = 'inventory'
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('items.id', on_delete='RESTRICT'))
    warehouse_id = db.Column(db.Integer, db.ForeignKey('warehouses.id', on_delete='RESTRICT'))
    stock = db.Column(db.Integer, default=0)
    batch_number = db.Column(db.String(50))
    expired_date = db.Column(db.Date)

    item_rel = db.relationship('Item', backref='inventories')
    warehouse_rel = db.relationship('Warehouse', backref='inventories')

class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    transaction_code = db.Column(db.String(50), unique=True)
    inventory_id = db.Column(db.Integer, db.ForeignKey('inventory.id', on_delete='RESTRICT'))
    user_id = db.Column(db.Integer, db.ForeignKey('accounts.id', on_delete='RESTRICT'))
    
    type = db.Column(db.String(10))
    quantity = db.Column(db.Integer)
    time_created = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)

    inventory_rel = db.relationship('Inventory', backref='transactions')
    user_rel = db.relationship('Account', backref='transactions')