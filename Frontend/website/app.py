# ==================== IMPORTS ====================
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from flask_cors import CORS
from functools import wraps
import os
import requests
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

# ==================== APP CONFIGURATION ====================
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

CORS(app, supports_credentials=True)

# Django API URL (for backend integration)
DJANGO_API_URL = os.getenv('DJANGO_API_URL', 'http://localhost:8000/api')

# ==================== HELPER FUNCTIONS ====================

def make_api_request(endpoint, method='GET', data=None, headers=None):
    """
    Helper function to make requests to Django backend
    UNCOMMENT THIS WHEN BACKEND IS READY
    """
    # try:
    #     url = f"{DJANGO_API_URL}/{endpoint}"
    #     
    #     # Add auth token if user is logged in
    #     if headers is None:
    #         headers = {}
    #     
    #     if 'auth_token' in session:
    #         headers['Authorization'] = f"Bearer {session['auth_token']}"
    #     
    #     if method == 'GET':
    #         response = requests.get(url, headers=headers, timeout=10)
    #     elif method == 'POST':
    #         response = requests.post(url, json=data, headers=headers, timeout=10)
    #     elif method == 'PUT':
    #         response = requests.put(url, json=data, headers=headers, timeout=10)
    #     elif method == 'DELETE':
    #         response = requests.delete(url, headers=headers, timeout=10)
    #     
    #     return response.json() if response.status_code < 400 else None
    # 
    # except requests.exceptions.RequestException as e:
    #     print(f"API Error: {e}")
    #     return None
    pass


def login_required(f):
    """
    Decorator to require login for certain routes
    UNCOMMENT THIS WHEN AUTHENTICATION IS READY
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # if 'user_id' not in session:
        #     flash('Please login to access this page', 'warning')
        #     return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def verify_flow(required_flow):
    """
    Decorator to verify user came from correct flow
    Example: @verify_flow('signup')
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # auth_flow = session.get('auth_flow')
            # if auth_flow != required_flow:
            #     flash('Invalid access. Please complete the registration process.', 'error')
            #     return redirect(url_for('register'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# ==================== PUBLIC ROUTES ====================

@app.route('/')
def index():
    """
    Homepage - Caregiver listing page
    """
    # BACKEND INTEGRATION:
    # caregivers = make_api_request('caregivers', method='GET')
    # filters = request.args.to_dict()
    # if filters:
    #     caregivers = make_api_request('caregivers/filter', method='POST', data=filters)
    
    return render_template('index.html')


@app.route('/landing')
def landing():
    """
    Language selection landing page
    First page users see before login/signup
    """
    return render_template('pages/landingPage.html')


