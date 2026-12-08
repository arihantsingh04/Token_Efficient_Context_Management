# How to run the demo (no coding needed)

This guide is for anyone on the team. You do not need to know programming.

## What the project does, in one sentence

AI coding assistants waste most of their time and money reading code they don't need. Our tool reads the
project once, and for any task it tells the assistant exactly which few functions to change and what might
break. That is 15 to 100 times less text for the AI to read.

## Before the judges arrive (do this once, about 20 minutes early)

1. **Install Python** if the laptop does not have it: download it from https://www.python.org/downloads/ and,
   in the installer, tick **"Add python.exe to PATH"**. (Skip this on Arihant's laptop; it is already set up.)
2. Open the project folder and **double-click `START_DEMO.bat`**.
   - The first time on a new laptop it installs everything. This takes 10 to 20 minutes and needs internet.
     After that it starts in about 20 seconds.
   - A black window opens. **Leave it open** for the whole demo. Closing it stops the app.
   - The browser opens by itself at `http://127.0.0.1:8000/app/`. If it does not, type that address in the
     browser.
3. Click one of the **One-click demo** buttons and wait until the message "Repository indexed" appears.
   - **Flask** (a famous open-source project) is the best one to show. It only appears on Arihant's laptop.
   - **This project** works on every laptop. The first time it takes a few minutes, so do it before the
     judges arrive. After that it loads in under a second.

## During the demo (about 3 minutes)

1. Say: *"An AI assistant normally has to read a lot of code before it can change anything. Watch what our
   tool gives it instead."*
2. Click the first task button, for example **"change how the session cookie is signed"**.
3. A **Context X-ray** card appears and animates. Point at each part:

   ![Context X-ray card](docs/figures/xray_card.png)

   - **The green steps:** *"These are the six stages: read the code, build a map of which function calls which,
     search, double-check with the map, squeeze the result into a small budget, and check how sure we are.
     All of that took about a tenth of a second."*
   - **The confidence line:** *"The tool says how sure it is. When it is sure, the AI gets a direct plan.
     When it is not, the AI only gets hints, so a wrong guess cannot mislead it."*
   - **The three bars:** *"Grey is the whole project. Orange is what the AI would normally open. The tiny
     green bar is what we send instead. Here it is 15 times less, and that saving shows up on the AI bill."*
   - **The graph:** *"Green dots are the exact functions to edit. Orange dots are other parts of the project
     that use them and may break, so the AI knows what to re-check."*
4. Click the task **"fix the bug users reported last week"**. It is deliberately vague.
   Say: *"This request is too vague, and the tool knows it. The confidence is low, so it only gives hints.
   This safety check is one of our main research results."*
5. Optional: scroll down and click **"Copy agent brief"**. That text is what we hand to tools like
   Claude Code or Cursor.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Python is not installed" in the black window | Install Python (step 1 above) and double-click `START_DEMO.bat` again. |
| The browser page does not open | Type `http://127.0.0.1:8000/app/` in the browser. |
| "Could not index the repository" | Click another demo button, or close the black window and start again. |
| The page says the backend is not running | The black window was closed. Double-click `START_DEMO.bat` again. |
| "Ask a question" only shows code, not an answer | That mode needs an AI key that only Arihant's laptop has. Stick to **Plan a change**. |

## Numbers you can quote

These come from our tests on 180 real tasks, including 60 from projects we never tuned on.

- The brief the AI receives is about **98% smaller** than the files it would otherwise read.
- At the same small budget, our smart compression shows **15 percentage points more** of the needed code
  than simply cutting text off.
- With our plan in the prompt, Claude finished tasks with **about 25% fewer steps** and **about a third fewer
  file reads** (256 test runs).
- We report honestly that this did **not** reliably make the total bill cheaper, and that ranking
  improvements we found on our main test projects did not carry over to new projects.
