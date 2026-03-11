from flask import Flask, render_template, request, redirect, session
import mysql.connector
from werkzeug.utils import secure_filename
import os

app = Flask(__name__)
app.secret_key = 'YOUR_SECRET_KEY'
app.config['UPLOAD_FOLDER'] = 'uploads'

db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root",  # set your mysql password
    database="bankdb"
)
cursor = db.cursor(dictionary=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'pdf', 'jpg', 'jpeg', 'png'}

def generate_account_number():
    branch_code = "101"
    cursor.execute("SELECT account_number FROM users ORDER BY user_id DESC LIMIT 1")
    last_acc = cursor.fetchone()
    if last_acc and last_acc['account_number']:
        serial = int(last_acc['account_number'][3:]) + 1
    else:
        serial = 1000001
    return branch_code + str(serial)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        account_type = request.form['account_type']
        balance = request.form['balance']
        phone = request.form['phone']
        email = request.form['email']
        dob = request.form['dob']
        if int(balance) < 500:
            return "Minimum initial deposit is ₹500."
        aadhaar_path = ''
        signature_path = ''
        photo_path = ''
        if 'aadhaar_photo' in request.files:
            aadhaar_file = request.files['aadhaar_photo']
            if aadhaar_file and allowed_file(aadhaar_file.filename):
                aadhaar_filename = secure_filename(aadhaar_file.filename)
                aadhaar_path = os.path.join(app.config['UPLOAD_FOLDER'], aadhaar_filename)
                aadhaar_file.save(aadhaar_path)
        if 'signature_photo' in request.files:
            signature_file = request.files['signature_photo']
            if signature_file and allowed_file(signature_file.filename):
                signature_filename = secure_filename(signature_file.filename)
                signature_path = os.path.join(app.config['UPLOAD_FOLDER'], signature_filename)
                signature_file.save(signature_path)
        if 'photo' in request.files:
            photo_file = request.files['photo']
            if photo_file and allowed_file(photo_file.filename):
                photo_filename = secure_filename(photo_file.filename)
                photo_path = os.path.join(app.config['UPLOAD_FOLDER'], photo_filename)
                photo_file.save(photo_path)
        account_number = generate_account_number()
        cursor.execute(
            "INSERT INTO users (username, password, account_type, balance, phone, email, dob, aadhaar_path, signature_path, photo_path, account_number) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (username, password, account_type, balance, phone, email, dob, aadhaar_path, signature_path, photo_path, account_number)
        )
        db.commit()
        return redirect('/')
    return render_template('register.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']
    cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
    user = cursor.fetchone()
    if user:
        session['user_id'] = user['user_id']
        session['username'] = user['username']
        return redirect('/dashboard')
    return "Invalid credentials"

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/')
    user_id = session['user_id']
    cursor.execute("SELECT * FROM users WHERE user_id=%s", (user_id,))
    user = cursor.fetchone()
    cursor.execute("SELECT * FROM transactions WHERE user_id=%s ORDER BY created_at DESC", (user_id,))
    transactions = cursor.fetchall()
    return render_template('dashboard.html', user=user, transactions=transactions)

@app.route('/send_money', methods=['GET', 'POST'])
def send_money():
    if 'user_id' not in session:
        return redirect('/login')
    user_id = session['user_id']
    cursor.execute("SELECT * FROM users WHERE user_id=%s", (user_id,))
    user = cursor.fetchone()
    error_msg = None
    if request.method == 'POST':
        to_account = request.form['to_account']
        amount = float(request.form['amount'])
        password_input = request.form['password']
        if user['password'] != password_input:
            error_msg = "Incorrect password!"
        else:
            cursor.execute("SELECT user_id, balance FROM users WHERE account_number=%s", (to_account,))
            receiver = cursor.fetchone()
            if not receiver:
                error_msg = "Receiver not found!"
            elif float(user['balance']) - amount < 500:
                error_msg = "You cannot go below minimum balance of ₹500!"
            elif amount > float(user['balance']):
                error_msg = "Insufficient balance"
            else:
                cursor.execute("UPDATE users SET balance=balance-%s WHERE user_id=%s", (amount, user_id))
                cursor.execute("INSERT INTO transactions (user_id, type, amount, details) VALUES (%s,'transfer',%s,%s)",
                               (user_id, amount, f"Sent to {to_account}"))
                receiver_id = receiver['user_id']
                cursor.execute("UPDATE users SET balance=balance+%s WHERE user_id=%s", (amount, receiver_id))
                cursor.execute("INSERT INTO transactions (user_id, type, amount, details) VALUES (%s,'deposit',%s,%s)",
                               (receiver_id, amount, f"Received from {user['account_number']}"))
                db.commit()
                return redirect('/dashboard')
    return render_template('send_money.html', user=user, error_msg=error_msg)




@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    if not os.path.isdir('uploads'):
        os.mkdir('uploads')
    app.run(debug=True)
