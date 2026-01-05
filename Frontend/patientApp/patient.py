from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from flask_cors import CORS
import requests
import os
from datetime import timedelta, datetime
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

CORS(app, supports_credentials=True)

# =============================================================================
# DJANGO API CONFIGURATION
# =============================================================================
DJANGO_API_BASE = os.getenv('DJANGO_API_URL', 'http://127.0.0.1:8000')

# Patient endpoints
DJANGO_PATIENT_ENDPOINT = f"{DJANGO_API_BASE}/patients/patient_info/"
DJANGO_PATIENT_SPECIFIC_ENDPOINT = f"{DJANGO_API_BASE}/patients/patient_specific_info/"
DJANGO_PATIENT_LOGIN_ENDPOINT = f"{DJANGO_API_BASE}/patients/patients_login/"
DJANGO_FORGOT_PASSWORD_ENDPOINT = f"{DJANGO_API_BASE}/patients/patients_forgot_password/"
DJANGO_OTP_ENDPOINT = f"{DJANGO_API_BASE}/otp_verification/"
DJANGO_MEMBER_ENDPOINT = f"{DJANGO_API_BASE}/patients/member_details/"

# Caregiver endpoints
DJANGO_CAREGIVER_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/"
DJANGO_CAREGIVER_DETAILS_ENDPOINT = f"{DJANGO_API_BASE}/caregiver/caregiver_info/caregiver_details/"

DJANGO_TIMEOUT = 30

DJANGO_HEADERS = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'ngrok-skip-browser-warning': 'true'
}


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
def calculate_age(dob_string):
    """Calculate age from date of birth string"""
    try:
        dob = datetime.strptime(dob_string, '%Y-%m-%d')
        today = datetime.today()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        return age
    except:
        return None


def validate_signup_data(data):
    """Validate signup form data"""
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
    
    mobile = data.get('mobile', '').strip()
    mobile_digits = ''.join([c for c in mobile if c.isdigit()])
    if not mobile:
        errors['mobile'] = 'Mobile number is required'
    elif len(mobile_digits) < 10:
        errors['mobile'] = 'Mobile number must be at least 10 digits'
    elif len(mobile_digits) > 15:
        errors['mobile'] = 'Mobile number must not exceed 15 digits'
    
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
        elif age > 120:
            errors['dob'] = 'Please enter a valid date of birth'
        elif age < 0:
            errors['dob'] = 'Date of birth cannot be in the future'
    
    return errors


def send_otp_email(email):
    """
    Send OTP to email via Django API
    Returns: (success: bool, otp: str|None, message: str)
    """
    try:
        print(f"\n📤 SENDING OTP to: {email}")
        
        response = requests.post(
            DJANGO_OTP_ENDPOINT,
            json={
                'email': email,
                'action': 'send'
            },
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"   Response Status: {response.status_code}")
        print(f"   Response Body: {response.text[:500]}")
        
        if response.status_code in [200, 201]:
            try:
                data = response.json()
                print(f"   📦 Parsed Data: {data}")
                
                # Try to extract OTP from various possible fields
                otp = None
                possible_fields = ['otp', 'code', 'OTP', 'Code']
                
                for field in possible_fields:
                    if field in data and data[field]:
                        otp = data[field]
                        break
                
                # Check nested data
                if not otp and 'data' in data:
                    nested = data['data']
                    if isinstance(nested, dict):
                        for field in possible_fields:
                            if field in nested and nested[field]:
                                otp = nested[field]
                                break
                
                message = data.get('message', 'OTP sent successfully')
                
                if otp:
                    otp_str = str(otp).strip()
                    print(f"   📧 OTP Found: {otp_str}")
                    
                    # Validate OTP format
                    if otp_str.isdigit() and len(otp_str) >= 4:
                        otp_str = otp_str[:4]  # Take first 4 digits
                        print(f"   ✅ Valid OTP: {otp_str}")
                        return True, otp_str, message
                    else:
                        print(f"   ⚠️ Invalid OTP format: {otp_str}")
                        return True, None, message
                else:
                    print(f"   ⚠️ No OTP in response - Django will verify")
                    return True, None, message
                    
            except ValueError as e:
                print(f"   ⚠️ JSON parse error: {e}")
                return True, None, 'OTP sent successfully'
        else:
            try:
                error_data = response.json()
                error_msg = error_data.get('message') or error_data.get('error', 'Failed to send OTP')
            except:
                error_msg = f'Failed to send OTP (Status: {response.status_code})'
            
            print(f"   ❌ Error: {error_msg}")
            return False, None, error_msg
                
    except requests.exceptions.Timeout:
        print("   ❌ Timeout")
        return False, None, 'Server timeout - please try again'
    except requests.exceptions.ConnectionError:
        print("   ❌ Connection error")
        return False, None, 'Cannot connect to server'
    except Exception as e:
        print(f"❌ OTP Error: {e}")
        import traceback
        traceback.print_exc()
        return False, None, str(e)


def verify_otp_with_django(email, otp):
    """
    Verify OTP via Django API
    Returns: (verified: bool, message: str)
    """
    try:
        print(f"\n🔐 DJANGO OTP VERIFICATION")
        print(f"   Email: {email}")
        print(f"   OTP: {otp}")
        
        response = requests.post(
            DJANGO_OTP_ENDPOINT,
            json={
                'email': email,
                'otp': otp,
                'action': 'verify'
            },
            headers=DJANGO_HEADERS,
            timeout=15
        )
        
        print(f"   Response Status: {response.status_code}")
        print(f"   Response Body: {response.text[:300]}")
        
        # Handle different status codes
        if response.status_code == 200:
            try:
                resp_data = response.json()
                print(f"   Parsed: {resp_data}")
                
                # Check explicit verification fields
                if resp_data.get('verified') is True:
                    return True, resp_data.get('message', 'OTP verified')
                
                if resp_data.get('success') is True:
                    return True, resp_data.get('message', 'OTP verified')
                
                if resp_data.get('status') == 'verified':
                    return True, resp_data.get('message', 'OTP verified')
                
                if resp_data.get('valid') is True:
                    return True, resp_data.get('message', 'OTP verified')
                
                # Check message for success keywords
                message = str(resp_data.get('message', '')).lower()
                success_indicators = [
                    'verified successfully',
                    'otp verified',
                    'verification successful',
                    'successfully verified',
                    'correct otp',
                    'otp is correct',
                    'valid otp',
                    'otp is valid',
                    'verified',
                    'success'
                ]
                
                for indicator in success_indicators:
                    if indicator in message:
                        print(f"   ✅ Success indicator found: '{indicator}'")
                        return True, resp_data.get('message', 'OTP verified')
                
                # If 200 but no clear indicator, might still be success
                # Some APIs just return 200 with any message for success
                if 'invalid' not in message and 'wrong' not in message and 'incorrect' not in message and 'expired' not in message:
                    print(f"   ⚠️ Assuming success (200 status, no failure keywords)")
                    return True, resp_data.get('message', 'OTP verified')
                
                print(f"   ❌ No success indicator found")
                return False, resp_data.get('message', 'Verification failed')
                
            except ValueError:
                # If we can't parse JSON but got 200, assume success
                print(f"   ⚠️ Cannot parse JSON, assuming success (200 status)")
                return True, 'OTP verified'
        
        elif response.status_code == 400:
            try:
                error_data = response.json()
                error_msg = error_data.get('message') or error_data.get('error', 'Invalid OTP')
            except:
                error_msg = 'Invalid OTP'
            
            print(f"   ❌ Verification failed (400): {error_msg}")
            return False, error_msg
        
        else:
            print(f"   ❌ Unexpected status: {response.status_code}")
            return False, f'Server error ({response.status_code})'
            
    except requests.exceptions.Timeout:
        print("   ❌ Timeout")
        return False, 'Verification timeout'
    except requests.exceptions.ConnectionError:
        print("   ❌ Connection error")
        return False, 'Cannot connect to server'
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False, str(e)


def test_django_connection():
    """Test Django API connection"""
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


