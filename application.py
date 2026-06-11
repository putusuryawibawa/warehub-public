from flask import request, redirect, url_for, render_template, flash, Flask, session
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Account, Warehouse, Item, Inventory, Transaction
from dotenv import load_dotenv
from datetime import datetime
from functools import wraps
import random
import os

load_dotenv()
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')

app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for('login'))
            
        user_account = Account.query.get(session['user_id'])
        
        if not user_account.warehouses:
            if request.path not in ['/warehouses/add', '/logout']:
                session.pop('_flashes', None) 
                flash("Anda wajib membuat gudang pertama terlebih dahulu!", "warning")
                return redirect(url_for('add_warehouse'))
            
        return f(*args, **kwargs)
    return decorated_function

@app.cli.command("init-db")
def init_db():
    db.drop_all()
    db.create_all()
    
    print("Database berhasil diinisialisasi secara bersih tanpa data dummy!")

@app.route('/inventory')
@login_required
def inventory():
    active_wh_id = session.get('active_warehouse_id')
    all_stok = Inventory.query.filter_by(warehouse_id=active_wh_id).all()
    return render_template('inventory.html', data_stok=all_stok)

@app.route('/inventory/add', methods=['GET', 'POST'])
@login_required
def add_inventory():
    if request.method == 'POST':
        item_id = request.form['item_id']
        warehouse_id = request.form['warehouse_id']
        quantity = int(request.form['quantity'])
        batch_number = request.form['batch_number']
        
        expired_date_raw = request.form.get('expired_date')
        expired_date = None
        
        if expired_date_raw:
            expired_date = datetime.strptime(expired_date_raw, '%Y-%m-%d').date()

        existing_stock = Inventory.query.filter_by(
            item_id=item_id, 
            warehouse_id=warehouse_id, 
            batch_number=batch_number,
            expired_date=expired_date
        ).first()

        target_inventory = None

        if existing_stock:
            existing_stock.stock += quantity
            target_inventory = existing_stock
        else:
            new_stock = Inventory(
                item_id=item_id,
                warehouse_id=warehouse_id,
                stock=quantity,
                batch_number=batch_number,
                expired_date=expired_date
            )
            db.session.add(new_stock)
            db.session.flush()
            target_inventory = new_stock

        tanggal_hari_ini = datetime.now().strftime("%Y%m%d")
        kode_trx = f"TRX-IN-{tanggal_hari_ini}-{random.randint(100, 999)}"

        nota_transaksi = Transaction(
            transaction_code=kode_trx,
            inventory_id=target_inventory.id,
            user_id=session.get('user_id'),
            type='IN',
            quantity=quantity,
            notes=f"Penambahan barang masuk. Batch: {batch_number}, Expired: {expired_date if expired_date else '-'}"
        )
        db.session.add(nota_transaksi)
        db.session.commit()
        
        return redirect(url_for('inventory'))

    current_user_id = session.get('user_id')
    all_items = Item.query.filter_by(user_id=current_user_id).all()
    
    active_wh_id = session.get('active_warehouse_id')
    active_warehouse = Warehouse.query.get(active_wh_id)
    
    return render_template('tambah_stok.html', items=all_items, warehouses=[active_warehouse])

@app.route('/inventory/reduce', methods=['GET', 'POST'])
@login_required
def reduce_inventory():
    user_account = Account.query.get(session['user_id'])
    
    if not user_account.warehouses:
        return redirect(url_for('add_warehouse'))

    if request.method == 'POST':
        inventory_id = request.form['inventory_id']
        quantity = int(request.form['quantity'])
        notes = request.form['notes']

        target_stock = Inventory.query.get(inventory_id)

        if not target_stock:
            flash("Data stok tidak ditemukan!", "danger")
            return redirect(url_for('reduce_inventory'))

        if target_stock.stock < quantity:
            flash(f"Stok tidak mencukupi! Sisa stok hanya {target_stock.stock}.", "danger")
            return redirect(url_for('reduce_inventory'))

        target_stock.stock -= quantity

        tanggal_hari_ini = datetime.now().strftime("%Y%m%d")
        kode_trx = f"TRX-OUT-{tanggal_hari_ini}-{random.randint(100, 999)}"

        nota_transaksi = Transaction(
            transaction_code=kode_trx,
            inventory_id=target_stock.id,
            user_id=session.get('user_id'),
            type='OUT',
            quantity=quantity,
            notes=notes
        )
        db.session.add(nota_transaksi)

        db.session.commit()
        
        return redirect(url_for('inventory'))

    active_wh_id = session.get('active_warehouse_id')
    
    if not active_wh_id and user_account.warehouses:
        active_wh_id = user_account.warehouses[0].id
        session['active_warehouse_id'] = active_wh_id
        session['active_warehouse_name'] = user_account.warehouses[0].name

    all_inventory = Inventory.query.filter_by(warehouse_id=active_wh_id).all()
    return render_template('kurang_stok.html', inventory_list=all_inventory)

