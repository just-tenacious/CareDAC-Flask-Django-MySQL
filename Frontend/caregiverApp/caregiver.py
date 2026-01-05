from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
import requests
import os
import uuid
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename

app = Flask(__name__, template_folder='templates')
app.secret_key = 'your-super-secret-key-change-in-production-12345'

# =============================================================================
# SESSION CONFIGURATION
# =============================================================================
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 18000  # 30 minutes

# =============================================================================
# DJANGO API CONFIGURATION
# =============================================================================
DJANGO_API_BASE = "http://127.0.0.1:8000"

# Caregiver endpoints
DJANGO_CAREGIVER_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/"
DJANGO_LOGIN_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_login/"
DJANGO_FORGOT_PASSWORD_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_forgot_password/"
DJANGO_CAREGIVER_DETAILS_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/caregiver_details/"
DJANGO_CAREGIVER_DOCUMENTS_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/documents/"
DJANGO_CAREGIVER_LANGUAGE_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/caregiver_language/"
DJANGO_CAREGIVER_PAYMENTS_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/caregiver_payments/"
DJANGO_OTP_ENDPOINT = f"{DJANGO_API_BASE}/otp_verification/"

DJANGO_TIMEOUT = 30

DJANGO_HEADERS = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'ngrok-skip-browser-warning': 'true'
}

# =============================================================================
# UPLOAD CONFIGURATION
# =============================================================================
UPLOAD_FOLDER = 'static/uploads/profiles'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
MAX_FILE_SIZE = 5 * 1024 * 1024

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

MIN_AGE = 18


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_unique_filename(original_filename):
    ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else 'jpg'
    unique_name = f"{uuid.uuid4().hex}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
    return unique_name


def save_profile_picture(file):
    if not file or file.filename == '':
        return None
    
    if not allowed_file(file.filename):
        return None
    
    try:
        filename = generate_unique_filename(secure_filename(file.filename))
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        print(f"✅ Profile picture saved: {filename}")
        return filename
    except Exception as e:
        print(f"❌ Failed to save profile picture: {e}")
        return None


def calculate_age(dob_string):
    try:
        dob = datetime.strptime(dob_string, '%Y-%m-%d')
        today = datetime.today()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        return age
    except:
        return None


def validate_signup_data(data):
    errors = {}
    
    full_name = data.get('fullName', '').strip()
    if not full_name:
        errors['fullName'] = 'Full name is required'
    elif len(full_name) < 2:
        errors['fullName'] = 'Full name must be at least 2 characters'
    
    email = data.get('email', '').strip().lower()
    if not email:
        errors['email'] = 'Email is required'
    elif '@' not in email or '.' not in email:
        errors['email'] = 'Please enter a valid email address'
    
    phone = data.get('mobile', '').strip()
    phone_digits = ''.join(filter(str.isdigit, phone))
    if not phone:
        errors['mobile'] = 'Mobile number is required'
    elif len(phone_digits) < 10:
        errors['mobile'] = 'Mobile number must be at least 10 digits'
    
    password = data.get('password', '')
    if not password:
        errors['password'] = 'Password is required'
    elif len(password) < 6:
        errors['password'] = 'Password must be at least 6 characters'
    
    confirm_password = data.get('confirmPassword', '')
    if not confirm_password:
        errors['confirmPassword'] = 'Please confirm your password'
    elif password != confirm_password:
        errors['confirmPassword'] = 'Passwords do not match'
    
    dob = data.get('dob', '')
    if not dob:
        errors['dob'] = 'Date of birth is required'
    else:
        age = calculate_age(dob)
        if age is None:
            errors['dob'] = 'Invalid date format'
        elif age < MIN_AGE:
            errors['dob'] = f'You must be at least {MIN_AGE} years old'
        elif age > 120:
            errors['dob'] = 'Please enter a valid date of birth'
    
    terms = data.get('terms', '')
    if terms != 'true' and terms != True:
        errors['terms'] = 'You must agree to the terms and conditions'
    
    return errors


def send_otp_email(email):
    """Send OTP to email via Django API"""
    try:
        print(f"📤 Sending OTP to: {email}")
        response = requests.post(
            DJANGO_OTP_ENDPOINT,
            json={'email': email},
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"   Response: {response.status_code} - {response.text[:200]}")
        
        if response.status_code in [200, 201]:
            try:
                data = response.json()
                otp = data.get('otp') or data.get('code') or data.get('OTP')
                return True, otp, data.get('message', 'OTP sent successfully')
            except:
                return True, None, 'OTP sent successfully'
        else:
            try:
                error_data = response.json()
                return False, None, error_data.get('message', 'Failed to send OTP')
            except:
                return False, None, 'Failed to send OTP'
                
    except requests.exceptions.Timeout:
        return False, None, 'Server timeout'
    except requests.exceptions.ConnectionError:
        return False, None, 'Cannot connect to server'
    except Exception as e:
        print(f"❌ OTP Error: {e}")
        return False, None, str(e)


def test_django_connection():
    try:
        response = requests.get(
            DJANGO_API_BASE,
            headers={'ngrok-skip-browser-warning': 'true'},
            timeout=10
        )
        print(f"✅ Django API accessible: {response.status_code}")
        return True
    except Exception as e:
        print(f"❌ Django API not accessible: {e}")
        return False


# =============================================================================
# PAGE ROUTES
# =============================================================================
@app.route('/')
def index():
    if session.get('is_logged_in'):
        return redirect(url_for('home'))
    return redirect(url_for('login'))


# =============================================================================
# LOGIN PAGE (GET only - render template)
# =============================================================================
@app.route('/login')
def login():
    """Render login page"""
    if session.get('is_logged_in'):
        return redirect(url_for('home'))
    return render_template('authPages/login.html')


# =============================================================================
# SIGNUP PAGE
# =============================================================================
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if session.get('is_logged_in'):
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        data = request.form.to_dict()

        file = request.files.get('profile_pic')
        saved_filename = None
        if file and file.filename != '':
            saved_filename = save_profile_picture(file)
            if not saved_filename:
                return jsonify({'success': False, 'message': 'Invalid profile image.'}), 400
            print(f"✅ Profile picture saved: {saved_filename}")

        payload = {
            'full_name': data.get('fullName'),
            'dob': data.get('dob'),
            'email': data.get('email'),
            'phone_no': data.get('mobile'),
            'password': data.get('password'),
            'gender': data.get('gender'),
            'profile_pic': saved_filename
        }

        session['auth_flow'] = 'signup'
        session['user_email'] = payload.get('email')
        session['signup_data'] = payload
        session.modified = True
        
        print(f"📝 Signup data stored in session: {payload['email']}")
        
        return redirect(url_for('otp'))

    return render_template('authPages/signup.html')


# =============================================================================
# OTP PAGE
# =============================================================================
@app.route('/otp')
def otp():
    signup_data = session.get('signup_data')
    login_data = session.get('login_data')
    forgot_data = session.get('forgot_data')
    auth_flow = session.get('auth_flow', 'signup')
    
    print(f"🔍 OTP Page Access:")
    print(f"   Auth Flow: {auth_flow}")
    print(f"   Signup Data: {signup_data is not None}")
    print(f"   Login Data: {login_data is not None}")
    print(f"   Forgot Data: {forgot_data is not None}")
    
    # Must have at least one type of session data
    if not signup_data and not login_data and not forgot_data:
        print("⚠️ No session data, redirecting to login")
        return redirect(url_for('login'))
    
    return render_template('authPages/otp-verification.html')


# =============================================================================
# FORGET PASSWORD PAGE
# =============================================================================
@app.route('/forget-pass')
def forget_password():
    return render_template('authPages/forget_password.html')


# =============================================================================
# DASHBOARD
# =============================================================================
@app.route('/dashboard')
def dashboard():
    user = session.get('user_data', {})
    if not user:
        return redirect(url_for('login'))
    
    profile_pic = user.get('profile_pic')
    if profile_pic:
        profile_pic_url = f"/uploads/profiles/{profile_pic}"
    else:
        profile_pic_url = "https://via.placeholder.com/100x100?text=No+Image"
    
    return f"""
    <html>
    <head>
        <title>Dashboard - CareConnect</title>
        <style>
            body {{ font-family: Arial, sans-serif; padding: 50px; text-align: center; background: #f5f5f5; }}
            .card {{ background: white; max-width: 500px; margin: 50px auto; padding: 40px; border-radius: 16px; box-shadow: 0 4px 20px rgba(0,0,0,0.1); }}
            h1 {{ color: #1e40af; margin-bottom: 20px; }}
            .success {{ color: #22c55e; font-size: 1.2rem; margin-bottom: 20px; }}
            .info {{ color: #666; margin: 10px 0; }}
            .info strong {{ color: #333; }}
            .btn {{ display: inline-block; margin-top: 20px; padding: 10px 30px; border-radius: 8px; text-decoration: none; margin: 5px; }}
            .home-btn {{ background: #1e40af; color: white; }}
            .logout-btn {{ background: #dc3545; color: white; }}
            .profile-pic {{ width: 100px; height: 100px; border-radius: 50%; object-fit: cover; margin-bottom: 20px; border: 3px solid #1e40af; }}
        </style>
    </head>
    <body>
        <div class="card">
            <img src="{profile_pic_url}" alt="Profile" class="profile-pic">
            <h1>🎉 Welcome!</h1>
            <p class="success">You're logged in!</p>
            <p class="info"><strong>Name:</strong> {user.get('full_name', 'N/A')}</p>
            <p class="info"><strong>Email:</strong> {user.get('email', 'N/A')}</p>
            <p class="info"><strong>Caregiver ID:</strong> {user.get('caregiver_id', 'N/A')}</p>
            <p class="info"><strong>Status:</strong> {'Verified ✅' if user.get('acc_status') == 1 else 'Not Verified ❌'}</p>
            <div>
                <a href="/home" class="btn home-btn">Go to Home</a>
                <a href="/logout" class="btn logout-btn">Logout</a>
            </div>
        </div>
    </body>
    </html>
    """


# =============================================================================
# LOGOUT
# =============================================================================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/uploads/profiles/<filename>')
def serve_profile_pic(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# =============================================================================
# DEBUG ENDPOINTS
# =============================================================================
@app.route('/api/debug/session')
def debug_session():
    return jsonify({
        'signup_data': session.get('signup_data'),
        'login_data': session.get('login_data'),
        'forgot_data': session.get('forgot_data'),
        'user_data': session.get('user_data'),
        'is_logged_in': session.get('is_logged_in'),
        'stored_otp': session.get('stored_otp'),
        'auth_flow': session.get('auth_flow')
    })


@app.route('/api/debug/django')
def debug_django():
    results = {}
    
    endpoints = {
        'login': DJANGO_LOGIN_ENDPOINT,
        'caregiver': DJANGO_CAREGIVER_ENDPOINT,
        'otp': DJANGO_OTP_ENDPOINT,
    }
    
    for name, url in endpoints.items():
        try:
            if name == 'otp':
                response = requests.post(url, json={"email": "test@test.com"}, headers=DJANGO_HEADERS, timeout=5)
            else:
                response = requests.get(url, headers=DJANGO_HEADERS, timeout=5)
            
            results[name] = {
                'url': url,
                'status': response.status_code,
                'response': response.text[:300] if response.text else 'Empty'
            }
        except Exception as e:
            results[name] = {'url': url, 'error': str(e)}
    
    return jsonify(results)


# =============================================================================
# API: SIGNUP
# =============================================================================
@app.route('/api/signup', methods=['POST'])
def api_signup():
    try:
        form_data = {
            'fullName': request.form.get('fullName', '').strip(),
            'email': request.form.get('email', '').strip().lower(),
            'mobile': request.form.get('mobile', '').strip(),
            'password': request.form.get('password', ''),
            'confirmPassword': request.form.get('confirmPassword', ''),
            'dob': request.form.get('dob', ''),
            'gender': request.form.get('gender', 'Male'),
            'terms': request.form.get('terms', 'false')
        }
        
        print("\n" + "=" * 60)
        print("📝 SIGNUP REQUEST")
        print("=" * 60)
        print(f"Email: {form_data['email']}")
        
        # Validate
        errors = validate_signup_data(form_data)
        if errors:
            print(f"❌ Validation errors: {errors}")
            return jsonify({
                'success': False,
                'message': 'Please fix the errors below',
                'errors': errors
            }), 400
        
        # Handle profile picture
        profile_pic_filename = None
        if 'profilePic' in request.files:
            profile_file = request.files['profilePic']
            if profile_file and profile_file.filename != '':
                if not allowed_file(profile_file.filename):
                    return jsonify({
                        'success': False,
                        'message': 'Invalid file type',
                        'errors': {'profilePic': 'Invalid file type'}
                    }), 400
                profile_pic_filename = save_profile_picture(profile_file)
        
        # Check if email exists
        try:
            response = requests.get(DJANGO_CAREGIVER_ENDPOINT, headers=DJANGO_HEADERS, timeout=10)
            if response.status_code == 200:
                caregivers = response.json()
                if isinstance(caregivers, list):
                    if any(c.get('email', '').lower() == form_data['email'] for c in caregivers):
                        if profile_pic_filename:
                            try:
                                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], profile_pic_filename))
                            except:
                                pass
                        return jsonify({
                            'success': False,
                            'message': 'Email already registered',
                            'errors': {'email': 'This email is already registered'}
                        }), 400
        except Exception as e:
            print(f"⚠️ Email check warning: {e}")
        
        # Send OTP
        success, otp, message = send_otp_email(form_data['email'])
        
        if success:
            # Store signup data in session
            session['signup_data'] = {
                'full_name': form_data['fullName'],
                'email': form_data['email'],
                'phone_no': form_data['mobile'],
                'password': form_data['password'],
                'dob': form_data['dob'],
                'gender': form_data['gender'],
                'profile_pic': profile_pic_filename
            }
            session['auth_flow'] = 'signup'
            
            if otp:
                session['stored_otp'] = str(otp)
                print(f"✅ OTP stored: {otp}")
            
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': message,
                'redirect_url': '/otp?from=signup',
                'debug_otp': otp  # Remove in production
            }), 200
        else:
            if profile_pic_filename:
                try:
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], profile_pic_filename))
                except:
                    pass
            
            return jsonify({
                'success': False,
                'message': message
            }), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Signup Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# DOCUMENTS UPLOAD CONFIGURATION
