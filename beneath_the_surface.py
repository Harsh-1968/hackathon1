import pygame
import sys
import random
import math
from collections import defaultdict

# ==========================================
# 1. INITIALIZATION & DIRECT ASSET LOADING
# ==========================================
pygame.init()

# Fixed design resolution — game always renders at this size (no squishing)
WIDTH, HEIGHT = 1280, 720
# Resizable window so you can drag it next to Cursor while debugging
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Beneath the Surface")
clock = pygame.time.Clock()
FPS = 60

# Window size can change; we render to DESIGN size then scale to window
window_w, window_h = WIDTH, HEIGHT
game_surface = pygame.Surface((WIDTH, HEIGHT))
# Pipe heights in level data were designed for 900px-tall screen
DESIGN_HEIGHT = 900
# Minimum gap between pipe_top and pipe_bottom (player 80px; extra room to maneuver)
MIN_PIPE_GAP = 200

# Collision hitbox insets: shrink obstacle rect so you only die when clearly touching the hazard
# (coral has bushy/transparent edges; full 320px would feel unfair)
PIPE_HITBOX_INSET_X = 60   # each side → effective pipe width 200
PIPE_HITBOX_INSET_Y = 25   # top/bottom
SPIKE_HITBOX_INSET = 8     # spikes: slight inset so you hit the pointy part

def load_graphic(filename, width, height, fallback_color, is_bg=False, tile=False):
    """Loads images directly. If 'tile' is True, it keeps a smaller size to loop it."""
    try:
        img = pygame.image.load(filename).convert_alpha() 
        if is_bg and not tile and img.get_width() < width:
             return pygame.transform.smoothscale(img, (width, height))
        return pygame.transform.scale(img, (width, height)) 
    except FileNotFoundError:
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        if is_bg: surf.fill(fallback_color)
        else: pygame.draw.rect(surf, fallback_color, (0,0,width,height))
        return surf

# DOUBLE SIZED TEXTURES
TEXTURES = {
    "bg_cave": load_graphic("bg_cave.png", WIDTH, HEIGHT, (30, 10, 10), is_bg=True),
    "bg_water": load_graphic("bg_water.png", WIDTH, HEIGHT, (0, 20, 50), is_bg=True),
    "floor": load_graphic("floor.png", 200, 100, (80, 40, 20), is_bg=True, tile=True), 
    "seafloor": load_graphic("seafloor.png", 200, 100, (20, 40, 80), is_bg=True, tile=True), 
    "spike": load_graphic("sppike.png", 60, 80, (200, 50, 50)), # GIANT SPIKES
    "firepillar": load_graphic("firepillar.png", 600, HEIGHT, (150, 40, 40)), # 600px WIDE PORTALS
    "coral_pillar": load_graphic("coral-pillar.png", 600, HEIGHT, (40, 150, 100)), 
    "submarine": load_graphic("submarine (1).png", 160, 100, (200, 200, 50)),
}

# GIANT PLAYER FRAMES
TEXTURES["player_frames"] = [
    load_graphic(f"frame_{i}_delay-0.1s.png", 120, 120, (255, 255, 255)) for i in range(5)
]

