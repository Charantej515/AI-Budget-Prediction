from rest_framework import serializers
from .models import Department, BudgetField, BudgetEntry, BudgetPrediction

class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = '__all__'

class BudgetFieldSerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetField
        fields = '__all__'

class BudgetEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetEntry
        fields = '__all__'

class BudgetPredictionSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = BudgetPrediction
        fields = ['id', 'department', 'department_name', 'predicted_expense', 'predicted_income', 'net_income', 'prediction_date']
