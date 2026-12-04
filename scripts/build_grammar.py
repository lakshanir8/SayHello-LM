#!/usr/bin/env python3
"""
Builds grammar/grammar.json (the single shared grammar) from:
  grammar/legacy_v4.json   the v3/v4 grammar extracted from the old gen_corpus.py (frozen, byte-identical output)
  the dictionaries below   the tags_version 2 additions
  data/original/*.txt      the `in` region, kept as literal lines that pass the content rules
Run:  python3 scripts/build_grammar.py            (rewrites grammar/grammar.json)
      python3 scripts/build_grammar.py --check    (exit 1 if grammar.json is out of date; used by CI)
grammar.json schema:
  openers{neutral, slot|formal|short|ta|hi -> {slot:[..]}}, slot_bodies{kind -> {slot:[..]}}, app_tails{kind -> {app:[..]}}
  rules[]: {v, where{sit,slot,app,tone,region}, loop, L, forms, T}  or  {v, where, lines}
  Expansion of a rule: for each combination in loop order (L/F/T) form.replace("{L}",l).replace("{T}",t).
  L and T entries starting with "$" are references resolved at expansion time (see validate3.expand).
"""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
LEG = json.load(open(os.path.join(ROOT, "grammar", "legacy_v4.json"), encoding="utf-8"))["legacy"]
TAGS = json.load(open(os.path.join(ROOT, "grammar", "tags.json"), encoding="utf-8"))
SLOTS = TAGS["time_slots"]; LEGACY_APPS = TAGS["legacy_apps"]
NEW_APPS = [a for a in TAGS["apps"] if a not in LEGACY_APPS]
PD, PU = [". ", "! "], None
F_DOT = ["{L}, {name}. {T}", "{L}, {name}! {T}"]
F_CALM = ["{L}, {name}. {T}", "{L}. {T}, {name}"]
rules = []

def rule(v, sit, tone, region="gen", slot=None, app=None, loop="LTF", L=None, forms=None, T=None, lines=None):
    w = {"sit": sit if isinstance(sit, list) else [sit], "slot": slot or ["anytime"],
         "tone": tone if isinstance(tone, list) else [tone], "region": [region]}
    if app: w["app"] = app
    r = {"v": v, "where": w}
    if lines is not None: r["lines"] = lines
    else: r.update({"loop": loop, "L": L, "forms": forms, "T": T})
    rules.append(r)

# ---------- legacy (v1): same order as the old gen_corpus.py ----------
for tone in ("plain", "humor"):
    rule(1, "timeOfDay", tone, slot=SLOTS, app=LEGACY_APPS, loop="LFT", L=["$openers.neutral", "$openers.slot"],
         forms=["{L}, {name}. {T}", "{L}, {name}! {T}"], T=["$app_tails." + tone, "$slot_bodies." + tone])
    rule(1, "timeOfDay", tone, slot=SLOTS, app=LEGACY_APPS, loop="LFT", L=["$openers.slot"],
         forms=["{L}! {T}, {name}"], T=["$app_tails." + tone, "$slot_bodies." + tone])
LF = ["{L}, {name}. {T}", "{L}, {name}! {T}"]
for sit, g in LEG["simple"].items():
    rule(1, sit, "plain", L=g["leads"], forms=LF, T=g["plain"]); rule(1, sit, "humor", L=g["leads"], forms=LF, T=g["humor"])
for g in LEG["fmt"]:
    rule(1, g["sit"], "plain", L=g["leads"], forms=LF, T=g["plain"]); rule(1, g["sit"], "humor", L=g["leads"], forms=LF, T=g["humor"])
for d, g in LEG["days"].items():
    Dn = d.capitalize()
    leads = ["Weekend", "Happy weekend", "Enjoy your weekend"] if d == "weekend" else [Dn, "Happy " + Dn, "It's " + Dn]
    rule(1, "day_" + d, "plain", L=leads, forms=LF, T=g["plain"]); rule(1, "day_" + d, "humor", L=leads, forms=LF, T=g["humor"])