# ==========================================
# 2. HAND-CRAFTED EXTENDED LEVEL (SCALED 2x)
# ==========================================
LEVEL_CORE = [
    # --- ZONE 1: Land Warmup ---
    {'x': 1200, 'type': 'spike', 'side': 'LAND'},
    {'x': 2200, 'type': 'spike', 'side': 'LAND'},
    {'x': 2260, 'type': 'spike', 'side': 'LAND'}, # Double jump (60px gap)
    {'x': 3200, 'type': 'spike', 'side': 'LAND'},
    
    # Dive 1 (The massive fire pillar portal)
    {'x': 4000, 'type': 'wall_land', 'side': 'LAND'}, 
    
    # --- ZONE 2: Easy Water ---
    {'x': 4800, 'type': 'pipe_top', 'side': 'WATER', 'height': 300},
    {'x': 4800, 'type': 'pipe_bottom', 'side': 'WATER', 'height': 400},
    {'x': 6000, 'type': 'pipe_top', 'side': 'WATER', 'height': 600},
    {'x': 6000, 'type': 'pipe_bottom', 'side': 'WATER', 'height': 200},
    
    # Rise 1 (The massive coral pillar portal)
    {'x': 7200, 'type': 'wall_water', 'side': 'WATER'},
    
    # --- ZONE 3: The Land Gauntlet ---
    {'x': 8000, 'type': 'spike', 'side': 'LAND'},
    {'x': 8800, 'type': 'spike', 'side': 'LAND'},
    {'x': 8860, 'type': 'spike', 'side': 'LAND'}, 
    {'x': 8920, 'type': 'spike', 'side': 'LAND'}, # Triple jump!
    {'x': 9800, 'type': 'spike', 'side': 'LAND'},
    
    # Dive 2
    {'x': 10800, 'type': 'wall_land', 'side': 'LAND'}, 
    
    # --- ZONE 4: Staggered Water Maze ---
    {'x': 11600, 'type': 'pipe_top', 'side': 'WATER', 'height': 800},
    {'x': 11600, 'type': 'pipe_bottom', 'side': 'WATER', 'height': 100},
    {'x': 12800, 'type': 'pipe_top', 'side': 'WATER', 'height': 100},  
    {'x': 12800, 'type': 'pipe_bottom', 'side': 'WATER', 'height': 800},
    {'x': 14000, 'type': 'pipe_top', 'side': 'WATER', 'height': 400},
    {'x': 14000, 'type': 'pipe_bottom', 'side': 'WATER', 'height': 400},
    
    # Rise 2
    {'x': 15200, 'type': 'wall_water', 'side': 'WATER'},
    
    # --- ZONE 5: Final Land Sprint ---
    {'x': 16000, 'type': 'spike', 'side': 'LAND'},
    {'x': 16060, 'type': 'spike', 'side': 'LAND'},
    {'x': 16800, 'type': 'spike', 'side': 'LAND'},
    {'x': 16860, 'type': 'spike', 'side': 'LAND'},
    {'x': 16920, 'type': 'spike', 'side': 'LAND'},
    
    # THE FINISH LINE
    {'x': 17600, 'type': 'finish', 'side': 'BOTH'}
]
TOTAL_LEVEL_LENGTH = 17600

# ==========================================
# 3. HYBRID PHYSICS & ANIMATED PLAYER
# ==========================================
class Player:
    def __init__(self):
        self.w, self.h = 80, 80 # Hitbox scaled up, but still forgiving
        self.x = 400 
        self.y = float(HEIGHT - 200)
        self.rect = pygame.Rect(self.x, int(self.y), self.w, self.h)
        self.vel_y = 0.0
        self.state = "LAND" 
        self.floor_y = HEIGHT - 100 # Scaled floor level
        self.frame_index = 0.0 

    def update(self):
        if self.state == "LAND":
            self.vel_y += 2.4 # Gravity scaled up
            self.y += self.vel_y
            
            if self.y + self.h >= self.floor_y:
                self.y = float(self.floor_y - self.h)
                self.vel_y = 0
                self.frame_index += 0.4 
            else:
                self.frame_index = 2 
        else:
            self.vel_y += 1.0 # Water gravity scaled up
            self.y += self.vel_y
            
            if self.y + self.h >= self.floor_y:
                self.y = float(self.floor_y - self.h)
                self.vel_y = 0
            
            self.frame_index = 0 

        self.rect.y = int(self.y)

    def jump(self):
        if self.state == "LAND" and self.y + self.h >= self.floor_y:
            self.vel_y = -32.0 # Jump power scaled up
        elif self.state == "WATER":
            self.vel_y = -16.0  

    def draw(self, surface):
        if self.state == "LAND":
            current_frame = int(self.frame_index) % len(TEXTURES["player_frames"])
            img = TEXTURES["player_frames"][current_frame]
            tilt = 0
        else:
            img = TEXTURES["submarine"]
            tilt = -self.vel_y * 1.5 
            
        rotated_img = pygame.transform.rotate(img, tilt)
        new_rect = rotated_img.get_rect(center=self.rect.center)
        surface.blit(rotated_img, new_rect.topleft)

