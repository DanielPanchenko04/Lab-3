import json
import requests
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

def index(request):
    return render(request, 'tracker/index.html')

# Ця функція буде приймати запити з фронтенду і пересилати їх на емулятор
@csrf_exempt
def update_config(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            response = requests.post('http://localhost:4001/config', json=data)
            return JsonResponse(response.json())
        except Exception as e:
            print(f"Помилка в update_config: {e}") # <--- Додали принт
            return JsonResponse({'error': str(e)}, status=400)
    return JsonResponse({'error': 'Only POST allowed'}, status=405)