def fetch_caregivers(filter_params=None, limit=20):
    """Fetch caregivers from Django API with optional filters and full details"""
    try:
        print(f"\n📥 Fetching caregivers with filters: {filter_params}")
        
        response = requests.get(
            DJANGO_CAREGIVER_ENDPOINT,
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"   Response Status: {response.status_code}")
        
        if response.status_code != 200:
            print(f"   ❌ Failed: {response.status_code}")
            return _get_mock_caregivers(limit)
        
        caregivers = response.json()
        
        if isinstance(caregivers, dict):
            caregivers = caregivers.get('data', caregivers.get('caregivers', []))
        
        if not isinstance(caregivers, list):
            caregivers = [caregivers] if caregivers else []
        
        # Filter active caregivers only
        active_caregivers = [
            c for c in caregivers 
            if c.get('acc_status', 0) == 1
        ]
        
        print(f"   Found {len(active_caregivers)} active caregivers")
        
        # =====================================================================
        # FETCH DETAILS FOR EACH CAREGIVER
        # =====================================================================
        for caregiver in active_caregivers:
            caregiver_id = caregiver.get('caregiver_id') or caregiver.get('id')
            
            # Build profile picture URL
            profile_pic = caregiver.get('profile_pic')
            if profile_pic:
                if profile_pic.startswith('/media/'):
                    caregiver['profile_pic_url'] = f"{DJANGO_API_BASE}{profile_pic}"
                elif profile_pic.startswith('http'):
                    caregiver['profile_pic_url'] = profile_pic
                else:
                    caregiver['profile_pic_url'] = f"{DJANGO_API_BASE}/media/{profile_pic}"
            else:
                name = caregiver.get('full_name', 'Caregiver')
                caregiver['profile_pic_url'] = f"https://ui-avatars.com/api/?name={name.replace(' ', '+')}&background=fc9255&color=fff&size=100"
            
            # Calculate age from DOB
            dob = caregiver.get('dob')
            if dob:
                caregiver['age'] = calculate_age(dob)
            
            # Fetch caregiver details
            try:
                details_response = requests.get(
                    f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                    headers=DJANGO_HEADERS,
                    timeout=10
                )
                
                if details_response.status_code == 200:
                    details = details_response.json()
                    
                    # Experience - Parse properly
                    experience_str = details.get('experience', '')
                    experience_years = 1
                    
                    if experience_str and experience_str != 'Not specified':
                        import re
                        years_match = re.search(r'(\d+)', str(experience_str))
                        if years_match:
                            extracted_year = int(years_match.group(1))
                            current_year = datetime.now().year
                            if extracted_year >= 1990 and extracted_year <= current_year:
                                experience_years = current_year - extracted_year
                            elif extracted_year > 0 and extracted_year <= 50:
                                experience_years = extracted_year
                    
                    caregiver['experience_years'] = max(1, min(50, experience_years))
                    caregiver['experience'] = experience_str
                    
                    # Hours worked
                    caregiver['hours_cnt'] = details.get('hours_cnt', 0)
                    
                    # Services offered
                    services_str = details.get('services_offered', '')
                    if services_str and services_str.strip():
                        caregiver['services'] = [s.strip() for s in services_str.split(',') if s.strip()]
                    else:
                        caregiver['services'] = []
                    
                    # Languages
                    languages_str = details.get('languages', '')
                    if languages_str and languages_str.strip():
                        caregiver['languages'] = [l.strip() for l in languages_str.split(',') if l.strip()]
                    else:
                        caregiver['languages'] = ['English']
                    
                    # Police check / Background check
                    police_status = details.get('police_chk_status', '')
                    caregiver['is_background_checked'] = police_status.lower() in ['completed', 'done', 'verified', 'passed'] if police_status else False
                    
                    # First Aid
                    caregiver['has_first_aid'] = details.get('first_aid_training', 0) == 1
                    
                    # NDIS
                    caregiver['has_ndis'] = details.get('ndis', 0) == 1
                    
                    # Preferred work area
                    caregiver['preferred_work_area'] = details.get('preferred_work_area', '')
                    
                else:
                    caregiver['experience_years'] = 1
                    caregiver['hours_cnt'] = 0
                    caregiver['services'] = []
                    caregiver['languages'] = ['English']
                    caregiver['is_background_checked'] = False
                    caregiver['has_first_aid'] = False
                    caregiver['has_ndis'] = False
                    
            except Exception as e:
                print(f"   ⚠️ Could not fetch details for caregiver {caregiver_id}: {e}")
                caregiver['experience_years'] = 1
                caregiver['hours_cnt'] = 0
                caregiver['services'] = []
                caregiver['languages'] = ['English']
                caregiver['is_background_checked'] = False
            
            # Set defaults
            caregiver.setdefault('rating', 4.5)
            caregiver.setdefault('reviews_count', 0)
            caregiver.setdefault('hourly_rate_min', 25)
            caregiver.setdefault('hourly_rate_max', 40)
            caregiver.setdefault('availability', 'Full Time Available')
            caregiver.setdefault('bio', 'Experienced and caring professional.')
        
        # =====================================================================
        # APPLY FILTERS
        # =====================================================================
        if filter_params:
            filtered_caregivers = active_caregivers.copy()
            
            print(f"\n🔍 Applying filters: {filter_params}")
            print(f"   Before filtering: {len(filtered_caregivers)} caregivers")
            
            # Filter by services
            services_filter = filter_params.get('services', [])
            if services_filter and len(services_filter) > 0:
                print(f"   Filtering by services: {services_filter}")
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if any(
                        any(fs.lower() in s.lower() for s in c.get('services', []))
                        for fs in services_filter
                    )
                ]
                print(f"   After services filter: {len(filtered_caregivers)}")
            
            # Filter by languages
            languages_filter = filter_params.get('languages', [])
            if languages_filter and len(languages_filter) > 0:
                print(f"   Filtering by languages: {languages_filter}")
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if any(
                        any(fl.lower() in l.lower() for l in c.get('languages', []))
                        for fl in languages_filter
                    )
                ]
                print(f"   After languages filter: {len(filtered_caregivers)}")
            
            # Filter by payrate
            payrate_min = filter_params.get('payrateMin') or filter_params.get('payrate_min')
            payrate_max = filter_params.get('payrateMax') or filter_params.get('payrate_max')
            
            if payrate_min is not None and payrate_max is not None:
                payrate_min = int(payrate_min)
                payrate_max = int(payrate_max)
                print(f"   Filtering by payrate: ${payrate_min} - ${payrate_max}")
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if c.get('hourly_rate_min', 25) >= payrate_min and c.get('hourly_rate_max', 40) <= payrate_max
                ]
                print(f"   After payrate filter: {len(filtered_caregivers)}")
            
            # Filter by rating
            rating_filter = filter_params.get('rating')
            if rating_filter is not None:
                rating_filter = float(rating_filter)
                print(f"   Filtering by rating >= {rating_filter}")
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if c.get('rating', 4.5) >= rating_filter
                ]
                print(f"   After rating filter: {len(filtered_caregivers)}")
            
            # Filter by city/location
            city_filter = filter_params.get('city')
            if city_filter:
                print(f"   Filtering by city: {city_filter}")
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if city_filter.lower() in (c.get('city', '') or '').lower()
                ]
                print(f"   After city filter: {len(filtered_caregivers)}")
            
            # Filter by gender
            gender_filter = filter_params.get('gender')
            if gender_filter:
                print(f"   Filtering by gender: {gender_filter}")
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if (c.get('gender', '') or '').lower() == gender_filter.lower()
                ]
                print(f"   After gender filter: {len(filtered_caregivers)}")
            
            # Filter by skills
            skills_filter = filter_params.get('skills', [])
            if skills_filter and len(skills_filter) > 0:
                print(f"   Filtering by skills: {skills_filter}")
                temp_list = []
                for c in filtered_caregivers:
                    include = True
                    for skill in skills_filter:
                        if skill == 'first_aid_training' and not c.get('has_first_aid'):
                            include = False
                            break
                        if skill == 'ndis_registered' and not c.get('has_ndis'):
                            include = False
                            break
                        if skill == 'special_need_care' and not c.get('is_disability_support_worker'):
                            include = False
                            break
                    if include:
                        temp_list.append(c)
                filtered_caregivers = temp_list
                print(f"   After skills filter: {len(filtered_caregivers)}")
            
            # Filter by preferences
            preferences_filter = filter_params.get('preferences', [])
            if preferences_filter and len(preferences_filter) > 0:
                print(f"   Filtering by preferences: {preferences_filter}")
                if 'background_checked' in preferences_filter:
                    filtered_caregivers = [
                        c for c in filtered_caregivers
                        if c.get('is_background_checked', False)
                    ]
                print(f"   After preferences filter: {len(filtered_caregivers)}")
            
            # Filter by service type (availability)
            service_type = filter_params.get('serviceType') or filter_params.get('service_type')
            if service_type:
                print(f"   Filtering by service type: {service_type}")
                availability_map = {
                    'full_time_caregiver': 'full time',
                    'part_time_caregiver': 'part time',
                    'one_time_sitter': 'one time'
                }
                search_term = availability_map.get(service_type, service_type).lower()
                filtered_caregivers = [
                    c for c in filtered_caregivers
                    if search_term in (c.get('availability', '') or '').lower()
                ]
                print(f"   After service type filter: {len(filtered_caregivers)}")
            
            print(f"   ✅ Final count after all filters: {len(filtered_caregivers)}")
            active_caregivers = filtered_caregivers
        
        print(f"   Returning {min(limit, len(active_caregivers))} caregivers")
        return active_caregivers[:limit]
        
    except requests.exceptions.Timeout:
        print("   ❌ Timeout - Using mock data")
        return _get_mock_caregivers(limit)
    except requests.exceptions.ConnectionError:
        print("   ❌ Connection error - Using mock data")
        return _get_mock_caregivers(limit)
    except Exception as e:
        print(f"   ❌ Error: {e} - Using mock data")
        import traceback
        traceback.print_exc()
        return _get_mock_caregivers(limit)