@app.route('/history')
@login_required
def history():
    current_user_id = session.get('user_id')
    user_account = Account.query.get(current_user_id)
    allowed_warehouse_ids = [wh.id for wh in user_account.warehouses]
    
    all_transactions = Transaction.query\
        .join(Inventory)\
        .filter(Inventory.warehouse_id == session.get('active_warehouse_id'))\
        .order_by(Transaction.time_created.desc())\
        .all()
        
    return render_template('history.html', transactions=all_transactions)

@app.route('/items/add', methods=['GET', 'POST'])
@login_required
def add_item():
    if request.method == 'POST':
        name = request.form['name']
        category = request.form['category']
        unit = request.form['unit']

        new_item = Item(
            name=name,
            category=category,
            unit=unit,
            user_id=session.get('user_id')
        )

        db.session.add(new_item)
        db.session.commit()

        return redirect(url_for('add_inventory'))

    return render_template('tambah_barang.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = Account.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['user_name'] = user.full_name
            
            if user.warehouses:
                session['active_warehouse_id'] = user.warehouses[0].id
                session['active_warehouse_name'] = user.warehouses[0].name
                return redirect(url_for('dashboard'))
            else:
                session['active_warehouse_id'] = None
                session['active_warehouse_name'] = "Belum Ada Gudang"
                flash("Akun Anda belum terikat dengan gudang mana pun. Silakan buat gudang pertama Anda!", "warning")
                return redirect(url_for('add_warehouse'))
        else:
            flash("Username atau Password salah!", "danger")
            return redirect(url_for('login'))
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('splash.html')

@app.route('/dashboard')
@login_required
def dashboard():
    current_user_id = session.get('user_id')
    user_account = Account.query.get(current_user_id)
    allowed_warehouse_ids = [wh.id for wh in user_account.warehouses]
    
    total_stok_baris = Inventory.query.filter(Inventory.warehouse_id.in_(allowed_warehouse_ids)).count()
    
    return render_template('dashboard.html', total_stok=total_stok_baris)

@app.route('/switch-warehouse/<int:warehouse_id>')
@login_required
def switch_warehouse(warehouse_id):
    current_user_id = session.get('user_id')
    user_account = Account.query.get(current_user_id)
    
    allowed_warehouse_ids = [wh.id for wh in user_account.warehouses]
    
    if warehouse_id in allowed_warehouse_ids:
        session['active_warehouse_id'] = warehouse_id
        for wh in user_account.warehouses:
            if wh.id == warehouse_id:
                session['active_warehouse_name'] = wh.name
        flash(f"Berhasil pindah ke {session['active_warehouse_name']}", "success")
    else:
        flash("Anda tidak memiliki akses ke gudang tersebut!", "danger")
        
    return redirect(url_for('dashboard'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        full_name = request.form['full_name']
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']

        existing_user = Account.query.filter((Account.username == username) | (Account.email == email)).first()
        
        if existing_user:
            session.pop('_flashes', None)
            flash("Username atau Email sudah terdaftar! Silakan gunakan data lain.", "danger")
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)

        new_user = Account(
            full_name=full_name,
            username=username,
            email=email,
            password=hashed_password
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Registrasi berhasil! Silakan login dan daftarkan gudang pertama Anda.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/warehouses/add', methods=['GET', 'POST'])
@login_required
def add_warehouse():
    if request.method == 'POST':
        name = request.form['name']
        location = request.form['location']

        new_wh = Warehouse(name=name, location=location)
        db.session.add(new_wh)
        
        current_user = Account.query.get(session['user_id'])
        current_user.warehouses.append(new_wh)
        
        db.session.flush() 
        db.session.commit()

        session['active_warehouse_id'] = new_wh.id
        session['active_warehouse_name'] = new_wh.name

        flash(f"Gudang {name} berhasil dibuat dan otomatis dijadikan gudang aktif Anda!", "success")
        
        return redirect(url_for('dashboard'))

    return render_template('tambah_gudang.html')

@app.context_processor
def inject_user_warehouses():
    if 'user_id' in session:
        user_account = Account.query.get(session['user_id'])
        return dict(current_user_warehouses=user_account.warehouses if user_account else [])
    return dict(current_user_warehouses=[])

if __name__ == '__main__':
    app.run(host="127.0.0.1", port=5000, debug=True)