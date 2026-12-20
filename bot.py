import json
import math
import os
import re
import urllib.request


BITS_PER_BYTE = 8

# Prefix factors: how many megabits are in one bit, kilobit and so on.
PREFIXES = {
    "": 0.000001, "K": 0.001, "M": 1, "G": 1000, "T": 1000000,
}
PREFIX_WORDS = {
    "": ("", "", ""),
    "K": ("kilo", "к", "кило"),
    "M": ("mega", "м", "мега"),
    "G": ("giga", "г", "гига"),
    "T": ("tera", "т", "тера"),
}


def build_data_units():
    """Build a dictionary: spelling of a data unit -> number of megabits."""
    units = {}
    for prefix, bits in PREFIXES.items():
        word, ru, ru_word = PREFIX_WORDS[prefix]
        small = prefix.lower()
        number_of_bytes = bits * BITS_PER_BYTE
        # Case matters here: MB is megabytes, Mb is megabits.
        units[prefix + "B"] = units[small + "B"] = number_of_bytes
        units[prefix + "b"] = bits
        # All other spellings are stored in lowercase.
        units[ru + "б"] = number_of_bytes
        for name in (small, word):
            for ending in ("", "s"):
                units[name + "bit" + ending] = bits
                units[name + "byte" + ending] = number_of_bytes
        for name in (ru, ru_word):
            for ending in ("", "а", "ы", "ов", "ах"):
                units[name + "бит" + ending] = bits
                units[name + "байт" + ending] = number_of_bytes
    return units


DATA_UNITS = build_data_units()

# Factors for converting time to seconds.
TIME_UNITS = {
    "ms": 0.001, "мс": 0.001,
    "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1,
    "с": 1, "сек": 1, "секунда": 1, "секунды": 1, "секунд": 1, "секунду": 1,
    "секундах": 1,
    "min": 60, "mins": 60, "minute": 60, "minutes": 60,
    "мин": 60, "минута": 60, "минуты": 60, "минут": 60, "минуту": 60,
    "минутах": 60,
    "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600,
    "ч": 3600, "час": 3600, "часа": 3600, "часов": 3600, "часах": 3600,
    "d": 86400, "day": 86400, "days": 86400,
    "день": 86400, "дня": 86400, "дней": 86400, "сутки": 86400, "суток": 86400,
}

# Different ways to write "per second".
PER_SECOND = ("/seconds", "/second", "/sec", "/s", " per second", "ps",
              "/секунду", "/сек", "/с", " в секунду")


def size_factor(unit):
    """Megabits in one size unit. None if the unit is unknown."""
    unit = unit.strip()
    if unit in ("b", "kb", "mb", "gb", "tb"):
        # A file size in lowercase ("240 mb") usually means bytes.
        unit = unit.upper()
    return DATA_UNITS.get(unit, DATA_UNITS.get(unit.lower()))


def speed_factor(unit):
    """Mbit/s in one speed unit. None if the unit is unknown."""
    unit = unit.strip()
    for ending in PER_SECOND:
        if unit.lower().endswith(ending):
            name = unit[:-len(ending)].strip()
            if name in ("b", "kb", "mb", "gb", "tb"):
                # A speed in lowercase ("mbps") usually means bits.
                name = name[:-1].upper() + "b"
            return DATA_UNITS.get(name, DATA_UNITS.get(name.lower()))
    if unit.lower().endswith(("bit", "bits", "бит")):
        # In everyday speech "50 megabit internet" means 50 megabits per second.
        return DATA_UNITS.get(unit.lower())
    return None


def time_factor(unit):
    """Seconds in one time unit. None if the unit is unknown."""
    return TIME_UNITS.get(unit.strip().lower())


def download_time(megabits, megabits_per_second):
    return megabits / megabits_per_second


def file_size(megabits_per_second, seconds):
    return megabits_per_second * seconds


def needed_speed(megabits, seconds):
    return megabits / seconds


MODEL = os.environ.get("OLLAMA_MODEL", "qwen3.5:9b-q4_K_M")
HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if "://" not in HOST:
    HOST = "http://" + HOST

