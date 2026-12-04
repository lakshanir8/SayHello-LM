#!/usr/bin/env python3
"""
Greeting dataset builder for a tiny on-device greeting model.

Expands compact seed phrases into labelled training lines:

    <slot> <app> <situation> <tone> <region> TEXT

Outputs (next to this script):
    train.txt, val.txt        one training line per greeting (control tokens + text)
    dataset_all.jsonl         the same data as JSON, easier to filter/inspect
    special_tokens.txt        tokens to register in the tokenizer
    README.md                 stats for this build

To customise: edit the seed lists below, or add rows to seed_custom.jsonl, then re-run:
    python3 build_dataset.py

Notes
- "~" inside a seed string becomes a double quote (keeps the Python source readable).
- Placeholders ({name}, {days}, ...) stay literal. The app fills them at runtime.
- Hindi/Tamil words are written in Roman script. Have a native speaker review them.
"""
import json, random, re, collections, pathlib

random.seed(42)
OUT = pathlib.Path(__file__).parent
MAX_LEN = 70          # characters per greeting (placeholders counted literally)
BUCKET_CAP = 100      # max time-of-day lines per (slot, app, tone, region)
VAL_FRACTION = 0.03

SLOTS = ["morning", "afternoon", "evening", "night", "lateNight"]
APPS = ["generic", "books", "fitness", "shopping", "finance", "music",
        "learning", "food", "productivity", "games", "news", "travel"]
COMBOS = [("plain", "gen"), ("plain", "in"), ("humor", "gen"), ("humor", "in")]

ALLOWED = {"name", "appName", "count", "days", "percent",
           "resumeTitle", "justCompleted", "milestone"}
PH = re.compile(r"\{(\w+)\}")
BANNED = re.compile(r"\b(stupid|idiot|hate|kill|dead|die|fat|lazy|loser)\b", re.I)

# --------------------------------------------------------------------------
# App profile fields used inside situation templates (%field%)
# --------------------------------------------------------------------------
APP = {
    "generic":      dict(streak="activity",  start="get started",              goal="daily goal",    done="completing", cn="new updates"),
    "books":        dict(streak="reading",   start="find your first read",     goal="reading goal",  done="finishing",  cn="new releases"),
    "fitness":      dict(streak="workout",   start="plan your first workout",  goal="workout goal",  done="completing", cn="challenges waiting"),
    "shopping":     dict(streak="visit",     start="browse the latest deals",  goal="daily goal",    done="completing", cn="items in your cart"),
    "finance":      dict(streak="check-in",  start="set up your accounts",     goal="savings goal",  done="completing", cn="new transactions"),
    "music":        dict(streak="listening", start="build your first playlist", goal="listening goal", done="finishing", cn="new releases"),
    "learning":     dict(streak="learning",  start="start your first lesson",  goal="learning goal", done="completing", cn="lessons waiting"),
    "food":         dict(streak="visit",     start="find something tasty",     goal="daily goal",    done="completing", cn="new offers"),
    "productivity": dict(streak="focus",     start="plan your first day",      goal="daily goal",    done="completing", cn="tasks due today"),
    "games":        dict(streak="play",      start="start your first game",    goal="daily goal",    done="completing", cn="rewards waiting"),
    "news":         dict(streak="reading",   start="pick your topics",         goal="reading goal",  done="finishing",  cn="new stories"),
    "travel":       dict(streak="planning",  start="plan your first trip",     goal="travel goal",   done="completing", cn="trip ideas"),
}

# --------------------------------------------------------------------------
# TIME OF DAY: openers + tails
# --------------------------------------------------------------------------
OPEN = {
    "gen": {
        "morning":   ["Good morning", "Morning", "Rise and shine", "Fresh morning", "Hey, good morning"],
        "afternoon": ["Good afternoon", "Afternoon", "Hey there", "Hope your afternoon is going well", "Hello"],
        "evening":   ["Good evening", "Evening", "Hey, good evening", "Hope you had a good day", "Welcome back this evening"],
        "night":     ["Hello", "Good evening", "Late evening", "Winding down", "Quiet night"],
        "lateNight": ["Still up", "Night owl", "Burning the midnight oil", "Hello, night owl", "Late night"],
    },
    "in": {
        "morning":   ["Namaste", "Suprabhat", "Vanakkam", "Good morning", "Namaskaram"],
        "afternoon": ["Namaste", "Vanakkam", "Good afternoon", "Namaskaram", "Hello"],
        "evening":   ["Shubh sandhya", "Namaste", "Vanakkam", "Good evening", "Namaskaram"],
        "night":     ["Shubh ratri", "Namaste", "Good evening", "Hello", "Vanakkam"],
        "lateNight": ["Still awake", "Night owl", "Burning the midnight oil", "Hello", "Late night"],
    },
}