# =============================================================================
DOCUMENTS_UPLOAD_FOLDER = 'static/uploads/documents'
ALLOWED_DOCUMENT_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf', 'doc', 'docx'}

app.config['DOCUMENTS_UPLOAD_FOLDER'] = DOCUMENTS_UPLOAD_FOLDER
os.makedirs(DOCUMENTS_UPLOAD_FOLDER, exist_ok=True)


def allowed_document_file(filename):
    """Check if file extension is allowed for documents"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_DOCUMENT_EXTENSIONS


def save_document_file(file, doc_type):
    """Save document file locally and return filename"""
    if not file or file.filename == '':
        return None
    
    if not allowed_document_file(file.filename):
        return None
    
    try:
        ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'pdf'
        unique_name = f"{doc_type}_{uuid.uuid4().hex}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
        filepath = os.path.join(app.config['DOCUMENTS_UPLOAD_FOLDER'], unique_name)
        file.save(filepath)
        print(f"✅ Document saved: {unique_name}")
        return unique_name
    except Exception as e:
        print(f"❌ Failed to save document: {e}")
        return None


# =============================================================================
# DOCUMENT UPLOAD PAGE ROUTES
# =============================================================================
@app.route('/background-check')
def background_check():
    """Background check - Document upload page (Step 1)"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('authPages/background_check.html', user=user)


@app.route('/qa-register')
def qa_register():
    """QA Register - Questions page (Step 2)"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('authPages/QA_register.html', user=user)


@app.route('/add-info')
def addition_info_register():
    """Additional Info - Final page (Step 3)"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('authPages/Additional_info_register.html', user=user)


@app.route('/uploads/documents/<filename>')
def serve_document(filename):
    """Serve uploaded document files"""
    return send_from_directory(app.config['DOCUMENTS_UPLOAD_FOLDER'], filename)