for w, g in LEG["weather"].items():
    rule(1, "weather_" + w, "plain", L=g["leads"], forms=LF, T=g["plain"]); rule(1, "weather_" + w, "humor", L=g["leads"], forms=LF, T=g["humor"])
for h, g in LEG["holidays"].items():
    rule(1, "holiday_" + h, "plain", L=[g["lead"]], forms=LF, T=g["plain"])

# ---------- new apps: timeOfDay ----------
APP_TAILS = {"plain": dict(LEG["plain"]), "humor": dict(LEG["humor"])}
APP_TAILS["plain"].update({
 "health": ["Your check-in is ready", "A mindful pause awaits", "Your daily summary is ready", "Small habits add up", "Your routine is ready", "Take a moment for yourself"],
 "video": ["Your watchlist is ready", "New episodes are in", "Pick up where you paused", "Your queue is ready", "Something good is playing", "Settle in and press play"],
 "social": ["Your friends are around", "Catch up whenever you like", "New posts are in", "Share something good", "Say hello to your circle", "Drop in anytime, no pressure"],
 "meditation": ["Take a slow breath", "Your calm space is ready", "Settle in and breathe", "A quiet moment awaits", "Your session is ready", "Unwind at your own pace"],
 "notes": ["Your notes are ready", "Capture a thought", "Your ideas are saved", "A fresh page awaits", "Jot something down", "Your lists are in order"],
 "ride": ["Your rides are ready", "Where to?", "Your saved places are ready", "Plan your next ride", "Your trip options are ready", "Get where you're going"]})
APP_TAILS["humor"].update({
 "video": ["Snacks ready? Press play", "Just one more episode", "The remote is warming up", "Buffering excitement", "Your queue is judging you"],
 "social": ["The group chat misses you", "Scrolling is optional", "Thumbs warmed up", "Likes are loading", "Your feed has gossip"],
 "notes": ["Brain dump open for business", "Sticky notes are jealous", "Your ideas want a home", "Typing beats remembering", "Your notes are feeling neglected"]})
APP_TAILS["motivational"] = {
 "fitness": ["Every rep builds strength", "Small steps add up", "Show up for yourself"],
 "learning": ["Every lesson builds you", "Curiosity grows with you", "Keep learning, keep growing"],
 "productivity": ["One task at a time", "Small wins add up", "Steady progress counts"],
 "books": ["Every page builds a habit", "A few pages go a long way", "Reading grows you"]}
SB = {"plain": LEG["slot_bodies"]["plain"], "humor": LEG["slot_bodies"]["humor"],
 "calm": {"morning": ["Begin gently", "A calm start", "Ease into the day", "Take a breath first", "Welcome the day slowly"],
          "afternoon": ["A gentle pause", "Slow down for a moment", "Breathe and reset", "Stay present", "Unwind a little"],
          "evening": ["Let the day settle", "Time to slow down", "Breathe out the day", "A calm end to the day", "Ease into your rest"],
          "night": ["Rest well", "Let your mind settle", "A quiet moment", "Slow down and rest", "A peaceful end to the day"],
          "lateNight": ["Rest is important", "Quiet hours, soft glow", "Be gentle with yourself", "Sleep when you are ready", "Take it slowly"]},
 "formal": {"morning": ["I hope you slept well", "Wishing you a productive day", "Your day is ready", "Let us begin"],
            "afternoon": ["I hope your day is going well", "Your updates are ready", "Welcome back", "Here is your summary"],
            "evening": ["I hope your day went well", "Your summary is ready", "Welcome back", "Wishing you a pleasant rest of the day"],
            "night": ["Wishing you a calm end to the day", "Your summary is ready", "Welcome back", "I hope you had a good day"],
            "lateNight": ["It is getting late", "Please rest well", "Your summary is ready", "Wishing you a good rest"]},
 "motivational": {"morning": ["You've got this", "A fresh chance to grow", "Today is full of promise", "Start with one small step", "Make it a good one"],
            "afternoon": ["Keep your momentum", "You're doing well", "Steady steps win", "Stay with it", "Progress is progress"],
            "evening": ["Be proud of today", "You did what you could", "Reflect on your wins", "A good day's work", "Celebrate small wins"],
            "night": ["Rest and recharge", "Tomorrow is another chance", "You did well today", "Let today's effort rest", "Ready to grow again soon"],
            "lateNight": ["Rest builds strength", "Look after yourself", "Tomorrow awaits you", "Rest is part of progress", "Be kind to yourself"]},
 "short": {s: ["Ready?", "Let's go", "All set", "Welcome", "Hi there", "Let's start", "Go for it", "Nice to see you", "Take it easy", "Here we go", "Go time", "Enjoy", "Relax", "Be well", "Hello"] for s in SLOTS}}
