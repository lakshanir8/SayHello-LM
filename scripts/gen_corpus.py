import random, hashlib, itertools, json, sys
from validate2 import validate
APPS = "generic productivity music fitness books games finance food shopping travel news learning".split()
PLAIN = {
"generic": ["Ready when you are","Good to see you","Your space is ready","Let's get going","Glad you're here","Pick up where you left off"],
"productivity": ["Your tasks are lined up","Let's tackle the list","One task at a time","Your focus list is ready","Small steps add up","Time to check things off"],
"music": ["Your playlist is ready","Find your sound","Hit play when you're ready","Your tunes are waiting","Fresh tracks are in","Press play and settle in"],
"fitness": ["Your workout is ready","Time to move","Every rep counts","Let's keep the streak going","Stretch it out","Your goals are waiting"],
"books": ["Your next chapter awaits","Time for a good read","Your bookmark is waiting","Pick up your book","A page or two?","Your reading list is ready"],
"games": ["Your game is waiting","Ready for a round?","New challenges are in","Controller ready","Let's play","Your high score awaits"],
"finance": ["Your budget is ready","Your spending summary is in","Check in on your goals","Your accounts are up to date","Small savings add up","Let's review your numbers"],
"food": ["Something tasty is waiting","Fresh recipes are in","What shall we cook?","Hungry for ideas?","Your menu is ready","Let's find a good meal"],
"shopping": ["New deals are in","Your cart is waiting","Fresh picks for you","Find something you love","Your wishlist is ready","Great finds are waiting"],
"travel": ["Your next trip awaits","Where to next?","Plan your next escape","Adventure is calling","Your itinerary is ready","New places to explore"],
"news": ["Your briefing is ready","Top stories are in","Catch up on the headlines","Here's what's happening","Your news is fresh","Stay in the loop"],
"learning": ["Your lesson is ready","Time to learn something new","Keep your streak going","Let's build your skills","Curiosity pays off","Your next lesson awaits"],
}
HUMOR = {
"generic": ["Look who showed up","The app missed you","Plot twist: you're here","Ta-da, it's you"],
"productivity": ["Tasks are plotting without you","The to-do list is staring","Procrastination is on break","Let's pretend we're organised"],
"music": ["Your playlist is judging you","Headphones on, world off","The speakers are warming up","Bass is loading"],
"fitness": ["The couch can wait","Sweat now, snacks later","Your sneakers miss you","Gains are loading"],
"books": ["Plot twists await","Just one more chapter, promise","Your bookmark is lonely","Spoilers are not allowed"],
"games": ["Boss fights wait for no one","Snacks, check. Controller, check","Level up time","Respawn complete"],
"food": ["Calories do not count here","Snack radar is on","Your stomach called","Recipe roulette is open"],
"shopping": ["Your cart misses you","Window shopping is free","Wallet, brace yourself","Sales are calling"],
"travel": ["Pack light, dream big","Passport not required yet","Your suitcase is restless","Wanderlust is loading"],
"news": ["Headlines, minus the drama","Fresh news, no spoilers","Plot twists are in","Read all about it"],
"learning": ["Brain gym is open","Smarter in five minutes","Your brain called","Knowledge loading"],
}
SLOTS = ["morning","afternoon","evening","night","lateNight"]
OPEN_N = ["Hey there","Hello","Hi","Welcome"]
OPEN = {
"morning": ["Good morning","Morning","Rise and shine","Fresh morning","Hello this morning"],
"afternoon": ["Good afternoon","Afternoon","Hi this afternoon","Fresh afternoon"],
"evening": ["Good evening","Evening","Welcome back this evening","Hello this evening"],
"night": ["Late evening","Quiet night","Hi tonight","Hello tonight"],
"lateNight": ["Night owl","Late night","Burning the midnight oil","Still up","Midnight hours"],
}
SB = {"plain": {
"morning": ["Let's plan your day","Fresh start ahead","A new day, a clear list","Make today count","Start small, finish strong"],
"afternoon": ["Keep the momentum going","Halfway there","Time for a quick break","Let's keep moving","Stay on track"],
"evening": ["Time to wind down","Let's wrap up the day","Relax and enjoy","How did the day go?","Nearly done for the day"],
"night": ["Time to unwind","Let's end the day calmly","Take it easy","Nearly time to rest","One more, then rest"],
"lateNight": ["Don't stay up too late","Rest is important too","Quiet hours, soft glow","Pace yourself","Still going strong"]},
"humor": {
"morning": ["Coffee first, then greatness","Alarm survived","Brain still booting","Breakfast counts as progress"],
"afternoon": ["Post-lunch slump incoming","Snack o'clock approaches","Inbox won't clear itself","Second coffee o'clock"],
"evening": ["Couch mode: unlocked","Dinner or snacks first?","Day survived, nice work","Pyjamas are calling"],
"night": ["Sleep is calling","Pillow is getting jealous","Blanket mode: loading","The couch says hello"],
"lateNight": ["Sleep is overrated, apparently","Midnight snack energy","The moon says go to bed","Your pillow is waiting"]}}
SEPS = [". ", "! ", ": "]
def tod():
    for slot in SLOTS:
        for app in APPS:
            for tone in ["plain","humor"]:
                if tone=="humor" and app=="finance": continue
                bodies = (PLAIN if tone=="plain" else HUMOR)[app] + SB[tone][slot]
                for o in OPEN_N+OPEN[slot]:
                    for sep in [". ","! "]:
                        for b in bodies:
                            yield slot, app, "timeOfDay", tone, f"{o}, {{name}}{sep}{b}"
                # name-last variant
                for o in OPEN[slot]:
                    for b in bodies:
                        yield slot, app, "timeOfDay", tone, f"{o}! {b}, {{name}}"