SLOT_PLAIN = {
    "morning":   ["Ready for the day?", "Let's start fresh", "Make today count", "Hope you slept well"],
    "afternoon": ["Hope your day is going well", "Time for a quick break?", "Halfway there", "Keep the momentum going"],
    "evening":   ["Time to unwind", "Hope you had a good day", "Relax and enjoy", "Let's wrap up the day"],
    "night":     ["Time to wind down", "Almost bedtime", "Relax for a bit", "Quiet time for you"],
    "lateNight": ["Don't forget to rest", "It's getting late", "Sleep matters too", "One more, then rest"],
}
SLOT_IN = {
    "morning":   ["Aapka din shubh ho", "Chai ready hai?", "Naya din, nayi shuruaat"],
    "afternoon": ["Lunch ho gaya?", "Din kaisa chal raha hai?", "Thodi der ka break?"],
    "evening":   ["Chai time?", "Din kaisa raha?", "Thoda aaram karein"],
    "night":     ["Dinner ho gaya?", "Aaj ka din kaisa raha?", "Ab thoda aaram"],
    "lateNight": ["Neend nahi aa rahi?", "Thoda aaram bhi zaroori hai", "So jaiye, kal milte hain"],
}
SLOT_HUM = {
    "morning":   ["Coffee first, then conquer", "Your bed misses you already", "Brain loading, please wait", "Let's pretend we're morning people"],
    "afternoon": ["Post-lunch dip incoming", "Pretend to look busy", "The afternoon slump says hi", "Snack break counts as a plan"],
    "evening":   ["The day survived. Respect", "Couch mode: unlocked", "Adulting can wait till tomorrow", "Dinner or snacks first?"],
    "night":     ["Pretending to sleep early?", "One more scroll, right?", "Tomorrow's problems can wait", "Your pillow is calling"],
    "lateNight": ["Sleep is just a rumour", "Future you is not impressed", "The moon says go to bed", "3 am thoughts incoming"],
}
SLOT_HUM_IN = {
    "morning":   ["Chai first, decisions later", "Filter coffee is calling", "Alarm snoozed three times, right?", "Traffic can wait"],
    "afternoon": ["Post-biryani nap loading", "Lunch coma recovery time", "Chai break is a valid plan", "Paani piyo, boss"],
    "evening":   ["Chai o'clock", "Pakoda weather or not", "Traffic survived. Hero", "Samosa or biscuit?"],
    "night":     ["Dinner ke baad scroll?", "Pretending you'll sleep early?", "Mummy would say: go to sleep", "Tomorrow's problem for tomorrow"],
    "lateNight": ["Neend aayi kya?", "Sleep is just a rumour", "Chai at midnight? Respect", "Exam week or just vibes?"],
}

APP_PLAIN = {
    "generic":      ["Ready when you are", "Let's get started", "Good to see you", "Here's what's new today", "Let's make today count", "Welcome back"],
    "books":        ["A new chapter awaits", "Your book is waiting", "Ready for a few pages?", "Where did you leave off?", "Find your next read", "Time for a story"],
    "fitness":      ["Ready to move?", "Let's get a workout in", "Your goals are waiting", "Every rep counts", "Time to stretch it out", "Let's get moving"],
    "shopping":     ["Fresh deals are in", "See what's new", "Your wishlist is waiting", "New arrivals today", "Great finds await", "Happy browsing"],
    "finance":      ["Here is your overview", "Your accounts at a glance", "All set for today", "Let's review your week", "Stay on top of things", "Here is your summary"],
    "music":        ["What are we playing?", "Your playlist is ready", "New tracks are waiting", "Press play on your day", "Time for some music", "Find your sound"],
    "learning":     ["Ready to learn something new?", "Your next lesson is ready", "A quick lesson today?", "Keep building your skills", "Learn something new", "Let's study a little"],
    "food":         ["Hungry yet?", "What are you craving?", "Good food awaits", "Time to eat well", "Explore tasty options", "Let's find a meal"],
    "productivity": ["Let's plan your day", "Your tasks are ready", "Time to focus", "One task at a time", "Let's get things done", "Your day, organised"],
    "games":        ["Ready to play?", "Your game is waiting", "Time to level up", "New challenges await", "Let's play", "Rewards are waiting"],
    "news":         ["Here are today's top stories", "Catch up on the day", "Your briefing is ready", "Stay informed", "What's happening today", "Your headlines are ready"],
    "travel":       ["Where to next?", "Your next trip awaits", "Time to plan an escape", "Explore new places", "Adventure is calling", "Let's plan a journey"],
}
APP_HUM = {
    "generic":      ["Let's pretend we're productive", "Snacks not included", "I saved your seat", "No pressure, just vibes"],
    "books":        ["Chapter one of many bad decisions", "Your TBR pile says hi", "Just one more page, right?", "Books don't read themselves"],
    "fitness":      ["Your couch will survive", "Sweat now, snack later", "Leg day is watching", "Stretch like nobody's watching"],
    "shopping":     ["Your cart misses you", "Window shopping is free", "Wallet, brace yourself", "Add to cart, think later"],
    "music":        ["Your neighbours are ready", "Shower singing, level up", "Headphones on, world off", "Skip the small talk"],
    "learning":     ["Brain gym is open", "Smart is the new cool", "Neurons, assemble", "Homework you'll actually enjoy"],
    "food":         ["Diet starts tomorrow", "Calories don't count here", "Your stomach filed a request", "Snack o'clock"],
    "productivity": ["Procrastination can wait", "To-do list, meet your hero", "Inbox zero is a myth", "Let's look busy and be busy"],
    "games":        ["Just one more level", "Controller ready", "Snacks, check. Game, check", "Bosses fear you"],
    "news":         ["The world did things again", "Headlines, hold the drama", "Doomscroll responsibly", "Breaking: you're informed"],
    "travel":       ["Your passport is jealous", "Pack light, dream big", "Out of office loading", "Wanderlust levelled up"],
}  # finance intentionally has no humor
APP_IN = {
    "generic":      ["Chai ready hai?", "Sab badhiya?", "Chalo, shuru karein"],
    "books":        ["Chai and a good book?", "Ek kitaab ho jaye?", "Chalo, ek chapter padhein"],
    "fitness":      ["Thoda yoga ho jaye?", "Chalo, thoda move karein", "Ek walk toh banta hai"],
    "shopping":     ["Festive deals await", "Desi finds today", "Kuch naya dekhein?"],
    "finance":      ["Here is your summary", "Your accounts at a glance", "Your rupees, at a glance"],
    "music":        ["Ek gaana ho jaye?", "Bollywood or lo-fi?", "Playlist ready hai"],
    "learning":     ["Thoda seekhein?", "Exam mode or chill mode?", "Ek lesson ho jaye?"],
    "food":         ["Biryani or dosa today?", "Chai and snacks?", "Kya khayenge aaj?"],
    "productivity": ["Aaj ka plan ready hai", "Chalo, kaam shuru karein", "Ek ek task, step by step"],
    "games":        ["Ek round ho jaye?", "Chalo, khelte hain", "Level up karein?"],
    "news":         ["Aaj ki taaza khabar", "Aapki khabrein ready hain", "Chalo, khabrein dekhein"],
    "travel":       ["Kahan ghoomne chalein?", "Next trip kahan?", "Chalo, ghoomne chalein"],
}

