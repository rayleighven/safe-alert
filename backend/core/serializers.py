from rest_framework import serializers

from .models import Barangay


class StrictRequiredFieldsMixin:
    """Reject blank or whitespace-only values for every required text field.

    DRF already rejects absent required fields. This shared layer normalizes
    submitted strings first, so API clients cannot bypass that rule with
    whitespace. Optional text fields retain their model/serializer settings.
    """
    def to_internal_value(self, data):
        if hasattr(data, 'copy'):
            data = data.copy()
        for name, field in self.fields.items():
            if name not in data or not isinstance(data[name], str):
                continue
            value = data[name].strip()
            if field.required and not value:
                raise serializers.ValidationError({name: 'This field cannot be blank.'})
            data[name] = value
        return super().to_internal_value(data)


class StrictModelSerializer(StrictRequiredFieldsMixin, serializers.ModelSerializer):
    pass


class StrictSerializer(StrictRequiredFieldsMixin, serializers.Serializer):
    pass


class StrictWholeNumberField(serializers.IntegerField):
    """Integer field that rejects booleans and decimal inputs like 3.0 or 3.5."""

    def to_internal_value(self, data):
        if isinstance(data, bool):
            raise serializers.ValidationError('Enter a whole number.')
        if isinstance(data, float) or (isinstance(data, str) and '.' in data):
            raise serializers.ValidationError('Enter a whole number without decimals.')
        return super().to_internal_value(data)


class BarangaySerializer(StrictModelSerializer):
    class Meta:
        model = Barangay
        fields = ['barangay_id', 'name', 'municipality', 'province']