class LevelObject:
    def __init__(self, data):
        self.type = data['type']
        self.side = data['side']
        self.world_x = float(data['x'])
        
        if self.type == 'spike':
            self.w, self.h = 60, 80 
            self.y = (HEIGHT - 100) - self.h
        elif self.type == 'wall_land' or self.type == 'wall_water':
            self.w, self.h = 600, HEIGHT 
            self.y = 0
        elif self.type == 'pipe_top':
            h = int(data['height'] * HEIGHT / DESIGN_HEIGHT)
            self.w, self.h = 320, h
            self.y = 0
        elif self.type == 'pipe_bottom':
            h = int(data['height'] * HEIGHT / DESIGN_HEIGHT)
            self.w, self.h = 320, h
            self.y = HEIGHT - self.h
        elif self.type == 'finish':
            self.w, self.h = 200, HEIGHT
            self.y = 0
            
        self.rect = pygame.Rect(0, self.y, self.w, self.h)

    def draw(self, surface, camera_x):
        screen_x = self.world_x - camera_x
        self.rect.x = int(screen_x)
        if screen_x < -600 or screen_x > WIDTH:
            return
        if self.type == 'finish':
            pygame.draw.rect(surface, (255, 255, 255, 50), self.rect)
        elif self.type == 'wall_land':
            surface.blit(TEXTURES["firepillar"], self.rect.topleft)
        elif self.type == 'wall_water':
            surface.blit(TEXTURES["coral_pillar"], self.rect.topleft)
        elif 'pipe' in self.type:
            scaled_coral = pygame.transform.scale(TEXTURES["coral_pillar"], (self.w, self.h))
            if self.type == 'pipe_top':
                scaled_coral = pygame.transform.flip(scaled_coral, False, True)
            surface.blit(scaled_coral, self.rect.topleft)
        elif self.type == 'spike':
            surface.blit(TEXTURES["spike"], self.rect.topleft)


def _create_death_particles(cx, cy, in_water=False):
    """Create explosion debris pieces flying outward from (cx, cy). Returns list of particle dicts."""
    colors = [(255, 120, 40), (255, 80, 20), (255, 200, 50), (180, 60, 20), (80, 80, 90), (60, 60, 70)]
    particles = []
    n = 16
    for i in range(n):
        angle = (i / n) * 2 * 3.14159 + random.uniform(0, 0.5)
        speed = random.uniform(6, 18)
        vx = math.cos(angle) * speed + random.uniform(-3, 3)
        vy = math.sin(angle) * speed + random.uniform(-3, 3)
        size = random.randint(12, 28)
        particles.append({
            "x": cx, "y": cy, "vx": vx, "vy": vy,
            "w": size, "h": max(8, size - random.randint(0, 10)),
            "color": random.choice(colors),
            "rotation": random.uniform(0, 360),
            "rot_speed": random.uniform(-15, 15),
            "alpha": 255,
        })
    return particles


def _update_draw_death_particles(surface, particles):
    """Update particle positions/alpha and draw them. Returns updated list (remove dead)."""
    alive = []
    for p in particles:
        p["x"] += p["vx"]
        p["y"] += p["vy"]
        p["vy"] += 0.4  # gravity on debris
        p["rotation"] += p["rot_speed"]
        p["alpha"] = max(0, p["alpha"] - 10)
        if p["alpha"] <= 0:
            continue
        alive.append(p)
        surf = pygame.Surface((p["w"], p["h"]))
        surf.fill(p["color"])
        surf.set_alpha(int(p["alpha"]))
        rot = pygame.transform.rotate(surf, p["rotation"])
        r = rot.get_rect(center=(p["x"], p["y"]))
        surface.blit(rot, r.topleft)
    return alive