OPEN = {"neutral": LEG["open_neutral"], "slot": LEG["open"],
 "formal": {"morning": ["Good morning", "Hello this morning", "Welcome this morning"], "afternoon": ["Good afternoon", "Hello this afternoon", "Welcome this afternoon"],
            "evening": ["Good evening", "Hello this evening", "Welcome this evening"], "night": ["Hello tonight", "Welcome tonight", "Late evening"],
            "lateNight": ["Late night", "Hello at this late hour", "Welcome at this late hour"]},
 "short": {"morning": ["Morning", "Good morning", "Rise and shine", "Hello"], "afternoon": ["Afternoon", "Good afternoon", "Hi", "Hello"],
           "evening": ["Evening", "Good evening", "Hi", "Hello"], "night": ["Hello tonight", "Quiet night", "Late evening", "Hi tonight", "Tonight", "Good night"],
           "lateNight": ["Night owl", "Late night", "Still up", "Still awake", "Hello", "Hi"]},
 "ta": {"morning": ["Kaalai vanakkam", "Vanakkam"], "afternoon": ["Vanakkam", "Nandri"], "evening": ["Maalai vanakkam", "Vanakkam"],
        "night": ["Vanakkam", "Nandri"], "lateNight": ["Vanakkam", "Nandri"]},
 "hi": {"morning": ["Suprabhat", "Namaste"], "afternoon": ["Namaste", "Dhanyavaad"], "evening": ["Shubh sandhya", "Namaste"],
        "night": ["Shubh ratri", "Namaste"], "lateNight": ["Shubh ratri", "Namaste"]}}