# --------------------------------------------------------------------------
# SITUATIONS (not time-based). Keys: plain / humor / in / inhum
# --------------------------------------------------------------------------
SIT = {
    "firstVisit": {
        "plain": ["Welcome to {appName}, {name}!", "Great to have you here, {name}", "Hi {name}, let's %start%",
                  "Welcome, {name}. Let's %start%", "Glad you're here, {name}. Ready to %start%?"],
        "humor": ["Welcome, {name}. No pop quiz, we promise", "Hi {name}! We cleaned up just for you",
                  "Welcome to {appName}, {name}. Shoes optional", "New here, {name}? We don't bite"],
        "in":    ["Swagat hai, {name}!", "Namaste, {name}! Welcome to {appName}", "Welcome to {appName}, {name}. Chalo, shuru karein",
                  "Swagat hai, {name}! Let's %start%"],
        "inhum": ["Welcome, {name}! Chai on us (virtually)", "Welcome, {name}. No OTP required"],
    },
    "returning": {
        "plain": ["Long time no see, {name}", "Welcome back, {name}. We missed you", "Good to see you again, {name}",
                  "Look who's back, {name}!", "Welcome back, {name}. Pick up where you left off"],
        "humor": ["Long time no see, {name}. We kept your seat warm", "You're back, {name}! We saved your spot",
                  "{name}! We were about to send a search party", "Missed you, {name}. Even the app noticed"],
        "in":    ["Kaafi din baad, {name}! Welcome back", "Welcome back, {name}. Sab theek?",
                  "Aap wapas aaye, {name}. Swagat hai!", "Namaste, {name}. Long time!"],
        "inhum": ["Kaha the aap, {name}? We missed you", "Welcome back, {name}. Chai garam hai"],
    },
    "streak": {
        "plain": ["{days}-day %streak% streak, {name}. Keep it going!", "{days} days in a row, {name}. Nice rhythm",
                  "{days}-day %streak% streak, {name}! Don't stop now", "Streak alive: {days} days, {name}"],
        "humor": ["{days} days straight, {name}. Show-off", "{days}-day streak, {name}. Even we're impressed",
                  "{name}, {days} days. Habits are happening", "{days}-day streak! Your future self says thanks, {name}"],
        "in":    ["Shabash, {name}! {days}-day streak", "{days} din se lagataar, {name}. Zabardast!",
                  "{days}-day streak, {name}. Kya baat hai!", "Wah, {name}! {days} days in a row"],
        "inhum": ["{days}-day streak, {name}. Sharma ji ka beta jealous hai", "{days} days straight, {name}. Chai is on you"],
    },
    "streakBroken": {
        "plain": ["Fresh start today, {name}. Every day counts", "New day, new streak, {name}", "Let's start a new streak, {name}",
                  "No worries, {name}. Begin again today", "Welcome back, {name}. Day one starts now"],
        "humor": ["Streak broken, {name}. Plot twist: you're back", "Streaks are overrated. Let's start a new one, {name}",
                  "Oops, the streak slept in. Let's restart, {name}"],
        "in":    ["Koi baat nahi, {name}. Naya din, nayi shuruaat", "Chalo phir se shuru karein, {name}", "No tension, {name}. Day one again"],
        "inhum": ["Streak toot gayi, {name}. Chalo phir banate hain"],
    },
    "completed": {
        "plain": ["Nice work %done% ~{justCompleted}~, {name}!", "Congrats on %done% ~{justCompleted}~, {name}",
                  "~{justCompleted}~ done. What next, {name}?", "Well done, {name}. ~{justCompleted}~ is complete"],
        "humor": ["~{justCompleted}~ done. Take a bow, {name}", "You did it, {name}. ~{justCompleted}~ is history",
                  "Another one done: ~{justCompleted}~. Show-off, {name}"],
        "in":    ["Shabash, {name}! ~{justCompleted}~ complete", "Wah, {name}! ~{justCompleted}~ done",
                  "Badhai ho, {name}! ~{justCompleted}~ complete"],
        "inhum": ["~{justCompleted}~ khatam. Ab chai banta hai, {name}"],
    },
    "milestone": {
        "plain": ["Milestone unlocked, {name}: {milestone}!", "Congrats on {milestone}, {name}!", "Big one, {name}: {milestone}",
                  "{name}, you reached {milestone}. Great job"],
        "humor": ["You did it: {milestone}. Tell your friends, {name}", "{milestone}, {name}. Humble brag allowed",
                  "Level up, {name}: {milestone}"],
        "in":    ["Shabash, {name}! {milestone}", "Wah, {name}! {milestone} achieved", "Badhai ho, {name}! {milestone}"],
        "inhum": ["{milestone}, {name}. Mithai banti hai!"],
    },
    "goalReached": {
        "plain": ["Goal reached today, {name}! Well done", "You hit your %goal%, {name}. Great job", "Your %goal% is complete, {name}!"],
        "humor": ["Goal done, {name}. Treat yourself, responsibly", "%goal% crushed, {name}. Humble brag allowed",
                  "Goal reached, {name}. Overachiever alert"],
        "in":    ["Shabash, {name}! %goal% complete", "Wah, {name}! Aaj ka goal done", "Goal reached, {name}. Badhai ho!"],
        "inhum": ["Goal done, {name}. Ab chai banta hai"],
    },
    "count": {
        "plain": ["You have {count} %cn%, {name}", "{count} %cn% waiting, {name}", "Heads up, {name}: {count} %cn%",
                  "{name}, you have {count} %cn%"],
        "humor": ["Plot twist: {count} %cn%, {name}", "{count} %cn%. No pressure, {name}", "{name}, {count} %cn% walked in"],
        "in":    ["{name}, aapke {count} %cn% hain", "Aaj {count} %cn%, {name}", "{count} %cn% ready hain, {name}"],
        "inhum": ["{count} %cn%, {name}. Chai ke saath dekhein?"],
    },
    "birthday": {
        "plain": ["Happy birthday, {name}!", "Wishing you a wonderful birthday, {name}!", "Many happy returns, {name}!",
                  "Happy birthday, {name}. Have a great day"],
        "humor": ["Happy birthday, {name}! Cake is mandatory", "Another year wiser, {name}. Happy birthday!",
                  "Happy birthday, {name}! Age is just a number, mostly"],
        "in":    ["Janamdin mubarak, {name}!", "Happy birthday, {name}! Many happy returns",
                  "Janamdin ki hardik shubhkamnayein, {name}!", "Happy birthday, {name}! Sweets are on us"],
        "inhum": ["Happy birthday, {name}! Party kab hai?", "Happy birthday, {name}! Treat toh banti hai"],
    },
}

