from rest_framework import serializers
from .models import CaregiverInfo, CaregiverDocuments, CaregiverDetails, CaregiverLanguage, CaregiverPayments


class CaregiverInfoSerializer(serializers.ModelSerializer):
    """Serializer for CaregiverInfo model with optional fields"""
    
    class Meta:
        model = CaregiverInfo
        fields = '__all__'
        # ✅ Make these fields optional (not required)
        extra_kwargs = {
            'address': {'required': False, 'allow_blank': True, 'allow_null': True},
            'country': {'required': False, 'allow_blank': True, 'allow_null': True},
            'state': {'required': False, 'allow_blank': True, 'allow_null': True},
            'city': {'required': False, 'allow_blank': True, 'allow_null': True},
            'pincode': {'required': False, 'allow_blank': True, 'allow_null': True},
            'profile_pic': {'required': False, 'allow_null': True},
            'gender': {'required': False, 'allow_blank': True, 'allow_null': True},
            'phone_no': {'required': False, 'allow_blank': True, 'allow_null': True},
            'dob': {'required': False, 'allow_null': True},
            'acc_status': {'required': False, 'default': 0},
        }


# Keep your other serializers as they are
class CaregiverDocumentsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CaregiverDocuments
        fields = '__all__'


class CaregiverDetailsSerializer(serializers.ModelSerializer):
    experience = serializers.CharField(required=False)
    services_offered = serializers.CharField(required=False,allow_blank=True, allow_null=True)
    class Meta:
        model = CaregiverDetails
        fields = '__all__'


class CaregiverLanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CaregiverLanguage
        fields = '__all__'


class CaregiverPaymentSerializer(serializers.ModelSerializer):
    expiry_date = serializers.CharField()  # Accept string input
    
    class Meta:
        model = CaregiverPayments
        fields = '__all__'
    
    def validate_expiry_date(self, value):
        """Convert MM/YY to DateField"""
        if '/' in value:  # "12/25" format
            month, year = value.split('/')
            year = '20' + year  # "25" → "2025"
            # Convert to first day of expiry month
            from datetime import datetime
            date_obj = datetime.strptime(f"{year}-{month}-01", "%Y-%m-%d").date()
            return date_obj
        return value  # Already a date object
    
    def to_representation(self, instance):
        """Convert DateField back to MM/YY for frontend"""
        data = super().to_representation(instance)
        if instance.expiry_date:
            data['expiry_date'] = instance.expiry_date.strftime('%m/%y')  # "12/25"
        return data