GENERAL_NEW = ["video", "social", "notes", "ride"]; CALM = ["health", "meditation"]
HUMOR_NEW = ["video", "social", "notes"]
rule(2, "timeOfDay", "plain", slot=SLOTS, app=GENERAL_NEW, loop="LFT", L=["$openers.neutral", "$openers.slot"], forms=LF, T=["$app_tails.plain", "$slot_bodies.plain"])
rule(2, "timeOfDay", "plain", slot=SLOTS, app=GENERAL_NEW, loop="LFT", L=["$openers.slot"], forms=["{L}! {T}, {name}"], T=["$app_tails.plain", "$slot_bodies.plain"])
rule(2, "timeOfDay", "humor", slot=SLOTS, app=HUMOR_NEW, loop="LFT", L=["$openers.neutral", "$openers.slot"], forms=LF, T=["$app_tails.humor", "$slot_bodies.humor"])
rule(2, "timeOfDay", "humor", slot=SLOTS, app=HUMOR_NEW, loop="LFT", L=["$openers.slot"], forms=["{L}! {T}, {name}"], T=["$app_tails.humor", "$slot_bodies.humor"])
rule(2, "timeOfDay", "plain", slot=SLOTS, app=CALM, loop="LFT", L=["$openers.neutral", "$openers.slot"], forms=["{L}, {name}. {T}"], T=["$app_tails.plain", "$slot_bodies.calm"])
rule(2, "timeOfDay", "plain", slot=SLOTS, app=CALM, loop="LFT", L=["$openers.slot"], forms=["{L}. {T}, {name}"], T=["$app_tails.plain", "$slot_bodies.calm"])
FORMAL_APPS = [a for a, c in TAGS["apps"].items() if "formal" in c["tones"]]
MOT_APPS = TAGS["tones"]["motivational"]["allowed_apps"]
rule(2, "timeOfDay", "formal", slot=SLOTS, app=FORMAL_APPS, loop="LFT", L=["$openers.formal"], forms=F_CALM, T=["$app_tails.plain", "$slot_bodies.formal"])
rule(2, "timeOfDay", "motivational", slot=SLOTS, app=MOT_APPS, loop="LFT", L=["$openers.neutral", "$openers.slot"], forms=LF, T=["$app_tails.motivational", "$slot_bodies.motivational"])
rule(2, "timeOfDay", "short", slot=SLOTS, loop="LFT", L=["$openers.short"], forms=["{L}, {name}", "{L}! {T}", "{L}, {name}. {T}", "{L}. {T}"], T=["$slot_bodies.short"])
for reg in ("ta", "hi"):
    rule(2, "timeOfDay", "plain", region=reg, slot=SLOTS, loop="LFT", L=["$openers." + reg], forms=LF, T=["$app_tails.plain", "$slot_bodies.plain"])

# ---------- new situations / extensions (v2) ----------
def sit2(sit, tone, L, T, forms=None, region="gen", app=None):
    rule(2, sit, tone, region=region, app=app, L=L, forms=forms or (LF if tone in ("plain", "humor", "motivational") else F_CALM), T=T)

sit2("goalProgress", "plain", ["Nice progress", "You're moving along", "Good going", "Steady progress", "Progress update"],
     ["You're {percent} of the way there", "{percent} done so far", "That's {percent} complete", "{percent} and counting", "{percent} done in {minutes} minutes", "{minutes} minutes in and {percent} done"])
sit2("goalProgress", "humor", ["Look at you go", "Overachiever alert", "Halfway-ish heroics", "Plot twist: progress", "Gold star incoming"],
     ["{percent} done and still smiling", "{percent} complete, no big deal", "{percent} down, snacks later", "{percent}, not bad at all", "{percent} done, your future self cheers"])
sit2("goalProgress", "formal", ["Progress update", "Your progress", "Goal update", "Status update", "Current progress"],
     ["You have completed {percent} of your goal", "{percent} of your goal is complete", "You are {percent} of the way there", "Your goal is {percent} complete", "{percent} complete so far"])
sit2("goalProgress", "motivational", ["Great momentum", "Keep building", "Strong work", "Steady steps", "You're getting there"],
     ["{percent} done, one step at a time", "{percent} complete and growing", "Every step counts, {percent} so far", "{percent} done, you've got this", "{percent} in, progress is progress"])
sit2("streakAtRisk", "plain", ["A quick hello", "Quick check-in", "Still here for you", "Gentle reminder", "Whenever you're ready"],
     ["Your {days} day streak is waiting", "Your streak of {days} days is still going", "{days} days so far, nice and steady", "A short visit keeps your {days} days going", "A quick visit keeps {days} days alive", "{days} days and one tiny step away"])
sit2("streakAtRisk", "humor", ["Psst", "Tiny nudge", "Friendly wave", "Knock knock", "Hey, it's us"],
     ["Your {days} days are saying hi", "{days} days of fame are waiting", "Your {days} day streak sends a hug", "{days} days, one tap to continue", "Your streak is getting comfy at {days} days"])
