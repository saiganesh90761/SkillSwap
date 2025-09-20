from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import uuid

app = Flask(__name__)

# MySQL Configuration
MYSQL_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'saiganesh',
    'database': 'skillswap'
}

# Configure Flask with MySQL using PyMySQL
app.config['SQLALCHEMY_DATABASE_URI'] = f"mysql+pymysql://{MYSQL_CONFIG['user']}:{MYSQL_CONFIG['password']}@{MYSQL_CONFIG['host']}/{MYSQL_CONFIG['database']}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'

# File upload configuration
app.config['UPLOAD_FOLDER'] = 'static/uploads/book_covers'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

# Initialize SQLAlchemy
db = SQLAlchemy(app)

# Helper functions for file upload
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    """Save uploaded file and return the relative path"""
    if file and allowed_file(file.filename):
        # Generate unique filename
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        
        # Ensure upload directory exists
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        
        # Save file
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(file_path)
        
        # Return relative path for database storage
        return f"uploads/book_covers/{unique_filename}"
    return None

# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    
    # Relationships
    books = db.relationship('Book', backref='owner', lazy=True)
    skills = db.relationship('Skill', backref='user', lazy=True)
    sent_messages = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy=True)
    received_messages = db.relationship('Message', foreign_keys='Message.receiver_id', backref='receiver', lazy=True)

    def __repr__(self):
        return f'<User {self.name}>'