# =============================================================================
# API: UPLOAD SINGLE DOCUMENT TO DJANGO
# =============================================================================
@app.route('/api/upload-document', methods=['POST'])
def api_upload_document():
    """Upload single document to Django immediately"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        doc_type = request.form.get('doc_type')
        if not doc_type:
            return jsonify({'success': False, 'message': 'Document type is required'}), 400
        
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'}), 400
        
        if not allowed_document_file(file.filename):
            return jsonify({'success': False, 'message': 'Invalid file type. Allowed: PNG, JPG, PDF, DOC, DOCX'}), 400
        
        print(f"\n📄 UPLOAD DOCUMENT: {doc_type} for Caregiver ID: {caregiver_id}")
        print(f"   File: {file.filename}")
        
        # Map doc_type to Django field name
        doc_field_mapping = {
            'covid': 'covid_19',
            'firstaid': 'first_aid',
            'ndis': 'ndis',
            'police': 'police',
            'child': 'child_chk',
            'visa': 'visa',
            'resume': 'resume'
        }
        
        django_field = doc_field_mapping.get(doc_type)
        if not django_field:
            return jsonify({'success': False, 'message': 'Invalid document type'}), 400
        
        # First, check if document record exists for this caregiver
        try:
            check_response = requests.get(
                f"{DJANGO_CAREGIVER_DOCUMENTS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            doc_exists = check_response.status_code == 200
            print(f"   Document record exists: {doc_exists}")
        except:
            doc_exists = False
        
        # Prepare file for upload
        file.seek(0)  # Reset file pointer
        files = {
            django_field: (file.filename, file.stream, file.content_type)
        }
        
        headers = {
            'Accept': 'application/json',
            'ngrok-skip-browser-warning': 'true'
        }
        
        if doc_exists:
            # UPDATE existing document record
            print(f"   📝 Updating existing document...")
            response = requests.patch(
                f"{DJANGO_CAREGIVER_DOCUMENTS_ENDPOINT}{caregiver_id}/",
                files=files,
                headers=headers,
                timeout=DJANGO_TIMEOUT
            )
        else:
            # CREATE new document record
            print(f"   ✨ Creating new document record...")
            data = {'caregiver': caregiver_id}
            response = requests.post(
                DJANGO_CAREGIVER_DOCUMENTS_ENDPOINT,
                data=data,
                files=files,
                headers=headers,
                timeout=DJANGO_TIMEOUT
            )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:500]}")
        
        if response.status_code in [200, 201]:
            try:
                resp_data = response.json()
                # Get the uploaded file URL from response
                file_url = resp_data.get(django_field) or resp_data.get('data', {}).get(django_field)
                
                if file_url:
                    if file_url.startswith('/media/'):
                        file_url = f"{DJANGO_API_BASE}{file_url}"
                    elif not file_url.startswith('http'):
                        file_url = f"{DJANGO_API_BASE}/media/{file_url}"
                
                print(f"   ✅ File URL: {file_url}")
                
                # Store in session for tracking
                if 'uploaded_documents' not in session:
                    session['uploaded_documents'] = {}
                session['uploaded_documents'][doc_type] = {
                    'url': file_url,
                    'filename': file.filename,
                    'uploaded_at': datetime.now().isoformat()
                }
                session.modified = True
                
                return jsonify({
                    'success': True,
                    'message': 'Document uploaded successfully!',
                    'file_url': file_url,
                    'filename': file.filename
                }), 200
            except Exception as e:
                print(f"   ⚠️ Parse error: {e}")
                return jsonify({
                    'success': True,
                    'message': 'Document uploaded successfully!',
                    'file_url': None,
                    'filename': file.filename
                }), 200
        else:
            error_msg = 'Failed to upload document'
            try:
                error_data = response.json()
                if isinstance(error_data, dict):
                    for field, errors in error_data.items():
                        if isinstance(errors, list) and len(errors) > 0:
                            error_msg = f"{errors[0]}"
                            break
                        elif isinstance(errors, str):
                            error_msg = errors
                            break
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            print(f"   ❌ Error: {error_msg}")
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Upload Document Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: GET UPLOADED DOCUMENT URL
# =============================================================================
@app.route('/api/get-document/<doc_type>', methods=['GET'])
def api_get_document(doc_type):
    """Get uploaded document URL for viewing"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        # Check session first
        uploaded_docs = session.get('uploaded_documents', {})
        if doc_type in uploaded_docs and uploaded_docs[doc_type].get('url'):
            return jsonify({
                'success': True,
                'file_url': uploaded_docs[doc_type]['url'],
                'filename': uploaded_docs[doc_type].get('filename', 'Document')
            }), 200
        
        # Fetch from Django
        doc_field_mapping = {
            'covid': 'covid_19',
            'firstaid': 'first_aid',
            'ndis': 'ndis',
            'police': 'police',
            'child': 'child_chk',
            'visa': 'visa',
            'resume': 'resume'
        }
        
        django_field = doc_field_mapping.get(doc_type)
        if not django_field:
            return jsonify({'success': False, 'message': 'Invalid document type'}), 400
        
        response = requests.get(
            f"{DJANGO_CAREGIVER_DOCUMENTS_ENDPOINT}{caregiver_id}/",
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        if response.status_code == 200:
            data = response.json()
            file_url = data.get(django_field)
            
            if file_url:
                if file_url.startswith('/media/'):
                    file_url = f"{DJANGO_API_BASE}{file_url}"
                elif not file_url.startswith('http'):
                    file_url = f"{DJANGO_API_BASE}/media/{file_url}"
                
                return jsonify({
                    'success': True,
                    'file_url': file_url
                }), 200
            else:
                return jsonify({
                    'success': False,
                    'message': 'Document not found'
                }), 404
        else:
            return jsonify({
                'success': False,
                'message': 'Document not found'
            }), 404
        
    except Exception as e:
        print(f"❌ Get Document Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: SAVE QA REGISTER DATA (Step 2)
# =============================================================================
@app.route('/api/save-qa-details', methods=['POST'])
def api_save_qa_details():
    """Save QA Register page data to CaregiverDetails"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        
        print(f"\n📝 SAVE QA DETAILS for Caregiver ID: {caregiver_id}")
        print(f"   Data: {data}")
        
        # Map form data to Django fields
        hours_mapping = {
            '1-10': 10,
            '11-25': 25,
            '26-35': 35,
            '36+': 40
        }
        
        payload = {
            'resume': 1 if data.get('has_cv') == 'yes' else 0,
            'disability_support_worker': 1 if data.get('worked_before') == 'yes' else 0,
            'hours_cnt': hours_mapping.get(data.get('work_hours'), 0),
            'experience': data.get('experience', 'Not specified'),
            'police_chk_status': 'Completed' if data.get('police_check') == 'yes' else 'Pending'
        }
        
        # Check if details exist
        try:
            check_response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            details_exist = check_response.status_code == 200
        except:
            details_exist = False
        
        if details_exist:
            # UPDATE existing
            response = requests.put(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                json=payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        else:
            # CREATE new
            payload['caregiver'] = caregiver_id
            payload['qualifications'] = 'To be updated'
            payload['preferred_work_area'] = 'Not specified'
            payload['languages'] = 'English'
            payload['services_offered'] = ''
            
            response = requests.post(
                DJANGO_CAREGIVER_DETAILS_ENDPOINT,
                json=payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:300]}")
        
        if response.status_code in [200, 201]:
            # Store in session for next page
            session['qa_details'] = data
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'Details saved successfully!',
                'redirect_url': '/add-info'
            }), 200
        else:
            error_msg = 'Failed to save details'
            try:
                error_data = response.json()
                error_msg = str(error_data)
            except:
                pass
            
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except Exception as e:
        print(f"❌ Save QA Details Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: SAVE ADDITIONAL INFO (Step 3 - Final)
# =============================================================================
@app.route('/api/save-additional-info', methods=['POST'])
def api_save_additional_info():
    """Save Additional Info page data to CaregiverDetails (Step before services)"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        
        print(f"\n📝 SAVE ADDITIONAL INFO for Caregiver ID: {caregiver_id}")
        print(f"   Data: {data}")
        
        # Map form data to Django fields
        qualifications = data.get('qualifications', [])
        qualifications_str = ', '.join(qualifications) if isinstance(qualifications, list) else qualifications
        
        payload = {
            'qualifications': qualifications_str or 'None',
            'wcc': 1 if data.get('wwcc') == 'yes' else 0,
            'ndis': 1 if data.get('ndis') == 'yes' else 0,
            'first_aid_training': 1 if data.get('first_aid') == 'yes' else 0,
            'preferred_work_area': data.get('work_area', 'Not specified')
        }
        
        # Check if details exist
        details_exist = False
        try:
            check_response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            details_exist = check_response.status_code == 200
        except:
            details_exist = False
        
        if details_exist:
            # UPDATE existing
            response = requests.put(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                json=payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        else:
            # CREATE new
            payload['caregiver'] = caregiver_id
            payload['hours_cnt'] = 0
            payload['experience'] = 'Not specified'
            payload['police_chk_status'] = 'Pending'
            payload['languages'] = 'English'
            payload['services_offered'] = ''
            
            response = requests.post(
                DJANGO_CAREGIVER_DETAILS_ENDPOINT,
                json=payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:300]}")
        
        if response.status_code in [200, 201]:
            # Store in session for next page
            session['additional_info'] = data
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'Details saved successfully!'
                # No redirect_url - frontend handles redirect to /service-offered
            }), 200
        else:
            error_msg = 'Failed to save details'
            try:
                error_data = response.json()
                error_msg = str(error_data)
            except:
                pass
            
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except Exception as e:
        print(f"❌ Save Additional Info Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API: CHECK DOCUMENTS STATUS
# =============================================================================
@app.route('/api/check-documents-status', methods=['GET'])
def api_check_documents_status():
    """Check which documents are already uploaded"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        try:
            response = requests.get(
                f"{DJANGO_CAREGIVER_DOCUMENTS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Build status for each document type
                status = {
                    'covid': bool(data.get('covid_19')),
                    'firstaid': bool(data.get('first_aid')),
                    'ndis': bool(data.get('ndis')),
                    'police': bool(data.get('police')),
                    'child': bool(data.get('child_chk')),
                    'visa': bool(data.get('visa')),
                    'resume': bool(data.get('resume'))
                }
                
                # Build URLs
                urls = {}
                for doc_type, django_field in [('covid', 'covid_19'), ('firstaid', 'first_aid'), ('ndis', 'ndis'), ('police', 'police'), ('child', 'child_chk'), ('visa', 'visa'), ('resume', 'resume')]:
                    file_url = data.get(django_field)
                    if file_url:
                        if file_url.startswith('/media/'):
                            urls[doc_type] = f"{DJANGO_API_BASE}{file_url}"
                        elif file_url.startswith('http'):
                            urls[doc_type] = file_url
                        else:
                            urls[doc_type] = f"{DJANGO_API_BASE}/media/{file_url}"
                
                return jsonify({
                    'success': True,
                    'status': status,
                    'urls': urls
                }), 200
            else:
                return jsonify({
                    'success': True,
                    'status': {},
                    'urls': {}
                }), 200
        except:
            return jsonify({
                'success': True,
                'status': {},
                'urls': {}
            }), 200
        
    except Exception as e:
        print(f"❌ Check Documents Status Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# CAREGIVER LANGUAGES PAGE (Final Registration Step)
# =============================================================================
@app.route('/caregiver-languages', methods=['GET', 'POST'])
def caregiver_languages():
    """Languages selection page - Final step before home"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    user = session.get('user_data', {})
    
    # Available languages (can also fetch from Django API if you have language_options table)
    languages = [
        {'id': 1, 'name': 'English', 'code': 'en'},
        {'id': 2, 'name': 'Hindi', 'code': 'hi'},
        {'id': 3, 'name': 'Arabic', 'code': 'ar'},
        {'id': 4, 'name': 'Spanish', 'code': 'es'},
        {'id': 5, 'name': 'French', 'code': 'fr'},
        {'id': 6, 'name': 'Chinese (Mandarin)', 'code': 'zh'},
        {'id': 7, 'name': 'Portuguese', 'code': 'pt'},
        {'id': 8, 'name': 'Bengali', 'code': 'bn'},
        {'id': 9, 'name': 'Urdu', 'code': 'ur'},
        {'id': 10, 'name': 'Tamil', 'code': 'ta'},
        {'id': 11, 'name': 'Telugu', 'code': 'te'},
        {'id': 12, 'name': 'Marathi', 'code': 'mr'},
        {'id': 13, 'name': 'Gujarati', 'code': 'gu'},
        {'id': 14, 'name': 'Kannada', 'code': 'kn'},
        {'id': 15, 'name': 'Malayalam', 'code': 'ml'},
        {'id': 16, 'name': 'Punjabi', 'code': 'pa'},
    ]
    
    return render_template('authPages/caregiver_languages.html', languages=languages, user=user)


# =============================================================================
# API: SAVE CAREGIVER LANGUAGES (Final Registration Step)
# =============================================================================
@app.route('/api/save-caregiver-languages', methods=['POST'])
def api_save_caregiver_languages():
    """Save caregiver languages to CaregiverDetails table"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        languages = data.get('languages', [])
        
        if not languages or len(languages) == 0:
            return jsonify({
                'success': False,
                'message': 'Please select at least one language'
            }), 400
        
        # Convert languages list to comma-separated string
        languages_str = ', '.join(languages)
        
        print(f"\n🌐 SAVE CAREGIVER LANGUAGES for Caregiver ID: {caregiver_id}")
        print(f"   Languages: {languages_str}")
        
        # Check if caregiver details exist
        details_exist = False
        try:
            check_response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            details_exist = check_response.status_code == 200
            print(f"   Details exist: {details_exist}")
        except Exception as e:
            print(f"   ⚠️ Error checking details: {e}")
            details_exist = False
        
        # Prepare payload
        update_payload = {
            'languages': languages_str
        }
        
        if details_exist:
            # UPDATE existing details
            print("   📝 Updating existing details with languages...")
            response = requests.put(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                json=update_payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        else:
            # CREATE new details with languages
            print("   ✨ Creating new details with languages...")
            create_payload = {
                'caregiver': caregiver_id,
                'languages': languages_str,
                'hours_cnt': 0,
                'experience': 'Not specified',
                'police_chk_status': 'Pending',
                'qualifications': 'To be updated',
                'preferred_work_area': 'Not specified',
                'services_offered': ''
            }
            response = requests.post(
                DJANGO_CAREGIVER_DETAILS_ENDPOINT,
                json=create_payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:500]}")
        
        if response.status_code in [200, 201]:
            # Mark registration as complete
            session['registration_complete'] = True
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'Languages saved successfully!',
                'redirect_url': '/home'
            }), 200
        else:
            error_msg = 'Failed to save languages'
            try:
                error_data = response.json()
                if isinstance(error_data, dict):
                    for field, errors in error_data.items():
                        if isinstance(errors, list) and len(errors) > 0:
                            error_msg = f"{field}: {errors[0]}"
                            break
                        elif isinstance(errors, str):
                            error_msg = f"{field}: {errors}"
                            break
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            print(f"   ❌ Error: {error_msg}")
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Save Languages Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500





# =============================================================================
# API: LOGIN
# =============================================================================
@app.route('/api/login', methods=['POST'])
def api_login():
    """
    Handle login request
    Flow:
    1. Validate credentials with Django
    2. If acc_status == 0: Send OTP, redirect to OTP page
    3. If acc_status == 1: Direct login (or still require OTP - your choice)
    """
    try:
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict()
        
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        
        print("\n" + "=" * 60)
        print("🔐 LOGIN REQUEST")
        print("=" * 60)
        print(f"Email: {email}")
        print(f"Endpoint: {DJANGO_LOGIN_ENDPOINT}")
        
        # Validate
        if not email:
            return jsonify({
                'success': False,
                'message': 'Please fix the errors below',
                'errors': {'email': 'Email is required'}
            }), 400
        
        if not password:
            return jsonify({
                'success': False,
                'message': 'Please fix the errors below',
                'errors': {'password': 'Password is required'}
            }), 400
        
        # Call Django Login API
        try:
            response = requests.post(
                DJANGO_LOGIN_ENDPOINT,
                json={'email': email, 'password': password},
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            print(f"Django Response: {response.status_code}")
            print(f"Django Body: {response.text[:500]}")
            
        except requests.exceptions.Timeout:
            return jsonify({
                'success': False,
                'message': 'Server timeout. Please try again.'
            }), 504
        except requests.exceptions.ConnectionError:
            return jsonify({
                'success': False,
                'message': 'Cannot connect to server.'
            }), 503
        
        # Parse response
        try:
            login_response = response.json()
        except:
            return jsonify({
                'success': False,
                'message': 'Server error. Please try again.'
            }), 500
        
        # Handle list response
        if isinstance(login_response, list):
            if len(login_response) > 0:
                login_response = login_response[0]
            else:
                return jsonify({
                    'success': False,
                    'message': 'Invalid email or password',
                    'errors': {'email': 'No account found with this email'}
                }), 401
        
        # Check for error status codes
        if response.status_code == 401:
            return jsonify({
                'success': False,
                'message': 'Invalid email or password',
                'errors': {'password': 'Incorrect password'}
            }), 401
        
        if response.status_code == 404:
            return jsonify({
                'success': False,
                'message': 'Account not found',
                'errors': {'email': 'No account found with this email'}
            }), 404
        
        if response.status_code >= 400:
            error_msg = login_response.get('message') or login_response.get('error') or 'Login failed'
            return jsonify({
                'success': False,
                'message': error_msg
            }), response.status_code
        
        # Extract user info
        # Extract user info
        user_info = login_response.get('user') or login_response.get('caregiver') or login_response

        caregiver_id = user_info.get('caregiver_id') or user_info.get('id')
        acc_status = user_info.get('acc_status', 1)
        full_name = user_info.get('full_name', '')
        phone_no = user_info.get('phone_no', '')
        profile_pic = user_info.get('profile_pic')
        dob = user_info.get('dob', '')  # ✅ ADD THIS
        gender = user_info.get('gender', 'Male')  # ✅ ADD THIS

        print(f"✅ User found: {full_name} (ID: {caregiver_id}, Status: {acc_status})")
        print(f"   DOB: {dob}, Gender: {gender}")  # ✅ DEBUG PRINT

        # Store login data for OTP verification
        session['login_data'] = {
            'email': email,
            'caregiver_id': caregiver_id,
            'full_name': full_name,
            'phone_no': phone_no,
            'dob': dob,  # ✅ ADD THIS
            'gender': gender,  # ✅ ADD THIS
            'profile_pic': profile_pic,
            'acc_status': acc_status
        }
        session['auth_flow'] = 'login'
        
        # =================================================================
        # OPTION 1: Always require OTP for login (more secure)
        # =================================================================
        # Send OTP
        otp_success, otp, otp_message = send_otp_email(email)
        
        if otp_success:
            if otp:
                session['stored_otp'] = str(otp)
                print(f"✅ OTP sent and stored: {otp}")
        else:
            print(f"⚠️ OTP send warning: {otp_message}")
        
        session.modified = True
        
        return jsonify({
            'success': True,
            'message': 'Please verify with OTP',
            'requires_verification': True,
            'redirect_url': '/otp?from=login',
            'debug_otp': otp  # Remove in production
        }), 200
        
        # =================================================================
        # OPTION 2: Only require OTP if acc_status == 0 (uncomment to use)
        # =================================================================
        # if acc_status == 0:
        #     # Account not verified - need OTP
        #     otp_success, otp, otp_message = send_otp_email(email)
        #     
        #     if otp_success and otp:
        #         session['stored_otp'] = str(otp)
        #     
        #     session.modified = True
        #     
        #     return jsonify({
        #         'success': True,
        #         'message': 'Please verify your account with OTP',
        #         'requires_verification': True,
        #         'redirect_url': '/otp?from=login'
        #     }), 200
        # 
        # else:
        #     # Account verified - direct login
        #     session['user_data'] = {
        #         'caregiver_id': caregiver_id,
        #         'full_name': full_name,
        #         'email': email,
        #         'phone_no': phone_no,
        #         'profile_pic': profile_pic,
        #         'acc_status': acc_status,
        #         'is_authenticated': True
        #     }
        #     session['is_logged_in'] = True
        #     session.pop('login_data', None)
        #     session.pop('auth_flow', None)
        #     session.modified = True
        #     
        #     return jsonify({
        #         'success': True,
        #         'message': f'Welcome back, {full_name or email}!',
        #         'redirect_url': '/home'
        #     }), 200
        
    except Exception as e:
        print(f"❌ Login Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': 'An unexpected error occurred.'
        }), 500


# =============================================================================
# API: VERIFY OTP
# =============================================================================
@app.route('/api/verify-otp', methods=['POST'])
def api_verify_otp():
    try:
        data = request.get_json()
        entered_otp = data.get('otp', '').strip()
        email = data.get('email', '').strip().lower()
        otp_type = data.get('type', 'signup')
        
        print("\n" + "=" * 60)
        print("🔐 OTP VERIFICATION REQUEST")
        print("=" * 60)
        print(f"Entered OTP: {entered_otp}")
        print(f"Email: {email}")
        print(f"Type: {otp_type}")
        
        signup_data = session.get('signup_data')
        login_data = session.get('login_data')
        forgot_data = session.get('forgot_data')
        stored_otp = session.get('stored_otp')
        auth_flow = session.get('auth_flow', 'signup')
        
        print(f"Session Auth Flow: {auth_flow}")
        print(f"Signup Data: {signup_data is not None}")
        print(f"Login Data: {login_data is not None}")
        print(f"Forgot Data: {forgot_data is not None}")
        print(f"Stored OTP: {stored_otp}")
        
        # Check session
        if not signup_data and not login_data and not forgot_data:
            return jsonify({
                'success': False,
                'message': 'Session expired. Please try again.',
                'redirect_url': '/login'
            }), 400
        
        # Validate OTP format
        if not entered_otp or len(entered_otp) != 4:
            return jsonify({
                'success': False,
                'message': 'Please enter a valid 4-digit OTP'
            }), 400
        
        # Get email from session if not provided
        if not email:
            if signup_data:
                email = signup_data.get('email', '')
            elif login_data:
                email = login_data.get('email', '')
            elif forgot_data:
                email = forgot_data.get('email', '')
        
        # =================================================================
        # VERIFY OTP
        # =================================================================
        is_verified = False
        
        # Method 1: Local verification
        if stored_otp:
            print(f"🔍 Local: {entered_otp} vs {stored_otp}")
            if str(entered_otp) == str(stored_otp):
                is_verified = True
                print("✅ OTP matched locally!")
        
        # Method 2: Django API verification
        if not is_verified:
            print("📤 Trying Django API verification...")
            payloads = [
                {'email': email, 'otp': entered_otp},
                {'email': email, 'otp': entered_otp, 'action': 'verify'},
                {'email': email, 'code': entered_otp},
            ]
            
            for payload in payloads:
                try:
                    response = requests.post(
                        DJANGO_OTP_ENDPOINT,
                        json=payload,
                        headers=DJANGO_HEADERS,
                        timeout=DJANGO_TIMEOUT
                    )
                    
                    if response.status_code in [200, 201]:
                        try:
                            resp_data = response.json()
                            if (resp_data.get('verified') == True or 
                                resp_data.get('success') == True or
                                'success' in str(resp_data.get('message', '')).lower() or
                                'verified' in str(resp_data.get('message', '')).lower()):
                                is_verified = True
                                print("✅ OTP verified via Django API")
                                break
                        except:
                            pass
                except:
                    continue
        
        # OTP verification failed
        if not is_verified:
            return jsonify({
                'success': False,
                'message': 'Invalid OTP. Please try again.'
            }), 400
        
        print("✅ OTP VERIFIED!")
        
        # =================================================================
        # DETERMINE FLOW AND COMPLETE
        # =================================================================
        # Use type from request, fallback to session auth_flow
        actual_flow = otp_type if otp_type in ['signup', 'login', 'forgot-password'] else auth_flow
        
        print(f"📍 Completing flow: {actual_flow}")
        
        # SIGNUP FLOW
        if actual_flow == 'signup' and signup_data:
            return complete_signup(signup_data)
        
        # LOGIN FLOW
        elif actual_flow == 'login' and login_data:
            return complete_login(login_data)
        
        # FORGOT PASSWORD FLOW
        elif actual_flow == 'forgot-password' and forgot_data:
            return complete_forgot_password(forgot_data)
        
        else:
            # Try to determine flow from available data
            if signup_data:
                return complete_signup(signup_data)
            elif login_data:
                return complete_login(login_data)
            elif forgot_data:
                return complete_forgot_password(forgot_data)
            else:
                return jsonify({
                    'success': False,
                    'message': 'Session data not found. Please try again.',
                    'redirect_url': '/login'
                }), 400
        
    except Exception as e:
        print(f"❌ Verify OTP Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': 'An error occurred. Please try again.'
        }), 500


def complete_signup(signup_data):
    """Complete signup after OTP verification - Create caregiver"""
    print("\n👤 CREATING CAREGIVER...")
    
    profile_pic_filename = signup_data.get('profile_pic')
    
    form_data = {
        'full_name': signup_data['full_name'],
        'email': signup_data['email'],
        'phone_no': signup_data['phone_no'],
        'password': signup_data['password'],
        'dob': signup_data['dob'],
        'gender': signup_data['gender'],
        'acc_status': 1
    }
    
    files = {}
    file_handles = []
    
    if profile_pic_filename:
        profile_path = os.path.join(app.config['UPLOAD_FOLDER'], profile_pic_filename)
        if os.path.exists(profile_path):
            try:
                file_obj = open(profile_path, 'rb')
                file_handles.append(file_obj)
                files['profile_pic'] = (profile_pic_filename, file_obj, 'image/jpeg')
            except Exception as e:
                print(f"❌ Error opening profile picture: {e}")
    
    try:
        headers = {'Accept': 'application/json', 'ngrok-skip-browser-warning': 'true'}
        
        response = requests.patch(
            DJANGO_CAREGIVER_ENDPOINT,
            data=form_data,
            files=files if files else None,
            headers=headers,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"Django Response: {response.status_code} - {response.text[:500]}")
        
    except Exception as e:
        print(f"❌ Request Error: {e}")
        return jsonify({'success': False, 'message': f'Failed to create account: {str(e)}'}), 500
    
    finally:
        for file_obj in file_handles:
            try:
                file_obj.close()
            except:
                pass
    
    if response.status_code in [200, 201]:
        try:
            response_data = response.json()
            caregiver_data = response_data.get('data', response_data)
        except:
            caregiver_data = {}
        
        # Clear auth session
        session.pop('signup_data', None)
        session.pop('stored_otp', None)
        session.pop('auth_flow', None)
        
        # Set user session
        session['user_data'] = {
            'caregiver_id': caregiver_data.get('caregiver_id') or caregiver_data.get('id'),
            'full_name': signup_data['full_name'],
            'email': signup_data['email'],
            'phone_no': signup_data['phone_no'],
            'profile_pic': profile_pic_filename,
            'acc_status': 1,
            'is_authenticated': True
        }
        session['is_logged_in'] = True
        session.modified = True
        
        print("🎉 Signup completed successfully!")
        
        return jsonify({
            'success': True,
            'message': 'Account created successfully!',
            'redirect_url': '/background-check'
        }), 200
    
    else:
        error_msg = 'Failed to create account'
        try:
            error_data = response.json()
            if 'error' in error_data:
                error_msg = error_data['error']
            elif 'message' in error_data:
                error_msg = error_data['message']
            elif 'detail' in error_data:
                error_msg = error_data['detail']
            else:
                errors = []
                for field, msgs in error_data.items():
                    if isinstance(msgs, list):
                        errors.append(f"{field}: {msgs[0]}")
                    else:
                        errors.append(f"{field}: {msgs}")
                error_msg = '; '.join(errors) if errors else str(error_data)
        except:
            error_msg = response.text[:200] if response.text else error_msg
        
        return jsonify({'success': False, 'message': error_msg}), 400


def complete_login(login_data):
    """Complete login after OTP verification"""
    print("✅ Completing login after OTP verification...")
    
    # Clear auth session
    session.pop('login_data', None)
    session.pop('stored_otp', None)
    session.pop('auth_flow', None)
    
    # Set user session
    session['user_data'] = {
        'caregiver_id': login_data.get('caregiver_id'),
        'full_name': login_data.get('full_name', ''),
        'email': login_data.get('email'),
        'phone_no': login_data.get('phone_no', ''),
        'dob': login_data.get('dob'),  # ✅ ADD THIS LINE
        'gender': login_data.get('gender'),  # ✅ ADD THIS TOO
        'profile_pic': login_data.get('profile_pic'),
        'acc_status': login_data.get('acc_status', 1),
        'is_authenticated': True
    }
    session['is_logged_in'] = True
    session.modified = True
    
    print("🎉 Login completed successfully!")
    
    return jsonify({
        'success': True,
        'message': 'Login successful!',
        'redirect_url': '/home'
    }), 200


def complete_forgot_password(forgot_data):
    """Complete forgot password - redirect to reset password page"""
    print("✅ OTP verified for password reset")
    
    # Store verified state for reset password page
    session['password_reset_verified'] = True
    session['password_reset_email'] = forgot_data.get('email')
    
    # Clear forgot data
    session.pop('forgot_data', None)
    session.pop('stored_otp', None)
    session.pop('auth_flow', None)
    session.modified = True
    
    return jsonify({
        'success': True,
        'message': 'OTP verified! Please set your new password.',
        'redirect_url': '/reset-password'
    }), 200


# =============================================================================
# API: RESEND OTP
# =============================================================================
@app.route('/api/resend-otp', methods=['POST'])
def api_resend_otp():
    try:
        data = request.get_json() or {}
        email = data.get('email', '').strip().lower()
        
        # Get email from session if not provided
        if not email:
            signup_data = session.get('signup_data')
            login_data = session.get('login_data')
            forgot_data = session.get('forgot_data')
            
            if signup_data:
                email = signup_data.get('email', '')
            elif login_data:
                email = login_data.get('email', '')
            elif forgot_data:
                email = forgot_data.get('email', '')
        
        if not email:
            return jsonify({
                'success': False,
                'message': 'Email not found. Please try again.'
            }), 400
        
        print(f"\n🔄 RESENDING OTP to {email}...")
        
        success, otp, message = send_otp_email(email)
        
        if success:
            if otp:
                session['stored_otp'] = str(otp)
                session.modified = True
                print(f"✅ New OTP stored: {otp}")
            
            return jsonify({
                'success': True,
                'message': f'New OTP sent to {email}',
                'debug_otp': otp  # Remove in production
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': message or 'Failed to resend OTP'
            }), 400
        
    except Exception as e:
        print(f"❌ Resend Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: FORGOT PASSWORD
# =============================================================================
@app.route('/api/forgot-password', methods=['POST'])
def api_forgot_password():
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        
        if not email:
            return jsonify({
                'success': False,
                'message': 'Email is required',
                'errors': {'email': 'Email is required'}
            }), 400
        
        print(f"\n🔑 FORGOT PASSWORD REQUEST: {email}")
        
        # Check if email exists
        try:
            response = requests.get(DJANGO_CAREGIVER_ENDPOINT, headers=DJANGO_HEADERS, timeout=10)
            if response.status_code == 200:
                caregivers = response.json()
                if isinstance(caregivers, list):
                    if not any(c.get('email', '').lower() == email for c in caregivers):
                        return jsonify({
                            'success': False,
                            'message': 'No account found with this email',
                            'errors': {'email': 'No account found with this email'}
                        }), 404
        except Exception as e:
            print(f"⚠️ Email check warning: {e}")
        
        # Send OTP
        success, otp, message = send_otp_email(email)
        
        if success:
            session['forgot_data'] = {'email': email}
            session['auth_flow'] = 'forgot-password'
            
            if otp:
                session['stored_otp'] = str(otp)
            
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'OTP sent to your email',
                'redirect_url': '/otp?from=forgot-password',
                'debug_otp': otp  # Remove in production
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': message
            }), 400
        
    except Exception as e:
        print(f"❌ Forgot Password Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# RESET PASSWORD PAGE
# =============================================================================
@app.route('/reset-password')
def reset_password():
    if not session.get('password_reset_verified'):
        return redirect(url_for('forget_password'))
    return render_template('authPages/reset_password.html')


@app.route('/api/reset-password', methods=['POST'])
def api_reset_password():
    try:
        if not session.get('password_reset_verified'):
            return jsonify({
                'success': False,
                'message': 'Session expired. Please try again.'
            }), 400
        
        data = request.get_json()
        new_password = data.get('password', '')
        confirm_password = data.get('confirmPassword', '')
        email = session.get('password_reset_email')
        
        if not new_password:
            return jsonify({
                'success': False,
                'errors': {'password': 'Password is required'}
            }), 400
        
        if len(new_password) < 6:
            return jsonify({
                'success': False,
                'errors': {'password': 'Password must be at least 6 characters'}
            }), 400
        
        if new_password != confirm_password:
            return jsonify({
                'success': False,
                'errors': {'confirmPassword': 'Passwords do not match'}
            }), 400
        
        # Call Django API to reset password
        response = requests.post(
            DJANGO_FORGOT_PASSWORD_ENDPOINT,
            json={'email': email, 'new_password': new_password},
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        if response.status_code in [200, 201]:
            # Clear reset session
            session.pop('password_reset_verified', None)
            session.pop('password_reset_email', None)
            
            return jsonify({
                'success': True,
                'message': 'Password reset successfully!',
                'redirect_url': '/login'
            }), 200
        else:
            try:
                error_data = response.json()
                error_msg = error_data.get('message', 'Failed to reset password')
            except:
                error_msg = 'Failed to reset password'
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except Exception as e:
        print(f"❌ Reset Password Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# SERVICES OFFERED PAGE (After Additional Info)
# =============================================================================
@app.route('/service-offered')
def service_offered():
    """Services offered page - Final step before home"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('authPages/services_offered.html', user=user)


# =============================================================================
# API: SAVE SERVICES OFFERED (Final Registration Step)
# =============================================================================
@app.route('/api/save-services-offered', methods=['POST'])
def api_save_services_offered():
    """Save services offered to CaregiverDetails table"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        services = data.get('services', [])
        
        if not services or len(services) == 0:
            return jsonify({
                'success': False,
                'message': 'Please select at least one service'
            }), 400
        
        # Convert services list to comma-separated string
        services_str = ', '.join(services)
        
        print(f"\n💼 SAVE SERVICES OFFERED for Caregiver ID: {caregiver_id}")
        print(f"   Services: {services_str}")
        
        # Check if caregiver details exist
        details_exist = False
        try:
            check_response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            details_exist = check_response.status_code == 200
            print(f"   Details exist: {details_exist}")
        except Exception as e:
            print(f"   ⚠️ Error checking details: {e}")
            details_exist = False
        
        # Prepare payload
        update_payload = {
            'services_offered': services_str
        }
        
        if details_exist:
            # UPDATE existing details
            print("   📝 Updating existing details with services...")
            response = requests.put(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                json=update_payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        else:
            # CREATE new details with services
            print("   ✨ Creating new details with services...")
            create_payload = {
                'caregiver': caregiver_id,
                'services_offered': services_str,
                'hours_cnt': 0,
                'experience': 'Not specified',
                'police_chk_status': 'Pending',
                'qualifications': 'To be updated',
                'preferred_work_area': 'Not specified',
                'languages': 'English'
            }
            response = requests.post(
                DJANGO_CAREGIVER_DETAILS_ENDPOINT,
                json=create_payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:500]}")
        
        if response.status_code in [200, 201]:
            # Clear registration session data
            session.pop('uploaded_documents', None)
            session.pop('qa_details', None)
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'Registration completed successfully!'
            }), 200
        else:
            error_msg = 'Failed to save services'
            try:
                error_data = response.json()
                if isinstance(error_data, dict):
                    for field, errors in error_data.items():
                        if isinstance(errors, list) and len(errors) > 0:
                            error_msg = f"{field}: {errors[0]}"
                            break
                        elif isinstance(errors, str):
                            error_msg = f"{field}: {errors}"
                            break
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            print(f"   ❌ Error: {error_msg}")
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Save Services Offered Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500



# =============================================================================
# OTHER ROUTES
# =============================================================================
@app.route('/home')
def home():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('pages/home.html', active_page='home', user=user)



@app.route('/filter')
def filter_page():
    return render_template('pages/filter.html')


@app.route('/my-review')
def my_review():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('pages/My-review.html')


@app.route('/messages')
def messages():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    msgs = [
        {'name': 'Lorri Warf', 'time': 'Nov 17, 2023', 'status': 'active', 'avatar_url': '31'},
        {'name': 'Corina McCoy', 'time': 'Oct 27, 2023', 'status': 'unread', 'avatar_url': '32'},
    ]
    return render_template('pages/message.html', messages=msgs)


@app.route('/chat')
def chat():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('pages/Chat.html', active_page='home')


@app.route('/shifts')
def shifts():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('pages/shifts.html',
                          pending_shifts=[],
                          appointments=[],
                          completed_appointments=[],
                          active_page='shifts')


@app.route('/shift-request')
def shift_request():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('pages/shift_requests.html', active_page='shifts')


@app.route('/Earning')
def Earning():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('pages/Earning.html', active_page='Earnings')


@app.route('/allTransaction')
def All_Transaction():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('pages/AllTransaction.html', active_page='Earnings')


@app.route('/profile')
def profile():
    user = session.get('user_data')

    if not user:
        return redirect(url_for('login'))

    # Create a copy to avoid modifying session directly
    user_data = dict(user)
    
    # Get profile picture
    profile_pic = user_data.get('profile_pic')
    profile_pic_url = user_data.get('profile_pic_url')  # Check if URL already stored

    # If we don't have a URL yet, generate it
    if not profile_pic_url and profile_pic:
        if profile_pic.startswith('/media/'):
            # Django media path - convert to full URL
            profile_pic_url = f"{DJANGO_API_BASE}{profile_pic}"
        elif profile_pic.startswith('http'):
            # Already a full URL
            profile_pic_url = profile_pic
        else:
            # Local Flask upload
            profile_pic_url = url_for('serve_profile_pic', filename=profile_pic)
    
    # Set the URL
    if profile_pic_url:
        user_data['profile_pic_url'] = profile_pic_url
    else:
        # Fallback to UI Avatars
        name = user_data.get('full_name', 'User')
        user_data['profile_pic_url'] = f"https://ui-avatars.com/api/?name={name}&background=667eea&color=fff&size=150"

    print(f"🖼️ Profile Picture URL: {user_data.get('profile_pic_url')}")

    return render_template('profile/profile.html', 
                         active_page='profile', 
                         user=user_data)


@app.route('/edit_profile')
def edit_profile():
    user = session.get('user_data')
    if not user:
        return redirect(url_for('login'))
    
    # Create a copy with all fields
    user_data = dict(user)
    
    # Add profile pic URL if not already set
    profile_pic = user_data.get('profile_pic')
    if profile_pic and not user_data.get('profile_pic_url'):
        if profile_pic.startswith('/media/'):
            user_data['profile_pic_url'] = f"{DJANGO_API_BASE}{profile_pic}"
        elif profile_pic.startswith('http'):
            user_data['profile_pic_url'] = profile_pic
        else:
            user_data['profile_pic_url'] = url_for('serve_profile_pic', filename=profile_pic)
    
    # Ensure all fields exist (even if empty)
    default_fields = {
        'full_name': '',
        'email': '',
        'phone_no': '',
        'emergency_phone': '',
        'dob': '',
        'gender': 'Male',
        'address_line1': '',
        'address_line2': '',
        'country': '',
        'state': '',
        'city': '',
        'pincode': '',
    }
    
    for field, default_value in default_fields.items():
        if field not in user_data:
            user_data[field] = default_value
    
    return render_template('profile/edit_profile.html', 
                         active_page='profile', 
                         user=user_data)

@app.route('/api/update-profile', methods=['POST'])
def api_update_profile():
    """Update caregiver profile"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        print(f"\n📝 UPDATE PROFILE for Caregiver ID: {caregiver_id}")
        
        # Prepare form data
        form_data = {
            'full_name': request.form.get('full_name', '').strip(),
            'dob': request.form.get('dob', ''),
            'phone_no': request.form.get('phone_no', '').strip(),
            'gender': request.form.get('gender', 'Male'),
            'address': request.form.get('address_line1', '').strip(),  # Note: 'address' not 'address_line1'
            'country': request.form.get('country', '').strip(),
            'state': request.form.get('state', '').strip(),
            'city': request.form.get('city', '').strip(),
            'pincode': request.form.get('pincode', '').strip(),
        }
        
        # Handle profile picture
        files = {}
        file_handles = []
        
        if 'profile_pic' in request.files:
            profile_file = request.files['profile_pic']
            if profile_file and profile_file.filename:
                if not allowed_file(profile_file.filename):
                    return jsonify({
                        'success': False,
                        'message': 'Invalid file type. Only PNG, JPG, JPEG, GIF, WEBP are allowed.'
                    }), 400
                
                profile_pic_filename = save_profile_picture(profile_file)
                if profile_pic_filename:
                    profile_path = os.path.join(app.config['UPLOAD_FOLDER'], profile_pic_filename)
                    if os.path.exists(profile_path):
                        try:
                            file_obj = open(profile_path, 'rb')
                            file_handles.append(file_obj)
                            files['profile_pic'] = (profile_pic_filename, file_obj, 'image/jpeg')
                            print(f"✅ Profile pic ready for upload: {profile_pic_filename}")
                        except Exception as e:
                            print(f"❌ Error opening file: {e}")
        
        try:
            headers = {
                'Accept': 'application/json',
                'ngrok-skip-browser-warning': 'true'
            }
            
            # ✅ OPTION 1: Use PATCH with query parameter on caregiver_info endpoint
            update_url = f"{DJANGO_CAREGIVER_ENDPOINT}?id={caregiver_id}"
            print(f"📤 PATCH to: {update_url}")
            
            response = requests.patch(
                update_url,
                data=form_data,
                files=files if files else None,
                headers=headers,
                timeout=DJANGO_TIMEOUT
            )
            
            print(f"📥 Response: {response.status_code}")
            print(f"   Body: {response.text[:500]}")
            
            # If PATCH fails, try PUT on caregiver_details
            if response.status_code not in [200, 201]:
                print(f"❌ PATCH failed, trying PUT on caregiver_details...")
                
                # Close and reopen files for second attempt
                for fh in file_handles:
                    try:
                        fh.close()
                    except:
                        pass
                file_handles = []
                
                # Reopen files
                if files and profile_pic_filename:
                    profile_path = os.path.join(app.config['UPLOAD_FOLDER'], profile_pic_filename)
                    if os.path.exists(profile_path):
                        file_obj = open(profile_path, 'rb')
                        file_handles.append(file_obj)
                        files = {'profile_pic': (profile_pic_filename, file_obj, 'image/jpeg')}
                
                # ✅ OPTION 2: Use PUT on caregiver_details endpoint
                update_url = f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/"
                print(f"📤 PUT to: {update_url}")
                
                response = requests.put(
                    update_url,
                    data=form_data,
                    files=files if files else None,
                    headers=headers,
                    timeout=DJANGO_TIMEOUT
                )
                
                print(f"📥 Response: {response.status_code}")
                print(f"   Body: {response.text[:500]}")
            
        except requests.exceptions.Timeout:
            print("❌ Request timeout")
            return jsonify({'success': False, 'message': 'Server timeout'}), 504
        except requests.exceptions.ConnectionError:
            print("❌ Connection error")
            return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
        except Exception as e:
            print(f"❌ Request Error: {e}")
            return jsonify({'success': False, 'message': str(e)}), 500
        
        finally:
            # Close file handles
            for file_obj in file_handles:
                try:
                    file_obj.close()
                    print("✅ Closed file handle")
                except:
                    pass
        
        # Handle response
        if response.status_code in [200, 201]:
            try:
                response_data = response.json()
                if 'data' in response_data:
                    updated_data = response_data['data']
                else:
                    updated_data = response_data
                print(f"✅ Update successful!")
            except:
                updated_data = {}
            
            # Get updated profile pic
            profile_pic_updated = updated_data.get('profile_pic')
            profile_pic_url = None
            
            if profile_pic_updated:
                if profile_pic_updated.startswith('/media/'):
                    profile_pic_url = f"{DJANGO_API_BASE}{profile_pic_updated}"
                elif profile_pic_updated.startswith('http'):
                    profile_pic_url = profile_pic_updated
                else:
                    profile_pic_url = url_for('serve_profile_pic', filename=profile_pic_updated)
                
                print(f"📸 New profile pic URL: {profile_pic_url}")
            
            # Update session
            session['user_data'].update({
                'full_name': form_data['full_name'],
                'phone_no': form_data['phone_no'],
                'dob': form_data['dob'],
                'gender': form_data['gender'],
                'address': form_data['address'],
                'country': form_data['country'],
                'state': form_data['state'],
                'city': form_data['city'],
                'pincode': form_data['pincode'],
            })
            
            if profile_pic_updated:
                session['user_data']['profile_pic'] = profile_pic_updated
                if profile_pic_url:
                    session['user_data']['profile_pic_url'] = profile_pic_url
            
            session.modified = True
            
            print("✅ Profile updated successfully!")
            
            return jsonify({
                'success': True,
                'message': 'Profile updated successfully!',
                'profile_pic_url': profile_pic_url
            }), 200
        
        else:
            error_msg = 'Failed to update profile'
            try:
                error_data = response.json()
                if 'error' in error_data:
                    error_msg = error_data['error']
                elif 'message' in error_data:
                    error_msg = error_data['message']
                elif 'detail' in error_data:
                    error_msg = error_data['detail']
                else:
                    # Field errors
                    errors = []
                    for field, msgs in error_data.items():
                        if isinstance(msgs, list):
                            errors.append(f"{field}: {msgs[0]}")
                        else:
                            errors.append(f"{field}: {msgs}")
                    if errors:
                        error_msg = '; '.join(errors)
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            print(f"❌ Error: {error_msg}")
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except Exception as e:
        print(f"❌ Update Profile Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': 'An unexpected error occurred'
        }), 500
    
