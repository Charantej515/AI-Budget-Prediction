from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from decimal import Decimal
import re
import os
import google.genai as genai

from .models import BudgetEntry, BudgetPrediction

client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))

def update_prediction_for_department(department):
    entries = BudgetEntry.objects.filter(department=department)
    total_expense = sum(e.amount for e in entries if e.budget_field.field_type == 'expense')
    total_income = sum(e.amount for e in entries if e.budget_field.field_type == 'income')

    prompt = (
        f"Given a department with total expense {total_expense} and total income {total_income}, "
        f"predict the next budget values with reasoning."
    )

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt
    )

    response_text = response.text.lower()

    predicted_expense_match = re.search(r'predicted expense[:\s]*([\d.]+)', response_text)
    predicted_income_match = re.search(r'predicted income[:\s]*([\d.]+)', response_text)

    predicted_expense = Decimal(predicted_expense_match.group(1)) if predicted_expense_match else Decimal(total_expense) * Decimal('1.1')
    predicted_income = Decimal(predicted_income_match.group(1)) if predicted_income_match else Decimal(total_income) * Decimal('1.1')

    net_income = predicted_income - predicted_expense

    BudgetPrediction.objects.update_or_create(
        department=department,
        defaults={
            'predicted_expense': predicted_expense,
            'predicted_income': predicted_income,
            'net_income': net_income,
            'user_department_id': department.department_id,
        },
    )

@receiver(post_save, sender=BudgetEntry)
@receiver(post_delete, sender=BudgetEntry)
def trigger_budget_prediction_update(sender, instance, **kwargs):
    if instance.department:
        update_prediction_for_department(instance.department)