sit2("rewardReady", "plain", ["A reward is ready", "Something for you", "Your reward is here", "Good news", "Treat unlocked"],
     ["Come and collect it", "It's waiting in your account", "Claim it whenever you like", "Take a look when you can", "Your reward is ready to open", "Next up: {nextItem}"])
sit2("rewardReady", "humor", ["Ding ding", "Ooh, shiny", "Loot alert", "Surprise inside", "Bonus round"],
     ["Claim your shiny thing", "It won't bite, promise", "Open it, it's fun", "Your loot is gleaming", "Go grab it, champion"])
sit2("appUpdated", "plain", ["Update complete", "All set", "Fresh and ready", "Good news", "Nice and new"],
     ["{appName} has been updated", "You're on the latest {appName}", "{appName} is fresh and ready", "{appName} just got better", "Enjoy the latest {appName}"])
sit2("appUpdated", "humor", ["Shiny and new", "Ta-da", "New and improved", "Update done", "Fresh coat of paint"],
     ["{appName} got a glow-up", "{appName} just hit the gym", "{appName} is feeling brand new", "{appName} says thanks for waiting", "{appName} did its homework"])
sit2("appUpdated", "formal", ["Update complete", "Update installed", "Your app is current", "Welcome", "Thank you for updating"],
     ["{appName} has been updated", "You are using the latest {appName}", "{appName} is up to date", "The latest {appName} is ready", "{appName} is ready for use"])
sit2("offline", "plain", ["You're offline", "No connection", "Offline mode", "Connection lost", "Working offline"],
     ["Your saved items are still here", "We'll sync when you're back online", "Everything saved is available", "Pick up where you left off", "Your changes will sync later"])
sit2("sessionEnd", "plain", ["See you soon", "Thanks for stopping by", "Until next time", "Take care", "Come back soon", "Goodbye for now"],
     ["Your progress is saved", "Everything is saved", "Have a good one", "We'll keep your place", "Catch you later", "Rest well"])
sit2("sessionEnd", "humor", ["Off you go", "Bye for now", "Mic drop", "Catch you later", "Nap time for the app"],
     ["The app will miss you a little", "We'll keep the lights on", "Don't be a stranger", "Your seat stays warm", "We'll be right here"])
sit2("sessionEnd", "formal", ["Thank you for visiting", "Goodbye for now", "See you next time", "Thank you", "Until next time"],
     ["Your progress has been saved", "Take care", "We look forward to your return", "Have a pleasant day", "Your session has ended"])
SHORT_F = ["{L}, {name}", "{L}! {T}", "{L}, {name}. {T}", "{L}. {T}"]
sit2("sessionEnd", "short", ["Bye", "See you", "Take care", "Thanks", "Cheers", "Goodbye", "Later", "So long"], ["Rest up", "Stay well", "Be back soon", "All saved", "Come back", "Safe travels"], SHORT_F)
sit2("returning", "short", ["Welcome back", "Hi again", "Back again", "Hello again", "Good to see you", "Nice to see you"], ["Ready?", "All set", "Let's go", "Shall we?", "Welcome", "Pick up?"], SHORT_F)
sit2("goalReached", "short", ["Goal reached", "You did it", "Target hit", "Goal done", "Nice one", "Well done"], ["Proud", "Great job", "Brilliant", "Well earned", "Cheers", "Bravo"], SHORT_F)
sit2("returning", "formal", ["Welcome back", "Good to see you again", "Welcome", "Hello again", "Good to have you back"],
     ["Your space is ready", "We have saved your place", "Your items are waiting", "Everything is ready for you", "Please continue where you left off"])
sit2("goalReached", "formal", ["Goal reached", "Congratulations", "Goal complete", "Well done", "Target achieved"],
     ["Your goal is complete", "Your effort has paid off", "That is a fine result", "Thank you for your effort", "A job well done"])
sit2("goalReached", "motivational", ["Goal reached", "You did it", "Target hit", "Goal complete", "Well earned"],
     ["Keep building on it", "Small steps made this happen", "Every step counted", "Your effort paid off", "Proud of your progress"])
