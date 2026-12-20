# NLP project: File Download Calculator

The bot answers three types of questions about downloading files, in English and Russian:

- **time** from size and speed: "How many minutes will 3 GB take at 120 Mbit/s?"
- **amount of data** from speed and time: "How many GB in 30 minutes at 40 Mbps?"
- **required speed** from size and time: "What speed is needed to download 900 MB in 3 minutes?"

## How the bot works

1. `reply()` sends the message to `read_question()`, which calls the local model `qwen3.5:9b-q4_K_M` through Ollama. The model returns JSON with the question type, numbers and units. It is told not to calculate.
2. `checked_input()` checks the size and speed and converts their units. `checked_time()` adds up days, hours, minutes and seconds.
3. `download_time()`, `file_size()` or `needed_speed()` calculates the result.
4. `result_unit()` chooses the answer unit: the one the user asked for, or seconds, MB or Mbps by default.

`reply()` returns `answer` with the number, `clarify` when data is missing or invalid, or `refuse` when the question is off-topic. Rules: 1 byte = 8 bits, 1 GB = 1000 MB, `MB` is megabytes, `Mb` is megabits.

## Test result

`check.py`: **53 of 53 correct**, the same in two runs in a row. `questions.csv` has 30 `answer`, 13 `clarify` and 10 `refuse` questions.

The bot was also tested on 64 extra questions in English and Russian. It got 60 of them (94%) right on the first try and 63 after the fixes. The one left is "Is 100 Mbps enough to download quickly?": the expected reply was `clarify`, but the bot refuses.

## Three wrong answers and fixes

1. **"My internet is 50 megabits per second. In how many minutes will 6 GB finish?"** (asked in Russian). The bot answered 960 instead of 16. **Reason:** the model missed that the answer was wanted in minutes, so Python returned seconds. **Fix:** examples in the instructions, and `result_unit()` now also reads the word after "how many" itself.
2. **"need sped for 750 Mbit in 15 s"** (asked in Russian). The bot asked for the time unit, although it was given. **Reason:** the model found the number 15 but lost the "s". **Fix:** the model now fills separate fields `days`, `hours`, `minutes` and `seconds`. The answer is now 50 Mbps.
3. **"need 60 megabytes in 12 seconds wat speed"**. The bot answered 5 instead of 40. **Reason:** the model chose MB/s for the speed because the size was in megabytes. **Fix:** new instructions did not help, so `count_data_units()` now counts the data units in the message. A single unit belongs to the input, not to the answer.