# ==================== AUTHENTICATION ROUTES ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """
    Login page with OTP flow
    Flow: Login → OTP → Dashboard/Index
    """
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        # BACKEND INTEGRATION:
        # response = make_api_request('auth/login', method='POST', data={
        #     'email': email,
        #     'password': password
        # })
        # 
        # if response and response.get('success'):
        #     session['auth_flow'] = 'login'
        #     session['user_email'] = email
        #     session['temp_user_id'] = response.get('user_id')
        #     
        #     # Send OTP
        #     otp_sent = make_api_request('auth/send-otp', method='POST', data={
        #         'email': email,
        #         'type': 'login'
        #     })
        #     
        #     if otp_sent:
        #         flash('OTP sent to your email', 'success')
        #         return redirect(url_for('otp_verify', **{'from': 'login'}))
        #     else:
        #         flash('Error sending OTP', 'error')
        # else:
        #     flash('Invalid credentials', 'error')
        
        # For demo (remove in production):
        session['auth_flow'] = 'login'
        session['user_email'] = email
        return redirect(url_for('otp_verify', **{'from': 'login'}))
    
    return render_template('pages/login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """
    Registration page with OTP flow
    Flow: Register → OTP → Who-need-care → Member-details → Patient-details → Index
    """
    if request.method == 'POST':
        data = {
            'full_name': request.form.get('fullName'),
            'dob': request.form.get('dob'),
            'email': request.form.get('email'),
            'mobile': request.form.get('mobile'),
            'password': request.form.get('password'),
            'gender': request.form.get('gender')
        }
        
        # BACKEND INTEGRATION:
        # response = make_api_request('auth/register', method='POST', data=data)
        # 
        # if response and response.get('success'):
        #     session['auth_flow'] = 'signup'
        #     session['user_email'] = data['email']
        #     session['temp_user_id'] = response.get('user_id')
        #     
        #     # Send OTP
        #     otp_sent = make_api_request('auth/send-otp', method='POST', data={
        #         'email': data['email'],
        #         'type': 'signup'
        #     })
        #     
        #     if otp_sent:
        #         flash('Please verify your email with OTP', 'success')
        #         return redirect(url_for('otp_verify', **{'from': 'signup'}))
        #     else:
        #         flash('Error sending OTP', 'error')
        # else:
        #     flash('Registration failed. Email may already exist.', 'error')
        
        # For demo (remove in production):
        session['auth_flow'] = 'signup'
        session['user_email'] = data['email']
        session['signup_data'] = data
        return redirect(url_for('otp_verify', **{'from': 'signup'}))
    
    return render_template('pages/register.html')


@app.route('/otp')
def otp_verify():
    """
    OTP verification page - handles multiple flows
    Flows:
    - login: OTP → Index
    - signup: OTP → Who-need-care
    - forgot-password: OTP → Reset-password
    """
    otp_from = request.args.get('from', 'login')
    
    # Store flow type in session
    if otp_from in ['login', 'signup', 'forgot-password']:
        session['otp_type'] = otp_from
    
    return render_template('pages/otp-verification.html', otp_from=otp_from)


@app.route('/api/verify-otp', methods=['POST'])
def api_verify_otp():
    """
    API endpoint to verify OTP
    Called from frontend JavaScript
    """
    data = request.get_json()
    otp = data.get('otp')
    email = data.get('email')
    otp_type = data.get('type')
    
    # BACKEND INTEGRATION:
    # response = make_api_request('auth/verify-otp', method='POST', data={
    #     'email': email,
    #     'otp': otp,
    #     'type': otp_type
    # })
    # 
    # if response and response.get('success'):
    #     if otp_type == 'login':
    #         session['user_id'] = response.get('user_id')
    #         session['auth_token'] = response.get('token')
    #         session['is_authenticated'] = True
    #         session.pop('auth_flow', None)
    #         return jsonify({'success': True, 'redirect': '/'})
    #     
    #     elif otp_type == 'signup':
    #         session['user_id'] = response.get('user_id')
    #         session['is_verified'] = True
    #         return jsonify({'success': True, 'redirect': '/whoneedcare'})
    #     
    #     elif otp_type == 'forgot-password':
    #         session['reset_token'] = response.get('reset_token')
    #         return jsonify({'success': True, 'redirect': '/reset-pass'})
    # 
    # return jsonify({'success': False, 'message': 'Invalid OTP'}), 400
    
    # For demo (remove in production):
    return jsonify({'success': True, 'redirect': '/whoneedcare' if otp_type == 'signup' else '/'})


@app.route('/api/resend-otp', methods=['POST'])
def api_resend_otp():
    """
    API endpoint to resend OTP
    """
    data = request.get_json()
    email = data.get('email')
    otp_type = data.get('type')
    
    # BACKEND INTEGRATION:
    # response = make_api_request('auth/resend-otp', method='POST', data={
    #     'email': email,
    #     'type': otp_type
    # })
    # 
    # if response and response.get('success'):
    #     return jsonify({'success': True, 'message': 'OTP resent successfully'})
    # 
    # return jsonify({'success': False, 'message': 'Failed to resend OTP'}), 400
    
    # For demo:
    return jsonify({'success': True, 'message': 'OTP resent successfully'})


@app.route('/forget-pass', methods=['GET', 'POST'])
def forget_password():
    """
    Forgot password page
    Flow: Forget-password → OTP → Reset-password → Login
    """
    if request.method == 'POST':
        email = request.form.get('email')
        
        # BACKEND INTEGRATION:
        # response = make_api_request('auth/forgot-password', method='POST', data={
        #     'email': email
        # })
        # 
        # if response and response.get('success'):
        #     session['auth_flow'] = 'forgot-password'
        #     session['user_email'] = email
        #     flash('OTP sent to your email', 'success')
        #     return redirect(url_for('otp_verify', **{'from': 'forgot-password'}))
        # else:
        #     flash('Email not found', 'error')
        
        # For demo:
        session['auth_flow'] = 'forgot-password'
        session['user_email'] = email
        return redirect(url_for('otp_verify', **{'from': 'forgot-password'}))
    
    return render_template('pages/forget-password.html')


@app.route('/reset-pass', methods=['GET', 'POST'])
def reset_password():
    """
    Reset password page
    Requires valid reset token from OTP verification
    """
    # Verify user came from OTP verification
    # if 'reset_token' not in session:
    #     flash('Invalid or expired reset link', 'error')
    #     return redirect(url_for('forget_password'))
    
    if request.method == 'POST':
        password = request.form.get('password')
        email = session.get('user_email')
        
        # BACKEND INTEGRATION:
        # response = make_api_request('auth/reset-password', method='POST', data={
        #     'email': email,
        #     'password': password,
        #     'token': session.get('reset_token')
        # })
        # 
        # if response and response.get('success'):
        #     session.pop('reset_token', None)
        #     session.pop('auth_flow', None)
        #     session.pop('user_email', None)
        #     flash('Password reset successfully! Please login.', 'success')
        #     return redirect(url_for('login'))
        # else:
        #     flash('Error resetting password', 'error')
        
        # For demo:
        flash('Password reset successfully!', 'success')
        return redirect(url_for('login'))
    
    return render_template('pages/reset-password.html')


@app.route('/logout')
def logout():
    """
    Logout user and clear session
    """
    # BACKEND INTEGRATION:
    # if 'auth_token' in session:
    #     make_api_request('auth/logout', method='POST')
    
    session.clear()
    flash('You have been logged out successfully', 'success')
    return redirect(url_for('landing'))


# ==================== ONBOARDING FLOW (After Signup) ====================

@app.route('/whoneedcare', methods=['GET', 'POST'])
# @verify_flow('signup')  # Uncomment in production
def who_need_care():
    """
    Multi-step form: Who needs care
    Flow after signup: Who-need-care → Member-details → Patient-details → Index
    """
    if request.method == 'POST':
        data = request.get_json()
        
        # BACKEND INTEGRATION:
        # response = make_api_request('care-needs', method='POST', data={
        #     'user_id': session.get('user_id'),
        #     'who_needs_care': data.get('whoNeedsCare'),
        #     'age': data.get('age'),
        #     'postcode': data.get('postcode'),
        #     'help_option': data.get('helpOption'),
        #     'services': data.get('services')
        # })
        # 
        # if response and response.get('success'):
        #     session['care_need_id'] = response.get('care_need_id')
        #     return jsonify({'success': True, 'redirect': '/enter-member-details'})
        # 
        # return jsonify({'success': False}), 400
        
        # For demo:
        return jsonify({'success': True})
    
    return render_template('pages/who-need-care.html')


@app.route("/enter-member-details", methods=["GET", "POST"])
# @login_required  # Uncomment in production
def enter_member_details():
    """
    Enter member details form
    Part of signup onboarding flow
    """
    if request.method == "POST":
        data = request.form.to_dict()
        
        # BACKEND INTEGRATION:
        # response = make_api_request('members', method='POST', data={
        #     'user_id': session.get('user_id'),
        #     'care_need_id': session.get('care_need_id'),
        #     'full_name': data.get('fullName'),
        #     'dob': data.get('dob'),
        #     'phone': data.get('phone'),
        #     'gender': data.get('gender'),
        #     'address1': data.get('address1'),
        #     'address2': data.get('address2'),
        #     'country': data.get('country'),
        #     'state': data.get('state'),
        #     'city': data.get('city'),
        #     'pincode': data.get('pincode')
        # })
        # 
        # if response and response.get('success'):
        #     session['member_id'] = response.get('member_id')
        #     return redirect(url_for('enter_patient_details'))
        # else:
        #     flash('Error saving member details', 'error')
        
        print("Received member details:", data)
        return redirect(url_for('enter_patient_details'))
    
    return render_template("pages/enter-member-details.html")


@app.route("/enter-patient-details", methods=["GET", "POST"])
# @login_required  # Uncomment in production
def enter_patient_details():
    """
    Enter patient details form
    Final step of signup onboarding flow
    """
    if request.method == "POST":
        data = request.form.to_dict()
        
        # BACKEND INTEGRATION:
        # response = make_api_request('patients', method='POST', data={
        #     'user_id': session.get('user_id'),
        #     'member_id': session.get('member_id'),
        #     'address1': data.get('address1'),
        #     'address2': data.get('address2'),
        #     'country': data.get('country'),
        #     'state': data.get('state'),
        #     'city': data.get('city'),
        #     'pincode': data.get('pincode')
        # })
        # 
        # if response and response.get('success'):
        #     # Complete onboarding
        #     session['onboarding_completed'] = True
        #     session.pop('auth_flow', None)
        #     flash('Registration completed successfully!', 'success')
        #     return redirect(url_for('index'))
        # else:
        #     flash('Error saving patient details', 'error')
        
        print("Patient details received:", data)
        return redirect(url_for('success'))
    
    return render_template("pages/enter_patient_details.html")


# ==================== CAREGIVER & BOOKING ROUTES ====================

@app.route('/booking')
def booking():
    """
    Caregiver detail page
    Shows detailed information about a specific caregiver
    """
    # caregiver_id = request.args.get('id')
    
    # BACKEND INTEGRATION:
    # caregiver = make_api_request(f'caregivers/{caregiver_id}', method='GET')
    # reviews = make_api_request(f'caregivers/{caregiver_id}/reviews', method='GET')
    
    return render_template('pages/caregiver-detail.html')


@app.route("/book-user")
def book_user():
    """
    Redirect from caregiver detail "Book" button to booking form
    """
    # caregiver_id = request.args.get('id')
    # return redirect(url_for('book_patient', caregiver_id=caregiver_id))
    
    return redirect(url_for('book_patient'))


@app.route("/book-patient", methods=['GET', 'POST'])
# @login_required  # Uncomment in production
def book_patient():
    """
    Book patient form - select patient and time slot
    """
    if request.method == 'POST':
        data = request.get_json()
        
        # BACKEND INTEGRATION:
        # response = make_api_request('bookings', method='POST', data={
        #     'user_id': session.get('user_id'),
        #     'caregiver_id': data.get('caregiver_id'),
        #     'patient_id': data.get('patient_id'),
        #     'booking_date': data.get('date'),
        #     'booking_time': data.get('time'),
        #     'hourly_rate': data.get('hourly_rate')
        # })
        # 
        # if response and response.get('success'):
        #     return jsonify({
        #         'success': True,
        #         'booking_id': response.get('booking_id'),
        #         'redirect': '/appointment'
        #     })
        # 
        # return jsonify({'success': False, 'message': 'Booking failed'}), 400
        
        # For demo:
        return jsonify({'success': True})
    
    # GET: Show booking form
    # BACKEND INTEGRATION:
    # patients = make_api_request(f"users/{session.get('user_id')}/patients", method='GET')
    
    return render_template("pages/book_patient.html")


# ==================== CAREGIVER & BOOKING ROUTES (UPDATED) ====================

@app.route('/appointment')
# @login_required  # Uncomment in production
def appointment():
    """
    User's appointments page
    Shows current and upcoming appointments
    """
    # BACKEND INTEGRATION:
    # appointments = make_api_request(f"users/{session.get('user_id')}/appointments", method='GET')
    # current = [a for a in appointments if a['status'] == 'active']
    # previous = [a for a in appointments if a['status'] == 'completed']
    
    return render_template('pages/appointments.html')


@app.route('/appointment/current-booking')
@app.route('/appointment/current-booking/<int:booking_id>')
# @login_required  # Uncomment in production
def current_booking_details(booking_id=None):
    """
    CURRENT booking details page
    Shows active/ongoing booking with Call and Make Payment options
    """
    # Default to booking 1 if no ID provided
    if booking_id is None:
        booking_id = 1
    
    # BACKEND INTEGRATION:
    # booking = make_api_request(f'bookings/{booking_id}', method='GET')
    # if not booking or booking.get('status') != 'active':
    #     flash('Current booking not found', 'warning')
    #     return redirect(url_for('appointment'))
    # return render_template('pages/booking-details.html', booking=booking)
    
    # Mock current booking data
    booking = {
        'id': booking_id,
        'caregiver_id': 101,
        'caregiver_name': 'Paula Mora',
        'caregiver_role': 'Part-Time Caregiver',
        'caregiver_image': 'https://i.pravatar.cc/150?img=5',
        'rating': 5,
        'total_payment': '$4,584.43',
        'booking_date': 'Oct 17, 2023',
        'booking_time': '1:55 AM',
        'patient_name': 'Stephanie Sharkey',
        'patient_age': '3 Yrs',
        'patient_gender': 'Male',
        'hourly_rate': '$59/hr',
        'experience': '5 years',
        'language': 'English',
        'description': 'I am a 22-year-old graduate student pursuing my Master\'s in Social Work. I have 5 years of experience caring for children from newborn to 7 years.',
        'status': 'active',  # IMPORTANT: This makes it a CURRENT booking
        'show_map': True,
        'notes': [
            {'date': 'Nov 1, 2023 3:10 PM', 'content': 'Patient is doing well. Medication administered on time.'},
            {'date': 'Nov 2, 2023 10:15 AM', 'content': 'Morning routine completed successfully.'},
        ]
    }
    
    return render_template('pages/booking-details.html', booking=booking)


@app.route('/appointment/previous-booking')
@app.route('/appointment/previous-booking/<int:booking_id>')
# @login_required  # Uncomment in production
def previous_booking_details(booking_id=None):
    """
    PREVIOUS booking details page
    Shows completed booking with Rebook option
    """
    # Default to booking 2 if no ID provided
    if booking_id is None:
        booking_id = 2
    
    # BACKEND INTEGRATION:
    # booking = make_api_request(f'bookings/{booking_id}', method='GET')
    # if not booking or booking.get('status') != 'completed':
    #     flash('Previous booking not found', 'warning')
    #     return redirect(url_for('appointment'))
    # return render_template('pages/booking-details.html', booking=booking)
    
    # Mock previous bookings data
    bookings_data = {
        2: {
            'id': 2,
            'caregiver_id': 102,
            'caregiver_name': 'Stephanie Sharkey',
            'caregiver_role': 'Full-Time Caregiver',
            'caregiver_image': 'https://i.pravatar.cc/150?img=8',
            'rating': 4.8,
            'total_payment': '$3,200.00',
            'booking_date': 'Oct 18, 2023',
            'booking_time': '1:55 AM',
            'patient_name': 'John Doe',
            'patient_age': '28 yrs',
            'patient_gender': 'Male',
            'hourly_rate': '$45/hr',
            'experience': '4 years',
            'language': 'English, Spanish',
            'description': 'Experienced full-time caregiver with expertise in elderly care and medical support.',
            'status': 'completed',  # IMPORTANT: This makes it a PREVIOUS booking
            'show_map': False,
            'notes': []
        },
        3: {
            'id': 3,
            'caregiver_id': 103,
            'caregiver_name': 'Alex Buckmaster',
            'caregiver_role': 'Night Sitter',
            'caregiver_image': 'https://i.pravatar.cc/150?img=10',
            'rating': 4.9,
            'total_payment': '$2,100.00',
            'booking_date': 'Oct 19, 2023',
            'booking_time': '2:00 AM',
            'patient_name': 'Mary Johnson',
            'patient_age': '35 yrs',
            'patient_gender': 'Female',
            'hourly_rate': '$35/hr',
            'experience': '6 years',
            'language': 'English',
            'description': 'Specialized in overnight care with extensive experience in patient monitoring.',
            'status': 'completed',
            'show_map': False,
            'notes': []
        },
        4: {
            'id': 4,
            'caregiver_id': 101,
            'caregiver_name': 'Paula Mora',
            'caregiver_role': 'Part-Time Caregiver',
            'caregiver_image': 'https://i.pravatar.cc/150?img=5',
            'rating': 5,
            'total_payment': '$1,800.00',
            'booking_date': 'Oct 20, 2023',
            'booking_time': '3:00 AM',
            'patient_name': 'Robert Smith',
            'patient_age': '33 yrs',
            'patient_gender': 'Female',
            'hourly_rate': '$59/hr',
            'experience': '5 years',
            'language': 'English',
            'description': 'Dedicated caregiver with a passion for helping others.',
            'status': 'completed',
            'show_map': False,
            'notes': []
        }
    }
    
    booking = bookings_data.get(booking_id)
    if not booking:
        flash('Booking not found', 'warning')
        return redirect(url_for('appointment'))
    
    return render_template('pages/booking-details.html', booking=booking)


# Remove this old route (no longer needed)
# @app.route('/appointment/current-booking')
# def currentBooking():
#     return render_template('pages/current-booking.html')




@app.route('/payments')
# @login_required  # Uncomment in production
def payment():
    """
    User's payment history
    """
    # BACKEND INTEGRATION:
    # payments = make_api_request(f"users/{session.get('user_id')}/payments", method='GET')
    
    return render_template('pages/payment.html')


# ==================== OTHER PAGES ====================

@app.route('/dashboard')
# @login_required  # Uncomment in production
def dashboard():
    """
    User dashboard
    """
    # BACKEND INTEGRATION:
    # user = make_api_request(f"users/{session.get('user_id')}", method='GET')
    # stats = make_api_request(f"users/{session.get('user_id')}/stats", method='GET')
    
    return render_template('pages/dashboard.html')


@app.route('/contact')
def contact():
    """
    Contact page
    """
    return render_template('pages/contact.html')


@app.route("/success")
def success():
    """
    Generic success page
    """
    message = request.args.get('message', 'Operation completed successfully!')
    return render_template('pages/login.html', message=message)



# ==================== PROFILE ROUTES ====================

@app.route('/profile')
@login_required  # Uncomment in production
def profile():
    """
    User Profile Page
    Shows user info, conditions, special needs, services, family members, payments
    """
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/profile', method='GET')
    # 
    # if response and response.get('success'):
    #     user_data = response.get('data')
    #     return render_template('pages/profile/profile.html', user=user_data)
    # else:
    #     flash('Unable to load profile', 'error')
    #     return redirect(url_for('index'))
    
    # Mock data for development (will be replaced with real data from backend)
    user = {
        "id": 1,
        "full_name": "John Doe",
        "email": "john@example.com",
        "mobile": "+91 9876543210",
        "emergency_mobile": "+91 9876543211",
        "dob": "1995-05-12",
        "gender": "Male",
        "address_line1": "2323 Dancing Dove Lane",
        "address_line2": "Long Island City",
        "city": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "pincode": "400001",
        "profile_image": None,  # Set to None to use default avatar, or add URL: "https://i.pravatar.cc/200?img=47"
        
        # Medical info
        "conditions": [
            {"id": 1, "name": "Improvement of Health Fitness"},
            {"id": 2, "name": "Covid 19 recovery"}
        ],
        "special_needs": [
            {"id": 1, "name": "Bathing"},
            {"id": 2, "name": "Walk on morning"},
            {"id": 3, "name": "Personal care"}
        ],
        "services": [
            {"id": 1, "name": "Personals care"},
            {"id": 2, "name": "Domestic Assistance"},
            {"id": 3, "name": "Out and About Transport"}
        ],
        
        # Family members
        "family_members": [
            {
                "id": 1,
                "name": "Olivia Rhye",
                "age": 21,
                "gender": "Male",
                "initials": "OR"
            },
            {
                "id": 2,
                "name": "Emma Smith",
                "age": 25,
                "gender": "Female",
                "initials": "ES"
            }
        ],
        
        # Payment methods
        "payment_methods": [
            {
                "id": 1,
                "card_name": "Samarth Patel",
                "card_number": "1234-5678-9012-1234",
                "card_number_masked": "1234",
                "expiry": "12/25",
                "is_primary": True
            },
            {
                "id": 2,
                "card_name": "Samarth Patel",
                "card_number": "5678-1234-5678-5678",
                "card_number_masked": "5678",
                "expiry": "08/26",
                "is_primary": False
            }
        ]
    }
    
    return render_template('pages/profile/profile.html', user=user)

@app.route('/edit-profile', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def edit_profile():
    """
    Edit Profile Page
    GET: Show form with current user data
    POST: Update user profile
    """
    if request.method == 'POST':
        # Collect form data
        profile_data = {
            'full_name': request.form.get('fullname'),
            'dob': request.form.get('dob'),
            'email': request.form.get('email'),
            'mobile': request.form.get('mobile'),
            'emergency_mobile': request.form.get('emergency'),
            'gender': request.form.get('gender'),
            'address_line1': request.form.get('addr1'),
            'address_line2': request.form.get('addr2'),
            'country': request.form.get('country'),
            'state': request.form.get('state'),
            'city': request.form.get('city'),
            'pincode': request.form.get('pin')
        }
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/profile', method='PUT', data=profile_data)
        # 
        # if response and response.get('success'):
        #     flash('Profile updated successfully!', 'success')
        #     return redirect(url_for('profile'))
        # else:
        #     flash('Failed to update profile. Please try again.', 'error')
        
        # For demo:
        print("Profile update data:", profile_data)
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    # GET: Load current profile data
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/profile', method='GET')
    # user_data = response.get('data') if response else {}
    
    # Mock data
    user_data = {
        "full_name": "John Doe",
        "email": "john@example.com",
        "mobile": "+91 9876543210",
        "emergency_mobile": "+91 9876543211",
        "dob": "1995-05-12",
        "gender": "Male",
        "address_line1": "2323 Dancing Dove Lane",
        "address_line2": "Apartment 4B",
        "city": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "pincode": "400001"
    }
    
    return render_template('pages/profile/edit_profile.html', user=user_data)


@app.route('/edit-condition', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def edit_condition():
    """
    Edit Medical Conditions
    Manages user's health conditions
    """
    if request.method == 'POST':
        data = request.get_json()
        conditions = data.get('conditions', [])
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/conditions', method='PUT', data={
        #     'conditions': conditions
        # })
        # 
        # if response and response.get('success'):
        #     return jsonify({'success': True, 'message': 'Conditions updated successfully'})
        # else:
        #     return jsonify({'success': False, 'message': 'Failed to update conditions'}), 400
        
        # For demo:
        print("Updated conditions:", conditions)
        return jsonify({'success': True, 'message': 'Conditions updated successfully'})
    
    # GET: Load current conditions
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/conditions', method='GET')
    # conditions = response.get('conditions', []) if response else []
    
    # Mock data
    conditions = [
        {"id": 1, "name": "Improvement of Health Fitness"},
        {"id": 2, "name": "Covid 19 recovery"}
    ]
    
    return render_template('pages/profile/condition.html', conditions=conditions)


@app.route('/edit-special-needs', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def special_needs():
    """
    Edit Special Needs
    Manages user's special care requirements
    """
    if request.method == 'POST':
        data = request.get_json()
        needs = data.get('needs', [])
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/special-needs', method='PUT', data={
        #     'special_needs': needs
        # })
        # 
        # if response and response.get('success'):
        #     return jsonify({'success': True, 'message': 'Special needs updated successfully'})
        # else:
        #     return jsonify({'success': False, 'message': 'Failed to update special needs'}), 400
        
        # For demo:
        print("Updated special needs:", needs)
        return jsonify({'success': True, 'message': 'Special needs updated successfully'})
    
    # GET: Load current special needs
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/special-needs', method='GET')
    # needs = response.get('special_needs', []) if response else []
    
    # Mock data
    needs = [
        {"id": 1, "name": "Bathing"},
        {"id": 2, "name": "Walk on morning"},
        {"id": 3, "name": "Personal care"}
    ]
    
    return render_template('pages/profile/special_needs.html', needs=needs)


@app.route('/edit-services', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def services():
    """
    Edit Required Services
    Manages services user needs
    """
    if request.method == 'POST':
        data = request.get_json()
        selected_services = data.get('services', [])
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/services', method='PUT', data={
        #     'services': selected_services
        # })
        # 
        # if response and response.get('success'):
        #     return jsonify({'success': True, 'message': 'Services updated successfully'})
        # else:
        #     return jsonify({'success': False, 'message': 'Failed to update services'}), 400
        
        # For demo:
        print("Updated services:", selected_services)
        return jsonify({'success': True, 'message': 'Services updated successfully'})
    
    # GET: Load available and selected services
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/services', method='GET')
    # services_data = response.get('services', []) if response else []
    
    # Mock data - all available services
    services_data = [
        {"id": 1, "name": "Personals care", "value": "personal", "selected": True},
        {"id": 2, "name": "Domestic Assistance", "value": "domestic", "selected": True},
        {"id": 3, "name": "Social Support & Community Participation", "value": "social", "selected": False},
        {"id": 4, "name": "Specialist Care", "value": "specialist", "selected": False},
        {"id": 5, "name": "Out and About Transport", "value": "transport", "selected": True},
        {"id": 6, "name": "Relief Respite Care", "value": "respite", "selected": False},
        {"id": 7, "name": "Coaching & Counselling", "value": "counselling", "selected": False},
        {"id": 8, "name": "Disability Products", "value": "products", "selected": False}
    ]
    
    return render_template('pages/profile/services.html', services=services_data)


# ==================== PAYMENT METHOD ROUTES ====================

@app.route('/edit-payment/<int:payment_id>', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def edit_payment(payment_id):
    """
    Edit existing payment method
    """
    if request.method == 'POST':
        payment_data = {
            'card_name': request.form.get('card_name'),
            'card_number': request.form.get('card_number'),
            'expiry': request.form.get('expiry'),
            'cvv': request.form.get('cvv'),
            'is_primary': request.form.get('is_primary') == 'on'
        }
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/payment-methods/{payment_id}', 
        #                            method='PUT', 
        #                            data=payment_data)
        # 
        # if response and response.get('success'):
        #     flash('Payment method updated successfully!', 'success')
        #     return redirect(url_for('profile'))
        # else:
        #     flash('Failed to update payment method', 'error')
        
        # For demo:
        print(f"Update payment {payment_id}:", payment_data)
        flash('Payment method updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    # GET: Load payment method details
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/payment-methods/{payment_id}', method='GET')
    # payment = response.get('payment_method', {}) if response else {}
    
    # Mock data
    payment = {
        "id": payment_id,
        "card_name": "Samarth Patel",
        "card_number": "1234-1234-1234-1234",
        "expiry": "12/25",
        "is_primary": True
    }
    
    return render_template('pages/profile/edit_payment.html', payment=payment)


@app.route('/add-payment', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def add_payment():
    """
    Add new payment method
    """
    if request.method == 'POST':
        payment_data = {
            'card_name': request.form.get('card_name'),
            'card_number': request.form.get('card_number'),
            'expiry': request.form.get('expiry'),
            'cvv': request.form.get('cvv'),
            'is_primary': request.form.get('is_primary') == 'on'
        }
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/payment-methods', 
        #                            method='POST', 
        #                            data=payment_data)
        # 
        # if response and response.get('success'):
        #     flash('Payment method added successfully!', 'success')
        #     return redirect(url_for('profile'))
        # else:
        #     flash('Failed to add payment method', 'error')
        
        # For demo:
        print("New payment method:", payment_data)
        flash('Payment method added successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('pages/profile/add_payment.html')


@app.route('/delete-payment/<int:payment_id>', methods=['POST'])
@login_required  # Uncomment in production
def delete_payment(payment_id):
    """
    Delete payment method
    """
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/payment-methods/{payment_id}', method='DELETE')
    # 
    # if response and response.get('success'):
    #     flash('Payment method deleted successfully!', 'success')
    # else:
    #     flash('Failed to delete payment method', 'error')
    
    # For demo:
    print(f"Delete payment method: {payment_id}")
    flash('Payment method deleted successfully!', 'success')
    return redirect(url_for('profile'))


# ==================== FAMILY MEMBER ROUTES ====================

@app.route('/family-member/<int:member_id>')
@login_required  # Uncomment in production
def family_member_details(member_id):
    """
    View family member details
    """
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/family-members/{member_id}', method='GET')
    # 
    # if response and response.get('success'):
    #     member = response.get('member')
    #     return render_template('pages/profile/family_member_details.html', member=member)
    # else:
    #     flash('Family member not found', 'error')
    #     return redirect(url_for('profile'))
    
    # Mock data for demo
    members_data = {
        1: {
            "id": 1,
            "name": "Olivia Rhye",
            "age": 21,
            "gender": "Male",
            "initials": "OR",
            "dob": "Jan 24th 1997",
            "relationship": "Son",
            "mobile": "+91 9876543210",
            "address": "31, Xavier Colony, Akhbar nagar, Ahmedabad, Gujarat-382732",
            "medical_notes": None
        },
        2: {
            "id": 2,
            "name": "Emma Smith",
            "age": 25,
            "gender": "Female",
            "initials": "ES",
            "dob": "Dec 15th 1998",
            "relationship": "Daughter",
            "mobile": "+91 9876543211",
            "address": "31, Xavier Colony, Akhbar nagar, Ahmedabad, Gujarat-382732",
            "medical_notes": "Allergic to penicillin"
        }
    }
    
    member = members_data.get(member_id)
    
    if not member:
        flash('Family member not found', 'error')
        return redirect(url_for('profile'))
    
    return render_template('pages/profile/family_member_details.html', member=member)


@app.route('/add-family-member', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def add_family_member():
    """
    Add new family member
    """
    if request.method == 'POST':
        member_data = {
            'name': request.form.get('name'),
            'age': request.form.get('age'),
            'gender': request.form.get('gender'),
            'dob': request.form.get('dob'),
            'relationship': request.form.get('relationship'),
            'mobile': request.form.get('mobile'),
            'address': request.form.get('address'),
            'medical_notes': request.form.get('medical_notes')
        }
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/family-members', 
        #                            method='POST', 
        #                            data=member_data)
        # 
        # if response and response.get('success'):
        #     flash('Family member added successfully!', 'success')
        #     return redirect(url_for('profile'))
        # else:
        #     flash('Failed to add family member', 'error')
        
        # For demo:
        print("New family member:", member_data)
        flash('Family member added successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('pages/profile/add_family_member.html')


@app.route('/edit-family-member/<int:member_id>', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def edit_family_member(member_id):
    """
    Edit family member details
    """
    if request.method == 'POST':
        member_data = {
            'name': request.form.get('name'),
            'age': request.form.get('age'),
            'gender': request.form.get('gender'),
            'dob': request.form.get('dob'),
            'relationship': request.form.get('relationship'),
            'mobile': request.form.get('mobile'),
            'address': request.form.get('address'),
            'medical_notes': request.form.get('medical_notes')
        }
        
        # BACKEND INTEGRATION:
        # user_id = session.get('user_id')
        # response = make_api_request(f'users/{user_id}/family-members/{member_id}', 
        #                            method='PUT', 
        #                            data=member_data)
        # 
        # if response and response.get('success'):
        #     flash('Family member updated successfully!', 'success')
        #     return redirect(url_for('family_member_details', member_id=member_id))
        # else:
        #     flash('Failed to update family member', 'error')
        
        # For demo:
        print(f"Update family member {member_id}:", member_data)
        flash('Family member updated successfully!', 'success')
        return redirect(url_for('family_member_details', member_id=member_id))
    
    # GET: Load member details
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/family-members/{member_id}', method='GET')
    # member = response.get('member', {}) if response else {}
    
    # Mock data
    member = {
        "id": member_id,
        "name": "Olivia Rhye",
        "age": 21,
        "gender": "Male",
        "dob": "1997-01-24",
        "relationship": "Son",
        "mobile": "+91 9876543210",
        "address": "31, Xavier Colony, Akhbar nagar, Ahmedabad, Gujarat-382732",
        "medical_notes": ""
    }
    
    return render_template('pages/profile/edit_family_member.html', member=member)


@app.route('/delete-family-member/<int:member_id>', methods=['POST'])
@login_required  # Uncomment in production
def delete_family_member(member_id):
    """
    Delete family member
    """
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/family-members/{member_id}', method='DELETE')
    # 
    # if response and response.get('success'):
    #     flash('Family member removed successfully!', 'success')
    # else:
    #     flash('Failed to remove family member', 'error')
    
    # For demo:
    print(f"Delete family member: {member_id}")
    flash('Family member removed successfully!', 'success')
    return redirect(url_for('profile'))

# ==================== SETTINGS & ACCOUNT ROUTES ====================

@app.route('/settings', methods=['GET', 'POST'])
@login_required  # Uncomment in production
def settings():
    """
    User settings page - Change password, preferences, etc.
    """
    if request.method == 'POST':
        action = request.form.get('action')
        
        # Change Password
        if action == 'change_password':
            password_data = {
                'current_password': request.form.get('current_password'),
                'new_password': request.form.get('new_password'),
                'confirm_password': request.form.get('confirm_password')
            }
            
            # Validation
            if password_data['new_password'] != password_data['confirm_password']:
                flash('New passwords do not match', 'error')
                return redirect(url_for('settings'))
            
            # BACKEND INTEGRATION:
            # user_id = session.get('user_id')
            # response = make_api_request(f'users/{user_id}/change-password', 
            #                            method='POST', 
            #                            data=password_data)
            # 
            # if response and response.get('success'):
            #     flash('Password changed successfully!', 'success')
            #     return redirect(url_for('settings'))
            # else:
            #     flash('Failed to change password. Current password may be incorrect.', 'error')
            
            # For demo:
            flash('Password changed successfully!', 'success')
            return redirect(url_for('settings'))
        
        # Update Notification Preferences
        elif action == 'update_notifications':
            notification_prefs = {
                'email_notifications': request.form.get('email_notifications') == 'on',
                'sms_notifications': request.form.get('sms_notifications') == 'on',
                'booking_reminders': request.form.get('booking_reminders') == 'on',
                'promotional_emails': request.form.get('promotional_emails') == 'on'
            }
            
            # BACKEND INTEGRATION:
            # user_id = session.get('user_id')
            # response = make_api_request(f'users/{user_id}/notification-preferences', 
            #                            method='PUT', 
            #                            data=notification_prefs)
            # 
            # if response and response.get('success'):
            #     flash('Notification preferences updated!', 'success')
            # else:
            #     flash('Failed to update preferences', 'error')
            
            # For demo:
            flash('Notification preferences updated!', 'success')
            return redirect(url_for('settings'))
    
    # GET: Load current settings
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/settings', method='GET')
    # user_settings = response.get('settings', {}) if response else {}
    
    # Mock data
    user_settings = {
        'email_notifications': True,
        'sms_notifications': True,
        'booking_reminders': True,
        'promotional_emails': False
    }
    
    return render_template('pages/settings.html', settings=user_settings)


@app.route('/notifications')
@login_required  # Uncomment in production
def notifications():
    """
    User notifications page
    """
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/notifications', method='GET')
    # notifications_data = response.get('notifications', []) if response else []
    
    # Mock data
    notifications_data = [
        {
            "id": 1,
            "title": "Booking Confirmed",
            "message": "Your booking with Paula Mora has been confirmed for Oct 17, 2023",
            "type": "success",
            "read": False,
            "created_at": "2023-10-15 10:30 AM"
        },
        {
            "id": 2,
            "title": "Payment Successful",
            "message": "Payment of $4,584.43 processed successfully",
            "type": "info",
            "read": True,
            "created_at": "2023-10-14 03:45 PM"
        },
        {
            "id": 3,
            "title": "Appointment Reminder",
            "message": "You have an appointment tomorrow at 1:55 AM",
            "type": "warning",
            "read": False,
            "created_at": "2023-10-13 09:00 AM"
        }
    ]
    
    return render_template('pages/notifications.html', notifications=notifications_data)


@app.route('/notifications/<int:notification_id>/mark-read', methods=['POST'])
@login_required  # Uncomment in production
def mark_notification_read(notification_id):
    """
    Mark notification as read
    """
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # response = make_api_request(f'users/{user_id}/notifications/{notification_id}/read', 
    #                            method='PUT')
    # 
    # if response and response.get('success'):
    #     return jsonify({'success': True})
    # else:
    #     return jsonify({'success': False}), 400
    
    # For demo:
    return jsonify({'success': True})


# ==================== PROFILE API ENDPOINTS (for AJAX) ====================

@app.route('/api/profile/upload-image', methods=['POST'])
@login_required  # Uncomment in production
def api_upload_profile_image():
    """
    Upload profile image via AJAX
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file provided'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'}), 400
    
    # Validate file type
    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
    if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
        return jsonify({'success': False, 'message': 'Invalid file type. Only images allowed.'}), 400
    
    # BACKEND INTEGRATION:
    # user_id = session.get('user_id')
    # 
    # # Upload to Django backend or cloud storage (S3, Cloudinary, etc.)
    # files = {'file': (file.filename, file.stream, file.content_type)}
    # response = make_api_request(f'users/{user_id}/profile/upload-image', 
    #                            method='POST', 
    #                            files=files)
    # 
    # if response and response.get('success'):
    #     return jsonify({
    #         'success': True,
    #         'image_url': response.get('image_url'),
    #         'message': 'Image uploaded successfully'
    #     })
    # else:
    #     return jsonify({'success': False, 'message': 'Failed to upload image'}), 500
    
    # For demo:
    return jsonify({
        'success': True,
        'image_url': 'https://i.pravatar.cc/180?img=47',
        'message': 'Image uploaded successfully'
    })


