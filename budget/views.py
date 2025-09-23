from decimal import Decimal
from rest_framework import generics, views, status
from rest_framework.response import Response
from .models import Department, BudgetField, BudgetEntry, BudgetPrediction
from .serializers import DepartmentSerializer, BudgetFieldSerializer, BudgetEntrySerializer, BudgetPredictionSerializer

import os
import google.genai as genai
import re

from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser
import csv
from datetime import datetime

# Initialize Gemini AI Client
client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))


class DepartmentListCreate(generics.ListCreateAPIView):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


class DepartmentDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


class BudgetFieldListCreate(generics.ListCreateAPIView):
    queryset = BudgetField.objects.all()
    serializer_class = BudgetFieldSerializer


class BudgetFieldDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = BudgetField.objects.all()
    serializer_class = BudgetFieldSerializer


class BudgetEntryListCreate(generics.ListCreateAPIView):
    queryset = BudgetEntry.objects.all()
    serializer_class = BudgetEntrySerializer


class BudgetEntryDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = BudgetEntry.objects.all()
    serializer_class = BudgetEntrySerializer


class BudgetPredictionList(generics.ListAPIView):
    queryset = BudgetPrediction.objects.all()
    serializer_class = BudgetPredictionSerializer


class PredictBudget(views.APIView):
    def post(self, request, format=None):
        try:
            user_department_id = request.data.get('department_id')
            if not user_department_id:
                return Response({"error": "department_id is required"}, status=status.HTTP_400_BAD_REQUEST)

            try:
                department = Department.objects.get(department_id=user_department_id)
            except Department.DoesNotExist:
                return Response({"error": "Department with given department_id not found."}, status=status.HTTP_404_NOT_FOUND)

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

            prediction_obj, created = BudgetPrediction.objects.update_or_create(
                department=department,
                defaults={
                    'predicted_expense': predicted_expense,
                    'predicted_income': predicted_income,
                    'net_income': net_income,
                    'user_department_id': user_department_id,
                }
            )

            response_data = {
                "predicted_expense": float(predicted_expense),
                "predicted_income": float(predicted_income),
                "net_income": float(net_income),
                "saved_record": not created,
                "department_id": user_department_id,
            }

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": f"Internal server error: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get(self, request, format=None):
        return Response(
            {"message": "Please use POST method with department_id (string) to get budget predictions."},
            status=status.HTTP_200_OK
        )


class CSVUploadAPIView(APIView):
    parser_classes = [MultiPartParser]

    def post(self, request, format=None):
        department_id = request.data.get('department_id')
        file_obj = request.FILES.get('file')

        if not department_id or not file_obj:
            return Response({'error': 'department_id and CSV file are required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            department = Department.objects.get(department_id=department_id)
        except Department.DoesNotExist:
            return Response({'error': 'Department not found'}, status=status.HTTP_404_NOT_FOUND)

        try:
            decoded_file = file_obj.read().decode('utf-8').splitlines()
            reader = csv.DictReader(decoded_file)
        except Exception:
            return Response({'error': 'Invalid CSV file or format'}, status=status.HTTP_400_BAD_REQUEST)

        columns = reader.fieldnames
        if 'date' not in [col.lower() for col in columns]:
            return Response({'error': 'CSV file must contain a "date" column'}, status=status.HTTP_400_BAD_REQUEST)

        budget_fields = [col for col in columns if col.lower() != 'date']

        # Compose prompt for Gemini AI classification
        prompt = (
            "You are an expert financial analyst. Classify each of the following college budget fields "
            "as 'expense' or 'income': " + ", ".join(budget_fields) + 
            ". Respond with one field per line in format 'field_name: classification'. "
            "Use only 'expense' or 'income' for classification."
        )

        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            classification_text = response.text.lower()
        except Exception as e:
            return Response({'error': f'Error calling Gemini AI: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Parse Gemini response
        field_type_mapping = {}
        for line in classification_text.split('\n'):
            parts = line.split(':')
            if len(parts) == 2:
                field, ftype = parts[0].strip(), parts[1].strip()
                if ftype in ['expense', 'income']:
                    field_type_mapping[field] = ftype

        # Use manual overrides in case some common fields are misclassified
        manual_overrides = {
            'income': 'income',
            'research_grants': 'income',
            'total_budget': 'income',
        }
        for field in budget_fields:
            field_lower = field.lower()
            # Priority to manual overrides if exists
            if field_lower in manual_overrides:
                field_type_mapping[field] = manual_overrides[field_lower]
            else:
                # Default to expense if not classified
                field_type_mapping.setdefault(field, 'expense')

        # Bulk create / update BudgetFields
        budget_field_objs = []
        existing_fields = BudgetField.objects.filter(department=department).values_list('field_name', flat=True)
        for field_name in budget_fields:
            if field_name not in existing_fields:
                budget_field_objs.append(BudgetField(
                    department=department,
                    field_name=field_name,
                    field_type=field_type_mapping[field_name]
                ))
        if budget_field_objs:
            BudgetField.objects.bulk_create(budget_field_objs)

        # Fetch budget fields again, this time with types
        budget_fields_map = {bf.field_name: bf for bf in BudgetField.objects.filter(department=department)}

        budget_entry_objs = []
        errors = []
        total_entries = 0

        # Process each row and create BudgetEntry objects for bulk insert
        for row in reader:
            date_str = row.get('date')
            if not date_str:
                errors.append('Missing date in row, skipping')
                continue
            try:
                entry_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                errors.append(f'Invalid date format: {date_str}')
                continue

            for field_name in budget_fields:
                amount_str = row.get(field_name)
                if amount_str:
                    try:
                        amount = float(amount_str)
                        bf = budget_fields_map.get(field_name)
                        if bf:
                            budget_entry_objs.append(BudgetEntry(
                                department=department,
                                budget_field=bf,
                                amount=amount,
                                date=entry_date
                            ))
                            total_entries += 1
                    except Exception as e:
                        errors.append(f"Error parsing amount for field '{field_name}' on date '{date_str}': {str(e)}")

        # Bulk create all budget entries at once
        if budget_entry_objs:
            BudgetEntry.objects.bulk_create(budget_entry_objs)

        return Response({
            'message': f'Imported {total_entries} budget entries successfully.',
            'errors': errors,
            'field_types': field_type_mapping,
        }, status=status.HTTP_201_CREATED)