# ---- other situations: (leads, tails) plain/humor
S = {}
S["returning"] = (["Welcome back","Good to see you again","Hey, you're back","Nice to see you again"],
  ["Ready to continue?","Let's pick up where you left off","Your space is ready","We saved your spot","Glad you're back"],
  ["We kept your seat warm","Did you miss us?","The app did not blink","We only cried a little"])
S["streak"] = (["Nice streak","Keep it up","Streak alive","On a roll"],
  ["{days} days in a row","{days} days and counting","That's {days} days strong","{days} days of showing up"],
  ["{days} days and no excuses","{days} days. Show-off","{days} days. Who are you?"])
S["streakBroken"] = (["No worries","It happens","Fresh start","Let's go again"],
  ["Begin again today","Every streak starts at one","A new start awaits","Let's build it back"],
  ["The streak took a nap","Streaks reboot, so do we","Oops. Round two?"])
S["birthday"] = (["Happy birthday","Many happy returns","Wishing you a great birthday"],
  ["Have a wonderful day","Hope it's a great one","Treat yourself","Enjoy your special day"],
  ["Cake first, tasks later","Another lap around the sun","Age is just a number"])
S["goalReached"] = (["Goal reached","You did it","Target hit","Goal complete"],
  ["Great work","Proud of you","Well earned","Time to celebrate"],
  ["Take a bow","Victory dance approved","Show-off. We love it"])
for sit, (ld, tl, hm) in list(S.items()):
    pass
EXTRA = {}
def simple(sit, app_free=True):
    ld, tl, hm = S[sit]
    for tone, tails in (("plain", tl), ("humor", hm)):
        for l in ld:
            for t in tails:
                for sep in [". ","! "]:
                    yield "anytime", None, sit, tone, f"{l}, {{name}}{sep}{t}"
def fmt(sit, forms_plain, forms_humor, leads):
    for tone, forms in (("plain", forms_plain), ("humor", forms_humor)):
        for l in leads:
            for f in forms:
                for sep in [". ","! "]:
                    yield "anytime", None, sit, tone, f"{l}, {{name}}{sep}{f}"
