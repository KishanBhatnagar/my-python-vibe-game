import random
import math
import time
import pygame

# Pygame Zero config
TITLE = "Vibe Typing Racer"
WIDTH = 1000
HEIGHT = 600

# ------------------------------
# Game configuration
# ------------------------------
NUM_RUNNERS = 3  # including player
TRACK_TOP = 240
TRACK_SPACING = 120
FINISH_X = WIDTH - 80

# Player speed parameters (tuned for ~30–35s race duration without power-ups)
BASE_PLAYER_SPEED = 26.0   # pixels/sec base
BOOST_PER_WORD = 40.0      # temporary added speed after correct word
BOOST_DECAY_PER_SEC = 80.0
MISS_PENALTY = 25.0        # temporary slow on miss

# Power-up settings
TURBO_SHOES_STREAK = 3     # correct words needed for Turbo Shoes
PERFECT_PASS_STREAK = 5    # correct words needed for Perfect Pass
TURBO_SHOES_DURATION = 4.0  # seconds
PERFECT_PASS_DURATION = 6.0  # seconds
TURBO_SHOES_MULTIPLIER = 1.8  # speed multiplier during active power-up
PERFECT_PASS_MULTIPLIER = 2.5  # speed multiplier during active power-up

# AI speed parameters (more powerful opponents)
AI_BASE_SPEED_MIN = 42.0
AI_BASE_SPEED_MAX = 60.0
AI_VARIANCE_FREQ = 0.45    # Hz of speed wobble
AI_VARIANCE_AMPL = 16.0

# Visuals
PLAYER_COLOR = (255, 255, 255)
TRACK_COLORS = [(255, 94, 125), (0, 225, 255), (180, 255, 120)]
FINISH_COLOR = (255, 255, 0)
TEXT_COLOR = (240, 240, 240)
SUBTEXT_COLOR = (200, 200, 200)

# Themes (scenes) configuration
THEMES = [
    {
        "name": "City Night",
        "bg1": (30, 40, 80),
        "bg2": (20, 30, 60),
        "scenery": "city",
    },
    {
        "name": "Desert Sunset",
        "bg1": (200, 120, 60),
        "bg2": (120, 60, 30),
        "scenery": "desert",
    },
    {
        "name": "Forest Dawn",
        "bg1": (40, 90, 70),
        "bg2": (20, 60, 50),
        "scenery": "forest",
    },
    {
        "name": "Ocean Breeze",
        "bg1": (30, 100, 150),
        "bg2": (15, 60, 110),
        "scenery": "ocean",
    },
]
current_theme_idx = 0

# Word settings: large bank, no immediate repeats via shuffled pool
WORDS = (
    # short commons
    "time","year","way","day","man","thing","woman","life","child","world","school","state","family","student","group","country","problem","hand","part","place","case","week","company","system","program","question","work","night","point","home","water","room","mother","area","money","story","fact","month","lot","right","study","book","eye","job","word","business","issue","side","kind","head","house","service","friend","father","power","hour","game","line","end","member","law","car","city","community","name","team","minute","idea","kid","body","face","level","office","door","health","person","art","war","history","party","result","change","morning","reason","research","girl","guy","moment","air","teacher","force","education",
    # verbs and easy nouns
    "type","speed","racer","boost","shift","press","enter","space","start","finish","result","score","input","word","green","red","blue","teal","glow","shine","spark","fast","slow","clean","focus","vibe","pulse","dash","swift","smooth","quick","brisk","chill","zen","groove","tempo","beat","sound","music","color","track","lane","line","bar","block","rect","move","run","race","win","lose","tie","check","match","right","wrong","good","bad","true","false","low","high","near","far","left","right","top","bottom","start","end","again","restart","ready","go","type","letter","text","input","clear","back","submit","word","next","random","shuffle","pool",
    # extra small words
    "cat","dog","sun","sky","sea","tree","leaf","wind","rain","snow","ice","fire","rock","sand","dust","star","moon","light","dark","calm","soft","smooth","wave","flow","drift","slide","glide","sparkle","shine","glare","gloss","haze","mist","breeze","cloud","storm","flash","bolt","echo","hum","ring","ding","tap","click","tick","tock","zip","zap","zoom","whiz","ping","pong","pong","loop","path","road","way","route","trip","ride"
)