INSTRUCTIONS = """Read questions in English or Russian about downloading files.
Return only one JSON object. Always include all ten keys shown here:
{"type": "download_time", "size": null, "size_unit": null, "speed": null,
 "speed_unit": null, "days": null, "hours": null, "minutes": null,
 "seconds": null, "answer_unit": null}

Choose type by the result the user wants, even if an input is missing:
- download_time: asks for a duration ("как долго ждать?"). Inputs: size, speed.
- file_size: asks for the amount of data downloaded ("какой объём успею скачать?").
  Inputs: speed, time. A given speed and a time limit are inputs, so a
  question asking how much will download in that time is file_size.
- needed_speed: asks for the required speed. Inputs: size, time.
- other: the user is asking for something other than a download calculation,
  such as renaming a file. Set all other fields to null.

Decide the topic before checking the inputs. A missing, invalid, or impossible
input still belongs to the requested download calculation. For example, asking
how much can be downloaded at three kilograms per second is file_size with
speed_unit null. Asking what speed downloads a file in zero minutes is
needed_speed with minutes 0. Keep these values for Python to validate.
A question can refer to a file by its size without explicitly saying "download".
Leave unused fields as null. Extract each input independently. Keep every
provided number even if its unit is missing. Set only that unit field to null.
Keep the other inputs when a number or unit is missing. Use JSON numbers even
for numbers written in words or with a decimal comma. Keep their signs.
Use null for unknown or ambiguous units.
Use these labels for explicit units, including units written in Russian:
- Size: KB, MB, GB, TB for bytes; Kbit, Mbit, Gbit, Tbit for bits.
- Speed: KB/s, MB/s, GB/s for bytes per second; kbps, Mbps, Gbps for bits per second.
Write a given time into days, hours, minutes and seconds exactly as the user
said it, without converting: "1 час 30 минут" is hours 1 and minutes 30,
"1 hour 20 minutes" is hours 1 and minutes 20 (not hours 1.33),
"за 15 с" is seconds 15, "полтора часа" is hours 1.5, "за сутки" is days 1.
If a time has no unit ("за 20"), leave all four time fields null.
Uppercase B means bytes and lowercase b means bits: 5 MB is MB, 5 Mb is Mbit.
A file size written only in lowercase ("240 mb") and the Russian "Мб" mean MB.
Set answer_unit when the user names the unit the result should be in. It can be
a size unit, a speed unit, or s, min, h, day. Look at the question words:
"how many minutes" or "через сколько минут" is min, "how many hours" is h,
"how many days" is day, "сколько ГБ скачаю" is GB, "speed in MB/s" is MB/s.
Never copy the unit of an input into answer_unit: a file size in megabytes does
not mean that the speed is wanted in MB/s. If the user just asks "how
long", "how much" or "what speed", answer_unit is null.
Keep the number and the scale from the message. For example, "three gigabytes"
means size 3 and size_unit GB. Change only how the unit is written.
A speed unit must specify per second.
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
    # The first request waits for the model to load, which can take minutes.
    with urllib.request.urlopen(request, timeout=300) as response:
        result = json.load(response)
    return json.loads(result["message"]["content"])


# For size and speed: the unit key, the conversion function and the field names.
INPUT_FIELDS = {
    "size": ("size_unit", size_factor, "размер файла", "file size"),
    "speed": ("speed_unit", speed_factor, "скорость", "speed"),
}

# The model writes the time in parts, and Python adds them up.
TIME_PARTS = {"days": 86400, "hours": 3600, "minutes": 60, "seconds": 1}

# For each question type: the result conversion function, the default unit
# and the start of the answer in Russian and English.
RESULTS = {
    "download_time": (time_factor, "s", "Время скачивания", "Download time"),
    "file_size": (size_factor, "MB", "Размер файла", "File size"),
    "needed_speed": (speed_factor, "Mbps", "Нужная скорость", "Required speed"),
}

# Unit names for answers in Russian.
RUSSIAN_UNITS = {
    "s": "с", "min": "мин", "h": "ч", "day": "дн.",
    "KB": "КБ", "MB": "МБ", "GB": "ГБ", "TB": "ТБ",
    "KB/s": "КБ/с", "MB/s": "МБ/с", "GB/s": "ГБ/с",
    "kbps": "кбит/с", "Mbps": "Мбит/с", "Gbps": "Гбит/с",
}


def to_number(value):
    """Turn a JSON value into a number. 0 if it is not a number."""
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return 0


def checked_input(data, field, russian):
    """Check the number and its unit and convert to megabits or Mbit/s."""
    unit_field, get_factor, ru_name, en_name = INPUT_FIELDS[field]
    number = to_number(data.get(field))
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"Укажите положительное число для поля «{ru_name}»." if russian
                         else f"Please give a positive number for the {en_name}.")

    factor = get_factor(str(data.get(unit_field) or ""))
    if factor is None:
        raise ValueError(f"Укажите подходящую единицу для поля «{ru_name}»." if russian
                         else f"Please give a valid unit for the {en_name}.")
    return number * factor


def checked_time(data, russian):
    """Add up days, hours, minutes and seconds. Return the time in seconds."""
    seconds = sum(to_number(data.get(part)) * factor
                  for part, factor in TIME_PARTS.items())
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Укажите положительное время и его единицу, например «20 секунд»."
                         if russian else
                         "Please give a positive time with its unit, for example 20 seconds.")
    return seconds


def count_data_units(message):
    """Count the data units named in the message: MB, Mbit/s, gigabytes."""
    return len(re.findall(r"\b\d*(?:[kmgt]b|kilob|mega|giga|terab|megs?\b|gigs?\b|bits?\b|bytes?\b"
                          r"|[кмгт]б|килоб|мег|гиг|тераб|бит|байт)", message.lower()))


def result_unit(data, question_type, message):
    """Return the answer unit from the question or the default unit."""
    get_factor, default_unit, _, _ = RESULTS[question_type]
    unit = str(data.get("answer_unit") or "").strip()
    # The model sometimes misses the answer unit. It is safer to read the word
    # after "how many" or "сколько" from the message itself: "how many days".
    asked = re.search(r"(?:how many|сколько)\s+(\w+)", message, re.IGNORECASE)
    if asked and get_factor(asked.group(1)) is not None:
        unit = asked.group(1)
    factor = get_factor(unit)
    # A single data unit belongs to the input ("60 MB in 12 s"). For size and
    # speed, the answer unit must be named separately, as a second unit.
    copied = question_type != "download_time" and count_data_units(message) < 2
    if factor is None or copied:
        return default_unit, get_factor(default_unit)
    return unit, factor


def clarify(text):
    return {"type": "clarify", "value": None, "text": text}


def reply(message):
    # Answer in Russian if the message has Cyrillic letters, otherwise in English.
    russian = bool(re.search("[а-яё]", str(message).lower()))
    try:
        data = read_question(message)
    except Exception:
        return clarify("Не удалось разобрать вопрос. Проверьте Ollama и попробуйте ещё раз."
                       if russian else
                       "I could not read the question. Check Ollama and try again.")
    if not isinstance(data, dict):
        data = {}

    question_type = data.get("type")
    if question_type == "other":
        # Two numbers at once (for example, size and speed) look like a download
        # question. Off-topic questions can also contain one number.
        has_time = any(data.get(part) is not None for part in TIME_PARTS)
        numbers = [field for field in INPUT_FIELDS if data.get(field) is not None]
        if len(numbers) + has_time >= 2:
            return clarify("Уточните вопрос о скачивании и проверьте числа и единицы."
                           if russian else
                           "Please rephrase the download question and check the numbers and units.")
        return {
            "type": "refuse",
            "value": None,
            "text": "Я отвечаю на вопросы о времени, размере и скорости скачивания файлов."
                    if russian else
                    "I only answer questions about download time, size and speed.",
        }
    if question_type not in ("download_time", "file_size", "needed_speed"):
        return clarify("Уточните, что нужно найти — время, размер или скорость." if russian
                       else "Please say what to find: time, size or speed.")

    try:
        if question_type == "download_time":
            result = download_time(checked_input(data, "size", russian),
                                   checked_input(data, "speed", russian))
        elif question_type == "file_size":
            result = file_size(checked_input(data, "speed", russian),
                               checked_time(data, russian))
        else:
            result = needed_speed(checked_input(data, "size", russian),
                                  checked_time(data, russian))
        unit, factor = result_unit(data, question_type, message)
        value = result / factor
    except ValueError as error:
        return clarify(str(error))
    except ArithmeticError:
        value = 0

    if not math.isfinite(value) or value <= 0:
        return clarify("Числа выходят за допустимый диапазон. Проверьте значения и единицы."
                       if russian else
                       "The numbers are out of range. Please check the values and units.")
    _, _, ru_title, en_title = RESULTS[question_type]
    title = ru_title if russian else en_title
    if russian:
        unit = RUSSIAN_UNITS.get(unit, unit)
    return {"type": "answer", "value": value, "text": f"{title}: {value:.6g} {unit}"}


def main():
    print("Ask about download time, size or speed. Press Enter on an empty line to quit.")
    while True:
        message = input("> ").strip()
        if not message:
            break
        print(reply(message)["text"])


if __name__ == "__main__":
    main()