def others():
    for s in ["returning","streak","streakBroken","birthday","goalReached"]:
        yield from simple(s)
    yield from fmt("completed", ['"{justCompleted}" is complete','You finished "{justCompleted}"','"{justCompleted}" is done','"{justCompleted}" checked off'],
        ['"{justCompleted}" never stood a chance','"{justCompleted}" is history'], ["Well done","Nice work","Great job","Finished"])
    yield from fmt("milestone", ["You reached {milestone}","{milestone} unlocked","That's {milestone}, well earned","{milestone} is yours"],
        ["{milestone}. Tell your friends","{milestone}, no big deal. Okay, big deal"], ["Milestone","You did it","Look at you","Big moment"])
    yield from fmt("resume", ['Continue "{resumeTitle}"? You are {percent} through','Back to "{resumeTitle}", {percent} done','Pick up "{resumeTitle}", {percent} complete'],
        ['"{resumeTitle}" is waiting, {percent} done','"{resumeTitle}" misses you, {percent} in'], ["Welcome back","Hey","Ready"])
    yield from fmt("count", ["{count} new updates are waiting","You have {count} new items","{count} things are new","{count} updates since last time"],
        ["{count} new things walked in","{count} updates, zero drama"], ["Hello","Hey","Update"])
    yield from fmt("briefing", ["Your briefing has {count} items","{count} stories are ready","{count} headlines to catch up on"],
        ["{count} stories, no drama","{count} headlines, one coffee-free read"], ["Hello","Hey","Briefing ready"])
    yield from fmt("firstVisit", ["Welcome to {appName}","Glad you found {appName}","Let's explore {appName} together","{appName} is ready for you"],
        ["{appName} was getting lonely","{appName} has been waiting for you"], ["Hello","Hi","Welcome","Hey there"])
    days = {"monday":["A fresh start","Let's make it count","Ease into the week"],"tuesday":["Keep it rolling","Make it count","Steady progress"],
      "wednesday":["Halfway through the week","Keep it going","Stay on track"],"thursday":["Nearly there","Keep going","Almost the weekend"],
      "friday":["Finish strong","Almost the weekend","Wrap it up nicely"],"weekend":["Enjoy it","Time to relax","Make it a good one"],
      "saturday":["Enjoy it","Time to relax","Make it a good one"],"sunday":["Take it easy","Time to relax","Enjoy the pause"]}
    dh = {"monday":["Coffee is not optional","Mondays, am I right?"],"friday":["Weekend is knocking","Freedom is near"],"weekend":["Pants are optional","Couch mode on"],
          "tuesday":["Still Tuesday, still you"],"wednesday":["Hump day energy"],"thursday":["Friday's cousin is here"],"saturday":["Lazy mode on"],"sunday":["Sunday scaries not allowed"]}
    for d, tl in days.items():
        Dn = d.capitalize()
        for tone, tails in (("plain", tl), ("humor", dh[d])):
            for l in [Dn, f"Happy {Dn}", f"It's {Dn}"] if d!="weekend" else ["Weekend","Happy weekend","Enjoy your weekend"]:
                for t in tails:
                    for sep in [". ","! "]:
                        yield "anytime", None, "day_"+d, tone, f"{l}, {{name}}{sep}{t}"
    wx = {"rain":(["Rainy out there","Rain outside","Wet weather"],["Stay dry","Cosy up inside","Take an umbrella"],["Rain again? Snacks approved","Puddles await"]),
      "hot":(["Hot out there","It's a scorcher","Heat is on"],["Stay hydrated","Keep cool","Find some shade"],["Melting, but make it fashion","Ice cream is a survival tool"]),
      "cold":(["Chilly out there","Cold outside","It's freezing"],["Wrap up warm","Stay cosy","Warm drinks recommended"],["Blanket burrito time","Brrr, we meant it"]),
      "fog":(["Foggy out there","Misty outside","Low visibility"],["Take care","Drive safe","Go slow"],["Fog mode: squint harder"]),
      "cloudy":(["Cloudy skies","Grey skies outside","Overcast out there"],["A calm backdrop","Cosy light","Good for focus"],["The sun is on a break"]),
      "clear":(["Clear skies","Sunny out there","Lovely weather"],["Enjoy the light","Step outside for a bit","Great for a walk"],["Sun's out, snacks out"]),
      "snow":(["Snow outside","Snowy out there","It's snowing"],["Stay warm","Wrap up warm","Take care outside"],["Snow day energy"]),
      "humid":(["Sticky weather","Humid out there","Muggy outside"],["Stay hydrated","Keep cool","Take it slow"],["Your hair says hello"]),
      "storm":(["Storm outside","Stormy out there","Wild weather"],["Stay safe","Stay indoors","Take care"],["Thunder is just loud clouds"])}
    for w,(ld,tl,hm) in wx.items():
        for tone, tails in (("plain", tl), ("humor", hm)):
            for l in ld:
                for t in tails:
                    for sep in [". ","! "]:
                        yield "anytime", None, "weather_"+w, tone, f"{l}, {{name}}{sep}{t}"
    hol = {"newYear":("Happy New Year",["Wishing you a bright year ahead","Here's to a great year","May it be a good one","Wishing you joy"]),
           "eid":("Eid Mubarak",["Wishing you joy and peace","Enjoy the celebrations","Wishing you a blessed day","Warm wishes to you"]),
           "christmas":("Merry Christmas",["Wishing you warmth and joy","Enjoy the celebrations","Hope it's a lovely one","Warm wishes to you"])}
    for h,(l,tl) in hol.items():
        for t in tl:
            for sep in [". ","! "]:
                yield "anytime", None, "holiday_"+h, "plain", f"{l}, {{name}}{sep}{t}"
def all_rows():
    seen=set()
    for r in itertools.chain(tod(), others()):
        slot, app, sit, tone, text = r
        apps = [app] if app else APPS
        for a in apps:
            if tone=="humor" and a=="finance": continue
            ok, why = validate(text, sit, a, slot)
            if not ok:
                print("DROP", why, slot, sit, text, file=sys.stderr); continue
            key=(slot,a,sit,tone,text)
            if key in seen: continue
            seen.add(key); yield key
def split(text, sit):
    return int(hashlib.md5((sit+text).encode()).hexdigest(),16) % 100
if __name__=="__main__":
    HOLD=int(sys.argv[1]) if len(sys.argv)>1 else 35
    tr=[];va=[];te=[]
    for slot,a,sit,tone,text in all_rows():
        line=f"<{slot}> <{a}> <{sit}> <{tone}> <gen> {text}"
        h=split(text,sit)
        (tr if h>=HOLD else (va if h<HOLD//4 else te)).append(line)
    import random; random.seed(1); random.shuffle(tr)
    open("train.txt","w").write("\n".join(tr)+"\n"); open("val.txt","w").write("\n".join(va)+"\n"); open("test_unseen.txt","w").write("\n".join(te)+"\n")
    print(len(tr),len(va),len(te))