@app.route('/api/profile/get-location', methods=['POST'])
@login_required  # Uncomment in production
def api_get_location():
    """
    Get address from GPS coordinates (reverse geocoding)
    """
    data = request.get_json()
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    
    if not latitude or not longitude:
        return jsonify({'success': False, 'message': 'Coordinates required'}), 400
    
    # BACKEND INTEGRATION:
    # response = make_api_request('geocode/reverse', method='POST', data={
    #     'latitude': latitude,
    #     'longitude': longitude
    # })
    # 
    # if response and response.get('success'):
    #     return jsonify({
    #         'success': True,
    #         'address': response.get('address'),
    #         'city': response.get('city'),
    #         'state': response.get('state'),
    #         'country': response.get('country'),
    #         'pincode': response.get('pincode')
    #     })
    
    # For demo (mock geocoding):
    return jsonify({
        'success': True,
        'address': '2323 Dancing Dove Lane, Long Island City',
        'city': 'Mumbai',
        'state': 'Maharashtra',
        'country': 'India',
        'pincode': '400001'
    })


@app.route('/api/profile/validate-email', methods=['POST'])
def api_validate_email():
    """
    Check if email is already registered
    Used for real-time validation during registration/profile edit
    """
    data = request.get_json()
    email = data.get('email')
    
    if not email:
        return jsonify({'success': False, 'message': 'Email required'}), 400
    
    # BACKEND INTEGRATION:
    # response = make_api_request('auth/check-email', method='POST', data={'email': email})
    # 
    # if response:
    #     return jsonify({
    #         'success': True,
    #         'available': response.get('available'),
    #         'message': 'Email available' if response.get('available') else 'Email already registered'
    #     })
    
    # For demo:
    return jsonify({
        'success': True,
        'available': email != 'john@example.com',
        'message': 'Email available' if email != 'john@example.com' else 'Email already registered'
    })