sit2("streak", "motivational", ["Strong streak", "Steady wins", "Keep rolling", "Showing up works", "Consistency pays"],
     ["{days} days of showing up", "{days} days built one by one", "{days} days of steady effort", "That's {days} days of growth", "{days} days, step by step"])
sit2("streak", "formal", ["Streak update", "Well done", "Your streak continues", "Good progress", "Steady work"],
     ["You have kept it up for {days} days", "{days} days in a row", "Your streak stands at {days} days", "{days} consecutive days", "That is {days} days of steady effort"])
sit2("birthday", "formal", ["Happy birthday", "Warm birthday wishes", "Best wishes on your birthday", "Wishing you a happy birthday", "Many happy returns"],
     ["We hope you have a wonderful day", "Thank you for being with us", "May the year ahead be bright", "We wish you the very best", "Enjoy your special day"])
# days
for d, ex in {"tuesday": (["Good Tuesday", "Hello on Tuesday", "Tuesday check-in"], ["A steady day ahead", "Keep your rhythm", "One step at a time"],
                          ["Tuesday again", "Hello, Tuesday", "Tuesday has arrived"], ["Tuesday: a solid effort", "Tuesday is trying its best", "One day closer to the weekend", "Tuesday is doing its thing"]),
              "wednesday": (["Good Wednesday", "Hello on Wednesday", "Wednesday check-in"], ["Midweek momentum", "Pace yourself nicely", "Halfway, nicely done"],
                            ["Wednesday again", "Hello, Wednesday", "Wednesday has arrived"], ["Midweek mood: loading", "Hump day, but make it cute", "Half the week is behind us"]),
              "thursday": (["Good Thursday", "Hello on Thursday", "Thursday check-in"], ["Nearly at the finish", "One more push", "Stay steady"],
                           ["Thursday again", "Hello, Thursday", "Thursday has arrived"], ["Thursday: the weekend's opening act", "The weekend is warming up", "Almost-weekend energy", "Thursday brings good vibes"])}.items():
    g = LEG["days"][d]; Dn = d.capitalize(); base = [Dn, "Happy " + Dn, "It's " + Dn]
    sit2("day_" + d, "plain", base + ex[0], g["plain"] + ex[1]); sit2("day_" + d, "humor", base + ex[2], g["humor"] + ex[3])
sit2("day_monthStart", "plain", ["New month", "A fresh month", "Month begins", "First of the month", "Welcome to a new month"],
     ["A clean slate awaits", "Set a goal for the month", "Make it a good one", "Plan your month", "New month, new chances"])
sit2("day_monthStart", "humor", ["New month, who dis", "Calendar flipped", "Month reset", "Fresh page", "Page turned"],
     ["Same you, new calendar", "The calendar did a flip", "Fresh month, fresh snacks", "Reset, reload, relax", "Resolutions are optional"])
sit2("day_monthEnd", "plain", ["Month end", "Last day of the month", "Month's almost done", "Final stretch", "Wrapping up the month"],
     ["Time to review", "Take a moment to reflect", "Finish what matters", "Look back on your month", "Tie up loose ends"])
sit2("day_monthEnd", "humor", ["Month's final boss", "Calendar's last page", "Almost next month", "Month-end mode", "Last lap"],
     ["The calendar is almost flipping", "Wrap it up, champ", "One more day to shine", "Time flies, doesn't it", "The finish line is in sight"])
sit2("day_payday", "plain", ["Payday", "Payday is here", "It's payday", "Happy payday", "Payday today"],
     ["Review your budget", "Plan your spending", "Set aside some savings", "Check your goals", "Spend with care"])
sit2("day_payday", "humor", ["Wallet stretch time", "Payday energy", "Cha-ching", "Wallet's awake", "Payday glow"],
     ["Window shopping is free", "Your cart is ready", "Spend wisely, shopper", "Sales are calling", "Treat yourself, a little"])
