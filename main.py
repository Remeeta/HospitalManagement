from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import UserMixin, login_user, logout_user, login_required, current_user, LoginManager
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
from bson.objectid import ObjectId

# Flask app setup
app = Flask(__name__)
app.secret_key = 'mehere'

# MongoDB connection (adjust the URI if needed)
client = MongoClient("mongodb://localhost:27017/")
db = client["hospital"]

# Flask-Login setup
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# User class for Flask-Login (wraps a MongoDB document)
class User(UserMixin):
    def __init__(self, user_data):
        self.id = str(user_data["_id"])
        self.username = user_data["username"]
        self.role = user_data["role"]
        self.email = user_data["email"]

# User loader function
@login_manager.user_loader
def load_user(user_id):
    user_data = db.users.find_one({"_id": ObjectId(user_id)})
    return User(user_data) if user_data else None

# Routes

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/signup', methods=['POST', 'GET'])
def signup():
    if request.method == "POST":
        data = {
            "username": request.form.get("username"),
            "role": request.form.get("role"),
            "email": request.form.get("email"),
            "password": generate_password_hash(request.form.get("password"))
        }
        # Check if email already exists
        if db.users.find_one({"email": data['email']}):
            flash("Email Already Exists!", "warning")
            return render_template('signup.html')
        db.users.insert_one(data)
        flash("Signup Successful! Please Login", "success")
        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['POST', 'GET'])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user_data = db.users.find_one({"email": email})
        if user_data and check_password_hash(user_data["password"], password):
            login_user(User(user_data))
            flash("Login Successful!", "info")
            return redirect(url_for('index'))
        flash("Invalid Credentials!", "danger")
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logout successful", "primary")
    return redirect(url_for('login'))

@app.route('/doctors', methods=['POST', 'GET'])
@login_required
def doctors():
    # Only users with role 'Doctor' should access this route.
    if current_user.role != 'Doctor':
        flash("Access restricted to doctors only", "danger")
        return redirect(url_for('index'))
    
    if request.method == "POST":
        email = request.form.get("email")
        doctorsname = request.form.get("doctorsname")
        dept = request.form.get("dept")
        
        if email and doctorsname and dept:
            new_doc = {
                "email": email,
                "doctorsname": doctorsname,
                "dept": dept
            }
            db.doctors.insert_one(new_doc)
            flash("Doctor information stored successfully!", "info")
        else:
            flash("All fields are required!", "warning")
    
    return render_template('doctors.html')

@app.route('/patients', methods=['POST', 'GET'])
@login_required
def patients():
    # Fetch distinct departments from doctors collection
    departments = db.doctors.distinct("dept")
    
    if request.method == "POST":
        data = {
            "email": request.form.get("email"),
            "name": request.form.get("name"),
            "gender": request.form.get("gender"),
            "slot": request.form.get("slot"),
            "disease": request.form.get("disease"),
            "time": request.form.get("time"),   # Expected format: HH:MM:SS
            "date": request.form.get("date"),   # Expected format: YYYY-MM-DD
            "dept": request.form.get("dept"),
            "number": request.form.get("number")
        }
        
        if not data["dept"]:
            flash("Please select a department!", "warning")
            return render_template('patients.html', departments=departments)
        
        if len(data['number']) != 10:
            flash("Please provide a valid 10-digit number", "warning")
            return render_template('patients.html', departments=departments)
        
        db.patients.insert_one(data)
        flash("Booking Confirmed", "info")
        return redirect(url_for('bookings'))
    
    return render_template('patients.html', departments=departments)

@app.route('/bookings')
@login_required
def bookings():
    if current_user.role == "Doctor":
        appointments = list(db.patients.find())
    else:
        appointments = list(db.patients.find({"email": current_user.email}))
    
    # Convert ObjectId to string for each appointment
    for appt in appointments:
        appt["_id"] = str(appt["_id"])
    
    return render_template('bookings.html', query=appointments)

@app.route('/edit/<pid>', methods=['POST', 'GET'])
@login_required
def edit(pid):
    appointment = db.patients.find_one({"_id": ObjectId(pid)})
    if not appointment:
        flash("Appointment not found", "danger")
        return redirect(url_for('bookings'))
    
    if request.method == "POST":
        updated_data = {
            "email": request.form.get("email"),
            "name": request.form.get("name"),
            "gender": request.form.get("gender"),
            "slot": request.form.get("slot"),
            "disease": request.form.get("disease"),
            "time": request.form.get("time"),
            "date": request.form.get("date"),
            "dept": request.form.get("dept"),
            "number": request.form.get("number")
        }
        db.patients.update_one({"_id": ObjectId(pid)}, {"$set": updated_data})
        flash("Slot Updated Successfully!", "success")
        return redirect(url_for('bookings'))
    
    return render_template('edit.html', appointment=appointment)

@app.route('/delete/<pid>', methods=['POST', 'GET'])
@login_required
def delete(pid):
    db.patients.delete_one({"_id": ObjectId(pid)})
    flash("Slot Deleted Successfully!", "danger")
    return redirect(url_for('bookings'))

@app.route('/search', methods=['POST', 'GET'])
@login_required
def search():
    if request.method == "POST":
        query = request.form.get("search")
        # Search by doctor's name or department
        doctor = db.doctors.find_one({"$or": [{"doctorsname": query}, {"dept": query}]})
        if doctor:
            flash("Doctor is available!", "info")
        else:
            flash("Doctor is not available!", "danger")
    return render_template('bookings.html')

if __name__ == "__main__":
    app.run(debug=True)
