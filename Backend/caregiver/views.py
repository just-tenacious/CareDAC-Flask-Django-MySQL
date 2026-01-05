from django.http import JsonResponse
from rest_framework import status
from rest_framework.decorators import api_view , parser_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from .serializer import CaregiverInfoSerializer, CaregiverDocumentsSerializer , CaregiverLanguageSerializer , CaregiverDetailsSerializer , CaregiverPaymentSerializer
from .models import CaregiverInfo, CaregiverDocuments , CaregiverDetails, CaregiverLanguage , CaregiverPayments
import os
from django.utils.crypto import get_random_string
from django.core.mail import send_mail  

@api_view(['GET','POST'])
def caregiver_home(request):
    status = {'message': ''}
    if request.method == 'GET':
        status['message'] = "This is GET method"
        return Response(status)
    elif request.method == 'POST':
        status['message'] = "This is POST method"
        return Response(status)


@api_view(['POST'])
def caregiver_login(request):

    email = request.data.get('email')
    password = request.data.get('password')

    if not email or not password:
        return Response(
            {"error": "Email and password are required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        caregiver = CaregiverInfo.objects.get(email=email)
    except CaregiverInfo.DoesNotExist:
        return Response(
            {"error": "Invalid email or password."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    # If password is stored as plain text (not recommended)
    if caregiver.password != password:
        return Response(
            {"error": "Invalid email or password."},
            status=status.HTTP_401_UNAUTHORIZED
        )

    # Optionally, you could use a serializer to return caregiver info
    serializer = CaregiverInfoSerializer(caregiver)
    return Response({
        "message": "Login successful",
        "caregiver": serializer.data
    })

@api_view(['POST'])
def caregiver_forgot_password(request):
    """
    Send a temporary password to caregiver email.
    """
    email = request.data.get('email')
    
    if not email:
        return Response({"error": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        caregiver = CaregiverInfo.objects.get(email=email)
    except CaregiverInfo.DoesNotExist:
        return Response({"error": "No account found with this email."}, status=status.HTTP_404_NOT_FOUND)
    
    # Generate a temporary password
    temp_password = get_random_string(length=8)  # e.g., "aB3dE9hJ"
    
    # Update caregiver password (plain text for now, but can hash if using hashed passwords)
    caregiver.password = temp_password
    caregiver.save()
    
    # Send email
    subject = "Password Reset Request"
    message = f"Hello {caregiver.full_name},\n\nYour temporary password is: {temp_password}\nPlease login and change your password immediately."
    from_email = None  # uses DEFAULT_FROM_EMAIL
    recipient_list = [email]
    
    try:
        send_mail(subject, message, from_email, recipient_list)
    except Exception as e:
        return Response({"error": f"Failed to send email: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return Response({"message": "Temporary password sent to your email."})


@api_view(['GET', 'POST', 'PUT', 'PATCH'])
@parser_classes([MultiPartParser, FormParser]) 
def caregiverInfo(request):
    if request.method == 'GET':
        objs = CaregiverInfo.objects.all()
        serializer = CaregiverInfoSerializer(objs, many=True)
        return Response(serializer.data)

    elif request.method == 'PUT':
        caregiver_id = request.query_params.get('id')
        if not caregiver_id:
            return Response(
                {"error": "ID is required for PUT update."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            doc = CaregiverInfo.objects.get(id=caregiver_id)
        except CaregiverInfo.DoesNotExist:
            return Response(
                {"error": "Object not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = CaregiverInfoSerializer(doc, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'PATCH':
        # Flexible signup: create caregiver with only required fields (email, full_name, password)
        email = request.data.get('email')
        full_name = request.data.get('full_name')
        password = request.data.get('password')
        
        caregiver_id = request.query_params.get('id')
        
        if caregiver_id:
            # PATCH update existing caregiver with partial data
            try:
                caregiver = CaregiverInfo.objects.get(caregiver_id=caregiver_id)
            except CaregiverInfo.DoesNotExist:
                return Response(
                    {"error": "Caregiver not found."},
                    status=status.HTTP_404_NOT_FOUND
                )
            serializer = CaregiverInfoSerializer(caregiver, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response({"message": "Caregiver updated successfully", "data": serializer.data})
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        else:
            # Create new caregiver with partial data
            if not email or not full_name or not password:
                return Response({"error": "email, full_name, and password are required"}, status=status.HTTP_400_BAD_REQUEST)
            
            if CaregiverInfo.objects.filter(email=email).exists():
                return Response({"error": "Caregiver with this email already exists"}, status=status.HTTP_400_BAD_REQUEST)
            
            caregiver_data = {
                'email': email,
                'full_name': full_name,
                'password': password,
            }
            # Add optional fields if provided
            optional_fields = ['phone_no', 'dob', 'gender', 'address', 'country', 'state', 'city', 'pincode', 'profile_pic', 'acc_status']
            for field in optional_fields:
                if field in request.data:
                    caregiver_data[field] = request.data.get(field)
                elif field in request.FILES:
                    caregiver_data[field] = request.FILES.get(field)
            
            serializer = CaregiverInfoSerializer(data=caregiver_data)
            if serializer.is_valid():
                serializer.save()
                return Response({"message": "Caregiver created successfully", "data": serializer.data}, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    else:  # POST - strict mode (all fields required)
        data = request.data
        print("FILES =>", request.FILES)  
        print("DATA  =>", request.data)

        serializer = CaregiverInfoSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors)


@api_view(['GET', 'POST'])
@parser_classes([MultiPartParser, FormParser])
def caregiverDocumentsList(request):    
    if request.method == 'GET':
        docs = CaregiverDocuments.objects.all()
        serializer = CaregiverDocumentsSerializer(docs, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        print("FILES =>", request.FILES)  
        print("DATA  =>", request.data)
        serializer = CaregiverDocumentsSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH'])
def caregiverDocuments(request, pk):    
    try:
        doc = CaregiverDocuments.objects.get(pk=pk)
    except CaregiverDocuments.DoesNotExist:
        return Response({"error": "Document not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = CaregiverDocumentsSerializer(doc)
        return Response(serializer.data)

    elif request.method == 'PUT':
        serializer = CaregiverDocumentsSerializer(doc, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'PATCH':
        serializer = CaregiverDocumentsSerializer(doc, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET','POST','PUT'])
# def caregiverDetails(request):
#     if request.method == 'GET':
#         details = CaregiverDetails.objects.all()
#         serializer = CaregiverDetailsSerializer(details, many=True)
#         return Response(serializer.data)
#     elif request.method == 'POST':
#         data = request.data
#         serializer = CaregiverDetailsSerializer(data=data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data)
#         return Response(serializer.errors)
#     elif request.method == 'PUT':
#         data = request.data
#         serializer = CaregiverDetailsSerializer(data=data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data)
#         return Response(serializer.errors)

@api_view(['GET', 'POST', 'PUT'])
def caregiverDetails(request, caregiver_id=None):
    """
    GET: Fetch caregiver details. If caregiver_id is provided, fetch only for that caregiver.
    POST: Add new caregiver details
    PUT: Update existing caregiver details by caregiver_id
    """
    if request.method == 'GET':
        if caregiver_id:
            try:
                details = CaregiverDetails.objects.get(caregiver_id=caregiver_id)
                serializer = CaregiverDetailsSerializer(details)
            except CaregiverDetails.DoesNotExist:
                return Response({"error": "Caregiver details not found"}, status=status.HTTP_404_NOT_FOUND)
        else:
            details = CaregiverDetails.objects.all()
            serializer = CaregiverDetailsSerializer(details, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = CaregiverDetailsSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'PUT':
        if not caregiver_id:
            return Response({"error": "caregiver_id is required for PUT"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            details = CaregiverDetails.objects.get(caregiver_id=caregiver_id)
        except CaregiverDetails.DoesNotExist:
            return Response({"error": "Caregiver details not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = CaregiverDetailsSerializer(details, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET','POST','PUT','DELETE'])
def caregiverLanguage(request):
    status = {'message': ''}
    if request.method == 'GET':
        languages = CaregiverLanguage.objects.all()
        serializer = CaregiverLanguageSerializer(languages, many=True)
        return Response(serializer.data)
    elif request.method == 'POST':
        data = request.data
        serializer = CaregiverLanguageSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors)
    elif request.method == 'PUT':
        data = request.data
        serializer = CaregiverLanguageSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors)
    elif request.method == 'DELETE':
        status['message'] = "This is DELETE method for Caregiver Language"
        return Response(status)

@api_view(['GET','POST','PUT','DELETE'])
def caregiverPayments(request):
    status = {'message': ''}
    if request.method == 'GET':
        payment = CaregiverPayments.objects.all()
        serializer = CaregiverPaymentSerializer(payment, many=True)
        return Response(serializer.data)
    elif request.method == 'POST':
        data = request.data
        serializer = CaregiverPaymentSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors)
    elif request.method == 'PUT':
        data = request.data
        serializer = CaregiverPaymentSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors)
    elif request.method == 'DELETE':
        data = request.data
        obj = CaregiverPayments.get(pk=data['payment_id'])
        obj.delete()
        status['message'] = "Payment method deleted successfully"
        
@api_view(['GET', 'POST', 'PUT', 'DELETE'])
def specificCaregiverPayment(request, caregiver_id):
    """
    GET: Get all payment methods for a caregiver
    POST: Add new payment method for a caregiver
    PUT: Update a specific payment method
    DELETE: Delete all payment methods for this caregiver
    """
    
    # POST - Create new payment
    if request.method == 'POST':
        data = request.data.copy()
        data['caregiver_id'] = caregiver_id
        
        serializer = CaregiverPaymentSerializer(data=data)
        if serializer.is_valid():
            # ✅ If this card is set as primary, unset all other cards first
            if serializer.validated_data.get('set_primary') == True:
                CaregiverPayments.objects.filter(caregiver_id=caregiver_id).update(set_primary=False)
            
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    # For GET, PUT, DELETE
    payments = CaregiverPayments.objects.filter(caregiver_id=caregiver_id)
    
    if request.method == 'GET':
        if not payments.exists():
            return Response([], status=status.HTTP_200_OK)
        serializer = CaregiverPaymentSerializer(payments, many=True)
        return Response(serializer.data)

    elif request.method == 'PUT':
        payment_id = request.data.get('payment_id')
        if not payment_id:
            return Response({"error": "payment_id is required to update a payment"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            payment = CaregiverPayments.objects.get(pk=payment_id, caregiver_id=caregiver_id)
        except CaregiverPayments.DoesNotExist:
            return Response({"error": "Payment method not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = CaregiverPaymentSerializer(payment, data=request.data, partial=True)
        if serializer.is_valid():
            # ✅ If this card is set as primary, unset all other cards first
            if serializer.validated_data.get('set_primary') == True:
                CaregiverPayments.objects.filter(caregiver_id=caregiver_id).exclude(pk=payment_id).update(set_primary=False)
            
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        if not payments.exists():
            return Response({"error": "No payment methods found"}, status=status.HTTP_404_NOT_FOUND)
        payments.delete()
        return Response({"message": "All payment methods deleted successfully"}, status=status.HTTP_204_NO_CONTENT)


@api_view(['GET', 'PUT', 'DELETE'])
def singlePaymentMethod(request, payment_id):
    """Get, Update, or Delete individual payment method"""
    try:
        payment = CaregiverPayments.objects.get(pk=payment_id)
    except CaregiverPayments.DoesNotExist:
        return Response({"error": "Payment method not found"}, status=status.HTTP_404_NOT_FOUND)
    
    if request.method == 'GET':
        serializer = CaregiverPaymentSerializer(payment)
        return Response(serializer.data)
    
    elif request.method == 'PUT':
        serializer = CaregiverPaymentSerializer(payment, data=request.data, partial=True)
        if serializer.is_valid():
            # ✅ If this card is set as primary, unset all other cards first
            if serializer.validated_data.get('set_primary') == True:
                CaregiverPayments.objects.filter(
                    caregiver_id=payment.caregiver_id
                ).exclude(pk=payment_id).update(set_primary=False)
            
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        payment.delete()
        return Response({"message": "Payment method deleted"}, status=status.HTTP_204_NO_CONTENT)