def _get_mock_caregivers(limit=10):
    """Return mock caregiver data for testing when Django is unavailable"""
    mock_caregivers = [
        {
            'caregiver_id': 1,
            'full_name': 'Sarah Johnson',
            'email': 'sarah@example.com',
            'profile_pic_url': 'https://ui-avatars.com/api/?name=Sarah+Johnson&background=fc9255&color=fff&size=100',
            'rating': 4.8,
            'reviews_count': 24,
            'hourly_rate_min': 20,
            'hourly_rate_max': 35,
            'experience_years': 5,
            'city': 'Mumbai',
            'state': 'Maharashtra',
            'is_background_checked': True,
            'availability': 'Full Time Available',
            'bio': 'Experienced caregiver with 5 years of experience in elderly care.'
        },
        {
            'caregiver_id': 2,
            'full_name': 'Michael Rodriguez',
            'email': 'michael@example.com',
            'profile_pic_url': 'https://ui-avatars.com/api/?name=Michael+Rodriguez&background=fc9255&color=fff&size=100',
            'rating': 4.6,
            'reviews_count': 18,
            'hourly_rate_min': 22,
            'hourly_rate_max': 38,
            'experience_years': 4,
            'city': 'Bangalore',
            'state': 'Karnataka',
            'is_background_checked': True,
            'availability': 'Part Time Available',
            'bio': 'Caring professional dedicated to providing quality healthcare services.'
        },
        {
            'caregiver_id': 3,
            'full_name': 'Emma Watson',
            'email': 'emma@example.com',
            'profile_pic_url': 'https://ui-avatars.com/api/?name=Emma+Watson&background=fc9255&color=fff&size=100',
            'rating': 4.9,
            'reviews_count': 31,
            'hourly_rate_min': 25,
            'hourly_rate_max': 45,
            'experience_years': 7,
            'city': 'Delhi',
            'state': 'Delhi',
            'is_background_checked': True,
            'availability': 'Full Time Available',
            'bio': 'Senior caregiver with specialization in pediatric care and special needs.'
        },
        {
            'caregiver_id': 4,
            'full_name': 'Priya Sharma',
            'email': 'priya@example.com',
            'profile_pic_url': 'https://ui-avatars.com/api/?name=Priya+Sharma&background=fc9255&color=fff&size=100',
            'rating': 4.7,
            'reviews_count': 20,
            'hourly_rate_min': 18,
            'hourly_rate_max': 32,
            'experience_years': 3,
            'city': 'Hyderabad',
            'state': 'Telangana',
            'is_background_checked': True,
            'availability': 'Full Time Available',
            'bio': 'Compassionate healthcare provider with certification in first aid.'
        },
        {
            'caregiver_id': 5,
            'full_name': 'David Chen',
            'email': 'david@example.com',
            'profile_pic_url': 'https://ui-avatars.com/api/?name=David+Chen&background=fc9255&color=fff&size=100',
            'rating': 4.5,
            'reviews_count': 15,
            'hourly_rate_min': 24,
            'hourly_rate_max': 40,
            'experience_years': 6,
            'city': 'Chennai',
            'state': 'Tamil Nadu',
            'is_background_checked': True,
            'availability': 'Flexible',
            'bio': 'Professional caregiver with experience in patient mobility assistance.'
        }
    ]
    
    print(f"   📦 Returning {min(limit, len(mock_caregivers))} mock caregivers")
    return mock_caregivers[:limit]


