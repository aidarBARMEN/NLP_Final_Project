import json
import math
import urllib.request


BITS_PER_BYTE = 8

# Коэффициенты для перевода размера в мегабиты.
SIZE_TO_MBIT = {
    "KB": 0.008, "КБ": 0.008, "kb": 0.001, "кбит": 0.001,
    "MB": 8, "МБ": 8, "Mb": 1, "Мбит": 1,
    "GB": 8000, "ГБ": 8000, "Gb": 1000, "Гбит": 1000,
}

# Коэффициенты для перевода скорости в мегабиты в секунду.
SPEED_TO_MBIT_PER_SECOND = {
    "kbps": 0.001, "кбит/с": 0.001, "KB/s": 0.008, "КБ/с": 0.008,
    "Mbps": 1, "Mb/s": 1, "Мбит/с": 1, "MB/s": 8, "MBps": 8, "МБ/с": 8,
    "Gbps": 1000, "Gb/s": 1000, "Гбит/с": 1000, "GB/s": 8000, "ГБ/с": 8000,
}

# Коэффициенты для перевода времени в секунды.
TIME_TO_SECONDS = {
    "s": 1, "с": 1,
    "min": 60, "мин": 60,
    "h": 3600, "ч": 3600,
}


def download_time(size, size_unit, speed, speed_unit):
    megabits = size * SIZE_TO_MBIT[size_unit]
    megabits_per_second = speed * SPEED_TO_MBIT_PER_SECOND[speed_unit]
    return megabits / megabits_per_second


def file_size(speed, speed_unit, duration, time_unit):
    megabits_per_second = speed * SPEED_TO_MBIT_PER_SECOND[speed_unit]
    seconds = duration * TIME_TO_SECONDS[time_unit]
    return megabits_per_second * seconds / BITS_PER_BYTE


def needed_speed(size, size_unit, duration, time_unit):
    megabits = size * SIZE_TO_MBIT[size_unit]
    seconds = duration * TIME_TO_SECONDS[time_unit]
    return megabits / seconds


MODEL = "qwen3.5:9b-q4_K_M"
HOST = "http://127.0.0.1:11434"

INSTRUCTIONS = """Read questions in English or Russian about downloading files.
Return only one JSON object. Always include all seven keys shown here:
{"type": "download_time", "size": null, "size_unit": null, "speed": null,
 "speed_unit": null, "duration": null, "time_unit": null}

Choose type by the result the user wants, even if an input is missing:
- download_time: asks for a duration ("как долго ждать?"). Inputs: size, speed.
- file_size: asks for the amount of data downloaded ("какой объём успею скачать?").
  Inputs: speed, duration. A given speed and a time limit are inputs, so a
  question asking how much will download in that time is file_size.
- needed_speed: asks for the required speed. Inputs: size, duration.
- other: the user is asking for something other than a download calculation,
  such as renaming a file. Set all other fields to null.

Decide the topic before checking the inputs. A missing, invalid, or impossible
input still belongs to the requested download calculation. For example, asking
how much can be downloaded at three kilograms per second is file_size with
speed_unit null. Asking what speed downloads a file in zero minutes is
needed_speed with duration 0. Keep these values for Python to validate.
A question can refer to a file by its size without explicitly saying "download".
Leave unused fields as null. Extract each input independently. Keep every
provided number even if its unit is missing. Set only that unit field to null.
Keep the other inputs when a number or unit is missing. Use JSON numbers even
for numbers written in words or with a decimal comma. Keep their signs.
Use null for unknown or ambiguous units.
Use these labels for explicit units, including units written in Russian:
- Size: KB, MB, GB for bytes; kb, Mb, Gb for bits.
- Speed: KB/s, MB/s, GB/s for bytes per second; kbps, Mbps, Gbps for bits per second.
- Duration: s, min, h.
Keep the number and the scale from the message. For example, "three gigabytes"
means size 3 and size_unit GB. Change only how the unit is written.
MB and Mb are different. A speed unit must specify per second.
Do not calculate, convert values between units, or infer any missing data.
"""


def read_question(message):
    body = {
        "model": MODEL,
        "stream": False,
        "format": "json",
        "think": False,
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": message},
        ],
    }
    request = urllib.request.Request(
        HOST + "/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        result = json.load(response)
    return json.loads(result["message"]["content"])


# Для каждого числа храним ключ его единицы, словарь единиц и название поля.
INPUT_FIELDS = {
    "size": ("size_unit", SIZE_TO_MBIT, "размер файла"),
    "speed": ("speed_unit", SPEED_TO_MBIT_PER_SECOND, "скорость"),
    "duration": ("time_unit", TIME_TO_SECONDS, "время"),
}


def checked_input(data, field):
    unit_field, allowed_units, label = INPUT_FIELDS[field]
    number_error = f"Укажите положительное число для поля «{label}»."
    try:
        number = float(str(data.get(field)).replace(",", "."))
    except ValueError:
        raise ValueError(number_error) from None
    if not math.isfinite(number) or number <= 0:
        raise ValueError(number_error)

    unit = str(data.get(unit_field, "")).strip()
    if unit not in allowed_units:
        raise ValueError(f"Укажите подходящую единицу для поля «{label}».")
    return number, unit


def clarify(text):
    return {"type": "clarify", "value": None, "text": text}


def reply(message):
    try:
        data = read_question(message)
    except Exception:
        return clarify("Не удалось разобрать вопрос. Проверьте Ollama и попробуйте ещё раз.")
    if not isinstance(data, dict):
        return clarify("Попробуйте переформулировать вопрос.")

    question_type = data.get("type")
    if question_type == "other":
        if any(data.get(field) is not None for field in INPUT_FIELDS):
            return clarify("Уточните вопрос о скачивании и проверьте числа и единицы.")
        return {
            "type": "refuse",
            "value": None,
            "text": "Я отвечаю на вопросы о времени, размере и скорости скачивания файлов.",
        }
    if question_type not in ("download_time", "file_size", "needed_speed"):
        return clarify("Уточните, что нужно найти — время, размер или скорость.")

    calculation_error = "Числа выходят за допустимый диапазон. Проверьте значения и единицы."
    try:
        if question_type == "download_time":
            size, size_unit = checked_input(data, "size")
            speed, speed_unit = checked_input(data, "speed")
            value = download_time(size, size_unit, speed, speed_unit)
            text = f"Время скачивания — {value:.6g} с."
        elif question_type == "file_size":
            speed, speed_unit = checked_input(data, "speed")
            duration, time_unit = checked_input(data, "duration")
            value = file_size(speed, speed_unit, duration, time_unit)
            text = f"Размер файла — {value:.6g} МБ."
        else:
            size, size_unit = checked_input(data, "size")
            duration, time_unit = checked_input(data, "duration")
            value = needed_speed(size, size_unit, duration, time_unit)
            text = f"Нужная скорость — {value:.6g} Мбит/с."
    except ValueError as error:
        return clarify(str(error))
    except ArithmeticError:
        return clarify(calculation_error)

    if not math.isfinite(value) or value <= 0:
        return clarify(calculation_error)
    return {"type": "answer", "value": value, "text": text}