# =============================================================================
# SERVICE I OFFER ROUTES
# =============================================================================
@app.route('/ServiceIOffer')
def ServiceIOffer():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('profile/ServiceIOffer.html', active_page='profile')


@app.route('/api/save-services', methods=['POST'])
def api_save_services():
    """Save caregiver services to CaregiverDetails table"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({
                'success': False,
                'message': 'Not logged in'
            }), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({
                'success': False,
                'message': 'Caregiver ID not found'
            }), 400
        
        data = request.get_json()
        services = data.get('services', [])
        
        if not services or len(services) == 0:
            return jsonify({
                'success': False,
                'message': 'Please select at least one service'
            }), 400
        
        # Convert services list to comma-separated string
        services_str = ', '.join(services)
        
        print(f"\n💼 SAVE SERVICES for Caregiver ID: {caregiver_id}")
        print(f"   Services: {services_str}")
        
        # ✅ STEP 1: Check if caregiver details exist
        details_exist = False
        try:
            check_response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            details_exist = check_response.status_code == 200
            print(f"   Details exist: {details_exist}")
            
        except Exception as e:
            print(f"   ⚠️ Error checking details: {e}")
            details_exist = False
        
        # ✅ STEP 2: Prepare payloads
        update_payload = {
            'services_offered': services_str
        }
        
        # ✅ FIX: Use 'caregiver' (not 'caregiver_id') and provide non-blank values
        create_payload = {
            'caregiver': caregiver_id,  # ✅ Correct field name
            'services_offered': services_str,
            'hours_cnt': 0,
            'experience': 'Not specified',
            'police_chk_status': 'Pending',
            'qualifications': 'To be updated',
            'preferred_work_area': 'Not specified',  # ✅ Cannot be blank
            'languages': 'English'  # ✅ Cannot be blank - default to English
        }
        
        # ✅ STEP 3: UPDATE or CREATE
        if details_exist:
            # UPDATE existing details
            print("   📝 Updating existing details...")
            
            response = requests.put(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                json=update_payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        else:
            # CREATE new details
            print("   ✨ Creating new details...")
            
            response = requests.post(
                f"{DJANGO_API_BASE}/caregiver/caregiver_info/caregiver_details/",
                json=create_payload,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:500]}")
        
        # ✅ STEP 4: Handle response
        if response.status_code in [200, 201]:
            return jsonify({
                'success': True,
                'message': 'Services saved successfully!',
                'redirect_url': '/profile'
            }), 200
        else:
            # Enhanced error message extraction
            error_msg = 'Failed to save services'
            try:
                error_data = response.json()
                if isinstance(error_data, dict):
                    # Extract first error message
                    for field, errors in error_data.items():
                        if isinstance(errors, list) and len(errors) > 0:
                            error_msg = f"{field}: {errors[0]}"
                            break
                        else:
                            error_msg = f"{field}: {errors}"
                            break
            except:
                error_msg = response.text[:200] if response.text else 'Unknown error'
            
            print(f"   ❌ Error: {error_msg}")
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except requests.exceptions.Timeout:
        return jsonify({
            'success': False,
            'message': 'Server timeout. Please try again.'
        }), 504
    except requests.exceptions.ConnectionError:
        return jsonify({
            'success': False,
            'message': 'Cannot connect to server.'
        }), 503
    except Exception as e:
        print(f"❌ Save Services Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': 'An unexpected error occurred'
        }), 500

@app.route('/api/get-services', methods=['GET'])
def api_get_services():
    """Get saved services for current caregiver"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({
                'success': False,
                'message': 'Not logged in'
            }), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({
                'success': False,
                'message': 'Caregiver ID not found'
            }), 400
        
        print(f"\n📖 GET SERVICES for Caregiver ID: {caregiver_id}")
        
        try:
            response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                details = response.json()
                services = details.get('services_offered', '')
                
                print(f"~Found services: {services}")
                
                return jsonify({
                    'success': True,
                    'services': services
                }), 200
            else:
                # No details found yet
                return jsonify({
                    'success': True,
                    'services': ''
                }), 200
        
        except Exception as e:
            print(f"   ⚠️ Error fetching services: {e}")
            return jsonify({
                'success': True,
                'services': ''
            }), 200
        
    except Exception as e:
        print(f"❌ Get Services Error: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/change-language')
def change_language():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    if request.method == 'POST':
        session['language'] = request.form.get('language')
    return render_template('profile/Change_language.html', active_page='profile', current_language=session.get('language', 'en'))

@app.route('/company-guidelines')
def company_guidelines():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('profile/company_guidelines.html', active_page='profile')

@app.route('/company-policy')
def company_policy():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    return render_template('profile/company_policy.html', active_page='profile')

# =============================================================================
# AVAILABILITY API CONFIGURATION
# =============================================================================
DJANGO_AVAILABILITY_ENDPOINT = f"{DJANGO_API_BASE}/communication/api/availability/"

# =============================================================================
# TIME_OFFERING VALUES (Option B)
# =============================================================================
# 0 = Partial BREAK (unavailable for specific hours)
# 1 = Full-day BREAK (unavailable entire day)
# 2 = AVAILABLE (caregiver can work)
# =============================================================================

# =============================================================================
# AVAILABILITY PAGE ROUTES
# =============================================================================
@app.route('/my-availability')
def my_availability():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('profile/my_availability.html', active_page='profile', user=user)


@app.route('/edit-availability')
def edit_availability():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('profile/edit_availability.html', active_page='profile', user=user)


@app.route('/add-break')
def add_break():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('profile/add_break.html', active_page='profile', user=user)



# =============================================================================
# API: GET BREAKS ONLY (for my_availability page)
# =============================================================================
@app.route('/api/breaks', methods=['GET'])
def api_get_breaks():
    """Get only breaks (time_offering = 0 or 1) for logged-in caregiver"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        print(f"\n🚫 GET BREAKS ONLY for Caregiver ID: {caregiver_id}")
        
        try:
            response = requests.get(
                f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                raw_data = response.json()
                
                breaks = []
                for slot in raw_data:
                    time_offering = slot.get('time_offering', 0)
                    
                    # Only include breaks (time_offering 0 or 1)
                    if time_offering in [0, 1]:
                        breaks.append({
                            'id': slot.get('availability_id'),
                            'date': slot.get('date'),
                            'start_time': slot.get('start_time'),
                            'end_time': slot.get('end_time'),
                            'time_offering': time_offering,
                            'is_full_day': time_offering == 1,
                            'type': 'full' if time_offering == 1 else 'partial'
                        })
                
                print(f"   📊 Found {len(breaks)} breaks")
                
                return jsonify({
                    'success': True,
                    'breaks': breaks,
                    'count': len(breaks)
                }), 200
            
            else:
                return jsonify({
                    'success': True,
                    'breaks': [],
                    'count': 0
                }), 200
        
        except Exception as e:
            print(f"   ⚠️ Error: {e}")
            return jsonify({
                'success': True,
                'breaks': [],
                'count': 0
            }), 200
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: GET AVAILABILITY ONLY (time_offering = 2)
# =============================================================================
@app.route('/api/availability-only', methods=['GET'])
def api_get_availability_only():
    """Get only availability (time_offering = 2) for logged-in caregiver"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        print(f"\n✅ GET AVAILABILITY ONLY for Caregiver ID: {caregiver_id}")
        
        try:
            response = requests.get(
                f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                raw_data = response.json()
                
                availability = []
                for slot in raw_data:
                    time_offering = slot.get('time_offering', 0)
                    
                    # Only include availability (time_offering = 2)
                    if time_offering == 2:
                        availability.append({
                            'id': slot.get('availability_id'),
                            'date': slot.get('date'),
                            'start_time': slot.get('start_time'),
                            'end_time': slot.get('end_time'),
                            'time_offering': time_offering,
                            'child_count': slot.get('child_count', 0),
                            'skills': slot.get('skills_display', []),
                            'preferences': slot.get('preferences_display', []),
                            'languages': slot.get('languages_display', []),
                            'services': slot.get('services_display', []),
                        })
                
                print(f"   📊 Found {len(availability)} availability slots")
                
                return jsonify({
                    'success': True,
                    'availability': availability,
                    'count': len(availability)
                }), 200
            
            else:
                return jsonify({
                    'success': True,
                    'availability': [],
                    'count': 0
                }), 200
        
        except Exception as e:
            print(f"   ⚠️ Error: {e}")
            return jsonify({
                'success': True,
                'availability': [],
                'count': 0
            }), 200
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: GET AVAILABILITY BY DATE (for calendar)
# =============================================================================
@app.route('/api/availability/calendar', methods=['GET'])
def api_get_availability_calendar():
    """Get availability formatted for calendar display"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        month = request.args.get('month', datetime.now().month)
        year = request.args.get('year', datetime.now().year)
        
        print(f"\n📅 GET CALENDAR for {month}/{year}, Caregiver ID: {caregiver_id}")
        
        try:
            response = requests.get(
                f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                raw_data = response.json()
                
                # Group by date for calendar
                calendar_data = {}
                for slot in raw_data:
                    date_str = slot.get('date')
                    time_offering = slot.get('time_offering', 0)
                    
                    if date_str:
                        if date_str not in calendar_data:
                            calendar_data[date_str] = []
                        
                        # Determine type based on time_offering
                        if time_offering == 2:
                            slot_type = 'available'
                        elif time_offering == 1:
                            slot_type = 'full-break'
                        else:
                            slot_type = 'partial-break'
                        
                        calendar_data[date_str].append({
                            'id': slot.get('availability_id'),
                            'start_time': slot.get('start_time'),
                            'end_time': slot.get('end_time'),
                            'time_offering': time_offering,
                            'is_full_day': time_offering == 1,
                            'is_available': time_offering == 2,
                            'type': slot_type
                        })
                
                return jsonify({
                    'success': True,
                    'calendar': calendar_data,
                    'month': int(month),
                    'year': int(year)
                }), 200
            
            else:
                return jsonify({
                    'success': True,
                    'calendar': {},
                    'month': int(month),
                    'year': int(year)
                }), 200
        
        except Exception as e:
            print(f"❌ Calendar Error: {e}")
            return jsonify({
                'success': True,
                'calendar': {},
                'month': int(month),
                'year': int(year)
            }), 200
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# HELPER: Delete all entries for a specific date
# =============================================================================
def delete_entries_for_date(caregiver_id, date_str):
    """Delete all availability/break entries for a specific date"""
    try:
        # First get all entries for this date
        response = requests.get(
            f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        if response.status_code == 200:
            entries = response.json()
            deleted_count = 0
            deleted_availability = False
            
            for entry in entries:
                if entry.get('date') == date_str:
                    entry_id = entry.get('availability_id')
                    time_offering = entry.get('time_offering', 0)
                    
                    # Track if we're deleting availability (for restore later)
                    if time_offering == 2:
                        deleted_availability = True
                    
                    # Delete the entry
                    del_response = requests.delete(
                        f"{DJANGO_AVAILABILITY_ENDPOINT}{entry_id}/",
                        headers=DJANGO_HEADERS,
                        timeout=DJANGO_TIMEOUT
                    )
                    
                    if del_response.status_code in [200, 204]:
                        deleted_count += 1
                        print(f"   🗑️ Deleted entry {entry_id} for {date_str}")
            
            return deleted_count, deleted_availability
        
        return 0, False
    
    except Exception as e:
        print(f"   ⚠️ Error deleting entries: {e}")
        return 0, False


# =============================================================================
# HELPER: Get weekly schedule from session
# =============================================================================
def get_availability_for_date(caregiver_id, date_str):
    """Get the default availability for a specific date from weekly schedule"""
    weekly_schedule = session.get('weekly_availability', {})
    
    if not weekly_schedule:
        return None
    
    # Parse date to get day of week
    from datetime import datetime
    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
    day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    day_name = day_names[date_obj.weekday()]
    
    day_data = weekly_schedule.get(day_name, {})
    
    if day_data.get('enabled', False) and day_data.get('slots'):
        return day_data['slots']
    
    return None


# =============================================================================
# API: ADD BREAK (with auto-delete existing entries)
# =============================================================================
@app.route('/api/availability/add-break', methods=['POST'])
def api_add_break():
    """Add a break - auto-deletes existing entries for the date
    - Full day break: Deletes ALL entries, creates ONE full-day break
    - Partial break: Deletes availability, can have multiple partial breaks
    """
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        
        print(f"\n🚫 ADD BREAK for Caregiver ID: {caregiver_id}")
        print(f"   Data: {data}")
        
        start_date = data.get('start_date')
        end_date = data.get('end_date') or start_date
        break_type = data.get('break_type', 'full')
        time_slots = data.get('time_slots', [])
        
        if not start_date:
            return jsonify({'success': False, 'message': 'Start date is required'}), 400
        
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        
        created_count = 0
        deleted_count = 0
        errors = []
        
        current_date = start
        while current_date <= end:
            date_str = current_date.strftime('%Y-%m-%d')
            
            if break_type == 'full':
                # Full day break: Delete ALL existing entries first
                del_count, _ = delete_entries_for_date(caregiver_id, date_str)
                deleted_count += del_count
                
                # Create full-day break
                payload = {
                    'caregiver': caregiver_id,
                    'date': date_str,
                    'start_time': '00:00:00',
                    'end_time': '23:59:59',
                    'time_offering': 1,  # Full-day BREAK
                    'child_count': 1,
                    'child_age_service': None,
                    'skills': [],
                    'preferences_accepted': [],
                    'languages_known': [],
                    'services_offering': []
                }
                
                try:
                    response = requests.post(
                        DJANGO_AVAILABILITY_ENDPOINT,
                        json=payload,
                        headers=DJANGO_HEADERS,
                        timeout=DJANGO_TIMEOUT
                    )
                    
                    if response.status_code in [200, 201]:
                        created_count += 1
                        print(f"   ✅ Created full-day break: {date_str}")
                    else:
                        errors.append(f"{date_str}: {response.text[:100]}")
                        print(f"   ❌ Failed {date_str}: {response.status_code}")
                except Exception as e:
                    errors.append(f"{date_str}: {str(e)}")
            
            else:
                # Partial break: Delete only availability (keep other partial breaks)
                # First, get existing entries
                try:
                    response = requests.get(
                        f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                        headers=DJANGO_HEADERS,
                        timeout=DJANGO_TIMEOUT
                    )
                    
                    if response.status_code == 200:
                        entries = response.json()
                        for entry in entries:
                            if entry.get('date') == date_str:
                                time_offering = entry.get('time_offering', 0)
                                # Delete availability (time_offering=2) or full-day break (time_offering=1)
                                if time_offering in [1, 2]:
                                    entry_id = entry.get('availability_id')
                                    del_response = requests.delete(
                                        f"{DJANGO_AVAILABILITY_ENDPOINT}{entry_id}/",
                                        headers=DJANGO_HEADERS,
                                        timeout=DJANGO_TIMEOUT
                                    )
                                    if del_response.status_code in [200, 204]:
                                        deleted_count += 1
                                        print(f"   🗑️ Deleted entry {entry_id} for {date_str}")
                except Exception as e:
                    print(f"   ⚠️ Error checking entries: {e}")
                
                # Create partial break(s)
                if not time_slots:
                    time_slots = [{'start_time': '09:00:00', 'end_time': '17:00:00'}]
                
                for slot in time_slots:
                    start_time = slot.get('start_time', '09:00:00')
                    end_time = slot.get('end_time', '17:00:00')
                    
                    if len(start_time) == 5:
                        start_time += ':00'
                    if len(end_time) == 5:
                        end_time += ':00'
                    
                    payload = {
                        'caregiver': caregiver_id,
                        'date': date_str,
                        'start_time': start_time,
                        'end_time': end_time,
                        'time_offering': 0,  # Partial BREAK
                        'child_count': 1,
                        'child_age_service': None,
                        'skills': [],
                        'preferences_accepted': [],
                        'languages_known': [],
                        'services_offering': []
                    }
                    
                    try:
                        response = requests.post(
                            DJANGO_AVAILABILITY_ENDPOINT,
                            json=payload,
                            headers=DJANGO_HEADERS,
                            timeout=DJANGO_TIMEOUT
                        )
                        
                        if response.status_code in [200, 201]:
                            created_count += 1
                            print(f"   ✅ Created partial break: {date_str} {start_time}-{end_time}")
                        else:
                            errors.append(f"{date_str}: {response.text[:100]}")
                            print(f"   ❌ Failed {date_str}: {response.status_code}")
                    except Exception as e:
                        errors.append(f"{date_str}: {str(e)}")
            
            current_date += timedelta(days=1)
        
        if created_count > 0:
            msg = f'Break added successfully! ({created_count} created'
            if deleted_count > 0:
                msg += f', {deleted_count} replaced'
            msg += ')'
            
            return jsonify({
                'success': True,
                'message': msg,
                'created_count': created_count,
                'deleted_count': deleted_count
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': 'Failed to add break',
                'errors': errors[:5]
            }), 400
        
    except Exception as e:
        print(f"❌ Add Break Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: SAVE WEEKLY AVAILABILITY (with auto-delete existing entries)
# =============================================================================
@app.route('/api/availability/save-weekly', methods=['POST'])
def api_save_weekly_availability():
    """Save weekly availability schedule
    Auto-deletes existing entries before creating new ones
    """
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        schedule = data.get('schedule', {})
        
        print(f"\n✅ SAVE WEEKLY AVAILABILITY for Caregiver ID: {caregiver_id}")
        print(f"   Schedule: {schedule}")
        
        # Store schedule in session for auto-restore
        session['weekly_availability'] = schedule
        session.modified = True
        
        day_mapping = {
            'Monday': 0, 'Tuesday': 1, 'Wednesday': 2, 'Thursday': 3,
            'Friday': 4, 'Saturday': 5, 'Sunday': 6
        }
        
        today = datetime.now()
        created_count = 0
        deleted_count = 0
        errors = []
        
        # Generate availability entries for next 4 weeks
        for week in range(4):
            for day_name, day_data in schedule.items():
                if not day_data.get('enabled', False):
                    continue
                
                target_weekday = day_mapping.get(day_name, 0)
                days_ahead = target_weekday - today.weekday()
                if days_ahead <= 0:
                    days_ahead += 7
                days_ahead += (week * 7)
                
                target_date = today + timedelta(days=days_ahead)
                date_str = target_date.strftime('%Y-%m-%d')
                
                # Delete existing entries for this date (except partial breaks)
                try:
                    response = requests.get(
                        f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                        headers=DJANGO_HEADERS,
                        timeout=DJANGO_TIMEOUT
                    )
                    
                    if response.status_code == 200:
                        entries = response.json()
                        has_break = False
                        
                        for entry in entries:
                            if entry.get('date') == date_str:
                                time_offering = entry.get('time_offering', 0)
                                
                                # If there's a break, don't add availability
                                if time_offering in [0, 1]:
                                    has_break = True
                                    break
                                
                                # Delete existing availability
                                if time_offering == 2:
                                    entry_id = entry.get('availability_id')
                                    del_response = requests.delete(
                                        f"{DJANGO_AVAILABILITY_ENDPOINT}{entry_id}/",
                                        headers=DJANGO_HEADERS,
                                        timeout=DJANGO_TIMEOUT
                                    )
                                    if del_response.status_code in [200, 204]:
                                        deleted_count += 1
                        
                        # Skip if there's already a break
                        if has_break:
                            print(f"   ⏭️ Skipping {date_str} - break exists")
                            continue
                
                except Exception as e:
                    print(f"   ⚠️ Error checking entries: {e}")
                
                # Create availability entries
                for slot in day_data.get('slots', []):
                    start_time = slot.get('start', '09:00')
                    end_time = slot.get('end', '17:00')
                    
                    if len(start_time) == 5:
                        start_time += ':00'
                    if len(end_time) == 5:
                        end_time += ':00'
                    
                    payload = {
                        'caregiver': caregiver_id,
                        'date': date_str,
                        'start_time': start_time,
                        'end_time': end_time,
                        'time_offering': 2,  # AVAILABLE
                        'child_count': 1,
                        'child_age_service': '1-3 years',
                        'skills': [],
                        'preferences_accepted': [],
                        'languages_known': ['english'],
                        'services_offering': []
                    }
                    
                    try:
                        response = requests.post(
                            DJANGO_AVAILABILITY_ENDPOINT,
                            json=payload,
                            headers=DJANGO_HEADERS,
                            timeout=DJANGO_TIMEOUT
                        )
                        
                        if response.status_code in [200, 201]:
                            created_count += 1
                            print(f"   ✅ Created availability: {date_str} {start_time}-{end_time}")
                        else:
                            print(f"   ⚠️ Failed {date_str}: {response.status_code}")
                            errors.append(f"{date_str}: {response.text[:100]}")
                    except Exception as e:
                        errors.append(f"{date_str}: {str(e)}")
        
        if created_count > 0:
            return jsonify({
                'success': True,
                'message': f'Availability saved! ({created_count} slots created for next 4 weeks)',
                'created_count': created_count,
                'deleted_count': deleted_count
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': 'Failed to create availability slots. Some dates may have breaks.',
                'errors': errors[:5]
            }), 400
        
    except Exception as e:
        print(f"❌ Save Weekly Availability Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: DELETE AVAILABILITY/BREAK (with auto-restore)
# =============================================================================
@app.route('/api/availability/<int:availability_id>', methods=['DELETE'])
def api_delete_availability(availability_id):
    """Delete entry and auto-restore availability if deleting a break"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        
        print(f"\n🗑️ DELETE ENTRY ID: {availability_id}")
        
        # First, get the entry details to know what we're deleting
        entry_date = None
        entry_time_offering = None
        
        try:
            response = requests.get(
                f"{DJANGO_AVAILABILITY_ENDPOINT}{availability_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                entry = response.json()
                entry_date = entry.get('date')
                entry_time_offering = entry.get('time_offering', 0)
                print(f"   Entry: {entry_date}, time_offering: {entry_time_offering}")
        except Exception as e:
            print(f"   ⚠️ Could not get entry details: {e}")
        
        # Delete the entry
        response = requests.delete(
            f"{DJANGO_AVAILABILITY_ENDPOINT}{availability_id}/",
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"   Response: {response.status_code}")
        
        if response.status_code in [200, 204]:
            result = {
                'success': True,
                'message': 'Deleted successfully'
            }
            
            # Auto-restore availability if we deleted a break
            if entry_time_offering in [0, 1] and entry_date and caregiver_id:
                # Check if there are other breaks remaining
                try:
                    check_response = requests.get(
                        f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                        headers=DJANGO_HEADERS,
                        timeout=DJANGO_TIMEOUT
                    )
                    
                    if check_response.status_code == 200:
                        remaining = check_response.json()
                        has_other_breaks = any(
                            e.get('date') == entry_date and e.get('time_offering') in [0, 1]
                            for e in remaining
                        )
                        
                        # Only restore if no other breaks exist
                        if not has_other_breaks:
                            slots = get_availability_for_date(caregiver_id, entry_date)
                            
                            if slots:
                                print(f"   🔄 Restoring availability for {entry_date}")
                                restored = 0
                                
                                for slot in slots:
                                    start_time = slot.get('start', '09:00')
                                    end_time = slot.get('end', '17:00')
                                    
                                    if len(start_time) == 5:
                                        start_time += ':00'
                                    if len(end_time) == 5:
                                        end_time += ':00'
                                    
                                    payload = {
                                        'caregiver': caregiver_id,
                                        'date': entry_date,
                                        'start_time': start_time,
                                        'end_time': end_time,
                                        'time_offering': 2,
                                        'child_count': 1,
                                        'child_age_service': '1-3 years',
                                        'skills': [],
                                        'preferences_accepted': [],
                                        'languages_known': ['english'],
                                        'services_offering': []
                                    }
                                    
                                    restore_response = requests.post(
                                        DJANGO_AVAILABILITY_ENDPOINT,
                                        json=payload,
                                        headers=DJANGO_HEADERS,
                                        timeout=DJANGO_TIMEOUT
                                    )
                                    
                                    if restore_response.status_code in [200, 201]:
                                        restored += 1
                                
                                if restored > 0:
                                    result['message'] = f'Break deleted & availability restored'
                                    result['restored'] = True
                                    print(f"   ✅ Restored {restored} availability slots")
                
                except Exception as e:
                    print(f"   ⚠️ Could not restore availability: {e}")
            
            return jsonify(result), 200
        
        elif response.status_code == 404:
            return jsonify({
                'success': False,
                'message': 'Item not found'
            }), 404
        
        else:
            return jsonify({
                'success': False,
                'message': 'Failed to delete'
            }), 400
        
    except Exception as e:
        print(f"❌ Delete Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: GET ALL AVAILABILITY (simplified for display)
# =============================================================================
@app.route('/api/availability', methods=['GET'])
def api_get_availability():
    """Get availability with single status per date (priority-based)"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        print(f"\n📅 GET AVAILABILITY for Caregiver ID: {caregiver_id}")
        
        try:
            response = requests.get(
                f"{DJANGO_AVAILABILITY_ENDPOINT}?caregiver_id={caregiver_id}",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            print(f"📥 Django Response: {response.status_code}")
            
            if response.status_code == 200:
                raw_data = response.json()
                
                # Group by date
                by_date = {}
                for slot in raw_data:
                    date_str = slot.get('date')
                    if date_str not in by_date:
                        by_date[date_str] = []
                    
                    by_date[date_str].append({
                        'id': slot.get('availability_id'),
                        'date': date_str,
                        'start_time': slot.get('start_time'),
                        'end_time': slot.get('end_time'),
                        'time_offering': slot.get('time_offering', 0),
                        'child_count': slot.get('child_count', 0),
                    })
                
                # Create simplified response with priority
                all_items = []
                for date_str, entries in by_date.items():
                    # Determine priority status
                    has_full_break = any(e['time_offering'] == 1 for e in entries)
                    has_partial_break = any(e['time_offering'] == 0 for e in entries)
                    has_available = any(e['time_offering'] == 2 for e in entries)
                    
                    if has_full_break:
                        status = 'full-break'
                        time_offering = 1
                        is_full_day = True
                    elif has_partial_break:
                        status = 'partial-break'
                        time_offering = 0
                        is_full_day = False
                    elif has_available:
                        status = 'available'
                        time_offering = 2
                        is_full_day = False
                    else:
                        continue
                    
                    # Get all entries for this date
                    date_entries = [e for e in entries if e['time_offering'] == time_offering]
                    
                    all_items.append({
                        'date': date_str,
                        'status': status,
                        'time_offering': time_offering,
                        'is_full_day': is_full_day,
                        'entries': date_entries,
                        'entry_count': len(date_entries)
                    })
                
                print(f"   📊 Processed {len(all_items)} dates")
                
                return jsonify({
                    'success': True,
                    'availability': all_items,
                    'count': len(all_items)
                }), 200
            
            elif response.status_code == 404:
                return jsonify({
                    'success': True,
                    'availability': [],
                    'count': 0
                }), 200
            
            else:
                return jsonify({
                    'success': False,
                    'message': 'Failed to fetch availability'
                }), 400
        
        except requests.exceptions.Timeout:
            return jsonify({'success': False, 'message': 'Server timeout'}), 504
        except requests.exceptions.ConnectionError:
            return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API: UPDATE AVAILABILITY/BREAK
# =============================================================================
@app.route('/api/availability/<int:availability_id>', methods=['PUT', 'PATCH'])
def api_update_availability(availability_id):
    """Update a specific availability or break slot"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        data = request.get_json()
        
        print(f"\n📝 UPDATE AVAILABILITY/BREAK ID: {availability_id}")
        print(f"   Data: {data}")
        
        response = requests.patch(
            f"{DJANGO_AVAILABILITY_ENDPOINT}{availability_id}/",
            json=data,
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"   Response: {response.status_code}")
        
        if response.status_code in [200, 201]:
            return jsonify({
                'success': True,
                'message': 'Updated successfully',
                'data': response.json()
            }), 200
        
        else:
            error_msg = 'Failed to update'
            try:
                error_msg = response.json()
            except:
                pass
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except Exception as e:
        print(f"❌ Update Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# PAYMENT API CONFIGURATION
# =============================================================================
DJANGO_SINGLE_PAYMENT_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/caregiver_payment/"

# =============================================================================
# PAYMENT PAGE ROUTES
# =============================================================================
@app.route('/bank-account-details')
def bank_account_details():
    """Display list of saved payment methods"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('profile/bank_accounts_details.html', active_page='profile', user=user)


@app.route('/add-bank-account')
def add_bank_account():
    """Add new payment method page"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('profile/add_bank_detail.html', active_page='profile', user=user)


@app.route('/edit-payment-method')
def edit_payment_method():
    """Edit existing payment method page"""
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    payment_id = request.args.get('id')
    if not payment_id:
        return redirect(url_for('bank_account_details'))
    
    user = session.get('user_data', {})
    return render_template('profile/edit_payment_details.html', 
                         active_page='profile', 
                         user=user,
                         payment_id=payment_id)


# =============================================================================
# API: GET ALL PAYMENT METHODS
# =============================================================================
@app.route('/api/payment-methods', methods=['GET'])
def api_get_payment_methods():
    """Get all payment methods for logged-in caregiver"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        print(f"\n💳 GET PAYMENT METHODS for Caregiver ID: {caregiver_id}")
        
        try:
            response = requests.get(
                f"{DJANGO_CAREGIVER_PAYMENTS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            print(f"📥 Django Response: {response.status_code}")
            print(f"   Body: {response.text[:300]}")
            
            if response.status_code == 200:
                payments = response.json()
                
                # Handle if response is a dict with data key
                if isinstance(payments, dict):
                    payments = payments.get('data', payments.get('payments', []))
                
                if not isinstance(payments, list):
                    payments = [payments] if payments else []
                
                # Mask card numbers for security
                for payment in payments:
                    if payment.get('card_number'):
                        card_num = str(payment['card_number'])
                        if len(card_num) >= 8:
                            payment['card_number_masked'] = f"{card_num[:4]}-XXXX-XXXX-{card_num[-4:]}"
                        else:
                            payment['card_number_masked'] = "XXXX-XXXX-XXXX-XXXX"
                    # Never return CVV
                    payment['cvv'] = '***'
                
                return jsonify({
                    'success': True,
                    'payments': payments,
                    'count': len(payments)
                }), 200
            
            elif response.status_code == 404:
                # No payment methods found - return empty list
                return jsonify({
                    'success': True,
                    'payments': [],
                    'count': 0
                }), 200
            
            else:
                return jsonify({
                    'success': False,
                    'message': 'Failed to fetch payment methods'
                }), 400
        
        except requests.exceptions.Timeout:
            return jsonify({'success': False, 'message': 'Server timeout'}), 504
        except requests.exceptions.ConnectionError:
            return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: GET SINGLE PAYMENT METHOD
# =============================================================================
@app.route('/api/payment-method/<int:payment_id>', methods=['GET'])
def api_get_payment_method(payment_id):
    """Get single payment method by ID"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        print(f"\n💳 GET PAYMENT METHOD ID: {payment_id}")
        
        response = requests.get(
            f"{DJANGO_SINGLE_PAYMENT_ENDPOINT}{payment_id}/",
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:300]}")
        
        if response.status_code == 200:
            payment = response.json()
            
            # Handle nested data
            if isinstance(payment, dict) and 'data' in payment:
                payment = payment['data']
            
            # Mask card number
            if payment.get('card_number'):
                card_num = str(payment['card_number'])
                if len(card_num) >= 8:
                    payment['card_number_masked'] = f"{card_num[:4]}-XXXX-XXXX-{card_num[-4:]}"
                else:
                    payment['card_number_masked'] = "XXXX-XXXX-XXXX-XXXX"
            
            # Never return CVV
            payment['cvv'] = '***'
            
            return jsonify({
                'success': True,
                'payment': payment
            }), 200
        
        elif response.status_code == 404:
            return jsonify({
                'success': False,
                'message': 'Payment method not found'
            }), 404
        
        else:
            return jsonify({
                'success': False,
                'message': 'Failed to fetch payment method'
            }), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: ADD PAYMENT METHOD
# =============================================================================
@app.route('/api/add-payment-method', methods=['POST'])
def api_add_payment_method():
    """Add new payment method"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        caregiver_id = user.get('caregiver_id')
        if not caregiver_id:
            return jsonify({'success': False, 'message': 'Caregiver ID not found'}), 400
        
        data = request.get_json()
        
        print(f"\n💳 ADD PAYMENT METHOD for Caregiver ID: {caregiver_id}")
        print(f"   Data: {data}")
        
        # Validate required fields
        if not data.get('card_name'):
            return jsonify({'success': False, 'message': 'Name on card is required'}), 400
        
        if not data.get('card_number'):
            return jsonify({'success': False, 'message': 'Card number is required'}), 400
        
        if not data.get('expiry_date'):
            return jsonify({'success': False, 'message': 'Expiry date is required'}), 400
        
        if not data.get('cvv'):
            return jsonify({'success': False, 'message': 'CVV is required'}), 400
        
        # Clean card number (remove dashes and spaces)
        card_number = data.get('card_number', '').replace('-', '').replace(' ', '')
        
        # Validate card number
        if not card_number.isdigit() or len(card_number) < 13 or len(card_number) > 16:
            return jsonify({'success': False, 'message': 'Invalid card number. Must be 13-16 digits.'}), 400
        
        # Validate CVV
        cvv = data.get('cvv', '').replace(' ', '')
        if not cvv.isdigit() or len(cvv) != 3:
            return jsonify({'success': False, 'message': 'CVV must be 3 digits'}), 400
        
        # Validate expiry date format (MM/YY)
        expiry_date = data.get('expiry_date', '')
        if '/' not in expiry_date:
            return jsonify({'success': False, 'message': 'Expiry date must be in MM/YY format'}), 400
        
        # Prepare payload (use correct field names from model)
        payload = {
            'caregiver_id': caregiver_id,
            'card_name': data.get('card_name'),
            'card_number': card_number,
            'expiry_date': expiry_date,
            'cvv': cvv,
            'set_primary': data.get('set_primary', False)
        }
        
        print(f"   Payload: {payload}")
        
        response = requests.post(
            f"{DJANGO_CAREGIVER_PAYMENTS_ENDPOINT}{caregiver_id}/",
            json=payload,
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:500]}")
        
        if response.status_code in [200, 201]:
            return jsonify({
                'success': True,
                'message': 'Payment method added successfully!',
                'redirect_url': '/bank-account-details'
            }), 200
        
        else:
            error_msg = 'Failed to add payment method'
            try:
                error_data = response.json()
                if isinstance(error_data, dict):
                    # Extract first error
                    for field, errors in error_data.items():
                        if isinstance(errors, list) and len(errors) > 0:
                            error_msg = f"{field}: {errors[0]}"
                            break
                        elif isinstance(errors, str):
                            error_msg = f"{field}: {errors}"
                            break
                    else:
                        error_msg = error_data.get('error') or error_data.get('message') or str(error_data)
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            print(f"   ❌ Error: {error_msg}")
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: UPDATE PAYMENT METHOD
# =============================================================================
@app.route('/api/update-payment-method/<int:payment_id>', methods=['PUT', 'PATCH'])
def api_update_payment_method(payment_id):
    """Update existing payment method"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        data = request.get_json()
        
        print(f"\n💳 UPDATE PAYMENT METHOD ID: {payment_id}")
        print(f"   Data: {data}")
        
        # Prepare payload (only include fields that were sent)
        payload = {}
        
        if 'card_name' in data and data['card_name']:
            payload['card_name'] = data['card_name']
        
        if 'expiry_date' in data and data['expiry_date']:
            expiry_date = data['expiry_date']
            if '/' not in expiry_date:
                return jsonify({'success': False, 'message': 'Expiry date must be in MM/YY format'}), 400
            payload['expiry_date'] = expiry_date
        
        if 'cvv' in data and data['cvv']:
            cvv = str(data['cvv']).replace(' ', '')
            if cvv != '***':  # Don't update if masked value
                if not cvv.isdigit() or len(cvv) != 3:
                    return jsonify({'success': False, 'message': 'CVV must be 3 digits'}), 400
                payload['cvv'] = cvv
        
        if 'set_primary' in data:
            payload['set_primary'] = data['set_primary']
        
        print(f"   Payload: {payload}")
        
        if not payload:
            return jsonify({'success': False, 'message': 'No data to update'}), 400
        
        response = requests.put(
            f"{DJANGO_SINGLE_PAYMENT_ENDPOINT}{payment_id}/",
            json=payload,
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"📥 Django Response: {response.status_code}")
        print(f"   Body: {response.text[:300]}")
        
        if response.status_code in [200, 201]:
            return jsonify({
                'success': True,
                'message': 'Payment method updated successfully!',
                'redirect_url': '/bank-account-details'
            }), 200
        
        else:
            error_msg = 'Failed to update payment method'
            try:
                error_data = response.json()
                error_msg = error_data.get('error') or error_data.get('message') or str(error_data)
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: DELETE PAYMENT METHOD
# =============================================================================
@app.route('/api/delete-payment-method/<int:payment_id>', methods=['DELETE'])
def api_delete_payment_method(payment_id):
    """Delete payment method"""
    try:
        user = session.get('user_data')
        if not user:
            return jsonify({'success': False, 'message': 'Not logged in'}), 401
        
        print(f"\n💳 DELETE PAYMENT METHOD ID: {payment_id}")
        
        response = requests.delete(
            f"{DJANGO_SINGLE_PAYMENT_ENDPOINT}{payment_id}/",
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"📥 Django Response: {response.status_code}")
        
        if response.status_code in [200, 204]:
            return jsonify({
                'success': True,
                'message': 'Payment method deleted successfully!',
                'redirect_url': '/bank-account-details'
            }), 200
        
        elif response.status_code == 404:
            return jsonify({
                'success': False,
                'message': 'Payment method not found'
            }), 404
        
        else:
            error_msg = 'Failed to delete payment method'
            try:
                error_data = response.json()
                error_msg = error_data.get('error') or error_data.get('message') or error_msg
            except:
                pass
            
            return jsonify({
                'success': False,
                'message': error_msg
            }), 400
        
    except requests.exceptions.Timeout:
        return jsonify({'success': False, 'message': 'Server timeout'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
    except Exception as e:
        print(f"❌ Error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500




# =============================================================================
# RUN APPLICATION
# =============================================================================
if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("🏥 CAREGIVER FLASK APPLICATION")
    print("=" * 60)
    print(f"Django API:      {DJANGO_API_BASE}")
    print(f"Login Endpoint:  {DJANGO_LOGIN_ENDPOINT}")
    print(f"OTP Endpoint:    {DJANGO_OTP_ENDPOINT}")
    print(f"Caregiver:       {DJANGO_CAREGIVER_ENDPOINT}")
    print("=" * 60 + "\n")
    
    test_django_connection()
    
    app.run(debug=True, port=5003, host='0.0.0.0')