RESUME = {
    "generic":      ["Pick up ~{resumeTitle}~ again, {name}?", "Continue ~{resumeTitle}~, {name}? {percent}% done", "Back to ~{resumeTitle}~, {name}?"],
    "books":        ["Continue ~{resumeTitle}~, {name}? You are {percent}% through", "{percent}% into ~{resumeTitle}~, {name}. Keep reading?", "Back to ~{resumeTitle}~, {name}?"],
    "fitness":      ["Resume ~{resumeTitle}~, {name}? {percent}% done", "Finish ~{resumeTitle}~, {name}. You are {percent}% there", "Pick up ~{resumeTitle}~ again, {name}?"],
    "shopping":     ["Still thinking about ~{resumeTitle}~, {name}?", "~{resumeTitle}~ is still in your cart, {name}", "Back for ~{resumeTitle}~, {name}?"],
    "finance":      ["Continue setting up ~{resumeTitle}~, {name}?", "Back to ~{resumeTitle}~, {name}?"],
    "music":        ["Keep listening to ~{resumeTitle}~, {name}?", "Back to ~{resumeTitle}~, {name}?", "Resume ~{resumeTitle}~, {name}?"],
    "learning":     ["Continue ~{resumeTitle}~, {name}? {percent}% complete", "{percent}% through ~{resumeTitle}~, {name}. Keep going!", "Back to ~{resumeTitle}~, {name}?"],
    "food":         ["Reorder ~{resumeTitle}~, {name}?", "Craving ~{resumeTitle}~ again, {name}?", "Your usual ~{resumeTitle}~, {name}?"],
    "productivity": ["Back to ~{resumeTitle}~, {name}? {percent}% done", "Finish ~{resumeTitle}~, {name}. {percent}% there", "Pick up ~{resumeTitle}~, {name}?"],
    "games":        ["Jump back into ~{resumeTitle}~, {name}?", "Continue ~{resumeTitle}~, {name}? {percent}% complete", "~{resumeTitle}~ is waiting, {name}"],
    "news":         ["Finish reading ~{resumeTitle}~, {name}?", "Back to ~{resumeTitle}~, {name}?", "You left ~{resumeTitle}~ unfinished, {name}"],
    "travel":       ["Continue planning ~{resumeTitle}~, {name}?", "Back to ~{resumeTitle}~, {name}?", "~{resumeTitle}~ is waiting, {name}"],
}
RESUME_TONE = {
    "humor": ["~{resumeTitle}~ misses you, {name}", "~{resumeTitle}~ is waiting. No pressure, {name}", "~{resumeTitle}~ is giving you puppy eyes, {name}"],
    "in":    ["Chai aur ~{resumeTitle}~, {name}?", "~{resumeTitle}~ wapas shuru karein, {name}?", "Chalo, ~{resumeTitle}~ continue karein, {name}?"],
    "inhum": ["~{resumeTitle}~ intezaar kar raha hai, {name}", "~{resumeTitle}~ aapko yaad kar raha hai, {name}"],
}

# News-only briefing situation
BRIEF = {"morning": "morning briefing", "afternoon": "afternoon update", "evening": "evening digest",
         "night": "night wrap-up", "lateNight": "late-night catch-up"}

