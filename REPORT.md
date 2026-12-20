# NLP project: File Download Calculator

The bot answers three types of questions about downloading files, in English and Russian:

- **time** from size and speed: "How many minutes will 3 GB take at 120 Mbit/s?"
- **amount of data** from speed and time: "How many GB in 30 minutes at 40 Mbps?"
- **required speed** from size and time: "What speed is needed to download 900 MB in 3 minutes?"

## How the bot works

1. `reply()` sends the message to `read_question()`, which calls the local model `qwen3.5:9b-q4_K_M` through Ollama. The model returns JSON: the question type, the numbers, their units, and the answer unit if the user named one. The instructions tell the model not to calculate.
2. `checked_input()` checks the size and speed and converts them to megabits and Mbit/s. `checked_time()` adds up days, hours, minutes and seconds.
3. `download_time()`, `file_size()` or `needed_speed()` calculates the result.
4. `result_unit()` chooses the answer unit. If the user did not name one, it is seconds, MB or Mbps.

`reply()` returns `type`, `value` and `text`. The type is `answer` when the result is calculated, `clarify` when data is missing or invalid, and `refuse` when the question is off-topic.

Rules: 1 byte = 8 bits, 1 GB = 1000 MB, `MB` is megabytes, `Mb` is megabits. A lowercase size (`240 mb`) means bytes, a lowercase speed (`mbps`) means bits.

## Test result

`check.py`: **53 of 53 correct**, the same in two runs in a row. `questions.csv` has 30 `answer`, 13 `clarify` and 10 `refuse` questions. Numbers count as correct within 1%.

The bot was also tested on 64 extra questions in English and Russian, in three rounds. It got 60 of them (94%) right on the first try and 63 after the fixes. The one left is "Is 100 Mbps enough to download quickly?": we expected `clarify`, but the bot replies `refuse`.

## Three wrong answers and fixes

1. **"My internet is 50 megabits per second. In how many minutes will 6 GB finish?"** (asked in Russian). The bot answered 960 instead of 16. The model did not notice that the answer was wanted in minutes, so Python returned seconds. We added examples such as "how many days" to the instructions, but the model still missed the unit sometimes. So `result_unit()` now also reads the word after "how many" itself. Now the answer is **16 min**.
2. **"need sped for 750 Mbit in 15 s"** (asked in Russian). The bot asked for the time unit, although it was given. The model found the number 15 but lost the "s". Now the model fills separate fields `days`, `hours`, `minutes` and `seconds` instead of a number and a unit. Now the answer is **50 Mbps**.
3. **"need 60 megabytes in 12 seconds wat speed"**. The bot answered 5 instead of 40. The model decided that the speed was wanted in MB/s because the size was in megabytes. Changing the instructions did not help, so we added a check in Python: `count_data_units()` counts the data units in the message. If there is only one, it belongs to the input, not to the answer. Now the answer is **40 Mbps**.
