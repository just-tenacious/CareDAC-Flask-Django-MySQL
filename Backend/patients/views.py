from django.http import JsonResponse
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework import status
from django.core.mail import send_mail

from .models import (
    PatientMaster, PatientCondition, PatientHelp, PatientService, 
    PatientLanguage, PatientPayments, MemberDetails, SpecialNeeds
)
from .serializers import (
    PatientMasterSerializer, PatientConditionSerializer, PatientHelpSerializer,
    PatientServiceSerializer, PatientLanguageSerializer, PatientPaymentsSerializer,
    MemberDetailsSerializer, SpecialNeedsSerializer, PatientLoginSerializer, 
    ForgotPasswordSerializer
)


def patients_home(request):
    return JsonResponse({"message": "Patients API Root"})


def patients_list(request):
    return JsonResponse({"message": "List of patients (sample API)"})


# =============================================================================
# AUTHENTICATION ENDPOINTS
# =============================================================================

@api_view(['POST'])
def patient_login(request):
    """Patient login endpoint"""
    serializer = PatientLoginSerializer(data=request.data)
    if serializer.is_valid():
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']
        
        try:
            patient = PatientMaster.objects.get(email=email)
        except PatientMaster.DoesNotExist:
            return Response(
                {"error": "Invalid email or password"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # For testing. In production, use hashed passwords
        if patient.password == password:
            # Include profile_pic_url in response
            profile_pic_url = None
            if patient.profile_pic:
                profile_pic_url = request.build_absolute_uri(patient.profile_pic.url)
            
            return Response({
                "message": "Login successful",
                "patient_id": patient.patient_id,
                "full_name": patient.full_name,
                "email": patient.email,
                "profile_pic_url": profile_pic_url
            })
        else:
            return Response(
                {"error": "Invalid email or password"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def forgot_password(request):
    """
    Forgot password endpoint
    - If only email provided: Verify email exists (for OTP sending)
    - If email + new_password provided: Update password (after OTP verification)
    """
    serializer = ForgotPasswordSerializer(data=request.data)
    if serializer.is_valid():
        email = serializer.validated_data['email']
        new_password = request.data.get('new_password')
        
        try:
            patient = PatientMaster.objects.get(email=email)
            
            # If new_password is provided, update it
            if new_password:
                patient.password = new_password  # In production: hash this!
                patient.save()
                return Response({
                    "message": "Password updated successfully"
                }, status=status.HTTP_200_OK)
            
            # Otherwise, just confirm email exists (for OTP flow)
            return Response({
                "message": f"Password recovery email sent to {email}"
            }, status=status.HTTP_200_OK)
            
        except PatientMaster.DoesNotExist:
            return Response(
                {"error": "Email not found"}, 
                status=status.HTTP_404_NOT_FOUND
            )
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# =============================================================================
# PATIENT INFO ENDPOINTS
# =============================================================================

@api_view(['GET', 'POST', 'PATCH'])
def patient_info(request):
    """
    GET: List all patients
    POST: Create new patient (strict - all required fields)
    PATCH: Create new patient (flexible - minimal fields)
    """
    if request.method == 'GET':
        patients = PatientMaster.objects.all()
        serializer = PatientMasterSerializer(patients, many=True, context={'request': request})
        return Response(serializer.data)
    
    elif request.method == 'POST':
        # Strict POST: all required fields must be present
        serializer = PatientMasterSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'PATCH':
        # Flexible PATCH: create new patient with only required fields
        email = request.data.get('email')
        full_name = request.data.get('full_name')
        password = request.data.get('password')
        
        # Check if patient already exists
        if email and PatientMaster.objects.filter(email=email).exists():
            return Response(
                {"error": "Patient with this email already exists"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not email or not full_name or not password:
            return Response(
                {"error": "email, full_name, and password are required"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create patient with partial data
        patient_data = {
            'email': email,
            'full_name': full_name,
            'password': password,
        }
        
        # Add optional fields if provided
        optional_fields = [
            'phone', 'dob', 'gender', 'address', 'city', 
            'state', 'country', 'pincode', 'emergency_phone'
        ]
        for field in optional_fields:
            if field in request.data:
                patient_data[field] = request.data.get(field)
        
        serializer = PatientMasterSerializer(data=patient_data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {"message": "Patient created successfully", "data": serializer.data}, 
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def patient_specific_info(request, patient_id):
    """
    GET: Retrieve patient by ID
    PUT: Full update
    PATCH: Partial update (supports file upload for profile_pic)
    DELETE: Delete patient
    """
    try:
        patient = PatientMaster.objects.get(pk=patient_id)
    except PatientMaster.DoesNotExist:
        return Response(
            {"error": "Patient not found"}, 
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == 'GET':
        serializer = PatientMasterSerializer(patient, context={'request': request})
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = PatientMasterSerializer(
            patient, 
            data=request.data, 
            context={'request': request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'PATCH':
        # Handle file upload
        data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        
        # If profile_pic is in FILES, it will be handled automatically
        if 'profile_pic' in request.FILES:
            data['profile_pic'] = request.FILES['profile_pic']
        
        serializer = PatientMasterSerializer(
            patient, 
            data=data, 
            partial=True, 
            context={'request': request}
        )
        
        if serializer.is_valid():
            # Delete old profile pic if new one is uploaded
            if 'profile_pic' in request.FILES and patient.profile_pic:
                try:
                    patient.profile_pic.delete(save=False)
                except Exception as e:
                    print(f"Could not delete old profile pic: {e}")
            
            serializer.save()
            return Response({
                "message": "Patient updated successfully", 
                "data": serializer.data
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        # Delete profile pic file when deleting patient
        if patient.profile_pic:
            try:
                patient.profile_pic.delete(save=False)
            except:
                pass
        patient.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# PATIENT CONDITIONS
# =============================================================================

@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def patient_conditions(request, patient_id):
    """Patient conditions CRUD"""
    conditions = PatientCondition.objects.filter(patient_id=patient_id)

    if request.method == 'GET':
        serializer = PatientConditionSerializer(conditions, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = PatientConditionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'PUT':
        return Response(
            {"error": "Bulk update not implemented"}, 
            status=status.HTTP_400_BAD_REQUEST
        )

    elif request.method == 'DELETE':
        conditions.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# PATIENT SERVICES
# =============================================================================

@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def patient_services(request, patient_id=None):
    """Patient services CRUD"""
    
    if patient_id is None:
        if request.method == 'GET':
            services = PatientService.objects.all()
            serializer = PatientServiceSerializer(services, many=True)
            return Response(serializer.data)

        if request.method == 'POST':
            serializer = PatientServiceSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        service = PatientService.objects.get(pk=patient_id)
    except PatientService.DoesNotExist:
        return Response(
            {"error": "Service not found"}, 
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == 'GET':
        serializer = PatientServiceSerializer(service)
        return Response(serializer.data)

    if request.method == 'PUT':
        serializer = PatientServiceSerializer(service, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    if request.method == 'DELETE':
        service.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# PATIENT HELP
# =============================================================================

@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def patient_help(request, patient_id=None):
    """Patient help CRUD"""
    
    if patient_id is None:
        if request.method == 'GET':
            helps = PatientHelp.objects.all()
            serializer = PatientHelpSerializer(helps, many=True)
            return Response(serializer.data)

        if request.method == 'POST':
            serializer = PatientHelpSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        help_entry = PatientHelp.objects.get(patient_id=patient_id)
    except PatientHelp.DoesNotExist:
        return Response(
            {"error": "Help entry not found"}, 
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == 'GET':
        serializer = PatientHelpSerializer(help_entry)
        return Response(serializer.data)

    if request.method == 'PUT':
        serializer = PatientHelpSerializer(help_entry, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    if request.method == 'DELETE':
        help_entry.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# PATIENT LANGUAGES
# =============================================================================

@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def patient_languages(request, patient_id=None):
    """Patient languages CRUD"""
    
    if patient_id is None:
        if request.method == 'GET':
            languages = PatientLanguage.objects.all()
            serializer = PatientLanguageSerializer(languages, many=True)
            return Response(serializer.data)

        if request.method == 'POST':
            serializer = PatientLanguageSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        language = PatientLanguage.objects.get(patient_id=patient_id)
    except PatientLanguage.DoesNotExist:
        return Response(
            {"error": "Language entry not found"}, 
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == 'GET':
        serializer = PatientLanguageSerializer(language)
        return Response(serializer.data)

    if request.method == 'PUT':
        serializer = PatientLanguageSerializer(language, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    if request.method == 'DELETE':
        language.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# PATIENT PAYMENTS
# =============================================================================

@api_view(['GET', 'POST'])
def patient_payments(request, patient_id):
    """Patient payments CRUD"""
    try:
        payment = PatientPayments.objects.get(patient_id=patient_id)
    except PatientPayments.DoesNotExist:
        return Response(status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = PatientPaymentsSerializer(payment)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = PatientPaymentsSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# =============================================================================
# MEMBER DETAILS
# =============================================================================

@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def member_details(request, patient_id=None):
    """Member details CRUD"""
    
    if patient_id is None:
        if request.method == 'GET':
            members = MemberDetails.objects.all()
            serializer = MemberDetailsSerializer(members, many=True)
            return Response(serializer.data)
        
        elif request.method == 'POST':
            serializer = MemberDetailsSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    else:
        if request.method == 'GET':
            members = MemberDetails.objects.filter(patient_id=patient_id)
            serializer = MemberDetailsSerializer(members, many=True)
            return Response(serializer.data)

        elif request.method in ['PUT', 'DELETE']:
            member_id = request.data.get('member_id')
            if not member_id:
                return Response(
                    {"error": "member_id is required for PUT/DELETE"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                member = MemberDetails.objects.get(
                    member_id=member_id, 
                    patient_id=patient_id
                )
            except MemberDetails.DoesNotExist:
                return Response(
                    {"error": "Member not found"}, 
                    status=status.HTTP_404_NOT_FOUND
                )

            if request.method == 'PUT':
                serializer = MemberDetailsSerializer(member, data=request.data)
                if serializer.is_valid():
                    serializer.save()
                    return Response(serializer.data)
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            elif request.method == 'DELETE':
                member.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)


# =============================================================================
# SPECIAL NEEDS
# =============================================================================

@api_view(['GET', 'POST'])
def special_needs_list(request):
    """List all or create new special needs"""
    if request.method == 'GET':
        needs = SpecialNeeds.objects.all()
        serializer = SpecialNeedsSerializer(needs, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = SpecialNeedsSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'DELETE'])
def special_needs_by_patient(request, patient_id):
    """Get, update, or delete special needs for a specific patient"""
    needs = SpecialNeeds.objects.filter(patient_id=patient_id)

    if request.method == 'GET':
        serializer = SpecialNeedsSerializer(needs, many=True)
        return Response(serializer.data)

    elif request.method == 'PUT':
        try:
            need = SpecialNeeds.objects.get(
                pk=request.data.get('id'), 
                patient_id=patient_id
            )
        except SpecialNeeds.DoesNotExist:
            return Response(
                {"error": "Special Need not found"}, 
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = SpecialNeedsSerializer(need, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        try:
            need = SpecialNeeds.objects.get(
                pk=request.data.get('id'), 
                patient_id=patient_id
            )
        except SpecialNeeds.DoesNotExist:
            return Response(
                {"error": "Special Need not found"}, 
                status=status.HTTP_404_NOT_FOUND
            )

        need.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

from django.http import JsonResponse

def booking_list(request):
    """List all bookings - placeholder"""
    return JsonResponse({
        'message': 'Booking list feature coming soon',
        'status': 'placeholder',
        'bookings': []
    })


def booking_detail(request, booking_id):
    """Get, update, or delete a specific booking"""
    if request.method == 'GET':
        return JsonResponse({
            'booking_id': booking_id,
            'status': 'placeholder',
            'message': 'Booking details will be implemented here.'
        })

    if request.method in ['PUT', 'PATCH']:
        return JsonResponse({
            'message': 'Booking updated',
            'booking_id': booking_id
        }, status=200)

    if request.method == 'DELETE':
        return JsonResponse(status=204)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


def patient_bookings(request, patient_id):
    """Get all bookings for a specific patient"""
    if request.method == 'GET':
        return JsonResponse({
            'patient_id': patient_id,
            'bookings': [],
            'message': 'Patient bookings feature coming soon'
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


def caregiver_bookings(request, caregiver_id):
    """Get all bookings for a specific caregiver"""
    if request.method == 'GET':
        return JsonResponse({
            'caregiver_id': caregiver_id,
            'bookings': [],
            'message': 'Caregiver bookings feature coming soon'
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    