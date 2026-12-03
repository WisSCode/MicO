from rest_framework import serializers

from apps.payments.models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ("checkout", "provider", "status", "amount", "refunded_amount")


class SimulateSerializer(serializers.Serializer):
    succeeded = serializers.BooleanField()