# Runtime state
game_started = False
race_finished = False
results_order = []
start_time = 0.0

class Runner:
    """Represents a runner lane. Index 0 is the player."""
    def __init__(self, lane_index, is_player=False):
        self.lane_index = lane_index
        self.is_player = is_player
        self.x = 40.0
        self.y = TRACK_TOP + lane_index * TRACK_SPACING
        self.base_speed = BASE_PLAYER_SPEED if is_player else random.uniform(AI_BASE_SPEED_MIN, AI_BASE_SPEED_MAX)
        self.speed_boost = 0.0
        self.stretch_px = 0.0  # visual stretch based on boost
        self.finished = False
        self.finish_time = None
        # A small phase offset so AI wobble is desynced
        self.phase = random.uniform(0, math.tau)

    def current_speed(self, t):
        if self.is_player:
            speed = max(0.0, self.base_speed + self.speed_boost)
            # Apply power-up multiplier if active
            global active_powerup, powerup_end_time
            if active_powerup and t < powerup_end_time:
                if active_powerup == "turbo_shoes":
                    speed *= TURBO_SHOES_MULTIPLIER
                elif active_powerup == "perfect_pass":
                    speed *= PERFECT_PASS_MULTIPLIER
            return speed
        # AI: base speed + gentle sinusoidal variance
        wobble = math.sin((t + self.phase) * math.tau * AI_VARIANCE_FREQ) * AI_VARIANCE_AMPL
        return max(0.0, self.base_speed + wobble)

    def update(self, dt, t):
        if self.finished:
            return
        # Update position
        self.x += self.current_speed(t) * dt
        # Player boost decay and stretch relax
        if self.is_player:
            if self.speed_boost > 0:
                self.speed_boost = max(0.0, self.speed_boost - BOOST_DECAY_PER_SEC * dt)
            elif self.speed_boost < 0:
                # recover from penalty
                self.speed_boost = min(0.0, self.speed_boost + BOOST_DECAY_PER_SEC * 0.8 * dt)
            # Stretch targets proportional to positive boost (softer)
            target_stretch = max(0.0, self.speed_boost * 0.08)
            self.stretch_px += (target_stretch - self.stretch_px) * min(1.0, 6.0 * dt)

        # Finish check
        if self.x >= FINISH_X and not self.finished:
            self.finished = True
            self.finish_time = t

    def rect(self):
        width = 120 + (self.stretch_px if self.is_player else 20)
        height = 26 if self.is_player else 22
        return Rect((self.x, self.y), (width, height))


# Initialize runners
runners = [Runner(i, is_player=(i == 0)) for i in range(NUM_RUNNERS)]

# Typing state
current_word = ""
typed = ""
words_completed = 0
words_correct = 0
word_pool = []

# Power-up system
correct_streak = 0
active_powerup = None  # "turbo_shoes" or "perfect_pass"
powerup_end_time = 0.0
powerup_notification_start = 0.0  # For showing notification animation
powerup_notification_type = None  # Which power-up to show in notification


def refill_word_pool():
    """Refill and shuffle the word pool to avoid repeats until exhausted."""
    global word_pool
    word_pool = list(WORDS)
    random.shuffle(word_pool)


# Font cache for measuring text widths
_font_cache = {}

def get_font(size):
    f = _font_cache.get(size)
    if f is None:
        try:
            f = pygame.font.SysFont(None, size)
        except Exception:
            pygame.font.init()
            f = pygame.font.SysFont(None, size)
        _font_cache[size] = f
    return f


def reset_game():
    global game_started, race_finished, results_order, start_time
    global runners, current_word, typed, words_completed, words_correct, word_pool
    global correct_streak, active_powerup, powerup_end_time, powerup_notification_start, powerup_notification_type
    game_started = False
    race_finished = False
    results_order = []
    start_time = 0.0
    runners = [Runner(i, is_player=(i == 0)) for i in range(NUM_RUNNERS)]
    refill_word_pool()
    current_word = word_pool.pop()
    typed = ""
    words_completed = 0
    words_correct = 0
    correct_streak = 0
    active_powerup = None
    powerup_end_time = 0.0
    powerup_notification_start = 0.0
    powerup_notification_type = None


