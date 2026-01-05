from rest_framework import serializers
from .models import (
    PatientMaster, PatientCondition, PatientHelp, 
    PatientService, PatientLanguage, PatientPayments, 
    MemberDetails, SpecialNeeds
)
from caredac_admin.models import ServicesOffered


# ============================================
# AUTHENTICATION SERIALIZERS
# ============================================
class PatientLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


# ============================================
# PATIENT SIGNUP SERIALIZER (Minimal fields)
# ============================================
class PatientSignupSerializer(serializers.ModelSerializer):
    """
    Used for initial registration - only required fields
    """
    class Meta:
        model = PatientMaster
        fields = ['full_name', 'email', 'password', 'phone']
        extra_kwargs = {
            'password': {'write_only': True},
            'phone': {'required': False, 'allow_blank': True, 'allow_null': True},
        }

    def validate_email(self, value):
        if PatientMaster.objects.filter(email=value).exists():
            raise serializers.ValidationError("A patient with this email already exists.")
        return value

    def create(self, validated_data):
        # Optional: Hash password before saving
        # from django.contrib.auth.hashers import make_password
        # validated_data['password'] = make_password(validated_data['password'])
        return super().create(validated_data)


# ============================================
# PATIENT PROFILE UPDATE SERIALIZER
# ============================================
class PatientProfileUpdateSerializer(serializers.ModelSerializer):
    """
    Used for updating profile after signup - all fields optional
    """
    class Meta:
        model = PatientMaster
        fields = [
            'full_name', 'dob', 'email', 'phone', 'gender',
            'address', 'city', 'state', 'country', 'pincode'
        ]
        extra_kwargs = {
            'full_name': {'required': False},
            'dob': {'required': False, 'allow_null': True},
            'email': {'required': False},
            'phone': {'required': False, 'allow_blank': True, 'allow_null': True},
            'gender': {'required': False, 'allow_blank': True, 'allow_null': True},
            'address': {'required': False, 'allow_blank': True, 'allow_null': True},
            'city': {'required': False, 'allow_blank': True, 'allow_null': True},
            'state': {'required': False, 'allow_blank': True, 'allow_null': True},
            'country': {'required': False, 'allow_blank': True, 'allow_null': True},
            'pincode': {'required': False, 'allow_blank': True, 'allow_null': True},
        }


# ============================================
# PATIENT MASTER SERIALIZER (Full - for GET/PUT)
# ============================================
class PatientMasterSerializer(serializers.ModelSerializer):
    """
    Used for retrieving and full updates of patient data
    """
    class Meta:
        model = PatientMaster
        fields = '__all__'
        extra_kwargs = {
            'password': {'write_only': True},
            'phone': {'required': False, 'allow_blank': True, 'allow_null': True},
            'dob': {'required': False, 'allow_null': True},
            'gender': {'required': False, 'allow_blank': True, 'allow_null': True},
            'address': {'required': False, 'allow_blank': True, 'allow_null': True},
            'city': {'required': False, 'allow_blank': True, 'allow_null': True},
            'state': {'required': False, 'allow_blank': True, 'allow_null': True},
            'country': {'required': False, 'allow_blank': True, 'allow_null': True},
            'pincode': {'required': False, 'allow_blank': True, 'allow_null': True},
        }


# ============================================
# PATIENT CONDITION SERIALIZER
# ============================================
class PatientConditionSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model = PatientCondition
        fields = ['condition_id', 'condition', 'patient', 'patient_name']


# ============================================
# PATIENT HELP SERIALIZER
# ============================================
class PatientHelpSerializer(serializers.ModelSerializer):
    help_name = serializers.CharField(source='help.help_name', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model = PatientHelp
        fields = ['patient_help_id', 'patient', 'patient_name', 'help', 'help_name']


# ============================================
# PATIENT SERVICE SERIALIZER
# ============================================
class PatientServiceSerializer(serializers.ModelSerializer):
    services_list = serializers.SerializerMethodField()
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model = PatientService
        fields = ['patient_service_id', 'patient', 'patient_name', 'services', 'services_list']

    def get_services_list(self, obj):
        import json
        try:
            service_ids = json.loads(obj.services)
        except:
            try:
                service_ids = [s.strip() for s in obj.services.split(',') if s.strip()]
            except:
                return []
        
        try:
            service_ids = [int(s) for s in service_ids if s]
        except:
            return []
        
        names = ServicesOffered.objects.filter(
            services_id__in=service_ids
        ).values_list('services', flat=True)
        
        return list(names)


# ============================================
# PATIENT LANGUAGE SERIALIZER
# ============================================
class PatientLanguageSerializer(serializers.ModelSerializer):
    language_name = serializers.CharField(source='language.language', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model = PatientLanguage
        fields = ['patient_language_id', 'patient', 'patient_name', 'language', 'language_name']


# ============================================
# PATIENT PAYMENTS SERIALIZER (THIS WAS MISSING!)
# ============================================
class PatientPaymentsSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    # Mask card number for security
    masked_card_number = serializers.SerializerMethodField()

    class Meta:
        model = PatientPayments
        fields = [
            'payment_id', 'card_name', 'card_number', 'masked_card_number',
            'expiry_date', 'cvv', 'set_primary', 'patient', 'patient_name'
        ]
        extra_kwargs = {
            'cvv': {'write_only': True},  # Never expose CVV
            'card_number': {'write_only': True},  # Only write, use masked for read
        }

    def get_masked_card_number(self, obj):
        if obj.card_number:
            return f"****-****-****-{obj.card_number[-4:]}"
        return None


# ============================================
# MEMBER DETAILS SERIALIZER
# ============================================
class MemberDetailsSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model = MemberDetails
        fields = [
            'member_id', 'full_name', 'dob', 'email', 'phone', 'password',
            'gender', 'address', 'city', 'state', 'country', 'pincode',
            'relation', 'patient', 'patient_name'
        ]
        extra_kwargs = {
            'password': {'write_only': True},
            'dob': {'required': False, 'allow_null': True},
            'phone': {'required': False, 'allow_blank': True, 'allow_null': True},
            'gender': {'required': False, 'allow_blank': True, 'allow_null': True},
            'address': {'required': False, 'allow_blank': True, 'allow_null': True},
            'city': {'required': False, 'allow_blank': True, 'allow_null': True},
            'state': {'required': False, 'allow_blank': True, 'allow_null': True},
            'country': {'required': False, 'allow_blank': True, 'allow_null': True},
            'pincode': {'required': False, 'allow_blank': True, 'allow_null': True},
        }


# ============================================
# SPECIAL NEEDS SERIALIZER
# ============================================
class SpecialNeedsSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)

    class Meta:
        model = SpecialNeeds
        fields = ['special_need_id', 'needs', 'patient', 'patient_name']