# Day of week
DAY = {
    "monday": {
        "plain": ["New week, fresh start, {name}", "Happy Monday, {name}. You've got this", "Monday, {name}. Let's make it a good one", "A new week begins, {name}"],
        "humor": ["Monday again, {name}. We're in this together", "Monday, {name}. Coffee is mandatory", "Happy Monday, {name}. Just kidding, hang in there"],
        "in":    ["Naya hafta, nayi shuruaat, {name}", "Happy Monday, {name}. Chai ready?", "Subah subah Monday, {name}. Chalo shuru karein"],
        "inhum": ["Monday blues, {name}? Chai solves everything"],
    },
    "friday": {
        "plain": ["Happy Friday, {name}!", "Almost the weekend, {name}", "Friday, {name}. Finish strong"],
        "humor": ["Friday, {name}. The finish line is in sight", "TGIF, {name}. Pants optional (at home)", "Friday vibes, {name}. Don't jinx it"],
        "in":    ["Friday aa gaya, {name}!", "Happy Friday, {name}. Weekend plan ready?"],
        "inhum": ["Friday, {name}. Biryani plans sorted?"],
    },
    "weekend": {
        "plain": ["Happy weekend, {name}", "Enjoy your weekend, {name}", "Weekend mode on, {name}"],
        "humor": ["Weekend, {name}. Alarm clocks are banned", "Weekend mode, {name}. Do nothing, proudly", "Happy weekend, {name}. The couch is calling"],
        "in":    ["Happy weekend, {name}. Chai aur aaram", "Weekend aa gaya, {name}! Enjoy", "Chhutti ka din, {name}. Enjoy!"],
        "inhum": ["Weekend hai, {name}. Biryani time?", "Weekend plan: nothing. Perfect, {name}"],
    },
}

# Weather
WEATHER = {
    "rain":  {"plain": ["Rainy day, {name}", "Rain outside, {name}", "Grab an umbrella, {name}"],
              "humor": ["The sky is crying, {name}. Umbrella time", "Rain again, {name}? Plans cancelled, snacks approved"],
              "in":    ["Barish ka mausam, {name}", "Monsoon vibes, {name}", "Mausam suhana hai, {name}"],
              "inhum": ["Barish aur chai, {name}. Perfect combo", "Rain + pakoda, {name}. You know the drill"]},
    "storm": {"plain": ["Stormy out there, {name}. Stay safe", "Storm alert, {name}. Stay indoors", "Rough weather, {name}. Take care"],
              "humor": ["Thunder is just the sky clearing its throat, {name}", "Storm outside, {name}. Perfect excuse to stay in"],
              "in":    ["Toofan aa raha hai, {name}. Stay safe", "Stormy weather, {name}. Ghar par rahein"],
              "inhum": ["Toofan hai, {name}. Chai and blankets"]},
    "snow":  {"plain": ["Snowy day, {name}. Stay warm", "Snow outside, {name}", "Bundle up, {name}. It's snowing"],
              "humor": ["Snow day, {name}. Hot chocolate allowed", "It's snowing, {name}. Winter is showing off"],
              "in":    ["Snowfall today, {name}. Stay warm", "Baraf gir rahi hai, {name}. Stay cosy"],
              "inhum": ["Snow aur chai, {name}. Perfect"]},
    "hot":   {"plain": ["It's hot out, {name}. Stay hydrated", "Hot day, {name}. Stay cool", "Heat alert, {name}. Drink water"],
              "humor": ["It's so hot, even the sun needs a break, {name}", "Hot day, {name}. Ice cream is a medical need"],
              "in":    ["Garmi alert, {name}. Paani piyo", "Tez dhoop, {name}. Stay hydrated", "Garmi hai, {name}. Nimbu paani time?"],
              "inhum": ["Garmi hai, {name}. AC is your best friend", "Itni garmi, {name}! Aam panna anyone?"]},
    "cold":  {"plain": ["Chilly day, {name}. Stay warm", "Cold outside, {name}. Bundle up", "Brr, it's cold, {name}"],
              "humor": ["Cold day, {name}. Blankets are heroes", "Chilly, {name}. Your blanket says hi"],
              "in":    ["Thand hai, {name}. Stay warm", "Sardi ka mausam, {name}. Chai time?"],
              "inhum": ["Sardi hai, {name}. Garam chai, please"]},
    "clear": {"plain": ["Lovely weather today, {name}", "Clear skies, {name}. Enjoy the day", "Sunny day, {name}"],
              "humor": ["Perfect weather, {name}. No excuses today", "The sun is out, {name}. Show-off"],
              "in":    ["Mausam saaf hai, {name}. Enjoy!", "Sunny day, {name}. Dhoop ka maza lo"],
              "inhum": ["Dhoop nikli hai, {name}. Sunscreen mat bhoolna"]},
    "cloudy": {"plain": ["Cloudy skies, {name}", "Grey sky today, {name}", "Overcast day, {name}"],
              "humor": ["Cloudy, {name}. The sun is on a break", "Grey sky, {name}. Cosy mode: on"],
              "in":    ["Badal chhaye hain, {name}", "Cloudy mausam, {name}. Chai ka time?"],
              "inhum": ["Badal hain, {name}. Pakode ka mausam"]},
    "fog":   {"plain": ["Foggy out there, {name}. Take care", "Fog today, {name}. Drive safe", "Low visibility, {name}. Be careful"],
              "humor": ["Foggy, {name}. The world is in beta mode", "Fog outside, {name}. Mystery novel weather"],
              "in":    ["Kohra hai, {name}. Drive safe", "Dhund hai bahar, {name}. Take care"],
              "inhum": ["Dhund mein chai, {name}. Perfect"]},
    "humid": {"plain": ["Humid day, {name}. Stay hydrated", "Sticky weather, {name}", "Muggy out there, {name}. Drink water"],
              "humor": ["Humid, {name}. Even the air is sweating", "Sticky weather, {name}. Hair has given up"],
              "in":    ["Umas bhari garmi, {name}. Paani piyo", "Humidity high hai, {name}. Stay cool"],
              "inhum": ["Chipchipi garmi, {name}. Nimbu paani please"]},
}
WGROUP = {"rain": "wet", "storm": "wet", "humid": "wet", "hot": "hot",
          "cold": "cold", "snow": "cold", "fog": "cold", "clear": "nice", "cloudy": "nice"}