# ==================== API ROUTES (for AJAX calls) ====================

@app.route('/api/caregivers/filter', methods=['POST'])
def api_filter_caregivers():
    """
    Filter caregivers based on criteria
    Called via AJAX from homepage
    """
    filters = request.get_json()
    
    # BACKEND INTEGRATION:
    # caregivers = make_api_request('caregivers/filter', method='POST', data=filters)
    # return jsonify(caregivers)
    
    # For demo:
    return jsonify({'success': True, 'caregivers': []})


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def page_not_found(e):
    """Handle 404 errors"""
    return render_template('pages/404.html'), 404


@app.errorhandler(500)
def internal_server_error(e):
    """Handle 500 errors"""
    return render_template('pages/500.html'), 500


@app.errorhandler(403)
def forbidden(e):
    """Handle 403 errors"""
    flash('You do not have permission to access this page', 'error')
    return redirect(url_for('index'))


# ==================== CONTEXT PROCESSORS ====================

@app.context_processor
def inject_globals():
    """
    Inject global variables into all templates
    Available in all templates without passing explicitly
    """
    return {
        'app_name': 'CareDac',
        'api_url': DJANGO_API_URL,
        'current_user': session.get('user_id'),
        'is_authenticated': session.get('is_authenticated', False),
        'user_email': session.get('user_email', '')
    }


