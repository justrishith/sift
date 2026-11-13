"""Generate AI-training images via Pollinations (free, no auth). Portrait-heavy mix."""
import os, sys, urllib.parse, urllib.request, concurrent.futures, random, time

OUT = r"C:\Users\krish\projects\sift\ml\data\raw\ai"
os.makedirs(OUT, exist_ok=True)

PEOPLE = [
    "studio portrait of a smiling woman", "headshot of a young man, soft light",
    "grandmother portrait warm lighting", "closeup face of a woman, golden hour",
    "businessman portrait, office background", "teenager taking a selfie",
    "portrait of a chef in kitchen", "elderly man face, wrinkled skin, studio",
    "family photo at the beach", "couple laughing together outdoors",
    "woman with curly hair, natural light portrait", "bearded man in a flannel shirt",
    "child blowing birthday candles", "nurse in scrubs smiling, hospital",
    "woman applying makeup, vanity mirror", "man with glasses reading a book",
    "bride and groom portrait", "baby crawling on carpet",
    "athlete holding a trophy", "barista making coffee, portrait",
]
SCENES = [
    "sunset over a mountain lake", "cozy living room interior with plants",
    "plate of pasta on a wooden table", "golden retriever puppy in grass",
    "city street in the rain at night", "bowl of fresh fruit on marble",
    "hiking trail through a pine forest", "vintage car on a desert road",
    "kitchen counter with fresh bread", "cat sleeping on a windowsill",
    "hotel pool at a resort", "flower field in spring",
    "snowy cabin in the woods", "open-air market with fruit stalls",
    "rowing boat on a calm lake", "modern office desk with monitor",
]
PROMPTS = (PEOPLE * 3 + SCENES)  # ~75% people/faces — the failure domain

def gen(i):
    prompt = PROMPTS[i % len(PROMPTS)]
    seed = 10000 + i
    w = random.choice([512, 512, 448, 576])
    h = random.choice([512, 512, 640, 384])
    url = (f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"
           f"?width={w}&height={h}&seed={seed}&nologo=true")
    dst = os.path.join(OUT, f"ai_{i:05d}.jpg")
    if os.path.exists(dst) and os.path.getsize(dst) > 4000:
        return i
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) > 4000:
                open(dst, "wb").write(data)
                return i
        except Exception:
            time.sleep(2 + attempt * 3)
    return -i

total = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
random.seed(42)
t0 = time.time()
ok, fail = 0, 0
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    for r in ex.map(gen, range(total)):
        if r >= 0: ok += 1
        else: fail += 1
        if (ok + fail) % 250 == 0:
            print(f"{ok+fail}/{total} ok={ok} fail={fail} {time.time()-t0:.0f}s", flush=True)
print(f"DONE ok={ok} fail={fail} in {time.time()-t0:.0f}s", flush=True)