WTAIL = {
    "generic":      dict(wet="Stay dry", hot="Stay cool", cold="Stay warm", nice="Enjoy the day"),
    "books":        dict(wet="Great reading weather", hot="Read somewhere cool", cold="Blanket and a book?", nice="Read by a window?"),
    "fitness":      dict(wet="Indoor workout today?", hot="Hydrate and train smart", cold="Warm up well", nice="Perfect for a walk"),
    "shopping":     dict(wet="Cozy deals inside", hot="Cool picks for today", cold="Warm picks for you", nice="Fresh finds today"),
    "finance":      dict(wet="Stay safe out there", hot="Stay hydrated", cold="Stay warm", nice="Have a good day"),
    "music":        dict(wet="Rainy day playlist?", hot="Chill beats for a hot day", cold="Warm up with music", nice="Sunny day playlist?"),
    "learning":     dict(wet="Perfect day to study", hot="Learn somewhere cool", cold="Cozy study time", nice="Study by the window?"),
    "food":         dict(wet="Hot food for a wet day?", hot="Something cool to eat?", cold="Warm food, anyone?", nice="Great day for a picnic"),
    "productivity": dict(wet="Good day to focus indoors", hot="Stay cool, stay focused", cold="Cozy focus time", nice="Great day to get things done"),
    "games":        dict(wet="Perfect gaming weather", hot="Cool off with a game", cold="Game time under a blanket", nice="Quick game before heading out?"),
    "news":         dict(wet="Check the local forecast too", hot="Stay safe in the heat", cold="Wrap up warm", nice="Catch up on the day"),
    "travel":       dict(wet="Check your trip forecast", hot="Pack light and cool", cold="Pack warm", nice="Great day to plan a trip"),
}

# Holidays: key -> (region, label, extra lines)
HOLIDAYS = {
    "newYear":         ("gen", "New Year", ["Happy New Year, {name}!", "Wishing you a great year ahead, {name}", "New year, fresh start, {name}", "Cheers to a new year, {name}!"]),
    "christmas":       ("gen", "Christmas", ["Merry Christmas, {name}!", "Wishing you a joyful Christmas, {name}", "Season's greetings, {name}", "Merry Christmas, {name}. Enjoy the day"]),
    "eid":             ("gen", "Eid", ["Eid Mubarak, {name}!", "Wishing you a blessed Eid, {name}", "Eid greetings to you, {name}", "Eid Mubarak, {name}. Wishing you joy"]),
    "diwali":          ("in", "Diwali", ["Shubh Deepavali, {name}!"]),
    "holi":            ("in", "Holi", ["Holi hai! Happy Holi, {name}", "Happy Holi, {name}. Stay colourful"]),
    "pongal":          ("in", "Pongal", ["Happy Pongal, {name}. Wishing you a bountiful harvest"]),
    "makarSankranti":  ("in", "Makar Sankranti", []),
    "onam":            ("in", "Onam", ["Happy Onam, {name}. Enjoy the festive feast"]),
    "navratri":        ("in", "Navratri", []),
    "dussehra":        ("in", "Dussehra", []),
    "ganeshChaturthi": ("in", "Ganesh Chaturthi", ["Ganpati Bappa Morya, {name}!"]),
    "durgaPuja":       ("in", "Durga Puja", []),
    "rakshaBandhan":   ("in", "Raksha Bandhan", []),
    "baisakhi":        ("in", "Baisakhi", []),
    "ugadi":           ("in", "Ugadi", []),
    "vishu":           ("in", "Vishu", []),
    "puthandu":        ("in", "Tamil New Year", []),
    "gurpurab":        ("in", "Gurpurab", []),
    "republicDay":     ("in", "Republic Day", ["Jai Hind, {name}! Happy Republic Day"]),
    "independenceDay": ("in", "Independence Day", ["Jai Hind, {name}! Happy Independence Day"]),
}
HOL_SUFFIX = {
    "generic": "Enjoy the celebrations", "books": "A festive read, perhaps?", "fitness": "Stay active this season",
    "shopping": "Festive deals inside", "music": "Your festive playlist is ready", "learning": "Learn something new today?",
    "food": "Festive treats await", "productivity": "Plan some time off?", "games": "Festive rewards inside",
    "news": "Festive stories inside", "travel": "Plan a festive getaway?",
}  # finance: none

# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------
rows = []


def valid(t):
    if not (6 <= len(t) <= MAX_LEN):
        return False
    if "  " in t or "%" in t or "@" in t or "~" in t:
        return False
    if any(p not in ALLOWED for p in PH.findall(t)):
        return False
    if BANNED.search(t):
        return False
    if t.count('"') % 2:
        return False
    return True