# weather
TEMP_T = ["It's {temp} outside", "{temp} right now", "Currently {temp}"]
for w, (cl, ct) in {"rain": (["Rain in {city}"], []), "hot": (["Hot in {city}"], []), "cold": (["Chilly in {city}"], []),
                    "clear": (["Clear skies in {city}"], []), "cloudy": (["Cloudy in {city}"], []), "humid": (["Humid in {city}"], [])}.items():
    g = LEG["weather"][w]
    sit2("weather_" + w, "plain", g["leads"] + cl, g["plain"] + TEMP_T)
sit2("weather_windy", "plain", ["Windy out there", "Breezy outside", "Gusty today", "Strong winds outside", "Wind is picking up", "Windy in {city}"],
     ["Hold on to your hat", "Take care outside", "Keep things tied down", "A good day to stay in", "Enjoy the fresh air", "{temp} and breezy"])
sit2("weather_windy", "humor", ["Wind alert", "Hair says hello", "Breezy business", "Wind is showing off", "Hold your hats"],
     ["Hair day: cancelled", "Your umbrella has plans of its own", "Even the trees are dancing", "Kites are thrilled", "Hats beware"])
sit2("weather_drizzle", "plain", ["Light drizzle outside", "A little drizzle", "Drizzly out there", "Soft rain outside", "Light rain today", "Drizzle in {city}"],
     ["A light jacket helps", "Take care out there", "Cosy up inside", "Carry a small umbrella", "A calm day for focus", "{temp} and damp"])
sit2("weather_drizzle", "humor", ["Drizzle drama", "Tiny raindrops", "Sprinkle alert", "Mist-ery weather", "Drip drop"],
     ["Rain, but make it gentle", "Not quite rain, not quite dry", "The clouds are just sprinkling", "Puddles are barely trying", "Umbrella optional, vibes mandatory"])
sit2("weather_pleasant", "plain", ["Lovely weather", "Pleasant out there", "A nice day outside", "Mild weather today", "Comfortable weather", "Pleasant in {city}"],
     ["Enjoy the day", "A good time for a walk", "Step outside if you can", "Fresh air awaits", "Make the most of it", "{temp} and pleasant"])
sit2("weather_pleasant", "humor", ["Weather is behaving", "Perfect weather alert", "The sky is showing off", "Nature did good", "Sunshine mode: on"],
     ["Windows down, worries out", "The forecast approves", "Your jacket can rest", "Outside looks inviting", "Go touch some grass"])
SEV = {"weather_heatwave": (["Very hot out there", "Extreme heat outside", "Heat is intense", "It's very hot today", "Hot weather outside", "{temp} and very hot", "Very hot in {city}"],
                            ["Stay hydrated", "Take care", "Take care out there", "Stay hydrated and take care", "Please take care"]),
       "weather_smoggy": (["Hazy air outside", "Smog in the air", "Air quality is low", "Smoggy out there", "Poor air today", "Air feels heavy", "Smoggy in {city}"],
                          ["Take care", "Take care out there", "Please take care", "Stay hydrated", "Stay hydrated and take care"]),
       "weather_storm": (["Storm outside", "Stormy out there", "Wild weather", "Stormy skies today", "Rough weather outside", "Heavy weather today", "Stormy in {city}"],
                         ["Stay safe", "Take care", "Take care out there", "Please stay safe", "Stay safe and take care"])}
for s, (l, t) in SEV.items():
    sit2(s, "plain", l, t, F_CALM)
# holidays
H_TAILS = ["Wishing you joy and peace", "Warm wishes to you", "Enjoy the celebrations", "Hope it's a lovely one", "May your day be bright"]
for key, names in {"karthigaiDeepam": "Karthigai Deepam", "bakrid": "Bakrid", "lohri": "Lohri", "bihu": "Bihu", "guruNanakJayanti": "Guru Nanak Jayanti"}.items():
    leads = ["Happy " + names, names + " wishes", "Warm " + names + " wishes", "Wishing you a joyful " + names, names + " greetings"]
    if key == "bakrid": leads[0] = "Bakrid Mubarak"
    sit2("holiday_" + key, "plain", leads, H_TAILS)
