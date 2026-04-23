import json
import asyncio
import websockets
import numpy as np
from channels.generic.websocket import AsyncWebsocketConsumer
from scipy.optimize import minimize


class GPSConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        # Як тільки клієнт (фронтенд) підключається, запускаємо фонове прослуховування емулятора
        self.emulator_task = asyncio.create_task(self.listen_to_emulator())

    async def disconnect(self, close_code):
        # Зупиняємо з'єднання з емулятором, якщо фронтенд відключився
        if hasattr(self, 'emulator_task'):
            self.emulator_task.cancel()

    async def listen_to_emulator(self):
        emulator_url = "ws://localhost:4001"
        satellites_data = {}

        try:
            print("Спроба підключення до емулятора...")
            async with websockets.connect(emulator_url) as ws:
                print("Успішно підключено до емулятора!")
                while True:
                    data = await ws.recv()
                    msg = json.loads(data)

                    # Виводимо ID супутника, щоб бачити, що дані йдуть
                    print(f"Отримано дані від супутника: {msg['id'][:6]}...")

                    satellites_data[msg['id']] = msg
                    sats_list = list(satellites_data.values())

                    if len(sats_list) >= 3:
                        print(f"Є {len(sats_list)} супутники. Рахуємо координати...")
                        try:
                            analytical_point = self.calculate_analytical(sats_list)
                            numerical_point = self.calculate_numerical(sats_list)

                            await self.send(text_data=json.dumps({
                                'satellites': sats_list,
                                'object_analytical': analytical_point,
                                'object_numerical': numerical_point
                            }))
                            print("Дані відправлено на фронтенд!")
                        except Exception as math_error:
                            print(f"Помилка в розрахунках: {math_error}")

        except Exception as e:
            print(f"КРИТИЧНА ПОМИЛКА з'єднання з йобаним емулятором: {e}")

    def calculate_analytical(self, sats):
        # Для точного аналітичного розв'язку (трилатерації) у 2D потрібно мінімум 3 супутники
        if len(sats) < 3:
            return {"x": sum(s['x'] for s in sats) / len(sats), "y": sum(s['y'] for s in sats) / len(sats)}

        # Беремо перші три супутники
        s1, s2, s3 = sats[0], sats[1], sats[2]

        x1, y1 = s1['x'], s1['y']
        x2, y2 = s2['x'], s2['y']
        x3, y3 = s3['x'], s3['y']

        # Відстань = час * швидкість світла (в масштабі емулятора беремо 300 км/мс)
        r1 = (s1['receivedAt'] - s1['sentAt']) * 300
        r2 = (s2['receivedAt'] - s2['sentAt']) * 300
        r3 = (s3['receivedAt'] - s3['sentAt']) * 300

        # Зводимо систему квадратних рівнянь кіл до системи з двох лінійних рівнянь
        A = 2 * (x2 - x1)
        B = 2 * (y2 - y1)
        C = r1 ** 2 - r2 ** 2 - x1 ** 2 + x2 ** 2 - y1 ** 2 + y2 ** 2

        D = 2 * (x3 - x2)
        E = 2 * (y3 - y2)
        F = r2 ** 2 - r3 ** 2 - x2 ** 2 + x3 ** 2 - y2 ** 2 + y3 ** 2

        # Розв'язуємо систему лінійних рівнянь методом Крамера
        denominator = A * E - B * D

        # Захист від ділення на нуль (якщо супутники на одній прямій)
        if denominator == 0:
            return {"x": sum(s['x'] for s in sats) / len(sats), "y": sum(s['y'] for s in sats) / len(sats)}

        x = (C * E - F * B) / denominator
        y = (A * F - C * D) / denominator

        return {"x": x, "y": y}

    def calculate_numerical(self, sats):
        # Чисельний метод: пошук точки (x, y), яка мінімізує похибку [cite: 8]
        def error_func(point):
            px, py = point
            total_error = 0
            for s in sats:
                # Час вказується в мілісекундах[cite: 34, 35]. Швидкість світла ~300 км/мс.
                # Відстань = час_затримки * швидкість
                time_diff_ms = s['receivedAt'] - s['sentAt']
                dist_measured = time_diff_ms * 300

                dist_calculated = np.sqrt((px - s['x']) ** 2 + (py - s['y']) ** 2)
                total_error += (dist_calculated - dist_measured) ** 2
            return total_error

        # Початкове наближення (можна брати з аналітичного методу для більшої точності)
        initial_guess = [100, 100]
        # Використовуємо функцію minimize з бібліотеки scipy
        res = minimize(error_func, initial_guess, method='Nelder-Mead')
        return {"x": res.x[0], "y": res.x[1]}