def finish(t):
    t = t.replace("~", '"').strip()
    for i, ch in enumerate(t):
        if ch.isalpha():
            t = t[:i] + ch.upper() + t[i + 1:]
            break
        if ch in "{":
            break
    return t


def add(slot, app, sit, tone, region, text):
    if app == "finance" and tone == "humor":
        return
    text = finish(text)
    if valid(text.replace('"', '"')):
        rows.append(dict(slot=slot, app=app, sit=sit, tone=tone, region=region, text=text))


def join(t, tail):
    return f"{t} {tail}" if t[-1] in "?!." else f"{t}. {tail}"


def fill_app(t, app):
    p = APP[app]
    for k, v in p.items():
        t = t.replace("%" + k + "%", v)
    return t


def tone_region(key):
    return {"plain": ("plain", "gen"), "humor": ("humor", "gen"),
            "in": ("plain", "in"), "inhum": ("humor", "in")}[key]


# 1) Time of day (combinatorial, capped per bucket)
for slot in SLOTS:
    for app in APPS:
        for tone, region in COMBOS:
            if tone == "humor" and app == "finance":
                continue
            if tone == "plain" and region == "gen":
                tails = SLOT_PLAIN[slot] + APP_PLAIN[app]
            elif tone == "plain" and region == "in":
                tails = SLOT_IN[slot] + APP_IN[app]
            elif tone == "humor" and region == "gen":
                tails = SLOT_HUM[slot] + APP_HUM[app]
            else:
                tails = SLOT_HUM_IN[slot] + APP_IN[app]
            cand = set()
            for o in OPEN[region][slot]:
                cand.add(f"{o}, {{name}}")
                cand.add(f"{o}, {{name}}!")
                for t in tails:
                    cand.add(f"{o}, {{name}}. {t}")
                    cand.add(f"{o}, {{name}}! {t}")
            for t in tails:
                if not t.endswith("?"):
                    cand.add(f"{t}, {{name}}")
            cand = sorted(c for c in cand if valid(finish(c)))
            for c in random.sample(cand, min(BUCKET_CAP, len(cand))):
                add(slot, app, "timeOfDay", tone, region, c)

# 2) Situations
for sit, pools in SIT.items():
    for app in APPS:
        for key, templates in pools.items():
            tone, region = tone_region(key)
            for t in templates:
                add("anytime", app, sit, tone, region, fill_app(t, app))

# 3) Resume (app-specific + shared tone lines)
for app in APPS:
    for t in RESUME[app]:
        add("anytime", app, "resume", "plain", "gen", t)
    for key, templates in RESUME_TONE.items():
        tone, region = tone_region(key)
        for t in templates:
            add("anytime", app, "resume", tone, region, t)

# 4) News briefing (news app only)
for slot, label in BRIEF.items():
    cap = label[0].upper() + label[1:]
    add(slot, "news", "briefing", "plain", "gen", f"Your {label} is ready, {{name}}")
    add(slot, "news", "briefing", "plain", "gen", f"{cap} for you, {{name}}")
    add(slot, "news", "briefing", "plain", "gen", f"{cap} is ready, {{name}}. {{count}} new stories")
    add(slot, "news", "briefing", "humor", "gen", f"Your {label} is ready, {{name}}. The world was busy")
    add(slot, "news", "briefing", "humor", "gen", f"{cap}, {{name}}. Drama included, spoilers excluded")
    add(slot, "news", "briefing", "plain", "in", f"Aapki {label} ready hai, {{name}}")
    add(slot, "news", "briefing", "plain", "in", f"Aaj ki khabar, {{name}}. {{count}} new stories")
    add(slot, "news", "briefing", "humor", "in", f"{cap} ready hai, {{name}}. Chai ke saath padhein")

# 5) Day of week (plain + tails)
for day, pools in DAY.items():
    for app in APPS:
        for key, templates in pools.items():
            tone, region = tone_region(key)
            for t in templates:
                add("anytime", app, f"day_{day}", tone, region, t)
                if tone == "plain" and region == "gen":
                    for tail in random.sample(APP_PLAIN[app], 2):
                        add("anytime", app, f"day_{day}", tone, region, join(t, tail))

# 6) Weather (base + app tail)
for w, pools in WEATHER.items():
    for app in APPS:
        tail = WTAIL[app][WGROUP[w]]
        for key, templates in pools.items():
            tone, region = tone_region(key)
            for t in templates:
                add("anytime", app, f"weather_{w}", tone, region, t)
                if tone == "plain":
                    add("anytime", app, f"weather_{w}", tone, region, join(t, tail))

# 7) Holidays (plain only, religious/cultural content is never humorous)
for key, (region, label, extra) in HOLIDAYS.items():
    base = list(extra)
    if key not in ("newYear", "christmas", "eid"):
        base += [f"Happy {label}, {{name}}!", f"Wishing you a joyful {label}, {{name}}",
                 f"{label} greetings, {{name}}", f"Warm {label} wishes, {{name}}"]
    base = list(dict.fromkeys(base))
    for app in APPS:
        for t in base:
            add("anytime", app, f"holiday_{key}", "plain", region, t)
            if app in HOL_SUFFIX:
                add("anytime", app, f"holiday_{key}", "plain", region, join(t.rstrip('!'), HOL_SUFFIX[app]))

# 8) Custom seeds (your own lines)
custom = OUT / "seed_custom.jsonl"
if custom.exists():
    for line in custom.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        add(r["slot"], r["app"], r["sit"], r["tone"], r["region"], r["text"])

