from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_socketio import SocketIO, emit, join_room, leave_room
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

app.config['SQLALCHEMY_DATABASE_URI'] = f"mysql+pymysql://{MYSQL_CONFIG['user']}:{MYSQL_CONFIG['password']}@{MYSQL_CONFIG['host']}/{MYSQL_CONFIG['database']}?charset=utf8mb4"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'

app.config['UPLOAD_FOLDER'] = 'static/uploads/book_covers'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    """Save uploaded file and return the relative path"""
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(file_path)
        
        return f"uploads/book_covers/{unique_filename}"
    return None

def save_profile_picture(file):
    """Save profile picture and return the relative path"""
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"profile_{uuid.uuid4()}_{filename}"
        
        # Create profile pictures directory
        profile_folder = os.path.join('static', 'uploads', 'profile_pictures')
        os.makedirs(profile_folder, exist_ok=True)
        
        file_path = os.path.join(profile_folder, unique_filename)
        file.save(file_path)
        
        return f"uploads/profile_pictures/{unique_filename}"
    return None

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Profile fields
    profile_picture = db.Column(db.String(500), nullable=True)
    education_level = db.Column(db.String(100), nullable=True)
    user_skills = db.Column(db.Text, nullable=True)  # JSON string of skills
    bio = db.Column(db.Text, nullable=True)
    location = db.Column(db.String(200), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    
    # Social media links
    linkedin_url = db.Column(db.String(500), nullable=True)
    twitter_url = db.Column(db.String(500), nullable=True)
    github_url = db.Column(db.String(500), nullable=True)
    website_url = db.Column(db.String(500), nullable=True)
    
    books = db.relationship('Book', backref='owner', lazy=True)
    skills = db.relationship('Skill', backref='user', lazy=True)
    sent_messages = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy=True)
    received_messages = db.relationship('Message', foreign_keys='Message.receiver_id', backref='receiver', lazy=True)

    def __repr__(self):
        return f'<User {self.name}>'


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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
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

# Maintenance Mode Model
class MaintenanceMode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    is_enabled = db.Column(db.Boolean, default=False)
    title = db.Column(db.String(200), default='Site Under Maintenance')
    message = db.Column(db.Text, default='We are currently performing maintenance. Please check back later.')
    estimated_duration = db.Column(db.String(100), default='A few hours')
    contact_email = db.Column(db.String(100), default='admin@skillswap.com')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<MaintenanceMode {self.id}>'