# ==================== BEFORE REQUEST HANDLERS ====================

@app.before_request
def before_request():
    """
    Runs before each request
    Use for session management, logging, etc.
    """
    session.permanent = True
    
    # UNCOMMENT FOR PRODUCTION:
    # # Check if auth token is still valid
    # if 'auth_token' in session and 'user_id' in session:
    #     # Verify token with backend
    #     response = make_api_request('auth/verify-token', method='POST', data={
    #         'token': session['auth_token']
    #     })
    #     
    #     if not response or not response.get('valid'):
    #         # Token expired, clear session
    #         session.clear()
    #         flash('Session expired. Please login again.', 'warning')


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def page_not_found(e):
    """Handle 404 errors"""
    return render_template('pages/404.html'), 404


@app.errorhandler(500)
def internal_server_error(e):
    """Handle 500 errors"""
    import uuid
    request_id = str(uuid.uuid4())[:8]  # Generate unique error ID
    
    # Log error for debugging
    app.logger.error(f'Server Error: {e}, Request ID: {request_id}')
    
    return render_template('pages/500.html', 
                         error=str(e) if app.debug else None,
                         request_id=request_id), 500


@app.errorhandler(403)
def forbidden(e):
    """Handle 403 errors"""
    flash('You do not have permission to access this page', 'error')
    return redirect(url_for('index'))


@app.errorhandler(400)
def bad_request(e):
    """Handle 400 errors"""
    return render_template('pages/400.html', error=str(e)), 400

# ==================== MAIN ====================

if __name__ == '__main__':
    print('\n\twebsite\n')
    # Development server
    app.run(
        debug=True,
        port=5000,
        host='0.0.0.0'
    )
    
    # PRODUCTION DEPLOYMENT:
    # Use Gunicorn or uWSGI instead
    # gunicorn -w 4 -b 0.0.0.0:5000 app:app