def fetch_caregiver_by_id(caregiver_id):
    """Fetch a single caregiver by ID from Django API with full details"""
    try:
        print(f"\n📥 Fetching caregiver ID: {caregiver_id}...")
        
        caregiver = None
        
        # Method 1: Try fetching from list
        try:
            response = requests.get(
                DJANGO_CAREGIVER_ENDPOINT,
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                all_caregivers = response.json()
                
                if isinstance(all_caregivers, dict):
                    all_caregivers = all_caregivers.get('data', all_caregivers.get('caregivers', []))
                
                for c in all_caregivers:
                    cg_id = c.get('caregiver_id') or c.get('id')
                    if str(cg_id) == str(caregiver_id):
                        caregiver = c
                        print(f"   ✅ Found: {c.get('full_name')}")
                        break
        except Exception as e:
            print(f"   ❌ List fetch failed: {e}")
        
        # Method 2: Try direct endpoint
        if not caregiver:
            endpoints = [
                f"{DJANGO_API_BASE}/caregiver/caregiver_info/{caregiver_id}/",
                f"{DJANGO_API_BASE}/caregiver/{caregiver_id}/",
            ]
            
            for url in endpoints:
                try:
                    response = requests.get(url, headers=DJANGO_HEADERS, timeout=DJANGO_TIMEOUT)
                    if response.status_code == 200:
                        caregiver = response.json()
                        break
                except:
                    continue
        
        if not caregiver:
            print(f"   ❌ Caregiver not found")
            return None
        
        if isinstance(caregiver, dict) and 'data' in caregiver:
            caregiver = caregiver['data']
        
        # Build profile picture URL
        profile_pic = caregiver.get('profile_pic')
        full_name = caregiver.get('full_name', 'Caregiver')
        
        if profile_pic:
            if profile_pic.startswith('http'):
                caregiver['profile_pic_url'] = profile_pic
            elif profile_pic.startswith('/media/'):
                caregiver['profile_pic_url'] = f"{DJANGO_API_BASE}{profile_pic}"
            else:
                caregiver['profile_pic_url'] = f"{DJANGO_API_BASE}/media/{profile_pic}"
        else:
            caregiver['profile_pic_url'] = f"https://ui-avatars.com/api/?name={full_name.replace(' ', '+')}&background=ff7a32&color=fff&size=150"
        
        # =====================================================================
        # FETCH CAREGIVER DETAILS (services, languages, qualifications, etc.)
        # =====================================================================
        try:
            print(f"   📄 Fetching caregiver details...")
            details_response = requests.get(
                f"{DJANGO_CAREGIVER_DETAILS_ENDPOINT}{caregiver_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            print(f"   Details Response: {details_response.status_code}")
            
            if details_response.status_code == 200:
                details = details_response.json()
                print(f"   Details Data: {details}")
                
                # =====================================================
                # EXPERIENCE - Parse properly (FIX FOR 2015+ ISSUE)
                # =====================================================
                experience_str = details.get('experience', '')
                experience_years = 1  # Default
                
                if experience_str and experience_str != 'Not specified':
                    import re
                    # Try to extract number from experience string
                    years_match = re.search(r'(\d+)', str(experience_str))
                    if years_match:
                        extracted_num = int(years_match.group(1))
                        
                        # Check if it's a year (like 2015, 2020) or just years count
                        current_year = datetime.now().year
                        
                        if extracted_num >= 1990 and extracted_num <= current_year:
                            # It's a year - calculate experience
                            experience_years = current_year - extracted_num
                            print(f"   📅 Calculated from year {extracted_num}: {experience_years} years")
                        elif extracted_num > 0 and extracted_num <= 50:
                            # It's already years count
                            experience_years = extracted_num
                            print(f"   📅 Direct years: {experience_years}")
                        else:
                            experience_years = 1
                else:
                    experience_years = 1
                
                # Ensure reasonable range
                if experience_years < 0:
                    experience_years = 0
                if experience_years > 50:
                    experience_years = 50
                
                caregiver['experience_years'] = experience_years
                caregiver['experience'] = experience_str
                
                # Services Offered (comma-separated string → list)
                services_str = details.get('services_offered', '')
                if services_str and services_str.strip():
                    caregiver['services'] = [s.strip() for s in services_str.split(',') if s.strip()]
                else:
                    caregiver['services'] = []
                
                # Languages (comma-separated string → list)
                languages_str = details.get('languages', '')
                if languages_str and languages_str.strip():
                    caregiver['languages'] = [l.strip() for l in languages_str.split(',') if l.strip()]
                else:
                    caregiver['languages'] = ['English']
                
                # Qualifications (comma-separated string → list)
                qualifications_str = details.get('qualifications', '')
                if qualifications_str and qualifications_str.strip() and qualifications_str != 'To be updated':
                    caregiver['qualifications'] = [q.strip() for q in qualifications_str.split(',') if q.strip()]
                else:
                    caregiver['qualifications'] = []
                
                # Hours worked
                hours_cnt = details.get('hours_cnt', 0)
                caregiver['hours_cnt'] = hours_cnt if hours_cnt else 0
                
                # Preferred work area
                preferred_area = details.get('preferred_work_area', '')
                if preferred_area and preferred_area != 'Not specified':
                    caregiver['preferred_work_area'] = preferred_area
                
                # Police check status
                police_status = details.get('police_chk_status', '')
                if police_status:
                    caregiver['police_chk_status'] = police_status
                    caregiver['is_background_checked'] = police_status.lower() in ['completed', 'done', 'verified', 'passed']
                
                # First Aid Training
                caregiver['has_first_aid'] = details.get('first_aid_training', 0) == 1
                
                # NDIS
                caregiver['has_ndis'] = details.get('ndis', 0) == 1
                
                # WWCC
                caregiver['has_wwcc'] = details.get('wcc', 0) == 1
                
                # Disability Support Worker experience
                caregiver['is_disability_support_worker'] = details.get('disability_support_worker', 0) == 1
                
                # Has resume
                caregiver['has_resume'] = details.get('resume', 0) == 1
                
                print(f"   ✅ Details loaded successfully")
                print(f"      Experience: {experience_str} → {experience_years} years")
                print(f"      Services: {caregiver.get('services')}")
                print(f"      Languages: {caregiver.get('languages')}")
                
            else:
                print(f"   ⚠️ No details found (Status: {details_response.status_code})")
                caregiver['experience_years'] = 1
                caregiver['services'] = []
                caregiver['languages'] = ['English']
                caregiver['qualifications'] = []
                
        except Exception as e:
            print(f"   ❌ Error fetching details: {e}")
            import traceback
            traceback.print_exc()
            caregiver['experience_years'] = 1
            caregiver['services'] = []
            caregiver['languages'] = ['English']
            caregiver['qualifications'] = []
        
        # Calculate age from DOB
        dob = caregiver.get('dob')
        if dob:
            caregiver['age'] = calculate_age(dob)
        
        # Build highlights dynamically
        highlights = []
        if caregiver.get('is_background_checked'):
            highlights.append('Background verified')
        if caregiver.get('has_first_aid'):
            highlights.append('First Aid certified')
        if caregiver.get('has_ndis'):
            highlights.append('NDIS registered')
        if caregiver.get('has_wwcc'):
            highlights.append('Working with Children Check')
        if caregiver.get('is_disability_support_worker'):
            highlights.append('Disability support experience')
        if caregiver.get('experience_years', 0) > 0:
            highlights.append(f"{caregiver.get('experience_years')}+ years experience")
        
        # Add some default highlights if list is empty
        if not highlights:
            highlights = ['Reliable and punctual', 'Dedicated professional']
        
        caregiver['highlights'] = highlights
        
        # Build additional services based on main services
        additional_services = []
        services = caregiver.get('services', [])
        
        if any('Personal Care' in s for s in services):
            additional_services.extend(['Bathing & Hygiene', 'Dressing Assistance', 'Mobility Support'])
        if any('Domestic' in s for s in services):
            additional_services.extend(['Light Housekeeping', 'Laundry', 'Meal Preparation'])
        if any('Social' in s for s in services):
            additional_services.extend(['Companionship', 'Social Activities', 'Community Outings'])
        if any('Specialist' in s for s in services):
            additional_services.extend(['Medication Reminders', 'Health Monitoring'])
        if any('Transport' in s for s in services):
            additional_services.extend(['Transportation', 'Errands', 'Medical Appointments'])
        
        # Remove duplicates and limit
        additional_services = list(set(additional_services))[:6]
        
        if not additional_services:
            additional_services = ['Companionship', 'Medication Reminders', 'Light Housekeeping']
        
        caregiver['additional_services'] = additional_services
        
        # Set defaults for missing fields
        caregiver.setdefault('caregiver_id', caregiver_id)
        caregiver.setdefault('id', caregiver_id)
        caregiver.setdefault('full_name', 'Caregiver')
        caregiver.setdefault('rating', 4.5)
        caregiver.setdefault('reviews_count', 0)
        caregiver.setdefault('hourly_rate_min', 25)
        caregiver.setdefault('hourly_rate_max', 40)
        caregiver.setdefault('experience_years', 1)
        caregiver.setdefault('hours_cnt', 0)
        caregiver.setdefault('is_background_checked', False)
        caregiver.setdefault('availability', 'Full Time Available')
        caregiver.setdefault('bio', 'Experienced and caring professional dedicated to providing quality care.')
        caregiver.setdefault('city', 'Mumbai')
        caregiver.setdefault('state', 'Maharashtra')
        caregiver.setdefault('country', 'India')
        caregiver.setdefault('gender', 'Not specified')
        caregiver.setdefault('phone_no', '')
        caregiver.setdefault('reviews', [])
        caregiver.setdefault('preferred_work_area', '')
        caregiver.setdefault('availability_dates', 'Flexible Schedule')
        caregiver.setdefault('availability_time', '9:00 AM - 5:00 PM')
        
        print(f"   ✅ Caregiver data ready")
        return caregiver
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

def complete_signup(signup_data):
    """Complete signup after OTP verification"""
    print("\n👤 CREATING PATIENT...")
    
    patient_data = {
        'full_name': signup_data['full_name'],
        'email': signup_data['email'],
        'phone': signup_data['phone'],
        'password': signup_data['password'],
        'dob': signup_data['dob'],
        'gender': signup_data['gender'],
        'address': '',
        'city': '',
        'state': '',
        'country': '',
        'pincode': ''
    }
    
    try:
        response = requests.patch(
            DJANGO_PATIENT_ENDPOINT,
            json=patient_data,
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        print(f"📥 Response: {response.status_code}")
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Failed to create account: {str(e)}'
        }), 500
    
    if response.status_code in [200, 201]:
        try:
            response_data = response.json()
            patient_info = response_data.get('data', response_data)
        except:
            patient_info = {}
        
        # Clear temp data
        session.pop('signup_data', None)
        session.pop('stored_otp', None)
        session.pop('auth_flow', None)
        
        session['user_data'] = {
            'patient_id': patient_info.get('patient_id'),
            'full_name': signup_data['full_name'],
            'email': signup_data['email'],
            'phone': signup_data['phone'],
            'dob': signup_data['dob'],
            'gender': signup_data['gender'],
            'is_authenticated': True
        }
        session['is_logged_in'] = True
        session.modified = True
        
        print("🎉 Patient created!")
        
        return jsonify({
            'success': True,
            'message': 'Account created successfully!',
            'redirect_url': '/whoneedcare'
        }), 200
    
    else:
        error_msg = 'Failed to create account'
        try:
            error_data = response.json()
            if 'error' in error_data:
                error_msg = error_data['error']
            elif 'message' in error_data:
                error_msg = error_data['message']
        except:
            pass
        
        return jsonify({
            'success': False,
            'message': error_msg
        }), 400



def complete_login(login_data):
    """Complete login after OTP verification"""
    print("✅ Completing login...")
    
    profile_pic_url = None
    
    try:
        patient_id = login_data.get('patient_id')
        if patient_id:
            response = requests.get(
                f"{DJANGO_PATIENT_SPECIFIC_ENDPOINT}{patient_id}/",
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
            
            if response.status_code == 200:
                patient_info = response.json()
                login_data.update(patient_info)
                
                # Extract profile_pic URL
                profile_pic = patient_info.get('profile_pic')
                if profile_pic:
                    if profile_pic.startswith('http'):
                        profile_pic_url = profile_pic
                    elif profile_pic.startswith('/media/'):
                        profile_pic_url = f"{DJANGO_API_BASE}{profile_pic}"
                    else:
                        profile_pic_url = f"{DJANGO_API_BASE}/media/{profile_pic}"
                    print(f"   📸 Profile pic found: {profile_pic_url}")
                else:
                    print("   📸 No profile pic in response")
                    
    except Exception as e:
        print(f"⚠️ Could not fetch full patient data: {e}")
    
    # Clear temp session data
    session.pop('login_data', None)
    session.pop('stored_otp', None)
    session.pop('auth_flow', None)
    
    # Generate fallback avatar URL
    full_name = login_data.get('full_name', 'User')
    fallback_url = f"https://ui-avatars.com/api/?name={full_name.replace(' ', '+')}&background=ff7a32&color=fff&size=150"
    
    # Set user session with profile_pic_url
    session['user_data'] = {
        'patient_id': login_data.get('patient_id'),
        'full_name': full_name,
        'email': login_data.get('email'),
        'phone': login_data.get('phone', ''),
        'dob': login_data.get('dob'),
        'gender': login_data.get('gender'),
        'address': login_data.get('address', ''),
        'city': login_data.get('city', ''),
        'state': login_data.get('state', ''),
        'country': login_data.get('country', ''),
        'pincode': login_data.get('pincode', ''),
        'emergency_phone': login_data.get('emergency_phone', ''),
        'profile_pic_url': profile_pic_url or fallback_url,  # ✅ Added this!
        'is_authenticated': True
    }
    session['is_logged_in'] = True
    session.modified = True
    
    print(f"🎉 Login completed! Profile pic: {session['user_data'].get('profile_pic_url')}")
    
    return jsonify({
        'success': True,
        'message': 'Login successful!',
        'redirect_url': '/home'
    }), 200

def complete_forgot_password(forgot_data):
    """Complete forgot password flow"""
    print("✅ OTP verified for password reset")
    
    session['password_reset_verified'] = True
    session['password_reset_email'] = forgot_data.get('email')
    
    session.pop('forgot_data', None)
    session.pop('stored_otp', None)
    session.pop('auth_flow', None)
    session.modified = True
    
    return jsonify({
        'success': True,
        'message': 'OTP verified! Please set your new password.',
        'redirect_url': '/reset-pass'
    }), 200


# =============================================================================
# PAGE ROUTES
# =============================================================================
@app.route('/')
def index():
    if session.get('is_logged_in'):
        return redirect(url_for('home'))
    return redirect(url_for('login'))


@app.route('/signup')
def signup():
    if session.get('is_logged_in'):
        return redirect(url_for('home'))
    return render_template('authPages/signup.html')


@app.route('/login')
def login():
    if session.get('is_logged_in'):
        return redirect(url_for('home'))
    return render_template('authPages/login.html')


@app.route('/otp')
def otp_verify():
    otp_from = request.args.get('from', 'signup')
    
    signup_data = session.get('signup_data')
    login_data = session.get('login_data')
    forgot_data = session.get('forgot_data')
    
    print(f"🔍 OTP Page - From: {otp_from}")
    print(f"   Signup: {signup_data is not None}")
    print(f"   Login: {login_data is not None}")
    print(f"   Forgot: {forgot_data is not None}")
    print(f"   Stored OTP: {session.get('stored_otp')}")
    
    if not signup_data and not login_data and not forgot_data:
        return redirect(url_for('signup'))
    
    session['otp_type'] = otp_from
    return render_template('authPages/otp-verification.html', otp_from=otp_from)


@app.route('/forget-pass')
def forget_password():
    return render_template('authPages/forget-password.html')


@app.route('/reset-pass')
def reset_password():
    if not session.get('password_reset_verified'):
        return redirect(url_for('forget_password'))
    return render_template('authPages/reset-password.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/home')
def home():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    user = session.get('user_data', {})
    
    filter_params = {}
    for key in ['service_type', 'location_type', 'city', 'service', 'gender', 'min_experience', 'date_start', 'date_end']:
        val = request.args.get(key)
        if val:
            filter_params[key] = val
    
    for key in ['payrate_min', 'payrate_max', 'rating', 'child_count']:
        val = request.args.get(key, type=int)
        if val is not None:
            filter_params[key] = val
    
    caregivers = fetch_caregivers(filter_params=filter_params if filter_params else None, limit=20)
    
    user_location = {
        'city': user.get('city', 'Mumbai'),
        'state': user.get('state', 'Maharashtra'),
        'display': f"{user.get('city', 'Thane')}, {user.get('state', 'Mumbai')}"
    }
    
    return render_template(
        'home.html', 
        active_page='home', 
        user=user,
        caregivers=caregivers,
        user_location=user_location
    )


@app.route('/caregiver/<int:id>')
def caregiver_details(id):
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    user = session.get('user_data', {})
    caregiver = fetch_caregiver_by_id(id)
    
    if not caregiver:
        caregiver = {
            'caregiver_id': id,
            'full_name': 'Caregiver Not Found',
            'rating': 0,
            'reviews_count': 0,
            'city': 'Unknown',
            'state': 'Unknown',
            'hourly_rate_min': 0,
            'hourly_rate_max': 0,
            'experience_years': 0,
            'profile_pic_url': 'https://ui-avatars.com/api/?name=NA&background=ccc&color=fff',
            'bio': 'This caregiver could not be found.',
            'is_background_checked': False
        }
    
    return render_template(
        'caregiver_details.html', 
        caregiver=caregiver, 
        user=user,
        active_page='home'
    )


@app.route('/book-now')
def book_now():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    caregiver_id = request.args.get('caregiver_id')
    if caregiver_id:
        return redirect(url_for('book_caregiver', caregiver_id=caregiver_id))
    return redirect(url_for('home'))


@app.route('/book-caregiver/<int:caregiver_id>')
def book_caregiver(caregiver_id):
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    user = session.get('user_data', {})
    patient_id = user.get('patient_id')
    
    caregiver = fetch_caregiver_by_id(caregiver_id)
    
    if not caregiver:
        flash('Caregiver not found', 'error')
        return redirect(url_for('home'))
    
    members = []
    try:
        response = requests.get(
            f"{DJANGO_MEMBER_ENDPOINT}{patient_id}/",
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        if response.status_code == 200:
            members = response.json()
            if isinstance(members, dict):
                members = members.get('data', members.get('members', []))
            if not isinstance(members, list):
                members = [members] if members else []
    except:
        pass
    
    return render_template(
        'book_now.html',
        caregiver=caregiver,
        user=user,
        members=members,
        active_page='home'
    )


@app.route('/booking-summary')
def booking_summary():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('booking_summary.html', user=user, active_page='home')


@app.route('/chat')
def chat():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('chat.html', user=user, active_page='chat')


@app.route('/payments')
def payments():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('payments.html', user=user, active_page='payments')


@app.route('/filter')
def filter():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('filter.html', user=user, active_page='filter')


@app.route('/bookings')
def bookings():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('bookings.html', user=user, active_page='bookings')


@app.route('/booking-filter')
def booking_filter():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('booking_filter.html', user=user, active_page='booking-filter')


@app.route('/payment')
def payment():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('payment.html', user=user, active_page='payment')


@app.route('/profile')
def profile():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    return render_template('profile/profile.html', active_page='profile', user=user)


@app.route('/edit-profile', methods=['GET', 'POST'])
def edit_profile():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    user = session.get('user_data', {})
    if request.method == 'POST':
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
    return render_template('profile/edit_profile.html', active_page='edit-profile', user=user)


@app.route('/my-condition')
def my_condition():
    return render_template('profile/my_condition.html')


@app.route('/special-need')
def special_needs():
    return render_template('profile/Special_needs.html')


@app.route('/my-member')
def my_members():
    return render_template('profile/my_members.html')


@app.route('/guidelines')
def guidelines():
    return render_template('profile/guidelines.html')


@app.route('/refer-friend')
def refer_friend():
    return render_template('profile/refer_friend.html')


@app.route('/add-need')
def add_need():
    return render_template('profile/add_need.html')


@app.route('/whoneedcare', methods=['GET', 'POST'])
def who_need_care():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    if request.method == 'POST':
        return jsonify({'success': True})
    return render_template('authPages/who-need-care.html')


@app.route("/enter-member-details", methods=["GET", "POST"])
def enter_member_details():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    if request.method == "POST":
        return redirect(url_for('enter_patient_details'))
    return render_template("authPages/enter_member_details.html")


@app.route("/enter-patient-details", methods=["GET", "POST"])
def enter_patient_details():
    if not session.get('is_logged_in'):
        return redirect(url_for('login'))
    
    user_data = session.get('user_data', {})
    
    if request.method == "POST":
        return redirect(url_for('home'))
    
    return render_template("authPages/enter_patient_details.html", user_data=user_data)


# =============================================================================
# API: SIGNUP
# =============================================================================
@app.route('/api/signup', methods=['POST'])
def api_signup():
    """Handle patient signup"""
    try:
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict()
        
        print("\n" + "=" * 60)
        print("📝 PATIENT SIGNUP")
        print("=" * 60)
        
        errors = validate_signup_data(data)
        if errors:
            return jsonify({
                'success': False,
                'message': 'Please fix the errors below',
                'errors': errors
            }), 400
        
        email = data.get('email', '').strip().lower()
        
        # Check if email exists
        try:
            response = requests.get(DJANGO_PATIENT_ENDPOINT, headers=DJANGO_HEADERS, timeout=10)
            if response.status_code == 200:
                patients = response.json()
                if isinstance(patients, list):
                    if any(p.get('email', '').lower() == email for p in patients):
                        return jsonify({
                            'success': False,
                            'message': 'Email already registered',
                            'errors': {'email': 'This email is already registered'}
                        }), 400
        except:
            pass
        
        # Send OTP
        success, otp, message = send_otp_email(email)
        
        if success:
            session['signup_data'] = {
                'full_name': data.get('fullName', '').strip(),
                'email': email,
                'phone': data.get('mobile', '').strip(),
                'password': data.get('password'),
                'dob': data.get('dob'),
                'gender': data.get('gender', 'Male'),
            }
            session['auth_flow'] = 'signup'
            session['user_email'] = email
            
            if otp:
                session['stored_otp'] = str(otp)
                print(f"✅ OTP stored: {otp}")
            else:
                print("⚠️ No OTP stored - Django will verify")
            
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': message,
                'redirect_url': '/otp?from=signup',
                'debug_otp': otp
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': message
            }), 400
        
    except Exception as e:
        print(f"❌ Signup Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: LOGIN
# =============================================================================
@app.route('/api/login', methods=['POST'])
def api_login():
    """Handle patient login"""
    try:
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict()
        
        email = data.get('email', '').strip().lower()
        password = data.get('password', '')
        
        print("\n" + "=" * 60)
        print("🔐 PATIENT LOGIN")
        print("=" * 60)
        print(f"Email: {email}")
        
        if not email:
            return jsonify({'success': False, 'errors': {'email': 'Email is required'}}), 400
        
        if not password:
            return jsonify({'success': False, 'errors': {'password': 'Password is required'}}), 400
        
        try:
            response = requests.post(
                DJANGO_PATIENT_LOGIN_ENDPOINT,
                json={'email': email, 'password': password},
                headers=DJANGO_HEADERS,
                timeout=DJANGO_TIMEOUT
            )
        except requests.exceptions.Timeout:
            return jsonify({'success': False, 'message': 'Server timeout'}), 504
        except requests.exceptions.ConnectionError:
            return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
        
        try:
            login_response = response.json()
        except:
            return jsonify({'success': False, 'message': 'Server error'}), 500
        
        if response.status_code >= 400:
            error_msg = login_response.get('error') or login_response.get('message') or 'Login failed'
            return jsonify({'success': False, 'message': error_msg}), 401
        
        patient_id = login_response.get('patient_id')
        full_name = login_response.get('full_name', '')
        
        print(f"✅ Found: {full_name} (ID: {patient_id})")
        
        session['login_data'] = {
            'email': email,
            'patient_id': patient_id,
            'full_name': full_name,
        }
        session['auth_flow'] = 'login'
        session['user_email'] = email
        
        # Send OTP
        otp_success, otp, otp_message = send_otp_email(email)
        
        if otp_success:
            if otp:
                session['stored_otp'] = str(otp)
                print(f"✅ OTP stored: {otp}")
            else:
                print("⚠️ No OTP stored - Django will verify")
            
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'Please verify with OTP',
                'requires_verification': True,
                'redirect_url': '/otp?from=login',
                'debug_otp': otp
            }), 200
        else:
            return jsonify({'success': False, 'message': otp_message}), 400
        
    except Exception as e:
        print(f"❌ Login Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: VERIFY OTP (UNIVERSAL - FIXED)
# =============================================================================
@app.route('/api/verify-otp', methods=['POST'])
def api_verify_otp():
    """
    Universal OTP verification for signup, login, and forgot-password
    Uses dual verification: local + Django API
    """
    try:
        data = request.get_json()
        entered_otp = data.get('otp', '').strip()
        email = data.get('email', '').strip().lower()
        otp_type = data.get('type', 'signup')
        
        print("\n" + "=" * 60)
        print("🔐 OTP VERIFICATION")
        print("=" * 60)
        print(f"Entered OTP: {entered_otp}")
        print(f"Type: {otp_type}")
        
        # Get session data
        signup_data = session.get('signup_data')
        login_data = session.get('login_data')
        forgot_data = session.get('forgot_data')
        stored_otp = session.get('stored_otp')
        auth_flow = session.get('auth_flow', 'signup')
        
        print(f"\n📋 Session State:")
        print(f"   Flow: {auth_flow}")
        print(f"   Signup: {signup_data is not None}")
        print(f"   Login: {login_data is not None}")
        print(f"   Forgot: {forgot_data is not None}")
        print(f"   Stored OTP: {stored_otp}")
        
        # Validate session
        if not signup_data and not login_data and not forgot_data:
            return jsonify({
                'success': False,
                'message': 'Session expired. Please try again.',
                'redirect_url': '/signup'
            }), 400
        
        # Validate OTP format
        if not entered_otp:
            return jsonify({'success': False, 'message': 'Please enter OTP'}), 400
        
        if len(entered_otp) != 4 or not entered_otp.isdigit():
            return jsonify({'success': False, 'message': 'Please enter a valid 4-digit OTP'}), 400
        
        # Get email from session if not provided
        if not email:
            email = (
                signup_data.get('email') if signup_data else
                login_data.get('email') if login_data else
                forgot_data.get('email') if forgot_data else
                None
            )
        
        if not email:
            return jsonify({'success': False, 'message': 'Email not found'}), 400
        
        print(f"Email: {email}")
        
        # =================================================================
        # OTP VERIFICATION (DUAL METHOD)
        # =================================================================
        is_verified = False
        verification_method = None
        
        # METHOD 1: Local verification
        if stored_otp:
            print(f"\n🔍 Local Verification:")
            print(f"   Entered: '{entered_otp}'")
            print(f"   Stored:  '{stored_otp}'")
            
            if str(entered_otp) == str(stored_otp):
                is_verified = True
                verification_method = "local"
                print("   ✅ MATCHED!")
            else:
                print("   ❌ MISMATCH")
        else:
            print("\n⚠️ No stored OTP - using Django verification only")
        
        # METHOD 2: Django API verification
        if not is_verified:
            print("\n📤 Django API Verification:")
            verified, message = verify_otp_with_django(email, entered_otp)
            
            if verified:
                is_verified = True
                verification_method = "django_api"
                print("   ✅ VERIFIED BY DJANGO!")
            else:
                print(f"   ❌ FAILED: {message}")
        
        # =================================================================
        # RESULT
        # =================================================================
        if not is_verified:
            print("\n" + "=" * 60)
            print("❌ OTP VERIFICATION FAILED!")
            print("=" * 60)
            
            return jsonify({
                'success': False,
                'message': 'Invalid OTP. Please try again.'
            }), 400
        
        print("\n" + "=" * 60)
        print(f"✅ OTP VERIFIED via {verification_method}!")
        print("=" * 60)
        
        # Clear OTP (one-time use)
        session.pop('stored_otp', None)
        session.modified = True
        
        # Determine flow and complete
        actual_flow = otp_type if otp_type in ['signup', 'login', 'forgot-password'] else auth_flow
        print(f"📍 Completing: {actual_flow}")
        
        if actual_flow == 'signup' and signup_data:
            return complete_signup(signup_data)
        elif actual_flow == 'login' and login_data:
            return complete_login(login_data)
        elif actual_flow == 'forgot-password' and forgot_data:
            return complete_forgot_password(forgot_data)
        else:
            # Fallback
            if signup_data:
                return complete_signup(signup_data)
            elif login_data:
                return complete_login(login_data)
            elif forgot_data:
                return complete_forgot_password(forgot_data)
            else:
                return jsonify({
                    'success': False,
                    'message': 'Session data not found.',
                    'redirect_url': '/signup'
                }), 400
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'message': 'An error occurred. Please try again.'
        }), 500


