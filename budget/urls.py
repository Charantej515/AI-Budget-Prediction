from django.urls import path
from .views import (
    DepartmentListCreate, DepartmentDetail,
    BudgetFieldListCreate, BudgetFieldDetail,
    BudgetEntryListCreate, BudgetEntryDetail,
    PredictBudget, BudgetPredictionList,CSVUploadAPIView
)


urlpatterns = [
    path('departments/', DepartmentListCreate.as_view(), name='departments-list-create'),
    path('departments/<int:pk>/', DepartmentDetail.as_view(), name='departments-detail'),
    path('budgetfields/', BudgetFieldListCreate.as_view(), name='budgetfields-list-create'),
    path('budgetfields/<int:pk>/', BudgetFieldDetail.as_view(), name='budgetfields-detail'),
    path('budgetentries/', BudgetEntryListCreate.as_view(), name='budgetentries-list-create'),
    path('budgetentries/<int:pk>/', BudgetEntryDetail.as_view(), name='budgetentries-detail'),
    path('predict/', PredictBudget.as_view(), name='predict-budget'),
    path('predictions/', BudgetPredictionList.as_view(), name='budget-predictions-list'),
    path('upload-csv/', CSVUploadAPIView.as_view(), name='api-upload-csv'),

]
