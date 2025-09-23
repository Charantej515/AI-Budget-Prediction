from django.db import models
from decimal import Decimal

TYPE_CHOICES = (
    ('expense', 'Expense'),
    ('income', 'Income'),
)

class Department(models.Model):
    department_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.name} ({self.department_id})"

class BudgetField(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="budget_fields")
    field_name = models.CharField(max_length=100)
    field_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='expense')

    def __str__(self):
        return f"{self.field_name} ({self.get_field_type_display()}) - {self.department.name}"

class BudgetEntry(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="budget_entries")
    budget_field = models.ForeignKey(BudgetField, on_delete=models.CASCADE, related_name="entries")
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    date = models.DateField()

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f"{self.department.name} - {self.budget_field.field_name}: {self.amount}"

class BudgetPrediction(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    predicted_expense = models.DecimalField(max_digits=15, decimal_places=2)
    predicted_income = models.DecimalField(max_digits=15, decimal_places=2)
    net_income = models.DecimalField(max_digits=15, decimal_places=2)
    prediction_date = models.DateTimeField(auto_now=True)
    user_department_id = models.CharField(max_length=100, blank=True, null=True, help_text="User provided department ID")

    def __str__(self):
        return f"Prediction for {self.department.name} at {self.prediction_date} (User ID: {self.user_department_id})"