# ==========================================
# 4. MAIN GAME LOOP
# ==========================================
def _ensure_pipe_gaps(objects):
    """Ensure each pipe pair has at least MIN_PIPE_GAP between top and bottom."""
    by_x = defaultdict(list)
    for obj in objects:
        if obj.type in ('pipe_top', 'pipe_bottom'):
            by_x[obj.world_x].append(obj)
    for world_x, group in by_x.items():
        tops = [o for o in group if o.type == 'pipe_top']
        bottoms = [o for o in group if o.type == 'pipe_bottom']
        if not tops or not bottoms:
            continue
        top_obj, bottom_obj = tops[0], bottoms[0]
        gap = HEIGHT - top_obj.h - bottom_obj.h
        if gap >= MIN_PIPE_GAP:
            continue
        # Shrink both pipes proportionally so gap = MIN_PIPE_GAP
        total_pipe = top_obj.h + bottom_obj.h
        max_pipe = HEIGHT - MIN_PIPE_GAP
        ratio_top = top_obj.h / total_pipe if total_pipe else 0.5
        new_top_h = int(max_pipe * ratio_top)
        new_bottom_h = max_pipe - new_top_h
        new_top_h = max(20, new_top_h)
        new_bottom_h = max(20, int(new_bottom_h))
        top_obj.h = new_top_h
        top_obj.y = 0
        top_obj.rect.h = new_top_h
        bottom_obj.h = new_bottom_h
        bottom_obj.y = HEIGHT - new_bottom_h
        bottom_obj.rect.y = int(bottom_obj.y)
        bottom_obj.rect.h = new_bottom_h


