from django.contrib import admin
from .models import Department, BudgetField, BudgetEntry, BudgetPrediction

admin.site.register([Department, BudgetField, BudgetEntry, BudgetPrediction])