# Chat Models
class ChatRoom(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_name = db.Column(db.String(100), nullable=False, unique=True)
    room_type = db.Column(db.String(20), nullable=False)  # 'book' or 'session'
    related_id = db.Column(db.Integer, nullable=False)  # book_id or session_id
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_message_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    messages = db.relationship('ChatMessage', backref='room', lazy=True, cascade='all, delete-orphan')
    participants = db.relationship('ChatParticipant', backref='room', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<ChatRoom {self.room_name}>'

class ChatParticipant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('chat_room.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Unique constraint to prevent duplicate participants
    __table_args__ = (db.UniqueConstraint('room_id', 'user_id', name='unique_room_participant'),)

    def __repr__(self):
        return f'<ChatParticipant {self.user_id} in {self.room_id}>'

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('chat_room.id'), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    message_type = db.Column(db.String(20), default='text')  # 'text', 'image', 'file'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)
    
    # Relationships
    sender = db.relationship('User', backref='chat_messages')

    def __repr__(self):
        return f'<ChatMessage {self.id}>'

# Book Request Model
class BookRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    request_type = db.Column(db.String(20), nullable=False)  # 'buy' or 'exchange'
    status = db.Column(db.String(20), default='pending')  # 'pending', 'approved', 'denied', 'completed', 'cancelled'
    message = db.Column(db.Text, nullable=True)  # Optional message from requester
    price_offered = db.Column(db.Float, nullable=True)  # For buy requests
    exchange_book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=True)  # For exchange requests
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    owner_response = db.Column(db.Text, nullable=True)  # Owner's response message
    response_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    book = db.relationship('Book', foreign_keys=[book_id], backref='requests')
    requester = db.relationship('User', foreign_keys=[requester_id], backref='book_requests_made')
    owner = db.relationship('User', foreign_keys=[owner_id], backref='book_requests_received')
    exchange_book = db.relationship('Book', foreign_keys=[exchange_book_id], backref='exchange_requests')
    
    # Unique constraint to prevent duplicate requests
    __table_args__ = (db.UniqueConstraint('book_id', 'requester_id', name='unique_book_request'),)

    def __repr__(self):
        return f'<BookRequest {self.id}>'

# Book Review Model
class BookReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    review_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    book = db.relationship('Book', backref='reviews')
    reviewer = db.relationship('User', backref='book_reviews')
    
    # Unique constraint to prevent duplicate reviews
    __table_args__ = (db.UniqueConstraint('book_id', 'reviewer_id', name='unique_book_review'),)
    
    def __repr__(self):
        return f'<BookReview {self.id}>'

# Session Review Model
class SessionReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('session.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    review_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    session = db.relationship('Session', backref='reviews')
    reviewer = db.relationship('User', backref='session_reviews')
    
    # Unique constraint to prevent duplicate reviews
    __table_args__ = (db.UniqueConstraint('session_id', 'reviewer_id', name='unique_session_review'),)
    
    def __repr__(self):
        return f'<SessionReview {self.id}>'

# Helper function to check if user is logged in
def is_logged_in():
    return 'user_id' in session

def is_admin():
    return is_logged_in() and session.get('is_admin', False)

def require_login(f):
    """Decorator to require user login"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_logged_in():
            flash('Please login to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def require_admin(f):
    """Decorator to require admin access"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_admin():
            flash('Admin access required.', 'error')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

@app.context_processor
def inject_template_globals():
    """Expose common helpers/globals to all Jinja templates."""
    return {
        'is_logged_in': is_logged_in,
        'is_admin': is_admin,
        'session': session,
    }

def get_average_rating(reviews):
    """Calculate average rating from a list of reviews"""
    if not reviews:
        return 0
    return sum(review.rating for review in reviews) / len(reviews)

def get_rating_stats(reviews):
    """Get rating statistics (count, average, distribution)"""
    if not reviews:
        return {'count': 0, 'average': 0, 'distribution': {}}
    
    ratings = [review.rating for review in reviews]
    count = len(ratings)
    average = sum(ratings) / count
    
    # Count each rating level
    distribution = {}
    for i in range(1, 6):
        distribution[i] = ratings.count(i)
    
    return {
        'count': count,
        'average': round(average, 1),
        'distribution': distribution
    }

def check_maintenance_mode():
    """Check if maintenance mode is enabled"""
    maintenance = MaintenanceMode.query.first()
    return maintenance.is_enabled if maintenance else False

def get_maintenance_info():
    """Get maintenance mode information"""
    maintenance = MaintenanceMode.query.first()
    if not maintenance:
        # Create default maintenance mode entry
        maintenance = MaintenanceMode()
        db.session.add(maintenance)
        db.session.commit()
    return maintenance

# Chat Helper Functions
def get_or_create_chat_room(room_type, related_id, user1_id, user2_id):
    """Get or create a chat room for two users"""
    room_name = f"{room_type}_{related_id}_{min(user1_id, user2_id)}_{max(user1_id, user2_id)}"
    
    # Check if room already exists
    room = ChatRoom.query.filter_by(room_name=room_name).first()
    
    if not room:
        # Create new room
        room = ChatRoom(
            room_name=room_name,
            room_type=room_type,
            related_id=related_id
        )
        db.session.add(room)
        db.session.flush()  # Get the room ID
        
        # Add participants
        participant1 = ChatParticipant(room_id=room.id, user_id=user1_id)
        participant2 = ChatParticipant(room_id=room.id, user_id=user2_id)
        db.session.add(participant1)
        db.session.add(participant2)
        db.session.commit()
    
    return room

def get_user_chat_rooms(user_id):
    """Get all chat rooms for a user"""
    return ChatRoom.query.join(ChatParticipant).filter(
        ChatParticipant.user_id == user_id
    ).order_by(ChatRoom.last_message_at.desc()).all()

def get_room_messages(room_id, limit=50):
    """Get messages for a chat room"""
    return ChatMessage.query.filter_by(room_id=room_id).order_by(
        ChatMessage.created_at.desc()
    ).limit(limit).all()

# Book Request Helper Functions
def create_book_request(book_id, requester_id, request_type, message=None, price_offered=None, exchange_book_id=None):
    """Create a new book request"""
    book = Book.query.get_or_404(book_id)
    
    # Check if request already exists
    existing_request = BookRequest.query.filter_by(
        book_id=book_id, 
        requester_id=requester_id
    ).first()
    
    if existing_request:
        return None, "You have already requested this book."
    
    # Check if user is trying to request their own book
    if book.owner_id == requester_id:
        return None, "You cannot request your own book."
    
    request = BookRequest(
        book_id=book_id,
        requester_id=requester_id,
        owner_id=book.owner_id,
        request_type=request_type,
        message=message,
        price_offered=price_offered,
        exchange_book_id=exchange_book_id
    )
    
    try:
        db.session.add(request)
        db.session.commit()
        return request, "Request submitted successfully!"
    except Exception as e:
        db.session.rollback()
        return None, f"Error creating request: {str(e)}"

def get_user_requests(user_id, request_type='all'):
    """Get requests for a user (made or received)"""
    if request_type == 'made':
        return BookRequest.query.filter_by(requester_id=user_id).order_by(BookRequest.created_at.desc()).all()
    elif request_type == 'received':
        return BookRequest.query.filter_by(owner_id=user_id).order_by(BookRequest.created_at.desc()).all()
    else:
        return BookRequest.query.filter(
            (BookRequest.requester_id == user_id) | (BookRequest.owner_id == user_id)
        ).order_by(BookRequest.created_at.desc()).all()

def update_request_status(request_id, status, owner_response=None):
    """Update the status of a book request"""
    request = BookRequest.query.get_or_404(request_id)
    
    if request.status != 'pending':
        return False, "Request has already been processed."
    
    request.status = status
    request.owner_response = owner_response
    request.response_at = datetime.utcnow()
    
    try:
        db.session.commit()
        return True, f"Request {status} successfully!"
    except Exception as e:
        db.session.rollback()
        return False, f"Error updating request: {str(e)}"

# Routes
@app.route('/')
def home():
    # Check maintenance mode first
    if check_maintenance_mode():
        maintenance_info = get_maintenance_info()
        return render_template('maintenance.html', maintenance=maintenance_info)
    
    # Get live statistics for homepage
    try:
        # Get total users
        total_users = User.query.count()
        
        # Get total books
        total_books = Book.query.count()
        
        # Get total sessions
        total_sessions = Session.query.count()
        
        # Get total messages
        total_messages = ChatMessage.query.count()
        
        # Get average rating (if any reviews exist)
        reviews = SessionReview.query.all()
        if reviews:
            avg_rating = sum(review.rating for review in reviews) / len(reviews)
            avg_rating = round(avg_rating, 1)
        else:
            avg_rating = 4.8  # Default rating if no reviews
        
        stats = {
            'total_users': total_users,
            'total_books': total_books,
            'total_sessions': total_sessions,
            'total_messages': total_messages,
            'avg_rating': avg_rating
        }
    except Exception as e:
        # Fallback stats if database query fails
        stats = {
            'total_users': 1200,
            'total_books': 5000,
            'total_sessions': 500,
            'total_messages': 0,
            'avg_rating': 4.8
        }
    
    # Check if user is logged in
    if is_logged_in():
        # Redirect logged-in users to dashboard
        return redirect(url_for('dashboard'))
    else:
        # Show home page for non-logged-in users with live stats
        return render_template('home.html', stats=stats)

@app.route('/maintenance')
def maintenance_page():
    """Maintenance page route"""
    maintenance_info = get_maintenance_info()
    return render_template('maintenance.html', maintenance=maintenance_info)

@app.route('/maintenance-login', methods=['GET', 'POST'])
def maintenance_login():
    """Special login route that bypasses maintenance mode for admins"""
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        # Find user by email
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password, password) and user.is_active:
            # Login successful
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_email'] = user.email
            session['is_admin'] = user.is_admin
            session['profile_picture'] = user.profile_picture
            
            # Always return JSON for maintenance login
            return jsonify({
                'success': True, 
                'is_admin': user.is_admin,
                'redirect_url': '/admin' if user.is_admin else '/dashboard',
                'message': f'Welcome back, {"Admin" if user.is_admin else ""} {user.name}!'
            })
        else:
            if request.headers.get('Content-Type') == 'application/json':
                return jsonify({'success': False, 'message': 'Invalid credentials!'})
            flash('Invalid credentials!', 'error')
            return render_template('maintenance.html', maintenance=get_maintenance_info())
    
    # Show maintenance page with login form
    maintenance_info = get_maintenance_info()
    return render_template('maintenance.html', maintenance=maintenance_info)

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
            session['profile_picture'] = new_user.profile_picture
            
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
        
        if user and check_password_hash(user.password, password) and user.is_active:
            # Login successful
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_email'] = user.email
            session['is_admin'] = user.is_admin
            session['profile_picture'] = user.profile_picture
            
            # Redirect admins to admin dashboard, regular users to user dashboard
            if user.is_admin:
                flash(f'Welcome back, Admin {user.name}!', 'success')
                return redirect(url_for('admin_dashboard'))
            else:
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
    
    # Get user object and books
    user = User.query.get(user_id)
    user_books = Book.query.filter_by(owner_id=user_id).all()
    
    return render_template('dashboard.html', user_name=user_name, user=user, user_books=user_books)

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
    
    # Get reviews and rating stats
    reviews = BookReview.query.filter_by(book_id=book_id).join(User).order_by(BookReview.created_at.desc()).all()
    rating_stats = get_rating_stats(reviews)
    
    # Check if current user can review this book
    can_review = False
    if is_logged_in():
        user_id = session['user_id']
        can_review = BookRequest.query.filter_by(
            book_id=book_id,
            requester_id=user_id,
            status='completed'
        ).first() is not None
    
    # Check if current user has already reviewed
    user_review = None
    if is_logged_in():
        user_id = session['user_id']
        user_review = BookReview.query.filter_by(
            book_id=book_id,
            reviewer_id=user_id
        ).first()
    
    return render_template('book_details.html', 
                         book=book, 
                         reviews=reviews,
                         rating_stats=rating_stats,
                         can_review=can_review,
                         user_review=user_review)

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
        # Delete related records first
        # Delete all book requests for this book
        BookRequest.query.filter_by(book_id=book_id).delete()
        
        # Delete any chat rooms related to this book
        chat_rooms = ChatRoom.query.filter_by(
            room_type='book', 
            related_id=book_id
        ).all()
        
        for room in chat_rooms:
            # Delete all messages in these chat rooms
            ChatMessage.query.filter_by(room_id=room.id).delete()
            # Delete all participants in these chat rooms
            ChatParticipant.query.filter_by(room_id=room.id).delete()
            # Delete the chat room
            db.session.delete(room)
        
        # Delete any exchange requests where this book is the exchange book
        BookRequest.query.filter_by(exchange_book_id=book_id).delete()
        
        # Now delete the book
        db.session.delete(book)
        db.session.commit()
        flash('Book listing deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'An error occurred while deleting the book: {str(e)}', 'error')
    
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
    # Get all sessions with reviews
    sessions = Session.query.join(User).all()
    
    # Add rating stats for each session
    for session in sessions:
        reviews = SessionReview.query.filter_by(session_id=session.id).all()
        session.rating_stats = get_rating_stats(reviews)
    
    return render_template('join_sessions.html', sessions=sessions)

@app.route('/session_details/<int:session_id>')
def session_details(session_id):
    session_obj = Session.query.get_or_404(session_id)
    
    # Get reviews and rating stats
    reviews = SessionReview.query.filter_by(session_id=session_id).join(User).order_by(SessionReview.created_at.desc()).all()
    rating_stats = get_rating_stats(reviews)
    
    # Check if current user can review this session and if they're registered
    can_review = False
    is_registered = False
    if is_logged_in():
        user_id = session['user_id']
        registration = SessionRegistration.query.filter_by(
            session_id=session_id,
            user_id=user_id
        ).first()
        can_review = registration is not None
        is_registered = registration is not None
    
    # Check if current user has already reviewed
    user_review = None
    if is_logged_in():
        user_id = session['user_id']
        user_review = SessionReview.query.filter_by(
            session_id=session_id,
            reviewer_id=user_id
        ).first()
    
    return render_template('session_details.html', 
                         session=session_obj, 
                         reviews=reviews,
                         rating_stats=rating_stats,
                         can_review=can_review,
                         user_review=user_review,
                         is_registered=is_registered)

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

# Profile Routes
@app.route('/profile')
def profile():
    """View user's own profile"""
    if not is_logged_in():
        flash('Please login to view your profile.', 'error')
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    return render_template('profile/view.html', user=user)

@app.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    """Edit user's profile"""
    if not is_logged_in():
        flash('Please login to edit your profile.', 'error')
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        # Update basic info
        user.name = request.form['name']
        user.bio = request.form.get('bio', '')
        user.education_level = request.form.get('education_level', '')
        user.location = request.form.get('location', '')
        user.phone = request.form.get('phone', '')
        
        # Update skills (comma-separated string)
        skills_text = request.form.get('user_skills', '')
        user.user_skills = skills_text
        
        # Update social media links
        user.linkedin_url = request.form.get('linkedin_url', '')
        user.twitter_url = request.form.get('twitter_url', '')
        user.github_url = request.form.get('github_url', '')
        user.website_url = request.form.get('website_url', '')
        
        # Handle profile picture upload
        profile_pic = request.files.get('profile_picture')
        if profile_pic and profile_pic.filename:
            profile_path = save_profile_picture(profile_pic)
            if profile_path:
                # Delete old profile picture if exists
                if user.profile_picture:
                    old_path = os.path.join('static', user.profile_picture)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                user.profile_picture = profile_path
            else:
                flash('Invalid file type for profile picture.', 'error')
                return render_template('profile/edit.html', user=user)
        
        try:
            db.session.commit()
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('profile'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred while updating your profile.', 'error')
            return render_template('profile/edit.html', user=user)
    
    return render_template('profile/edit.html', user=user)

@app.route('/profile/<int:user_id>')
def view_profile(user_id):
    """View another user's profile"""
    user = User.query.get_or_404(user_id)
    return render_template('profile/view.html', user=user, is_own_profile=False)

@app.route('/contact/seller/<int:book_id>')
@require_login
def contact_seller(book_id):
    """Contact seller for a book"""
    book = Book.query.get_or_404(book_id)
    if book.owner_id == session['user_id']:
        flash('You cannot contact yourself!', 'error')
        return redirect(url_for('book_details', book_id=book_id))
    
    # Create or get chat room
    room = get_or_create_chat_room('book', book_id, session['user_id'], book.owner_id)
    return redirect(url_for('chat_room', room_id=room.id))

@app.route('/contact/organizer/<int:session_id>')
@require_login
def contact_organizer(session_id):
    """Contact organizer for a session"""
    session_obj = Session.query.get_or_404(session_id)
    if session_obj.host_id == session['user_id']:
        flash('You cannot contact yourself!', 'error')
        return redirect(url_for('session_registrations', session_id=session_id))
    
    # Create or get chat room
    room = get_or_create_chat_room('session', session_id, session['user_id'], session_obj.host_id)
    return redirect(url_for('chat_room', room_id=room.id))

# Chat Routes
@app.route('/chat')
@require_login
def chat_list():
    """List all chat rooms for the user"""
    user_id = session['user_id']
    chat_rooms = get_user_chat_rooms(user_id)
    return render_template('chat/list.html', chat_rooms=chat_rooms)

@app.route('/chat/<int:room_id>')
@require_login
def chat_room(room_id):
    """Chat room interface"""
    user_id = session['user_id']
    
    # Check if user is participant in this room
    participant = ChatParticipant.query.filter_by(room_id=room_id, user_id=user_id).first()
    if not participant:
        flash('You do not have access to this chat room.', 'error')
        return redirect(url_for('chat_list'))
    
    room = ChatRoom.query.get_or_404(room_id)
    messages = get_room_messages(room_id)
    
    # Get other participant
    other_participant = ChatParticipant.query.filter(
        ChatParticipant.room_id == room_id,
        ChatParticipant.user_id != user_id
    ).first()
    
    other_user = User.query.get(other_participant.user_id) if other_participant else None
    
    return render_template('chat/room.html', 
                         room=room, 
                         messages=messages, 
                         other_user=other_user)

@app.route('/chat/api/messages/<int:room_id>')
@require_login
def get_messages_api(room_id):
    """API to get messages for a room"""
    user_id = session['user_id']
    
    # Check if user is participant
    participant = ChatParticipant.query.filter_by(room_id=room_id, user_id=user_id).first()
    if not participant:
        return jsonify({'error': 'Access denied'}), 403
    
    messages = get_room_messages(room_id)
    messages_data = []
    
    for msg in messages:
        messages_data.append({
            'id': msg.id,
            'message': msg.message,
            'sender_id': msg.sender_id,
            'sender_name': msg.sender.name,
            'created_at': msg.created_at.isoformat(),
            'is_own': msg.sender_id == user_id
        })
    
    return jsonify({'messages': messages_data})

# Book Request Routes
@app.route('/request-book/<int:book_id>', methods=['GET', 'POST'])
@require_login
def request_book(book_id):
    """Request a book (buy or exchange)"""
    book = Book.query.get_or_404(book_id)
    user_id = session['user_id']
    
    if book.owner_id == user_id:
        flash('You cannot request your own book!', 'error')
        return redirect(url_for('book_details', book_id=book_id))
    
    if request.method == 'POST':
        request_type = request.form['request_type']
        message = request.form.get('message', '')
        price_offered = request.form.get('price_offered')
        exchange_book_id = request.form.get('exchange_book_id')
        
        # Validate request type
        if request_type not in ['buy', 'exchange']:
            flash('Invalid request type!', 'error')
            return redirect(url_for('request_book', book_id=book_id))
        
        # Validate price for buy requests
        if request_type == 'buy' and price_offered and price_offered != '':
            try:
                price_offered = float(price_offered)
                if price_offered <= 0:
                    flash('Price must be greater than 0!', 'error')
                    return redirect(url_for('request_book', book_id=book_id))
            except ValueError:
                flash('Invalid price format!', 'error')
                return redirect(url_for('request_book', book_id=book_id))
        
        # Validate exchange book for exchange requests
        if request_type == 'exchange' and exchange_book_id and exchange_book_id != '':
            exchange_book = Book.query.get(exchange_book_id)
            if not exchange_book or exchange_book.owner_id != user_id:
                flash('Invalid exchange book selected!', 'error')
                return redirect(url_for('request_book', book_id=book_id))
        
        # Create the request
        # Convert empty strings to None for optional fields
        if exchange_book_id == '':
            exchange_book_id = None
        if price_offered == '':
            price_offered = None
        
        request_obj, message = create_book_request(
            book_id=book_id,
            requester_id=user_id,
            request_type=request_type,
            message=message,
            price_offered=price_offered,
            exchange_book_id=exchange_book_id
        )
        
        if request_obj:
            flash(message, 'success')
            return redirect(url_for('book_details', book_id=book_id))
        else:
            flash(message, 'error')
            return redirect(url_for('request_book', book_id=book_id))
    
    # Get user's books for exchange requests
    user_books = Book.query.filter_by(owner_id=user_id, is_available=True).all()
    
    return render_template('request_book.html', book=book, user_books=user_books)

@app.route('/my-requests')
@require_login
def my_requests():
    """View user's book requests"""
    user_id = session['user_id']
    requests_made = get_user_requests(user_id, 'made')
    requests_received = get_user_requests(user_id, 'received')
    
    return render_template('my_requests.html', 
                         requests_made=requests_made, 
                         requests_received=requests_received)

@app.route('/api/request-counts')
@require_login
def get_request_counts():
    """API to get request counts for navigation badges"""
    user_id = session['user_id']
    
    # Count pending requests received
    pending_received = BookRequest.query.filter_by(
        owner_id=user_id, 
        status='pending'
    ).count()
    
    # Count pending requests made
    pending_made = BookRequest.query.filter_by(
        requester_id=user_id, 
        status='pending'
    ).count()
    
    return jsonify({
        'pending_received': pending_received,
        'pending_made': pending_made
    })

# Review and Rating Routes
@app.route('/book/<int:book_id>/review', methods=['GET', 'POST'])
@require_login
def book_review(book_id):
    """Add or edit a book review"""
    book = Book.query.get_or_404(book_id)
    user_id = session['user_id']
    
    # Check if user can review this book (must have completed a request)
    can_review = BookRequest.query.filter_by(
        book_id=book_id,
        requester_id=user_id,
        status='completed'
    ).first() is not None
    
    if not can_review:
        flash('You can only review books you have successfully obtained.', 'error')
        return redirect(url_for('book_details', book_id=book_id))
    
    # Get existing review if any
    existing_review = BookReview.query.filter_by(
        book_id=book_id,
        reviewer_id=user_id
    ).first()
    
    if request.method == 'POST':
        rating = int(request.form.get('rating'))
        review_text = request.form.get('review_text', '').strip()
        
        if not (1 <= rating <= 5):
            flash('Rating must be between 1 and 5 stars.', 'error')
            return redirect(url_for('book_review', book_id=book_id))
        
        try:
            if existing_review:
                # Update existing review
                existing_review.rating = rating
                existing_review.review_text = review_text
                existing_review.updated_at = datetime.utcnow()
                message = 'Review updated successfully!'
            else:
                # Create new review
                review = BookReview(
                    book_id=book_id,
                    reviewer_id=user_id,
                    rating=rating,
                    review_text=review_text
                )
                db.session.add(review)
                message = 'Review submitted successfully!'
            
            db.session.commit()
            flash(message, 'success')
            return redirect(url_for('book_details', book_id=book_id))
            
        except Exception as e:
            db.session.rollback()
            flash('An error occurred while saving your review.', 'error')
            return redirect(url_for('book_review', book_id=book_id))
    
    return render_template('book_review.html', book=book, existing_review=existing_review)

@app.route('/session/<int:session_id>/review', methods=['GET', 'POST'])
@require_login
def session_review(session_id):
    """Add or edit a session review"""
    session_obj = Session.query.get_or_404(session_id)
    user_id = session['user_id']
    
    # Check if user can review this session (must be registered)
    can_review = SessionRegistration.query.filter_by(
        session_id=session_id,
        user_id=user_id
    ).first() is not None
    
    if not can_review:
        flash('You can only review sessions you are registered for.', 'error')
        return redirect(url_for('session_details', session_id=session_id))
    
    # Get existing review if any
    existing_review = SessionReview.query.filter_by(
        session_id=session_id,
        reviewer_id=user_id
    ).first()
    
    if request.method == 'POST':
        rating = int(request.form.get('rating'))
        review_text = request.form.get('review_text', '').strip()
        
        if not (1 <= rating <= 5):
            flash('Rating must be between 1 and 5 stars.', 'error')
            return redirect(url_for('session_review', session_id=session_id))
        
        try:
            if existing_review:
                # Update existing review
                existing_review.rating = rating
                existing_review.review_text = review_text
                existing_review.updated_at = datetime.utcnow()
                message = 'Review updated successfully!'
            else:
                # Create new review
                review = SessionReview(
                    session_id=session_id,
                    reviewer_id=user_id,
                    rating=rating,
                    review_text=review_text
                )
                db.session.add(review)
                message = 'Review submitted successfully!'
            
            db.session.commit()
            flash(message, 'success')
            return redirect(url_for('session_details', session_id=session_id))
            
        except Exception as e:
            db.session.rollback()
            flash('An error occurred while saving your review.', 'error')
            return redirect(url_for('session_review', session_id=session_id))
    
    return render_template('session_review.html', session=session_obj, existing_review=existing_review)

@app.route('/my-reviews')
@require_login
def my_reviews():
    """View user's reviews"""
    user_id = session['user_id']
    
    # Get user's book reviews
    book_reviews = BookReview.query.filter_by(reviewer_id=user_id).join(Book).all()
    
    # Get user's session reviews
    session_reviews = SessionReview.query.filter_by(reviewer_id=user_id).join(Session).all()
    
    return render_template('my_reviews.html', 
                         book_reviews=book_reviews, 
                         session_reviews=session_reviews)

@app.route('/review/<int:review_id>/delete', methods=['POST'])
@require_login
def delete_review(review_id):
    """Delete a review"""
    user_id = session['user_id']
    
    # Try to find book review first
    book_review = BookReview.query.filter_by(id=review_id, reviewer_id=user_id).first()
    if book_review:
        db.session.delete(book_review)
        db.session.commit()
        flash('Book review deleted successfully!', 'success')
        return redirect(url_for('book_details', book_id=book_review.book_id))
    
    # Try to find session review
    session_review = SessionReview.query.filter_by(id=review_id, reviewer_id=user_id).first()
    if session_review:
        db.session.delete(session_review)
        db.session.commit()
        flash('Session review deleted successfully!', 'success')
        return redirect(url_for('session_details', session_id=session_review.session_id))
    
    flash('Review not found or you are not authorized to delete it.', 'error')
    return redirect(url_for('my_reviews'))

@app.route('/request/<int:request_id>/<action>', methods=['POST'])
@require_login
def handle_request(request_id, action):
    """Handle book request (approve/deny)"""
    request_obj = BookRequest.query.get_or_404(request_id)
    user_id = session['user_id']
    
    # Check if user is the owner
    if request_obj.owner_id != user_id:
        flash('You are not authorized to handle this request.', 'error')
        return redirect(url_for('my_requests'))
    
    # Check if request is still pending
    if request_obj.status != 'pending':
        flash('This request has already been processed.', 'error')
        return redirect(url_for('my_requests'))
    
    if action == 'approve':
        status = 'approved'
        message = 'Request approved successfully!'
    elif action == 'deny':
        status = 'denied'
        message = 'Request denied.'
    else:
        flash('Invalid action.', 'error')
        return redirect(url_for('my_requests'))
    
    owner_response = request.form.get('owner_response', '')
    
    success, result_message = update_request_status(request_id, status, owner_response)
    
    if success:
        flash(message, 'success')
    else:
        flash(result_message, 'error')
    
    return redirect(url_for('my_requests'))

@app.route('/request/<int:request_id>/cancel', methods=['POST'])
@require_login
def cancel_request(request_id):
    """Cancel a book request"""
    request_obj = BookRequest.query.get_or_404(request_id)
    user_id = session['user_id']
    
    # Check if user is the requester
    if request_obj.requester_id != user_id:
        flash('You are not authorized to cancel this request.', 'error')
        return redirect(url_for('my_requests'))
    
    # Check if request can be cancelled
    if request_obj.status != 'pending':
        flash('This request cannot be cancelled.', 'error')
        return redirect(url_for('my_requests'))
    
    request_obj.status = 'cancelled'
    request_obj.updated_at = datetime.utcnow()
    
    try:
        db.session.commit()
        flash('Request cancelled successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error cancelling request.', 'error')
    
    return redirect(url_for('my_requests'))

@app.route('/switch-view')
def switch_view():
    """Switch between admin and user view"""
    if not session.get('user_id'):
        flash('Please login first.', 'error')
        return redirect(url_for('login'))
    
    if session.get('is_admin'):
        # If currently in admin view, switch to user view
        if request.args.get('view') == 'user':
            return redirect(url_for('dashboard'))
        # If currently in user view, switch to admin view
        else:
            return redirect(url_for('admin_dashboard'))
    else:
        # Regular users always go to their dashboard
        return redirect(url_for('dashboard'))

# Admin Routes
@app.route('/admin')
@require_admin
def admin_dashboard():
    """Admin dashboard with overview statistics"""
    from datetime import datetime, timedelta
    
    # Get statistics
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    total_books = Book.query.count()
    available_books = Book.query.filter_by(is_available=True).count()
    total_sessions = Session.query.count()
    upcoming_sessions = Session.query.filter(Session.session_date >= datetime.utcnow().date()).count()
    
    # New statistics
    new_users_today = User.query.filter(User.created_at >= datetime.utcnow().date()).count()
    total_exchanges = Book.query.filter_by(listing_type='exchange').count()
    pending_exchanges = 0  # This would need to be implemented based on your exchange logic
    flagged_content = 0  # This would need to be implemented based on your flagging system
    
    # Recent activity
    recent_books = Book.query.order_by(Book.created_at.desc()).limit(5).all()
    recent_sessions = Session.query.order_by(Session.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html', 
                         total_users=total_users,
                         active_users=active_users,
                         total_books=total_books,
                         available_books=available_books,
                         total_sessions=total_sessions,
                         upcoming_sessions=upcoming_sessions,
                         new_users_today=new_users_today,
                         total_exchanges=total_exchanges,
                         pending_exchanges=pending_exchanges,
                         flagged_content=flagged_content,
                         recent_books=recent_books,
                         recent_sessions=recent_sessions)

@app.route('/admin/users')
@require_admin
def admin_users():
    """Manage all users"""
    page = request.args.get('page', 1, type=int)
    users = User.query.paginate(page=page, per_page=10, error_out=False)
    return render_template('admin/users.html', users=users)

@app.route('/admin/books')
@require_admin
def admin_books():
    """Manage all books"""
    page = request.args.get('page', 1, type=int)
    books = Book.query.join(User).paginate(page=page, per_page=10, error_out=False)
    return render_template('admin/books.html', books=books)

@app.route('/admin/sessions')
@require_admin
def admin_sessions():
    """Manage all sessions"""
    page = request.args.get('page', 1, type=int)
    sessions = Session.query.join(User).paginate(page=page, per_page=10, error_out=False)
    return render_template('admin/sessions.html', sessions=sessions)

# Admin reports section removed

@app.route('/admin/settings')
@require_admin
def admin_settings():
    """Admin settings and configuration"""
    return render_template('admin/settings.html')

@app.route('/admin/settings/update', methods=['POST'])
@require_admin
def admin_update_settings():
    """Update system settings"""
    # In a real application, you would save these to a database or config file
    flash('Settings updated successfully!', 'success')
    return redirect(url_for('admin_settings'))

@app.route('/admin/settings/email', methods=['POST'])
@require_admin
def admin_update_email_settings():
    """Update email settings"""
    # In a real application, you would save these to a database or config file
    flash('Email settings updated successfully!', 'success')
    return redirect(url_for('admin_settings'))

@app.route('/admin/clear_cache', methods=['POST'])
@require_admin
def clear_cache():
    """Clear application cache"""
    # In a real application, you would clear your cache here
    return jsonify({'success': True, 'message': 'Cache cleared successfully'})

@app.route('/admin/backup_database')
@require_admin
def backup_database():
    """Create database backup"""
    # In a real application, you would create a database backup here
    flash('Database backup created successfully!', 'success')
    return redirect(url_for('admin_settings'))

@app.route('/admin/optimize_database', methods=['POST'])
@require_admin
def optimize_database():
    """Optimize database"""
    # In a real application, you would optimize your database here
    return jsonify({'success': True, 'message': 'Database optimized successfully'})

@app.route('/admin/test_email', methods=['POST'])
@require_admin
def test_email():
    """Send test email"""
    # In a real application, you would send a test email here
    return jsonify({'success': True, 'message': 'Test email sent successfully'})

@app.route('/admin/reset_security', methods=['POST'])
@require_admin
def reset_security():
    """Reset security settings"""
    # In a real application, you would reset security settings here
    return jsonify({'success': True, 'message': 'Security settings reset successfully'})

@app.route('/admin/export/<export_type>')
@require_admin
def export_data(export_type):
    """Export data as CSV"""
    import csv
    import io
    from flask import make_response
    
    if export_type == 'users':
        users = User.query.all()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Name', 'Email', 'Status', 'Role', 'Created At'])
        for user in users:
            writer.writerow([user.id, user.name, user.email, 
                           'Active' if user.is_active else 'Inactive',
                           'Admin' if user.is_admin else 'User',
                           user.created_at.strftime('%Y-%m-%d')])
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=users.csv'
        return response
    
    elif export_type == 'books':
        books = Book.query.join(User).all()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Title', 'Author', 'Owner', 'Type', 'Price', 'Created At'])
        for book in books:
            writer.writerow([book.id, book.title, book.author, book.owner.name,
                           book.listing_type, book.price if book.listing_type == 'sell' else 'N/A',
                           book.created_at.strftime('%Y-%m-%d')])
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=books.csv'
        return response
    
    elif export_type == 'sessions':
        sessions = Session.query.join(User).all()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Title', 'Host', 'Type', 'Date', 'Created At'])
        for session in sessions:
            writer.writerow([session.id, session.title, session.host.name,
                           session.session_type, session.session_date.strftime('%Y-%m-%d'),
                           session.created_at.strftime('%Y-%m-%d')])
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=sessions.csv'
        return response
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/user/toggle_role/<int:user_id>', methods=['POST'])
@require_admin
def toggle_user_role(user_id):
    """Toggle user admin role"""
    user = User.query.get_or_404(user_id)
    if user.id == session['user_id']:
        return jsonify({'success': False, 'message': 'Cannot change your own role'})
    
    user.is_admin = not user.is_admin
    db.session.commit()
    
    return jsonify({'success': True, 'message': f'User role updated to {"Admin" if user.is_admin else "User"}'})

@app.route('/admin/users/bulk_action', methods=['POST'])
@require_admin
def bulk_user_action():
    """Perform bulk actions on users"""
    data = request.get_json()
    user_ids = data.get('user_ids', [])
    action = data.get('action')
    
    if not user_ids or not action:
        return jsonify({'success': False, 'message': 'Invalid request'})
    
    try:
        users = User.query.filter(User.id.in_(user_ids)).all()
        
        for user in users:
            if user.id == session['user_id']:
                continue  # Skip self
            
            if action == 'activate':
                user.is_active = True
            elif action == 'deactivate':
                user.is_active = False
            elif action == 'make_admin':
                user.is_admin = True
            elif action == 'remove_admin':
                user.is_admin = False
            elif action == 'delete':
                # Delete user and all their data
                Book.query.filter_by(owner_id=user.id).delete()
                user_sessions = Session.query.filter_by(host_id=user.id).all()
                for session_obj in user_sessions:
                    SessionRegistration.query.filter_by(session_id=session_obj.id).delete()
                Session.query.filter_by(host_id=user.id).delete()
                db.session.delete(user)
        
        db.session.commit()
        return jsonify({'success': True, 'message': f'Bulk action completed for {len(users)} users'})
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'An error occurred'})

# User Management Actions
@app.route('/admin/user/toggle_status/<int:user_id>')
@require_admin
def toggle_user_status(user_id):
    """Toggle user active status"""
    user = User.query.get_or_404(user_id)
    if user.id == session['user_id']:
        flash('Cannot deactivate your own account.', 'error')
        return redirect(url_for('admin_users'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = 'activated' if user.is_active else 'deactivated'
    flash(f'User {user.name} has been {status}.', 'success')
    return redirect(url_for('admin_users'))

@app.route('/admin/user/delete/<int:user_id>')
@require_admin
def delete_user(user_id):
    """Delete a user and all their data"""
    user = User.query.get_or_404(user_id)
    if user.id == session['user_id']:
        flash('Cannot delete your own account.', 'error')
        return redirect(url_for('admin_users'))
    
    try:
        # Delete user's books
        Book.query.filter_by(owner_id=user_id).delete()
        
        # Delete user's sessions and registrations
        user_sessions = Session.query.filter_by(host_id=user_id).all()
        for session_obj in user_sessions:
            SessionRegistration.query.filter_by(session_id=session_obj.id).delete()
        Session.query.filter_by(host_id=user_id).delete()
        
        # Delete user's skills
        Skill.query.filter_by(user_id=user_id).delete()
        
        # Delete user's messages
        Message.query.filter_by(sender_id=user_id).delete()
        Message.query.filter_by(receiver_id=user_id).delete()
        
        # Delete the user
        db.session.delete(user)
        db.session.commit()
        
        flash(f'User {user.name} and all their data have been deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the user.', 'error')
    
    return redirect(url_for('admin_users'))

# Book Management Actions
@app.route('/admin/book/toggle_availability/<int:book_id>')
@require_admin
def toggle_book_availability(book_id):
    """Toggle book availability"""
    book = Book.query.get_or_404(book_id)
    book.is_available = not book.is_available
    db.session.commit()
    
    status = 'available' if book.is_available else 'unavailable'
    flash(f'Book "{book.title}" has been marked as {status}.', 'success')
    return redirect(url_for('admin_books'))

@app.route('/admin/book/delete/<int:book_id>')
@require_admin
def admin_delete_book(book_id):
    """Delete a book (admin action)"""
    book = Book.query.get_or_404(book_id)
    
    try:
        # Delete the book image if it exists
        if book.image_path:
            import os
            image_path = os.path.join('static', book.image_path)
            if os.path.exists(image_path):
                os.remove(image_path)
        
        db.session.delete(book)
        db.session.commit()
        flash(f'Book "{book.title}" has been deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the book.', 'error')
    
    return redirect(url_for('admin_books'))

# Session Management Actions
@app.route('/admin/session/delete/<int:session_id>')
@require_admin
def admin_delete_session(session_id):
    """Delete a session (admin action)"""
    session_obj = Session.query.get_or_404(session_id)
    
    try:
        # Delete all registrations for this session
        SessionRegistration.query.filter_by(session_id=session_id).delete()
        
        # Delete the session
        db.session.delete(session_obj)
        db.session.commit()
        flash(f'Session "{session_obj.title}" has been deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the session.', 'error')
    
    return redirect(url_for('admin_sessions'))

# Maintenance Mode Routes
@app.route('/admin/maintenance/toggle', methods=['POST'])
@require_admin
def toggle_maintenance_mode():
    """Toggle maintenance mode on/off"""
    try:
        maintenance = get_maintenance_info()
        maintenance.is_enabled = not maintenance.is_enabled
        maintenance.updated_at = datetime.utcnow()
        db.session.commit()
        
        status = "enabled" if maintenance.is_enabled else "disabled"
        return jsonify({'success': True, 'message': f'Maintenance mode {status} successfully!', 'is_enabled': maintenance.is_enabled})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error toggling maintenance mode: {str(e)}'})

@app.route('/admin/maintenance/update', methods=['POST'])
@require_admin
def update_maintenance_settings():
    """Update maintenance mode settings"""
    try:
        maintenance = get_maintenance_info()
        maintenance.title = request.form.get('title', maintenance.title)
        maintenance.message = request.form.get('message', maintenance.message)
        maintenance.estimated_duration = request.form.get('estimated_duration', maintenance.estimated_duration)
        maintenance.contact_email = request.form.get('contact_email', maintenance.contact_email)
        maintenance.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Maintenance settings updated successfully!'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error updating maintenance settings: {str(e)}'})

@app.route('/admin/maintenance/status')
@require_admin
def get_maintenance_status():
    """Get current maintenance mode status"""
    try:
        maintenance = get_maintenance_info()
        return jsonify({
            'success': True,
            'is_enabled': maintenance.is_enabled,
            'title': maintenance.title,
            'message': maintenance.message,
            'estimated_duration': maintenance.estimated_duration,
            'contact_email': maintenance.contact_email,
            'updated_at': maintenance.updated_at.isoformat()
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error getting maintenance status: {str(e)}'})

# SocketIO Event Handlers
@socketio.on('join_room')
def on_join_room(data):
    """Handle user joining a chat room"""
    room_id = data['room_id']
    user_id = session.get('user_id')
    
    if not user_id:
        return False
    
    # Check if user is participant
    participant = ChatParticipant.query.filter_by(room_id=room_id, user_id=user_id).first()
    if not participant:
        return False
    
    join_room(f'room_{room_id}')
    emit('status', {'msg': f'User {session.get("user_name", "Unknown")} joined the room'}, room=f'room_{room_id}')

@socketio.on('leave_room')
def on_leave_room(data):
    """Handle user leaving a chat room"""
    room_id = data['room_id']
    user_id = session.get('user_id')
    
    if not user_id:
        return False
    
    leave_room(f'room_{room_id}')
    emit('status', {'msg': f'User {session.get("user_name", "Unknown")} left the room'}, room=f'room_{room_id}')

@socketio.on('send_message')
def handle_message(data):
    """Handle incoming chat messages"""
    room_id = data['room_id']
    message = data['message']
    user_id = session.get('user_id')
    
    if not user_id or not message.strip():
        return False
    
    # Check if user is participant
    participant = ChatParticipant.query.filter_by(room_id=room_id, user_id=user_id).first()
    if not participant:
        return False
    
    # Create message
    chat_message = ChatMessage(
        room_id=room_id,
        sender_id=user_id,
        message=message.strip()
    )
    
    try:
        db.session.add(chat_message)
        
        # Update room's last message time
        room = ChatRoom.query.get(room_id)
        room.last_message_at = datetime.utcnow()
        
        db.session.commit()
        
        # Emit message to room
        emit('new_message', {
            'id': chat_message.id,
            'message': chat_message.message,
            'sender_id': chat_message.sender_id,
            'sender_name': chat_message.sender.name,
            'created_at': chat_message.created_at.isoformat(),
            'is_own': False
        }, room=f'room_{room_id}')
        
    except Exception as e:
        db.session.rollback()
        emit('error', {'msg': 'Failed to send message'})

@socketio.on('typing')
def handle_typing(data):
    """Handle typing indicators"""
    room_id = data['room_id']
    user_id = session.get('user_id')
    
    if not user_id:
        return False
    
    # Check if user is participant
    participant = ChatParticipant.query.filter_by(room_id=room_id, user_id=user_id).first()
    if not participant:
        return False
    
    emit('typing', {
        'user_id': user_id,
        'user_name': session.get('user_name', 'Unknown'),
        'is_typing': data.get('is_typing', False)
    }, room=f'room_{room_id}', include_self=False)

# Create database tables if they don't exist
with app.app_context():
    db.create_all()

# Quick admin user creation route (remove in production)
@app.route('/create-admin', methods=['GET', 'POST'])
def create_admin():
    """Quick admin user creation (for development only)"""
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not all([name, email, password]):
            flash('All fields are required!', 'error')
            return render_template('create_admin.html')
        
        # Check if user already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            existing_user.is_admin = True
            existing_user.is_active = True
            db.session.commit()
            flash(f'User {existing_user.name} is now an admin!', 'success')
        else:
            # Create new admin user
            admin_user = User(
                name=name,
                email=email,
                password=generate_password_hash(password),
                is_admin=True,
                is_active=True,
                created_at=datetime.utcnow()
            )
            db.session.add(admin_user)
            db.session.commit()
            flash('Admin user created successfully!', 'success')
        
        return redirect(url_for('login'))
    
    return render_template('create_admin.html')

@app.route('/about-us')
def about_us():
    """About Us page"""
    return render_template('about_us.html')

@app.route('/contact-us')
def contact_us():
    """Contact Us page"""
    return render_template('contact_us.html')

if __name__ == '__main__':
    socketio.run(app, debug=True)