def main():
    global window_w, window_h, screen
    player = Player()
    objects = [LevelObject(obj_data) for obj_data in LEVEL_CORE]
    _ensure_pipe_gaps(objects)

    camera_x = 0.0
    scroll_speed = 14.0 # Scroll speed doubled
    game_state = "START"
    
    bg_scroll_x = 0.0
    font = pygame.font.SysFont("Arial", 48, bold=True)
    ui_font = pygame.font.SysFont("Arial", 36, bold=True)

    def draw_tiled_floor(surface, texture, cam_x):
        img_w = texture.get_width()
        offset = int(cam_x) % img_w
        tiles_needed = (WIDTH // img_w) + 2
        for i in range(tiles_needed):
            surface.blit(texture, (i * img_w - offset, HEIGHT - 100))

    def window_to_game_pos(window_pos):
        """Convert window pixel coords to game surface coords (for mouse clicks)."""
        scale = min(window_w / WIDTH, window_h / HEIGHT)
        scaled_w, scaled_h = int(WIDTH * scale), int(HEIGHT * scale)
        ox, oy = (window_w - scaled_w) // 2, (window_h - scaled_h) // 2
        gx = (window_pos[0] - ox) / scale if scale > 0 else 0
        gy = (window_pos[1] - oy) / scale if scale > 0 else 0
        return gx, gy

    def do_restart():
        nonlocal game_state, player, camera_x, bg_scroll_x, restart_invincible
        game_state = "PLAY"
        player = Player()
        camera_x = 0.0
        bg_scroll_x = 0.0
        restart_invincible = 45  # ~0.75 sec of invincibility after restart

    # Button rect (game coords) for Replay / Play
    button_rect = pygame.Rect(0, 0, 220, 56)
    button_rect.center = (WIDTH // 2, HEIGHT // 2 + 55)

    restart_invincible = 0  # frames of invincibility after restart
    # Death animation: explode into pieces, then show restart after ~1 sec
    death_particles = []
    death_animation_frames = 0
    death_camera_x = 0.0
    death_bg_scroll_x = 0.0
    death_player_state = "LAND"
    death_cx, death_cy = 0, 0  # explosion center for flash

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.VIDEORESIZE:
                window_w, window_h = event.w, event.h
                screen = pygame.display.set_mode((window_w, window_h), pygame.RESIZABLE)
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    if game_state == "PLAY": 
                        player.jump()
                    elif game_state in ("GAME_OVER", "START"):
                        do_restart()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                gx, gy = window_to_game_pos(event.pos)
                if (game_state == "GAME_OVER" or game_state == "START") and button_rect.collidepoint(gx, gy):
                    do_restart()

        if game_state == "PLAY":
            camera_x += scroll_speed
            bg_scroll_x = (bg_scroll_x - scroll_speed * 0.2) % WIDTH
            player.update()

            # Player hitbox: slightly smaller than 80x80 so collision feels fair
            hitbox = player.rect.inflate(-16, -16)  # 64x64
            for obj in objects:
                screen_x = obj.world_x - camera_x
                # Build collision rect; use insets for pipes/spikes so you die when you actually hit the hazard
                if obj.type in ('pipe_top', 'pipe_bottom'):
                    ix, iy = PIPE_HITBOX_INSET_X, PIPE_HITBOX_INSET_Y
                    ow = max(40, obj.rect.w - 2 * ix)
                    oh = max(40, obj.rect.h - 2 * iy)
                    obj_rect_now = pygame.Rect(int(screen_x) + ix, obj.rect.y + iy, ow, oh)
                elif obj.type == 'spike':
                    i = SPIKE_HITBOX_INSET
                    obj_rect_now = pygame.Rect(
                        int(screen_x) + i, obj.rect.y + i,
                        max(20, obj.rect.w - 2 * i), max(30, obj.rect.h - 2 * i)
                    )
                else:
                    obj_rect_now = pygame.Rect(int(screen_x), obj.rect.y, obj.rect.w, obj.rect.h)
                if -obj.w < screen_x < WIDTH and hitbox.colliderect(obj_rect_now):
                    if obj.type == 'finish': 
                        game_state = "WIN"
                    
                    elif obj.type == 'wall_land' and player.state == "LAND":
                        player.state = "WATER"
                        player.vel_y = 10.0 
                    elif obj.type == 'wall_water' and player.state == "WATER":
                        player.state = "LAND"
                        player.vel_y = -30.0 
                        
                    elif obj.type in ['spike', 'pipe_top', 'pipe_bottom'] and restart_invincible <= 0:
                        game_state = "DEATH_ANIMATION"
                        death_camera_x = camera_x
                        death_bg_scroll_x = bg_scroll_x
                        death_player_state = player.state
                        death_cx, death_cy = player.rect.centerx, player.rect.centery
                        death_particles = _create_death_particles(death_cx, death_cy, player.state == "WATER")
                        death_animation_frames = 60  # ~1 second

            if restart_invincible > 0:
                restart_invincible -= 1
            if player.rect.top < -100: 
                game_state = "DEATH_ANIMATION"
                death_camera_x = camera_x
                death_bg_scroll_x = bg_scroll_x
                death_player_state = player.state
                death_cx, death_cy = player.rect.centerx, player.rect.centery
                death_particles = _create_death_particles(death_cx, death_cy, player.state == "WATER")
                death_animation_frames = 60

        if game_state == "DEATH_ANIMATION":
            death_animation_frames -= 1
            if death_animation_frames <= 0:
                game_state = "GAME_OVER"

        # --- DRAWING (to fixed-size game surface so assets never squish) ---
        draw_camera_x = death_camera_x if game_state == "DEATH_ANIMATION" else camera_x
        draw_bg_scroll = death_bg_scroll_x if game_state == "DEATH_ANIMATION" else bg_scroll_x
        draw_player_state = death_player_state if game_state == "DEATH_ANIMATION" else player.state
        if draw_player_state == "LAND":
            game_surface.blit(TEXTURES["bg_cave"], (draw_bg_scroll, 0))
            game_surface.blit(TEXTURES["bg_cave"], (draw_bg_scroll - WIDTH, 0))
            draw_tiled_floor(game_surface, TEXTURES["floor"], draw_camera_x)
        else:
            game_surface.blit(TEXTURES["bg_water"], (draw_bg_scroll, 0))
            game_surface.blit(TEXTURES["bg_water"], (draw_bg_scroll - WIDTH, 0))
            draw_tiled_floor(game_surface, TEXTURES["seafloor"], draw_camera_x)

        for obj in objects: 
            if obj.side == draw_player_state or obj.side == 'BOTH' or 'wall' in obj.type:
                obj.draw(game_surface, draw_camera_x)

        if game_state == "DEATH_ANIMATION":
            # Flash in first ~12 frames
            if death_animation_frames >= 48:
                alpha = int(220 * (60 - death_animation_frames) / 12)
                flash = pygame.Surface((160, 160), pygame.SRCALPHA)
                pygame.draw.circle(flash, (255, 200, 80, alpha), (80, 80), 80)
                game_surface.blit(flash, (death_cx - 80, death_cy - 80))
            death_particles = _update_draw_death_particles(game_surface, death_particles)
        elif game_state != "GAME_OVER":
            player.draw(game_surface)

        # --- UI ---
        if game_state == "PLAY":
            depth_percent = min((camera_x / TOTAL_LEVEL_LENGTH) * 100, 100)
            depth_text = ui_font.render(f"DEPTH: {int(camera_x)}m / {int(TOTAL_LEVEL_LENGTH)}m ({depth_percent:.1f}%)", True, (255, 255, 255))
            bg_rect = depth_text.get_rect(center=(WIDTH//2, 50)).inflate(30, 15)
            pygame.draw.rect(game_surface, (0, 0, 0, 150), bg_rect, border_radius=10)
            game_surface.blit(depth_text, depth_text.get_rect(center=(WIDTH//2, 50)))

        # --- MENUS ---
        if game_state == "START":
            txt = font.render("SPACE or click Play to start", True, (255,255,255))
            game_surface.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2 - 50))
            pygame.draw.rect(game_surface, (60, 180, 80), button_rect, border_radius=12)
            pygame.draw.rect(game_surface, (255, 255, 255), button_rect, 2, border_radius=12)
            btn_txt = font.render("Play", True, (255, 255, 255))
            game_surface.blit(btn_txt, btn_txt.get_rect(center=button_rect.center))
        elif game_state == "GAME_OVER":
            txt = font.render("WASTED!", True, (255,50,50))
            game_surface.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2 - 50))
            pygame.draw.rect(game_surface, (180, 60, 60), button_rect, border_radius=12)
            pygame.draw.rect(game_surface, (255, 255, 255), button_rect, 2, border_radius=12)
            btn_txt = font.render("Replay", True, (255, 255, 255))
            game_surface.blit(btn_txt, btn_txt.get_rect(center=button_rect.center))
        elif game_state == "WIN":
            txt = font.render("THE CORE REACHED! YOU WIN!", True, (50, 255, 100))
            game_surface.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2))

        # Scale game surface to window (preserve aspect ratio, no squishing)
        scale = min(window_w / WIDTH, window_h / HEIGHT)
        scaled_w, scaled_h = int(WIDTH * scale), int(HEIGHT * scale)
        offset_x, offset_y = (window_w - scaled_w) // 2, (window_h - scaled_h) // 2
        screen.fill((0, 0, 0))
        if scaled_w > 0 and scaled_h > 0:
            scaled_surf = pygame.transform.smoothscale(game_surface, (scaled_w, scaled_h))
            screen.blit(scaled_surf, (offset_x, offset_y))
        pygame.display.flip()
        clock.tick(FPS)

if __name__ == "__main__":
    main()