# Book Model
class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(200), nullable=False)
    release_year = db.Column(db.Integer, nullable=True)
    description = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(500), nullable=True)
    listing_type = db.Column(db.String(20), nullable=False)  # 'sell' or 'exchange'
    price = db.Column(db.Float, nullable=True)  # Only for sell listings
    exchange_details = db.Column(db.Text, nullable=True)  # Only for exchange listings
    is_available = db.Column(db.Boolean, default=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Book {self.title}>'

# Skill Model (Personal Skills Only)
class Skill(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    skill_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    proficiency_level = db.Column(db.String(50), nullable=True)  # Beginner, Intermediate, Advanced

    def __repr__(self):
        return f'<Skill {self.skill_name}>'

# Session Model (Separate from Skills)
class Session(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    skill_name = db.Column(db.String(100), nullable=False)  # What skill is being taught
    host_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Session details
    session_date = db.Column(db.Date, nullable=False)
    session_time = db.Column(db.Time, nullable=False)
    session_type = db.Column(db.String(20), nullable=False)  # 'online' or 'offline'
    online_link = db.Column(db.String(500), nullable=True)
    venue_details = db.Column(db.Text, nullable=True)
    max_participants = db.Column(db.Integer, nullable=True)
    current_participants = db.Column(db.Integer, default=0)
    
    # Relationships
    host = db.relationship('User', backref='hosted_sessions')
    registrations = db.relationship('SessionRegistration', backref='session_registration', lazy=True)

    def __repr__(self):
        return f'<Session {self.title}>'

# Message Model
class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())

    def __repr__(self):
        return f'<Message {self.id}>'

# Session Registration Model
class SessionRegistration(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey('session.id'), nullable=False)
    registration_date = db.Column(db.DateTime, nullable=False, default=db.func.current_timestamp())
    
    # Relationships
    user = db.relationship('User', backref='session_registrations')
    
    # Unique constraint to prevent duplicate registrations
    __table_args__ = (db.UniqueConstraint('user_id', 'session_id', name='unique_user_session_registration'),)

    def __repr__(self):
        return f'<SessionRegistration {self.id}>'

# Helper function to check if user is logged in
def is_logged_in():
    return 'user_id' in session

# Routes
@app.route('/')
def home():
    # Check if user is logged in
    if is_logged_in():
        # Redirect logged-in users to dashboard
        return redirect(url_for('dashboard'))
    else:
        # Show home page for non-logged-in users
        return render_template('home.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validation
        if not name:
            flash('Name is required!', 'error')
            return render_template('signup.html')
            
        if not email:
            flash('Email is required!', 'error')
            return render_template('signup.html')
            
        if not password:
            flash('Password is required!', 'error')
            return render_template('signup.html')
        
        if password != confirm_password:
            flash('Passwords do not match!', 'error')
            return render_template('signup.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long!', 'error')
            return render_template('signup.html')
        
        # Check if email already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already registered!', 'error')
            return render_template('signup.html')
        
        # Create new user with hashed password
        hashed_password = generate_password_hash(password)
        new_user = User(name=name, email=email, password=hashed_password)
        
        try:
            db.session.add(new_user)
            db.session.commit()
            
            # Automatically log in the user after successful signup
            session['user_id'] = new_user.id
            session['user_name'] = new_user.name
            session['user_email'] = new_user.email
            
            flash(f'Account created successfully! Welcome, {new_user.name}!', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.session.rollback()
            print(f"Signup error: {e}")  # Debug logging
            flash(f'An error occurred: {str(e)}', 'error')
            return render_template('signup.html')
    
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        # Find user by email
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password, password):
            # Login successful
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_email'] = user.email
            flash(f'Welcome back, {user.name}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials!', 'error')
            return render_template('login.html')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if not is_logged_in():
        flash('Please login to access the dashboard.', 'error')
        return redirect(url_for('login'))
    
    user_name = session.get('user_name', 'User')
    user_id = session.get('user_id')
    
    # Get user's books
    user_books = Book.query.filter_by(owner_id=user_id).all()
    
    return render_template('dashboard.html', user_name=user_name, user_books=user_books)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('home'))

# Book routes
@app.route('/add_book', methods=['GET', 'POST'])
def add_book():
    if not is_logged_in():
        flash('Please login to add a book.', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        title = request.form['title']
        author = request.form['author']
        release_year = request.form.get('release_year')
        description = request.form['description']
        # Handle file upload
        book_image = request.files.get('book_image')
        image_path = None
        if book_image and book_image.filename:
            image_path = save_uploaded_file(book_image)
            if not image_path:
                flash('Invalid file type. Please upload a valid image file (PNG, JPG, JPEG, GIF, WebP).', 'error')
                return render_template('add_book.html')
        listing_type = request.form['listing_type']
        price = request.form.get('price')
        exchange_details = request.form.get('exchange_details')
        
        if not title.strip() or not author.strip():
            flash('Book title and author are required!', 'error')
            return render_template('add_book.html')
        
        # Validate listing type specific fields
        if listing_type == 'sell' and not price:
            flash('Price is required for selling books!', 'error')
            return render_template('add_book.html')
        
        if listing_type == 'exchange' and not exchange_details.strip():
            flash('Exchange details are required for book exchanges!', 'error')
            return render_template('add_book.html')
        
        # Convert release year to int if provided
        release_year_int = None
        if release_year:
            try:
                release_year_int = int(release_year)
            except ValueError:
                flash('Release year must be a valid number!', 'error')
                return render_template('add_book.html')
        
        # Convert price to float if provided
        price_float = None
        if price:
            try:
                price_float = float(price)
            except ValueError:
                flash('Price must be a valid number!', 'error')
                return render_template('add_book.html')
        
        # Create new book
        new_book = Book(
            title=title,
            author=author,
            release_year=release_year_int,
            description=description,
            image_path=image_path,
            listing_type=listing_type,
            price=price_float,
            exchange_details=exchange_details,
            owner_id=session['user_id']
        )
        
        try:
            db.session.add(new_book)
            db.session.commit()
            flash('Book listing added successfully!', 'success')
            return redirect(url_for('my_book_listings'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred. Please try again.', 'error')
            return render_template('add_book.html')
    
    return render_template('add_book.html')

@app.route('/books')
def books():
    # Get filter parameters
    listing_type = request.args.get('type', 'all')  # all, sell, exchange
    search_query = request.args.get('search', '')
    
    # Build query
    query = Book.query.join(User).filter(Book.is_available == True)
    
    # Apply filters
    if listing_type != 'all':
        query = query.filter(Book.listing_type == listing_type)
    
    if search_query:
        query = query.filter(
            (Book.title.contains(search_query)) |
            (Book.author.contains(search_query))
        )
    
    all_books = query.order_by(Book.created_at.desc()).all()
    return render_template('books.html', books=all_books, current_filter=listing_type, search_query=search_query)

@app.route('/book_details/<int:book_id>')
def book_details(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template('book_details.html', book=book)

@app.route('/my_book_listings')
def my_book_listings():
    if not is_logged_in():
        flash('Please login to view your book listings.', 'error')
        return redirect(url_for('login'))
    
    user_books = Book.query.filter_by(owner_id=session['user_id']).order_by(Book.created_at.desc()).all()
    return render_template('my_book_listings.html', books=user_books)

@app.route('/delete_book/<int:book_id>')
def delete_book(book_id):
    if not is_logged_in():
        flash('Please login to delete books.', 'error')
        return redirect(url_for('login'))
    
    book = Book.query.get_or_404(book_id)
    
    # Check if user owns this book
    if book.owner_id != session['user_id']:
        flash('You can only delete your own books.', 'error')
        return redirect(url_for('my_book_listings'))
    
    try:
        db.session.delete(book)
        db.session.commit()
        flash('Book listing deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the book.', 'error')
    
    return redirect(url_for('my_book_listings'))

# Session routes
@app.route('/create_session', methods=['GET', 'POST'])
def create_session():
    if not is_logged_in():
        flash('Please login to create a session.', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        skill_name = request.form.get('skill_name', '').strip()
        session_date = request.form.get('session_date')
        session_time = request.form.get('session_time')
        session_type = request.form.get('session_type')
        online_link = request.form.get('online_link', '').strip()
        venue_details = request.form.get('venue_details', '').strip()
        max_participants = request.form.get('max_participants')
        
        # Validation
        if not title:
            flash('Session title is required!', 'error')
            return render_template('create_session.html')
        
        if not skill_name:
            flash('Skill name is required!', 'error')
            return render_template('create_session.html')
        
        if not session_date:
            flash('Session date is required!', 'error')
            return render_template('create_session.html')
        
        if not session_time:
            flash('Session time is required!', 'error')
            return render_template('create_session.html')
        
        if not session_type:
            flash('Session type is required!', 'error')
            return render_template('create_session.html')
        
        if session_type == 'online' and not online_link:
            flash('Online link is required for online sessions!', 'error')
            return render_template('create_session.html')
        
        if session_type == 'offline' and not venue_details:
            flash('Venue details are required for offline sessions!', 'error')
            return render_template('create_session.html')
        
        # Convert max_participants to integer
        max_participants_int = None
        if max_participants:
            try:
                max_participants_int = int(max_participants)
            except ValueError:
                flash('Maximum participants must be a valid number!', 'error')
                return render_template('create_session.html')
        
        # Create new session
        new_session = Session(
            title=title,
            description=description,
            skill_name=skill_name,
            host_id=session['user_id'],
            session_date=session_date,
            session_time=session_time,
            session_type=session_type,
            online_link=online_link if online_link else None,
            venue_details=venue_details if venue_details else None,
            max_participants=max_participants_int
        )
        
        try:
            db.session.add(new_session)
            db.session.commit()
            flash('Session created successfully!', 'success')
            return redirect(url_for('my_sessions'))
        except Exception as e:
            db.session.rollback()
            print(f"Error creating session: {e}")
            flash('An error occurred. Please try again.', 'error')
            return render_template('create_session.html')
    
    return render_template('create_session.html')

@app.route('/delete_session/<int:session_id>')
def delete_session(session_id):
    if not is_logged_in():
        flash('Please login to delete sessions.', 'error')
        return redirect(url_for('login'))
    
    session_obj = Session.query.get_or_404(session_id)
    
    # Check if user owns this session
    if session_obj.host_id != session['user_id']:
        flash('You can only delete your own sessions.', 'error')
        return redirect(url_for('my_sessions'))
    
    try:
        # Delete all registrations for this session first
        SessionRegistration.query.filter_by(session_id=session_id).delete()
        
        # Delete the session
        db.session.delete(session_obj)
        db.session.commit()
        flash('Session deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the session.', 'error')
    
    return redirect(url_for('my_sessions'))

# Session management routes
@app.route('/join_sessions')
def join_sessions():
    # Get all sessions
    sessions = Session.query.join(User).all()
    return render_template('join_sessions.html', sessions=sessions)

@app.route('/register_session/<int:session_id>')
def register_session(session_id):
    if not is_logged_in():
        flash('Please login to register for sessions.', 'error')
        return redirect(url_for('login'))
    
    session_obj = Session.query.get_or_404(session_id)
    user_id = session['user_id']
    
    # Check if user is trying to register for their own session
    if session_obj.host_id == user_id:
        flash('You cannot register for your own session.', 'error')
        return redirect(url_for('join_sessions'))
    
    # Check if user is already registered
    existing_registration = SessionRegistration.query.filter_by(
        user_id=user_id, 
        session_id=session_id
    ).first()
    
    if existing_registration:
        flash('You are already registered for this session.', 'info')
        return redirect(url_for('join_sessions'))
    
    # Check if session has space
    if session_obj.max_participants and session_obj.current_participants >= session_obj.max_participants:
        flash('This session is full.', 'error')
        return redirect(url_for('join_sessions'))
    
    try:
        # Create registration
        registration = SessionRegistration(user_id=user_id, session_id=session_id)
        db.session.add(registration)
        
        # Update participant count
        session_obj.current_participants += 1
        
        db.session.commit()
        flash(f'Successfully registered for {session_obj.title} session!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while registering for the session.', 'error')
    
    return redirect(url_for('join_sessions'))

@app.route('/unregister_session/<int:session_id>')
def unregister_session(session_id):
    if not is_logged_in():
        flash('Please login to unregister from sessions.', 'error')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    
    try:
        # Find and delete registration
        registration = SessionRegistration.query.filter_by(
            user_id=user_id, 
            session_id=session_id
        ).first()
        
        if registration:
            # Update participant count
            session_obj = Session.query.get(session_id)
            if session_obj and session_obj.current_participants > 0:
                session_obj.current_participants -= 1
            
            db.session.delete(registration)
            db.session.commit()
            flash('Successfully unregistered from the session.', 'success')
        else:
            flash('You are not registered for this session.', 'error')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while unregistering from the session.', 'error')
    
    return redirect(url_for('join_sessions'))

@app.route('/my_sessions')
def my_sessions():
    if not is_logged_in():
        flash('Please login to view your sessions.', 'error')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    
    # Get sessions created by the user
    my_created_sessions = Session.query.filter_by(host_id=user_id).all()
    
    # Get sessions the user has registered for
    my_registered_sessions = Session.query.join(SessionRegistration).filter(
        SessionRegistration.user_id == user_id
    ).all()
    
    return render_template('my_sessions.html', 
                         created_sessions=my_created_sessions,
                         registered_sessions=my_registered_sessions)

@app.route('/session_registrations/<int:session_id>')
def session_registrations(session_id):
    if not is_logged_in():
        flash('Please login to view session registrations.', 'error')
        return redirect(url_for('login'))
    
    session_obj = Session.query.get_or_404(session_id)
    
    # Check if user owns this session
    if session_obj.host_id != session['user_id']:
        flash('You can only view registrations for your own sessions.', 'error')
        return redirect(url_for('my_sessions'))
    
    # Get all registrations for this session
    registrations = SessionRegistration.query.filter_by(session_id=session_id).join(User).all()
    
    return render_template('session_registrations.html', 
                         session=session_obj, 
                         registrations=registrations)

# Create database tables if they don't exist
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