# Deduplicate
seen, uniq = set(), []
for r in rows:
    k = (r["slot"], r["app"], r["sit"], r["tone"], r["region"], r["text"])
    if k not in seen:
        seen.add(k)
        uniq.append(r)
rows = uniq
random.shuffle(rows)


def prefix(r):
    return f"<{r['slot']}> <{r['app']}> <{r['sit']}> <{r['tone']}> <{r['region']}>"


n_val = int(len(rows) * VAL_FRACTION)
val, train = rows[:n_val], rows[n_val:]

(OUT / "train.txt").write_text("\n".join(f"{prefix(r)} {r['text']}" for r in train) + "\n", encoding="utf-8")
(OUT / "val.txt").write_text("\n".join(f"{prefix(r)} {r['text']}" for r in val) + "\n", encoding="utf-8")
with open(OUT / "dataset_all.jsonl", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

tokens = sorted({f"<{r[k]}>" for r in rows for k in ("slot", "app", "sit", "tone", "region")})
tokens += ["{" + p + "}" for p in sorted(ALLOWED)]
(OUT / "special_tokens.txt").write_text("\n".join(tokens) + "\n", encoding="utf-8")

# Stats + README
def count(key):
    return collections.Counter(r[key] for r in rows)

def grp(s):
    return s.split("_")[0]

sit_groups = collections.Counter(grp(r["sit"]) for r in rows)
chars = sum(len(r["text"]) for r in rows)
stats = []
stats.append(f"Total lines: {len(rows):,}  (train {len(train):,}, val {len(val):,})")
stats.append(f"Average length: {chars / len(rows):.1f} characters")
stats.append(f"Special tokens: {len(tokens)}")

def table(title, counter):
    out = [f"\n**{title}**\n", "| Value | Lines |", "|---|---|"]
    for k, v in sorted(counter.items(), key=lambda kv: -kv[1]):
        out.append(f"| {k} | {v:,} |")
    return "\n".join(out)

readme = f"""# Greeting Dataset

Training data for a tiny on-device greeting model (see the llama2.c route in the main guide).
Generated by `build_dataset.py`. Re-run it after editing seeds.

## Line format

```
<slot> <app> <situation> <tone> <region> Greeting text with {{name}}
```

Example:

```
<evening> <books> <timeOfDay> <humor> <in> Good evening, {{name}}. Chai and one more chapter?
```

At generation time, give the model only the five control tokens and let it write the text.

| Field | Values |
|---|---|
| slot | morning, afternoon, evening, night, lateNight, anytime (for non-time situations) |
| app | {", ".join(APPS)} |
| situation | timeOfDay, firstVisit, returning, streak, streakBroken, resume, completed, milestone, goalReached, count, birthday, briefing (news), day_*, weather_*, holiday_* |
| tone | plain, humor |
| region | gen (generic), in (Indian flavour: Hinglish, Tamil/Hindi greetings, chai, monsoon, festivals) |

## Stats for this build

{chr(10).join("- " + s for s in stats)}
{table("By situation group", sit_groups)}
{table("By tone", count("tone"))}
{table("By region", count("region"))}
{table("By app", count("app"))}

## Files

| File | Purpose |
|---|---|
| `train.txt`, `val.txt` | One line per example, ready for tokenizer and training |
| `dataset_all.jsonl` | Same data with fields, easy to filter |
| `special_tokens.txt` | Register these in the tokenizer as single tokens |
| `seed_custom.jsonl` | Your own lines, merged on every build |
| `build_dataset.py` | The generator |

## Placeholders

`{{name}}`, `{{appName}}`, `{{count}}`, `{{days}}`, `{{percent}}`, `{{resumeTitle}}`, `{{justCompleted}}`, `{{milestone}}`.
Always fill them at runtime. The model never sees real names or titles.
Every line that uses a placeholder only works when that value exists, so check this in your validator.

## Safety and quality rules built into the data

- Finance has no humor lines at all.
- Religious and cultural holiday lines are plain only, with no jokes.
- No real news content is included. News lines are templates about counts and briefings.
- Hindi and Tamil words are in Roman script, so the tokenizer stays small. **Have a native speaker review them** before shipping.
- Lines are capped at {MAX_LEN} characters. Aim for under 45 for small phone screens when you add your own.
- Banned words are filtered out, and lines with unknown placeholders are dropped.

## Training tips

1. Train the tokenizer on `train.txt` with a vocabulary of 512 to 1,024 and register `special_tokens.txt` as user-defined symbols.
2. The time-of-day lines are combinatorial, so many are close variants. Dataset diversity is lower than the line count suggests. For the 5 MB model, add real variety with an LLM-written expansion, then merge it through `seed_custom.jsonl`.
3. Oversample the non-time situations (streak, resume, weather, and so on) about 2 to 3 times during training so they are not drowned out by time-of-day lines.
4. Check output on `val.txt` prefixes, and run every generated line through the validator before showing it.
5. For non-time rules, pass `<anytime>` as the slot in the prompt prefix.

## Adding more

- **New app category:** add it to `APPS`, `APP`, `APP_PLAIN`, `APP_HUM`, `APP_IN`, `RESUME`, `WTAIL`.
- **New situation:** add a block to `SIT` with plain, humor, in, inhum lists.
- **New language or region:** add a region code, an `OPEN` entry, and matching tail lists.
- **Quick one-off lines:** append JSON rows to `seed_custom.jsonl`.
"""
(OUT / "README.md").write_text(readme, encoding="utf-8")
print("\n".join(stats))
print(dict(sit_groups))
