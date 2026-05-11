import datetime
from flask import Flask, render_template, request, flash, redirect, url_for
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
import os
from werkzeug.utils import secure_filename
from waitress import serve

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///fansoasis.db'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# User Model for Authentication
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Model for Staff/Leader
class Staff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(100), nullable=False) # 'Leader' or 'Teacher'
    image_file = db.Column(db.String(100), default='default.jpg')

# Model for Admission Applications
class Admission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    parent_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    child_age = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='Pending') # Pending, Approved, Paid
    date_applied = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# Blog Post Model
class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_file = db.Column(db.String(100)) 
    post_type = db.Column(db.String(20), nullable=False, default='News')
    date_posted = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# Ensure upload folder exists 
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# ----- Auth Routes -----
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin'))
    
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        if user and bcrypt.check_password_hash(user.password, request.form.get('password')):
            login_user(user)
            return redirect(url_for('admin'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('home'))

# ----- Admin Routes -----
@app.route('/admin', methods=['GET', 'POST'])
@login_required
def admin():
    if request.method == 'POST':
        form_type = request.form.get('form_type')
        
        if form_type == 'blog_post':
            title = request.form.get('title')
            content = request.form.get('content')
            post_type = request.form.get('post_type')
            file = request.files.get('file')
            
            filename = None
            if file:
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            new_post = Post(title=title, content=content, post_type=post_type, image_file=filename)
            db.session.add(new_post)
            db.session.commit()
            flash(f'New {post_type} published successfully!', 'success')

        elif form_type == 'staff_member':
            name = request.form.get('name')
            role = request.form.get('role')
            file = request.files.get('image')
            
            if file:
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                new_staff = Staff(name=name, role=role, image_file=filename)
                db.session.add(new_staff)
                db.session.commit()
                flash(f'Team member {name} added!', 'success')

        return redirect(url_for('admin'))

    posts = Post.query.order_by(Post.date_posted.desc()).all()
    staff = Staff.query.all()
    admissions = Admission.query.order_by(Admission.date_applied.desc()).all()
    return render_template('admin.html', posts=posts, staff=staff, admissions=admissions)

@app.route('/update_admission/<int:id>/<string:status>')
@login_required
def update_admission(id, status):
    application = Admission.query.get_or_404(id)
    if status == 'Rejected':
        db.session.delete(application)
        flash('Application removed from system.', 'info')
    else:
        application.status = status
        flash(f'Application for {application.parent_name} marked as {status}!', 'success')
    db.session.commit()
    return redirect(url_for('admin'))

@app.route('/delete_staff/<int:staff_id>', methods=['POST'])
@login_required
def delete_staff(staff_id):
    staff = Staff.query.get_or_404(staff_id)
    db.session.delete(staff)
    db.session.commit()
    flash(f'Successfully deleted {staff.name}!', 'success')
    return redirect(url_for('admin'))

# ----- Main Routes -----
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/about')
def about():
    leaders = Staff.query.filter_by(role='Leader').all()
    teachers = Staff.query.filter_by(role='Teacher').all()
    return render_template('about.html', leaders=leaders, teachers=teachers)

@app.route('/programs')
def programs():
    age_groups = [
        {"name": "Infants", "age": "6-18 months", "focus": "Sensory exploration"},
        {"name": "Toddlers", "age": "18 months-2.5 years", "focus": "Language & Independence"}
    ]
    return render_template('programs.html', groups=age_groups)

@app.route('/community')
def community():
    return render_template('community.html')

@app.route('/submit_admission', methods=['POST'])
def submit_admission():
    new_admission = Admission(
        parent_name=request.form.get('parent_name'),
        email=request.form.get('email'),
        phone=request.form.get('phone'),
        child_age=request.form.get('age')
    )
    db.session.add(new_admission)
    db.session.commit()
    flash('Application Verified and Submitted!', 'success')
    return redirect(url_for('community'))

@app.route('/blog')
def blog():
    posts = Post.query.order_by(Post.date_posted.desc()).all()
    return render_template('blog.html', posts=posts)

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        flash('Thank you for your inquiry! We will contact you soon.', 'success')
        return redirect(url_for('contact'))
    return render_template('contact.html')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            hashed_password = bcrypt.generate_password_hash('admin123').decode('utf-8')
            admin_user = User(username='admin', password=hashed_password)
            db.session.add(admin_user)
            db.session.commit()
            print("Default admin user created: admin / admin123")
            
    print("------------------------------------------")
    print("🚀 FANS OASIS PRODUCTION SERVER STARTING")
    print("🌍 Access the site at: http://127.0.0.1:5001")
    print("------------------------------------------")
    serve(app, host='127.0.0.1', port=5001, threads=4)