# =============================================================================
# API: RESEND OTP
# =============================================================================
@app.route('/api/resend-otp', methods=['POST'])
def api_resend_otp():
    """Resend OTP"""
    try:
        data = request.get_json() or {}
        email = data.get('email', '').strip().lower()
        
        if not email:
            email = (
                session.get('signup_data', {}).get('email') or
                session.get('login_data', {}).get('email') or
                session.get('forgot_data', {}).get('email')
            )
        
        if not email:
            return jsonify({'success': False, 'message': 'Email not found'}), 400
        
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
                'debug_otp': otp
            }), 200
        else:
            return jsonify({'success': False, 'message': message}), 400
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: FORGOT PASSWORD
# =============================================================================
@app.route('/api/forgot-password', methods=['POST'])
def api_forgot_password():
    """Handle forgot password"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        
        if not email:
            return jsonify({
                'success': False,
                'message': 'Email is required',
                'errors': {'email': 'Email is required'}
            }), 400
        
        print(f"\n🔑 FORGOT PASSWORD: {email}")
        
        # Check if email exists
        try:
            response = requests.get(DJANGO_PATIENT_ENDPOINT, headers=DJANGO_HEADERS, timeout=10)
            if response.status_code == 200:
                patients = response.json()
                if isinstance(patients, list):
                    if not any(p.get('email', '').lower() == email for p in patients):
                        return jsonify({
                            'success': False,
                            'message': 'No account found with this email',
                            'errors': {'email': 'No account found'}
                        }), 404
        except:
            pass
        
        # Send OTP
        success, otp, message = send_otp_email(email)
        
        if success:
            session['forgot_data'] = {'email': email}
            session['auth_flow'] = 'forgot-password'
            session['user_email'] = email
            
            if otp:
                session['stored_otp'] = str(otp)
                print(f"✅ OTP stored: {otp}")
            
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'OTP sent to your email',
                'redirect_url': '/otp?from=forgot-password',
                'debug_otp': otp
            }), 200
        else:
            return jsonify({'success': False, 'message': message}), 400
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: RESET PASSWORD
# =============================================================================
@app.route('/api/reset-password', methods=['POST'])
def api_reset_password():
    """Reset password after OTP verification"""
    try:
        if not session.get('password_reset_verified'):
            return jsonify({'success': False, 'message': 'Session expired'}), 400
        
        data = request.get_json()
        new_password = data.get('password', '')
        confirm_password = data.get('confirmPassword', '')
        email = session.get('password_reset_email')
        
        if not new_password:
            return jsonify({'success': False, 'errors': {'password': 'Password is required'}}), 400
        
        if len(new_password) < 6:
            return jsonify({'success': False, 'errors': {'password': 'Password must be at least 6 characters'}}), 400
        
        if new_password != confirm_password:
            return jsonify({'success': False, 'errors': {'confirmPassword': 'Passwords do not match'}}), 400
        
        response = requests.post(
            DJANGO_FORGOT_PASSWORD_ENDPOINT,
            json={'email': email, 'new_password': new_password},
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )
        
        if response.status_code in [200, 201]:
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
            
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: UPDATE PATIENT PROFILE
# =============================================================================
@app.route('/api/update-patient-profile', methods=['POST'])
@app.route('/api/update-patient-profile', methods=['POST'])
def api_update_patient_profile():
    """Update patient profile including profile picture"""
    try:
        if not session.get('is_logged_in'):
            return jsonify({'success': False, 'message': 'Please login first'}), 401
        
        user_data = session.get('user_data', {})
        patient_id = user_data.get('patient_id')
        
        if not patient_id:
            return jsonify({'success': False, 'message': 'Patient ID not found'}), 400
        
        print(f"\n📝 UPDATE PATIENT PROFILE - ID: {patient_id}")
        
        # Get form data
        full_name = request.form.get('full_name', '').strip()
        dob = request.form.get('dob', '')
        phone = request.form.get('phone', '').strip()
        emergency_phone = request.form.get('emergency_phone', '').strip()
        gender = request.form.get('gender', '')
        address1 = request.form.get('address1', '').strip()
        address2 = request.form.get('address2', '').strip()
        city = request.form.get('city', '').strip()
        state = request.form.get('state', '').strip()
        country = request.form.get('country', '').strip()
        pincode = request.form.get('pincode', '').strip()
        
        full_address = f"{address1}, {address2}".strip(', ') if address2 else address1
        
        # Prepare update data
        update_data = {
            'full_name': full_name,
            'phone': phone,
            'gender': gender,
            'address': full_address,
            'city': city,
            'state': state,
            'country': country,
            'pincode': pincode
        }
        
        if dob:
            update_data['dob'] = dob
        if emergency_phone:
            update_data['emergency_phone'] = emergency_phone
        
        # Handle profile picture
        profile_pic = request.files.get('profile_pic')
        files = None
        has_new_image = False
        
        if profile_pic and profile_pic.filename:
            print(f"   📸 New profile pic: {profile_pic.filename} ({profile_pic.content_type})")
            files = {'profile_pic': (profile_pic.filename, profile_pic.stream, profile_pic.content_type)}
            has_new_image = True
        
        django_url = f"{DJANGO_PATIENT_SPECIFIC_ENDPOINT}{patient_id}/"
        print(f"   📤 Sending to: {django_url}")
        
        headers = {
            'Accept': 'application/json',
            'ngrok-skip-browser-warning': 'true'
        }
        
        try:
            if files:
                # Multipart request with file
                response = requests.patch(
                    django_url,
                    data=update_data,
                    files=files,
                    headers=headers,
                    timeout=DJANGO_TIMEOUT
                )
            else:
                # JSON request without file
                response = requests.patch(
                    django_url,
                    json=update_data,
                    headers=DJANGO_HEADERS,
                    timeout=DJANGO_TIMEOUT
                )
            
            print(f"   📥 Response: {response.status_code}")
            print(f"   📥 Body: {response.text[:500]}")
            
        except requests.exceptions.Timeout:
            return jsonify({'success': False, 'message': 'Server timeout'}), 504
        except requests.exceptions.ConnectionError:
            return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
        
        if response.status_code in [200, 201]:
            # Update session with new data
            session['user_data']['full_name'] = full_name or session['user_data'].get('full_name')
            session['user_data']['phone'] = phone or session['user_data'].get('phone')
            session['user_data']['dob'] = dob or session['user_data'].get('dob')
            session['user_data']['gender'] = gender or session['user_data'].get('gender')
            session['user_data']['address'] = full_address or session['user_data'].get('address')
            session['user_data']['city'] = city or session['user_data'].get('city')
            session['user_data']['state'] = state or session['user_data'].get('state')
            session['user_data']['country'] = country or session['user_data'].get('country')
            session['user_data']['pincode'] = pincode or session['user_data'].get('pincode')
            session['user_data']['emergency_phone'] = emergency_phone or session['user_data'].get('emergency_phone')
            
            # ✅ IMPORTANT: Update profile_pic_url from Django response
            try:
                resp_data = response.json()
                print(f"   📦 Response data keys: {resp_data.keys() if isinstance(resp_data, dict) else 'not dict'}")
                
                # Try to get profile_pic from response
                pic = None
                if isinstance(resp_data, dict):
                    pic = resp_data.get('profile_pic')
                    if not pic and 'data' in resp_data:
                        pic = resp_data['data'].get('profile_pic')
                
                print(f"   📸 Profile pic from response: {pic}")
                
                if pic:
                    # Build full URL
                    if pic.startswith('http://') or pic.startswith('https://'):
                        new_pic_url = pic
                    elif pic.startswith('/media/'):
                        new_pic_url = f"{DJANGO_API_BASE}{pic}"
                    else:
                        new_pic_url = f"{DJANGO_API_BASE}/media/{pic}"
                    
                    session['user_data']['profile_pic_url'] = new_pic_url
                    print(f"   ✅ Profile pic URL updated: {new_pic_url}")
                elif has_new_image:
                    # If we uploaded but didn't get URL back, fetch it
                    print("   🔄 Fetching updated profile from Django...")
                    fetch_response = requests.get(
                        django_url,
                        headers=DJANGO_HEADERS,
                        timeout=10
                    )
                    if fetch_response.status_code == 200:
                        fetch_data = fetch_response.json()
                        pic = fetch_data.get('profile_pic')
                        if pic:
                            if pic.startswith('http'):
                                new_pic_url = pic
                            elif pic.startswith('/media/'):
                                new_pic_url = f"{DJANGO_API_BASE}{pic}"
                            else:
                                new_pic_url = f"{DJANGO_API_BASE}/media/{pic}"
                            session['user_data']['profile_pic_url'] = new_pic_url
                            print(f"   ✅ Profile pic URL fetched: {new_pic_url}")
                    
            except Exception as e:
                print(f"   ⚠️ Could not parse response: {e}")
            
            session.modified = True
            
            print(f"   ✅ Session profile_pic_url: {session['user_data'].get('profile_pic_url')}")
            
            return jsonify({
                'success': True,
                'message': 'Profile updated successfully!',
                'redirect_url': '/profile'
            }), 200
        
        else:
            error_msg = 'Failed to update profile'
            try:
                error_data = response.json()
                error_msg = error_data.get('error') or error_data.get('message') or str(error_data)
            except:
                error_msg = response.text[:200] if response.text else error_msg
            
            print(f"   ❌ Error: {error_msg}")
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except Exception as e:
        print(f"❌ Update Profile Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API: UPDATE PATIENT DETAILS
# =============================================================================
@app.route('/api/update-patient-details', methods=['POST'])
def api_update_patient_details():
    """Update patient address details"""
    try:
        if not session.get('is_logged_in'):
            return jsonify({'success': False, 'message': 'Please login first', 'redirect_url': '/login'}), 401
        
        user_data = session.get('user_data', {})
        patient_id = user_data.get('patient_id')
        
        if not patient_id:
            return jsonify({'success': False, 'message': 'Patient ID not found', 'redirect_url': '/login'}), 400
        
        data = request.get_json()
        
        address1 = data.get('address1', '').strip()
        address2 = data.get('address2', '').strip()
        full_address = f"{address1}, {address2}".strip(', ') if address2 else address1
        
        update_data = {
            'address': full_address,
            'city': data.get('city', '').strip(),
            'state': data.get('state', '').strip(),
            'country': data.get('country', '').strip(),
            'pincode': data.get('pincode', '').strip()
        }
        
        django_url = f"{DJANGO_PATIENT_SPECIFIC_ENDPOINT}{patient_id}/"
        
        try:
            response = requests.patch(django_url, json=update_data, headers=DJANGO_HEADERS, timeout=DJANGO_TIMEOUT)
        except requests.exceptions.Timeout:
            return jsonify({'success': False, 'message': 'Server timeout'}), 504
        except requests.exceptions.ConnectionError:
            return jsonify({'success': False, 'message': 'Cannot connect to server'}), 503
        
        if response.status_code in [200, 201]:
            session['user_data'].update(update_data)
            session['user_data']['address'] = full_address
            session.modified = True
            
            return jsonify({
                'success': True,
                'message': 'Details saved successfully!',
                'redirect_url': '/home'
            }), 200
        else:
            error_msg = 'Failed to update details'
            try:
                error_data = response.json()
                error_msg = error_data.get('error') or error_data.get('message', error_msg)
            except:
                pass
            
            return jsonify({'success': False, 'message': error_msg}), 400
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: SAVE MEMBER DETAILS
# =============================================================================
@app.route('/api/save-member-details', methods=['POST'])
def api_save_member_details():
    """Save member details"""
    try:
        if not session.get('is_logged_in'):
            return jsonify({'success': False, 'message': 'Please login first', 'redirect_url': '/login'}), 401

        user_data = session.get('user_data', {})
        patient_id = user_data.get('patient_id')

        if not patient_id:
            return jsonify({'success': False, 'message': 'Patient ID not found'}), 400

        data = request.get_json()
        relation = data.get('relation', 'other')
        
        dob = data.get('dob', '')
        if dob and '/' in dob:
            parts = dob.split('/')
            if len(parts) == 3:
                dob = f"{parts[2]}-{parts[1]}-{parts[0]}"
        
        member_data = {
            'patient': patient_id,
            'full_name': data.get('fullName'),
            'dob': dob if dob else None,
            'email': user_data.get('email', ''),
            'phone': data.get('phone'),
            'password': 'member_default_123',
            'gender': data.get('gender'),
            'address': data.get('address'),
            'city': data.get('city'),
            'state': data.get('state'),
            'country': data.get('country'),
            'pincode': data.get('pincode'),
            'relation': relation
        }

        if relation == 'self':
            update_data = {
                'address': data.get('address'),
                'city': data.get('city'),
                'state': data.get('state'),
                'country': data.get('country'),
                'pincode': data.get('pincode')
            }
            
            try:
                requests.patch(
                    f"{DJANGO_PATIENT_SPECIFIC_ENDPOINT}{patient_id}/",
                    json=update_data,
                    headers=DJANGO_HEADERS,
                    timeout=DJANGO_TIMEOUT
                )
            except:
                pass
            
            session['user_data'].update(update_data)
            session.modified = True

        response = requests.post(
            DJANGO_MEMBER_ENDPOINT,
            json=member_data,
            headers=DJANGO_HEADERS,
            timeout=DJANGO_TIMEOUT
        )

        if response.status_code in [200, 201]:
            return jsonify({
                'success': True,
                'message': 'Details saved successfully!',
                'redirect_url': '/home'
            }), 200
        else:
            error_msg = 'Failed to save details'
            try:
                error_data = response.json()
                if isinstance(error_data, dict):
                    for field, msgs in error_data.items():
                        if isinstance(msgs, list):
                            error_msg = f"{field}: {msgs[0]}"
                        else:
                            error_msg = f"{field}: {msgs}"
                        break
            except:
                pass
            
            return jsonify({'success': False, 'message': error_msg}), 400

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: GET CAREGIVERS
# =============================================================================
# =============================================================================
# API: GET CAREGIVERS (SINGLE UNIFIED ENDPOINT)
# =============================================================================
@app.route('/api/caregivers', methods=['GET', 'POST'])
def api_get_caregivers():
    """API endpoint to fetch caregivers with filters"""
    try:
        # Get filters from request (GET params or POST body)
        if request.method == 'POST':
            filters = request.get_json() or {}
        else:
            filters = {}
            
            # Service Type
            service_type = request.args.get('service_type') or request.args.get('serviceType')
            if service_type:
                filters['serviceType'] = service_type
            
            # Location Type
            location_type = request.args.get('location_type') or request.args.get('locationType')
            if location_type:
                filters['locationType'] = location_type
            
            # Pay Rate
            payrate_min = request.args.get('payrate_min') or request.args.get('payrateMin')
            payrate_max = request.args.get('payrate_max') or request.args.get('payrateMax')
            if payrate_min:
                filters['payrateMin'] = int(payrate_min)
            if payrate_max:
                filters['payrateMax'] = int(payrate_max)
            
            # Rating
            rating = request.args.get('rating')
            if rating:
                filters['rating'] = float(rating)
            
            # Services (comma-separated)
            services = request.args.get('services') or request.args.get('service')
            if services:
                filters['services'] = [s.strip() for s in services.split(',') if s.strip()]
            
            # Languages (comma-separated)
            languages = request.args.get('languages')
            if languages:
                filters['languages'] = [l.strip() for l in languages.split(',') if l.strip()]
            
            # Skills (comma-separated)
            skills = request.args.get('skills')
            if skills:
                filters['skills'] = [s.strip() for s in skills.split(',') if s.strip()]
            
            # Preferences (comma-separated)
            preferences = request.args.get('preferences')
            if preferences:
                filters['preferences'] = [p.strip() for p in preferences.split(',') if p.strip()]
            
            # City
            city = request.args.get('city')
            if city:
                filters['city'] = city
            
            # Gender
            gender = request.args.get('gender')
            if gender:
                filters['gender'] = gender
        
        limit = request.args.get('limit', 20, type=int)
        
        print(f"\n🔍 API Caregivers Request")
        print(f"   Method: {request.method}")
        print(f"   Filters: {filters}")
        print(f"   Limit: {limit}")
        
        # Fetch caregivers with filters
        caregivers = fetch_caregivers(filter_params=filters if filters else None, limit=limit)
        
        return jsonify({
            'success': True,
            'count': len(caregivers),
            'filters_applied': filters,
            'caregivers': caregivers
        }), 200
        
    except Exception as e:
        print(f"❌ API Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/caregiver/<int:id>', methods=['GET'])
def api_get_caregiver(id):
    """API endpoint to fetch single caregiver"""
    try:
        if not session.get('is_logged_in'):
            return jsonify({'success': False, 'message': 'Please login first'}), 401
        
        caregiver = fetch_caregiver_by_id(id)
        
        if caregiver:
            return jsonify({'success': True, 'caregiver': caregiver}), 200
        else:
            return jsonify({'success': False, 'message': 'Caregiver not found'}), 404
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# API: CONFIRM BOOKING
# =============================================================================
@app.route('/api/confirm-booking', methods=['POST'])
def api_confirm_booking():
    """API to confirm booking"""
    try:
        if not session.get('is_logged_in'):
            return jsonify({'success': False, 'message': 'Please login first'}), 401
        
        user_data = session.get('user_data', {})
        patient_id = user_data.get('patient_id')
        
        data = request.get_json()
        
        booking_data = {
            'patient_id': patient_id,
            'caregiver_id': data.get('caregiver_id'),
            'member_id': data.get('patient_id') if data.get('patient_id') != 'self' else None,
            'service_type': data.get('service_type'),
            'date': data.get('date'),
            'start_time': data.get('start_time'),
            'duration_hours': data.get('duration_hours'),
            'notes': data.get('notes', ''),
            'total_price': data.get('total_price'),
            'status': 'pending'
        }
        
        # TODO: Send to Django booking endpoint
        
        return jsonify({
            'success': True,
            'message': 'Booking confirmed successfully!',
            'booking_id': 'temp_' + str(data.get('caregiver_id')),
            'redirect_url': '/bookings'
        }), 200
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# =============================================================================
# DEBUG ENDPOINT
# =============================================================================
@app.route('/api/debug/session')
def debug_session():
    """Debug endpoint to view session data"""
    return jsonify({
        'signup_data': session.get('signup_data'),
        'login_data': session.get('login_data'),
        'forgot_data': session.get('forgot_data'),
        'user_data': session.get('user_data'),
        'is_logged_in': session.get('is_logged_in'),
        'stored_otp': session.get('stored_otp'),
        'auth_flow': session.get('auth_flow'),
        'user_email': session.get('user_email')
    })


# =============================================================================
# RUN APPLICATION
# =============================================================================
if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("🏥 PATIENT FLASK APPLICATION")
    print("=" * 60)
    print(f"Django API:       {DJANGO_API_BASE}")
    print(f"OTP Endpoint:     {DJANGO_OTP_ENDPOINT}")
    print("=" * 60 + "\n")
    
    test_django_connection()
    
    app.run(debug=True, port=5002, host='0.0.0.0')