def start_race():
    global game_started, start_time
    if not game_started:
        game_started = True
        start_time = time.time()


def draw_dynamic_background():
    # Softer gradient background with theme-based scenery
    player = runners[0]
    t = time.time() if game_started else 0.0
    speed_factor = min(1.0, player.current_speed(t) / (BASE_PLAYER_SPEED + BOOST_PER_WORD))

    # Gentle pulse
    pulse = (math.sin(t * (0.6 + 1.2 * speed_factor)) + 1) * 0.5

    theme = THEMES[current_theme_idx]
    base1 = theme["bg1"]
    base2 = theme["bg2"]
    c1 = (
        int(base1[0] + 8 * pulse),
        int(base1[1] + 12 * pulse),
        int(base1[2] + 8 * pulse),
    )
    c2 = (
        int(base2[0] + 8 * (1 - pulse)),
        int(base2[1] + 12 * (1 - pulse)),
        int(base2[2] + 8 * (1 - pulse)),
    )

    stripes = 10
    for i in range(stripes):
        lerp = i / max(1, stripes - 1)
        r = int(c1[0] * (1 - lerp) + c2[0] * lerp)
        g = int(c1[1] * (1 - lerp) + c2[1] * lerp)
        b = int(c1[2] * (1 - lerp) + c2[2] * lerp)
        screen.draw.filled_rect(Rect((0, int(lerp * HEIGHT)), (WIDTH, int(HEIGHT / stripes) + 2)), (r, g, b))

    draw_theme_scenery(theme, t)


def draw_theme_scenery(theme, t):
    kind = theme["scenery"]
    if kind == "city":
        # Parallax city skyline
        base_y = HEIGHT - 180
        random.seed(0)
        offset = int((t * 20) % 80)
        for layer in range(2):
            y = base_y + layer * 24
            color = (40 + 20 * layer, 50 + 20 * layer, 80 + 10 * layer)
            x = -offset if layer == 0 else -offset // 2
            while x < WIDTH + 100:
                w = 30 + (random.randint(0, 40))
                h = random.randint(60, 130) + layer * 10
                screen.draw.filled_rect(Rect((x, y - h), (w, h)), color)
                x += w + 10
    elif kind == "desert":
        # Dunes
        for i in range(3):
            y = HEIGHT - (80 + i * 20)
            color = (180 - i * 20, 100 - i * 10, 50 - i * 5)
            for x in range(0, WIDTH, 8):
                dy = int(6 * math.sin((x * 0.02) + i + t * 0.5))
                screen.draw.line((x, y + dy), (x + 8, y + dy), color)
    elif kind == "forest":
        # Tree trunks
        random.seed(1)
        base_y = HEIGHT - 150
        for i in range(0, WIDTH, 40):
            h = 80 + (i % 80)
            screen.draw.filled_rect(Rect((i, base_y - h), (10, h)), (30, 70, 50))
        # Canopy band
        screen.draw.filled_rect(Rect((0, base_y - 20), (WIDTH, 30)), (20, 100, 70))
    elif kind == "ocean":
        # Waves
        base_y = HEIGHT - 120
        for band in range(3):
            color = (30, 130 - band * 20, 170 - band * 20)
            for x in range(0, WIDTH, 6):
                y = base_y + int(8 * math.sin((x * 0.03) + t * (0.6 + band * 0.2))) + band * 12
                screen.draw.line((x, y), (x + 6, y), color)