# ta / hi regions
GT = ["Ready when you are", "Good to see you", "Your space is ready", "Let's get going", "Glad you're here", "Pick up where you left off", "Welcome", "Take it easy"]
for reg, ld in {"ta": {"returning": ["Vanakkam", "Nandri", "Meendum vanakkam", "Varuga"], "goalReached": ["Vaazhthukkal", "Vaazhthukkal nanba", "Vanakkam", "Nandri"],
                       "birthday": ["Pirandha naal vaazhthukkal", "Iniya pirandha naal vaazhthukkal", "Vaazhthukkal"], "sessionEnd": ["Meendum santhippom", "Nandri", "Vanakkam", "Nandri, meendum varuga"]},
                "hi": {"returning": ["Namaste", "Swagat hai", "Dhanyavaad", "Phir se namaste"], "goalReached": ["Badhai ho", "Bahut badhai", "Shabash", "Namaste"],
                       "birthday": ["Janamdin mubarak", "Janamdin ki hardik badhai", "Janamdin ki shubhkamnayein", "Namaste"], "sessionEnd": ["Phir milenge", "Dhanyavaad", "Namaste", "Shukriya"]}}.items():
    tails = {"returning": LEG["simple"]["returning"]["plain"] + ["Welcome back", "Good to see you", "Glad you're here"],
             "goalReached": ["Goal reached", "You did it", "Great work", "Proud of you", "Well earned", "Target hit"],
             "birthday": LEG["simple"]["birthday"]["plain"] + ["Many happy returns", "Hope it's a great one", "Enjoy your day"],
             "sessionEnd": ["Your progress is saved", "Take care", "Everything is saved", "Come back soon", "Have a good one", "Catch you later"]}
    for sit, leads in ld.items():
        sit2(sit, "plain", leads, tails[sit], region=reg)

# ---------- `in` region: literal lines from data/original that pass the content rules ----------
def in_rules():
    import validate3
    seen = collections.defaultdict(list)
    for fn in ("train.txt", "val.txt"):
        for line in open(os.path.join(ROOT, "data", "original", fn), encoding="utf-8"):
            p = line.rstrip("\n").split(" ", 5)
            if len(p) < 6 or p[4] != "<in>": continue
            slot, app, sit, tone, _ = [x.strip("<>") for x in p[:5]]
            ok, why = validate3.validate(p[5], sit, app, slot, tone, "in", "content")
            if ok and p[5] not in seen[(slot, app, sit, tone)]: seen[(slot, app, sit, tone)].append(p[5])
    grouped = collections.OrderedDict()
    for (slot, app, sit, tone), lines in seen.items():
        grouped.setdefault((slot, sit, tone, tuple(lines)), []).append(app)
    for (slot, sit, tone, lines), apps in grouped.items():
        rule(2, sit, tone, region="in", slot=[slot], app=apps, lines=list(lines))

def build():
    global rules
    rules_before = list(rules)
    out = {"version": 2, "openers": OPEN, "slot_bodies": SB, "app_tails": APP_TAILS, "rules": None}
    # in-region rules need validate3, which needs a grammar-less content mode only
    in_rules()
    out["rules"] = rules
    return json.dumps(out, indent=0, ensure_ascii=False) + "\n"

if __name__ == "__main__":
    text = build()
    path = os.path.join(ROOT, "grammar", "grammar.json")
    if "--check" in sys.argv:
        sys.exit(0 if open(path, encoding="utf-8").read() == text else 1)
    open(path, "w", encoding="utf-8").write(text)
    print("rules:", len(rules), "bytes:", len(text))
