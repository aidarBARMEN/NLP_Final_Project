# NLP-проект «Время скачивания файла»

Чат-бот на локальной модели `qwen3.5:9b-q4_K_M`. Он считает время скачивания, объём данных или нужную скорость. Модель читает вопрос, а ответ вычисляет Python.

## Запуск

Нужны Python 3.9+ и [Ollama](https://ollama.com). Пакеты через `pip` не нужны.

```
ollama pull qwen3.5:9b-q4_K_M
python check.py
```

Чат в терминале: `python bot.py`. Один вопрос из кода:

```
python -c "from bot import reply; print(reply('How many minutes will a 9 GB file take at 100 Mbps?'))"
```

Другую модель или адрес Ollama можно задать через переменные `OLLAMA_MODEL` и `OLLAMA_HOST`.

## Файлы

- `bot.py` — бот и функция `reply()`
- `questions.csv` — 53 тестовых вопроса
- `check.py` — проверка бота на этих вопросах
- `REPORT.md` — отчёт