def draw_tracks_and_finish():
    # Draw finish line
    for i in range(0, HEIGHT, 12):
        color = FINISH_COLOR if (i // 12) % 2 == 0 else (80, 80, 0)
        screen.draw.line((FINISH_X, i), (FINISH_X, i + 8), color)

    # Lane stripes
    for i in range(NUM_RUNNERS):
        y = TRACK_TOP + i * TRACK_SPACING
        screen.draw.line((0, y - 28), (WIDTH, y - 28), (255, 255, 255))


def draw_runner(runner: 'Runner'):
    rect = runner.rect()
    color = TRACK_COLORS[0] if runner.is_player else TRACK_COLORS[(runner.lane_index) % len(TRACK_COLORS)]

    # Glow effect for player: enhanced during power-ups
    if runner.is_player:
        t = time.time()
        is_powered = active_powerup and t < powerup_end_time
        
        # Enhanced glow during power-ups
        glow_levels = 4 if is_powered else 2
        pulse = 1.0
        if is_powered:
            pulse = 0.7 + 0.3 * math.sin(t * 8.0)  # Pulsing effect
        
        for i in range(glow_levels, 0, -1):
            expand = int((i * 2 + int(runner.stretch_px * 0.05)) * pulse)
            if is_powered:
                expand = int(expand * 1.5)  # Bigger glow during power-up
            glow_rect = Rect((rect.x - expand, rect.y - expand), (rect.w + expand * 2, rect.h + expand * 2))
            
            if is_powered:
                # Colorful power-up glow
                if active_powerup == "turbo_shoes":
                    col = (255, 200, 0)  # Golden
                else:  # perfect_pass
                    col = (255, 255, 255)  # White/rainbow-like
            else:
                col = (
                    min(255, color[0] + i * 6),
                    min(255, color[1] + i * 6),
                    min(255, color[2] + i * 6),
                )
            screen.draw.rect(glow_rect, col)
        
        # Sparkle effect during power-ups
        if is_powered:
            for i in range(6):
                angle = (t * 2 + i * math.tau / 6) % math.tau
                dist = 25 + int(runner.stretch_px * 0.3)
                spark_x = int(rect.centerx + math.cos(angle) * dist)
                spark_y = int(rect.centery + math.sin(angle) * dist)
                spark_col = (255, 255, 200) if active_powerup == "turbo_shoes" else (255, 200, 255)
                screen.draw.filled_circle((spark_x, spark_y), 3, spark_col)

    # Body
    screen.draw.filled_rect(rect, color)
    screen.draw.rect(rect, (30, 30, 30))


def draw_ui():
    # Header background panel for readability
    screen.draw.filled_rect(Rect((20, 56), (WIDTH - 40, 78)), (10, 12, 20))
    # Header
    title = "Type the word and press SPACE or ENTER"
    screen.draw.text(title, center=(WIDTH // 2, 40), fontsize=36, color=TEXT_COLOR, owidth=1, ocolor=(0, 0, 0))

    # Word area
    screen.draw.filled_rect(Rect((20, 92), (WIDTH - 40, 72)), (10, 12, 20))
    screen.draw.text("Word:", topleft=(40, 70), fontsize=30, color=SUBTEXT_COLOR)
    screen.draw.text(current_word, topleft=(130, 68), fontsize=48, color=(255, 255, 255), owidth=1, ocolor=(0, 0, 0))

    # Input area
    screen.draw.filled_rect(Rect((20, 136), (WIDTH - 40, 70)), (10, 12, 20))
    screen.draw.text("You:", topleft=(40, 118), fontsize=30, color=SUBTEXT_COLOR)
    # Indicate correctness so far
    correct_prefix_len = 0
    for i, ch in enumerate(typed):
        if i < len(current_word) and current_word[i] == ch:
            correct_prefix_len += 1
        else:
            break
    good = typed[:correct_prefix_len]
    bad = typed[correct_prefix_len:]
    x = 110
    y = 116
    screen.draw.text(good, topleft=(x, y), fontsize=44, color=(140, 255, 160))
    w_good = get_font(44).size(good)[0]
    screen.draw.text(bad, topleft=(x + w_good, y), fontsize=44, color=(255, 140, 140))

    # Stats
    acc = (0 if words_completed == 0 else int(100 * (words_correct / max(1, words_completed))))
    t = 0.0 if not game_started else time.time() - start_time
    speed = int(runners[0].current_speed(time.time() if game_started else 0.0))
    stats = f"WPM-like boosts: {words_correct}  |  ACC: {acc}%  |  Speed: {speed} px/s  |  Time: {t:0.1f}s"
    screen.draw.filled_rect(Rect((0, HEIGHT - 40), (WIDTH, 42)), (10, 12, 20))
    screen.draw.text(stats, center=(WIDTH // 2, HEIGHT - 24), fontsize=28, color=TEXT_COLOR, owidth=1, ocolor=(0, 0, 0))
    
    # Streak and power-up display
    streak_text = f"Streak: {correct_streak}"
    screen.draw.text(streak_text, topleft=(WIDTH - 220, 130), fontsize=26, color=(255, 255, 200), owidth=1, ocolor=(0, 0, 0))
    
    # Active power-up indicator
    current_time = time.time() if game_started else 0.0
    if active_powerup and current_time < powerup_end_time:
        remaining = powerup_end_time - current_time
        powerup_name = "TURBO SHOES" if active_powerup == "turbo_shoes" else "PERFECT PASS"
        powerup_color = (255, 200, 0) if active_powerup == "turbo_shoes" else (255, 150, 255)
        powerup_text = f"{powerup_name} ({remaining:.1f}s)"
        screen.draw.text(powerup_text, topleft=(WIDTH - 280, 160), fontsize=24, color=powerup_color, owidth=1, ocolor=(0, 0, 0))
    
    # Power-up notification animation
    if powerup_notification_start > 0 and powerup_notification_type:
        elapsed = current_time - powerup_notification_start
        if elapsed < 2.0:  # Show for 2 seconds
            alpha = max(0.0, 1.0 - (elapsed / 2.0))  # Fade out
            scale = 1.0 + 0.3 * math.sin(elapsed * 10.0)  # Pulse
            
            if powerup_notification_type == "turbo_shoes":
                notif_text = "TURBO SHOES ACTIVATED!"
                notif_color = (255, 220, 0)
            else:  # perfect_pass
                notif_text = "PERFECT PASS ACTIVATED!"
                notif_color = (255, 150, 255)
            
            # Notification panel
            text_width = len(notif_text) * 16
            panel_rect = Rect((WIDTH // 2 - text_width // 2 - 20, 280), (text_width + 40, 50))
            screen.draw.filled_rect(panel_rect, (20, 24, 34))
            screen.draw.rect(panel_rect, notif_color)
            screen.draw.text(notif_text, center=(panel_rect.centerx, panel_rect.centery), 
                           fontsize=int(32 * scale * alpha), color=notif_color, owidth=1, ocolor=(0, 0, 0))


def draw_results():
    screen.draw.text("Race Results", center=(WIDTH // 2, 90), fontsize=64, color=(255, 255, 255), owidth=1, ocolor=(0, 0, 0))
    for i, (idx, t) in enumerate(results_order):
        name = "You" if idx == 0 else f"AI {idx}"
        color = TRACK_COLORS[0] if idx == 0 else TRACK_COLORS[idx % len(TRACK_COLORS)]
        screen.draw.text(f"{i + 1}. {name} - {t:0.2f}s", center=(WIDTH // 2, 180 + i * 60), fontsize=40, color=color, owidth=1, ocolor=(0, 0, 0))
    screen.draw.text("Press R to Restart", center=(WIDTH // 2, HEIGHT - 70), fontsize=36, color=SUBTEXT_COLOR)


def update(dt):
    global race_finished, results_order, active_powerup, powerup_end_time
    if not game_started or race_finished:
        return
    t = time.time()
    
    # Check for power-up expiration
    if active_powerup and t >= powerup_end_time:
        active_powerup = None
    
    # Update runners
    for r in runners:
        r.update(dt, t)

    # Collect finishers in order
    for i, r in enumerate(runners):
        if r.finished and not any(e[0] == i for e in results_order):
            results_order.append((i, r.finish_time - start_time))

    # End race when all have finished
    if len(results_order) == len(runners):
        race_finished = True

def draw():
    draw_dynamic_background()
    draw_tracks_and_finish()
    # Runners
    for r in runners:
        draw_runner(r)
    # UI or results
    if not game_started:
        screen.draw.text("Press SPACE to Start", center=(WIDTH // 2, HEIGHT // 2), fontsize=52, color=(255, 255, 255), owidth=1, ocolor=(0, 0, 0))
        screen.draw.text("LEFT/RIGHT to change theme", center=(WIDTH // 2, HEIGHT // 2 + 60), fontsize=32, color=SUBTEXT_COLOR)
        # Show theme name
        theme_name = THEMES[current_theme_idx]["name"]
        screen.draw.text(f"Theme: {theme_name}", center=(WIDTH // 2, HEIGHT // 2 + 100), fontsize=32, color=(255, 255, 255))
    elif race_finished:
        draw_results()
    else:
        draw_ui()
        # If someone has already finished, show a banner while others finish
        if results_order:
            idx, t = results_order[0]
            name = "You" if idx == 0 else f"AI {idx}"
            banner_text = f"{name} finished first!"
            # Banner panel
            panel_rect = Rect((WIDTH // 2 - 220, 180), (440, 48))
            screen.draw.filled_rect(panel_rect, (20, 24, 34))
            screen.draw.rect(panel_rect, (255, 255, 255))
            screen.draw.text(banner_text, center=(panel_rect.centerx, panel_rect.centery), fontsize=36, color=(255, 230, 120), owidth=1, ocolor=(0, 0, 0))


def submit_word():
    global current_word, typed, words_completed, words_correct, word_pool
    global correct_streak, active_powerup, powerup_end_time, powerup_notification_start
    global powerup_notification_type
    player = runners[0]
    words_completed += 1
    current_time = time.time()
    
    if typed == current_word:
        words_correct += 1
        correct_streak += 1
        
        # Add a speed boost and a little stretch pop
        player.speed_boost += BOOST_PER_WORD
        player.stretch_px += 18
        
        # Check for power-up activation
        if correct_streak >= PERFECT_PASS_STREAK and active_powerup != "perfect_pass":
            # Perfect Pass (stronger, supersedes Turbo Shoes)
            active_powerup = "perfect_pass"
            powerup_end_time = current_time + PERFECT_PASS_DURATION
            powerup_notification_start = current_time
            powerup_notification_type = "perfect_pass"
        elif correct_streak >= TURBO_SHOES_STREAK and active_powerup is None:
            # Turbo Shoes (only if no power-up active)
            active_powerup = "turbo_shoes"
            powerup_end_time = current_time + TURBO_SHOES_DURATION
            powerup_notification_start = current_time
            powerup_notification_type = "turbo_shoes"
        elif active_powerup:
            # Extend power-up duration on each correct word
            if active_powerup == "turbo_shoes":
                powerup_end_time = max(powerup_end_time, current_time + TURBO_SHOES_DURATION)
            elif active_powerup == "perfect_pass":
                powerup_end_time = max(powerup_end_time, current_time + PERFECT_PASS_DURATION)
    else:
        # Penalize: small temporary slowdown and reset streak
        player.speed_boost -= MISS_PENALTY
        correct_streak = 0
        # Power-ups don't expire immediately on one miss, but streak is lost
    
    if not word_pool:
        refill_word_pool()
    current_word = word_pool.pop()
    typed = ""


def on_key_down(key):
    global typed, current_theme_idx
    global active_powerup, powerup_end_time, powerup_notification_start, powerup_notification_type, correct_streak
    if key == keys.R and race_finished:
        reset_game()
        return

    if not game_started:
        if key == keys.SPACE:
            start_race()
        elif key == keys.LEFT:
            # change theme left
            current_theme_idx = (current_theme_idx - 1) % len(THEMES)
        elif key == keys.RIGHT:
            # change theme right
            current_theme_idx = (current_theme_idx + 1) % len(THEMES)
        return

    if race_finished:
        # Allow changing theme on results screen for next race
        if key == keys.LEFT:
            current_theme_idx = (current_theme_idx - 1) % len(THEMES)
        elif key == keys.RIGHT:
            current_theme_idx = (current_theme_idx + 1) % len(THEMES)
        return

    # Handle submission keys
    if key in (keys.RETURN, keys.SPACE):
        submit_word()
        return

    # Backspace
    if key == keys.BACKSPACE:
        if typed:
            typed = typed[:-1]
        return

    # Letters a-z only (lowercase)
    name = key.name if hasattr(key, 'name') else str(key)
    if len(name) == 1 and name.isalpha():
        ch = name.lower()
        # Cap input to reasonable length
        if len(typed) < 24:
            # Append and check immediate correctness
            candidate = typed + ch
            # If at any point the prefix mismatches, cancel any active power-up and reset streak
            if len(candidate) > len(current_word) or current_word[:len(candidate)] != candidate:
                active_powerup = None
                powerup_end_time = 0.0
                powerup_notification_start = 0.0
                powerup_notification_type = None
                correct_streak = 0
            typed = candidate


# Ensure game starts with a word ready
reset_game()




if __name__ == "__main__":
    # Allow running directly via IDLE or `python race_typing_pgz.py`
    import pgzrun
    pgzrun.go()
