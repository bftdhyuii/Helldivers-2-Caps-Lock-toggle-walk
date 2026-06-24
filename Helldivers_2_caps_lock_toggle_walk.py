import sys
import os
import ctypes
import time
import traceback

# --------------------------------------------------
# Provera biblioteka
# --------------------------------------------------

try:
    import keyboard
    import vgamepad as vg
except ImportError as e:
    print(f"\n[GRESKA] Nedostaje biblioteka: {e}")
    print("Instaliraj:")
    print("pip install keyboard vgamepad")
    input("\nPritisni Enter za izlaz...")
    sys.exit(1)

# --------------------------------------------------
# Admin privilegije
# --------------------------------------------------

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

if not is_admin():
    print("Pokretanje sa administratorskim pravima...")

    script = os.path.abspath(sys.argv[0])

    try:
        ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            sys.executable,
            f'"{script}"',
            None,
            1
        )
    except Exception:
        print("\nNeuspešno podizanje administratorskih prava:")
        traceback.print_exc()
        input("\nPritisni Enter za izlaz...")
    
    sys.exit()

# --------------------------------------------------
# Glavni program
# --------------------------------------------------

print("====================================")
print(" Helldivers 2 Slow Walk Driver (Toggle + WASD)")
print("====================================")
print("Press CAPS LOCK to toggle slow-walk MODE ON/OFF.")
print("When mode is ON, hold W/A/S/D to walk slowly (real keys are blocked).")
print("Press 'CTRL+C' in this command prompt window to exit.\n")

gamepad = None

# Stanje moda sporog hoda (uključen/isključen CAPS LOCK-om)
slow_walk_mode = False
was_caps_pressed = False

# Tasteri za kretanje koje hvatamo i njihovo trenutno stanje (pravi pritisak)
MOVE_KEYS = ["w", "a", "s", "d"]
key_pressed = {k: False for k in MOVE_KEYS}

# Vrednost moda sporog hoda za osu (manje od 1.0 da bude "spori hod")
SLOW_VALUE = 0.75


def make_key_handler(key_name):
    """
    Pravi handler za dati taster (w/a/s/d). Hvata SVE evente (down/up)
    PRE nego što stignu do bilo koje druge aplikacije (suppress=True),
    tako da pravi taster nikad ne stigne do igre kad je slow_walk_mode
    uključen — sprečava da se tastatura i virtuelni gamepad 'sabiraju'
    i forsiraju punu brzinu.
    """
    def handler(event):
        if event.event_type == keyboard.KEY_DOWN:
            key_pressed[key_name] = True
        elif event.event_type == keyboard.KEY_UP:
            key_pressed[key_name] = False

        # Kada mod NIJE uključen, propusti pravi taster dalje (normalno
        # kretanje). hook_key sa suppress=True blokira event; ručno ga
        # simuliramo nazad ka sistemu da ne pokvarimo normalno kretanje
        # kad mod nije aktivan.
        if not slow_walk_mode:
            if event.event_type == keyboard.KEY_DOWN:
                keyboard.press(key_name)
            else:
                keyboard.release(key_name)

    return handler


def release_stuck_keys():
    """
    Pušta sve tastere iz MOVE_KEYS koji su trenutno fizički pritisnuti.
    Koristi se pri ULASKU u slow_walk_mode: prethodni handler je već
    prosledio pravi taster (keyboard.press), i taj signal "visi" jer
    neće stići novi KEY_UP/KEY_DOWN dok god se taster ne pusti i ponovo
    pritisne. Bez ovoga, igra ostaje zaključana u trčanju (sprint lock)
    sve do sledećeg fizičkog pritiska na taj taster.
    """
    for k in MOVE_KEYS:
        if key_pressed[k]:
            keyboard.release(k)


def forward_stuck_keys():
    """
    Ponovo prosleđuje (press) sve tastere iz MOVE_KEYS koji su trenutno
    fizički pritisnuti. Koristi se pri IZLASKU iz slow_walk_mode da
    tasteri koji su i dalje fizički pritisnuti nastave normalno kretanje
    (umesto da ostanu "zaglavljeni" blokirani).
    """
    for k in MOVE_KEYS:
        if key_pressed[k]:
            keyboard.press(k)


try:
    print("Inicijalizacija virtuelnog kontrolera...")

    gamepad = vg.VX360Gamepad()

    print("[USPESNO] Virtuelni Xbox 360 kontroler je kreiran.\n")

    # suppress=True => pravi taster se NE prosleđuje dalje sistemu/igri.
    # Mi sami odlučujemo (u handleru) da li ćemo ga propustiti ili ne.
    for key_name in MOVE_KEYS:
        keyboard.hook_key(key_name, make_key_handler(key_name), suppress=True)

    while True:
        # CAPS LOCK samo uključuje/isključuje MOD sporog hoda
        is_caps_pressed = keyboard.is_pressed("caps lock")

        # Registrovanje pritiska tastera (samo u trenutku kada se spusti)
        if is_caps_pressed and not was_caps_pressed:
            slow_walk_mode = not slow_walk_mode
            status = "UKLJUCEN" if slow_walk_mode else "ISKLjUCEN"
            print(f"[STATUS] Mod sporog hoda je {status}")

            if slow_walk_mode:
                # Ulazak u mod: očisti sve "viseće" pravo-tasterske signale.
                release_stuck_keys()
            else:
                # Izlazak iz moda: nastavi normalno kretanje za tastere
                # koji su i dalje fizički pritisnuti.
                forward_stuck_keys()

        was_caps_pressed = is_caps_pressed

        # Dok je mod uključen, WASD aktivno pokreće spori hod preko
        # virtuelnog gamepad-a (pravi tasteri su suzbijeni u handlerima).
        # X osa: D = desno (+1), A = levo (-1)
        # Y osa: W = napred (+1), S = nazad (-1)
        if slow_walk_mode:
            x_dir = (1 if key_pressed["d"] else 0) - (1 if key_pressed["a"] else 0)
            y_dir = (1 if key_pressed["w"] else 0) - (1 if key_pressed["s"] else 0)

            x_value = x_dir * SLOW_VALUE
            y_value = y_dir * SLOW_VALUE

            # Normalizacija za dijagonalno kretanje, da brzina po dijagonali
            # ne bude veća od pravolinijskog sporog hoda.
            if x_dir != 0 and y_dir != 0:
                norm = (x_value ** 2 + y_value ** 2) ** 0.5
                if norm > 0:
                    scale = SLOW_VALUE / norm
                    x_value *= scale
                    y_value *= scale

            gamepad.left_joystick_float(
                x_value_float=x_value,
                y_value_float=y_value
            )
        else:
            gamepad.left_joystick_float(
                x_value_float=0.0,
                y_value_float=0.0
            )

        gamepad.update()

        # Mali odmor za procesor
        time.sleep(0.02)

except KeyboardInterrupt:
    print("\nProgram zaustavljen.")

except Exception as e:
    print("\n[GRESKA U RADU]")
    traceback.print_exc()

    if "VIGEM_ERROR_BUS_NOT_FOUND" in str(e):
        print("\nViGEmBus drajver nije instaliran.")

    input("\nPritisni Enter za izlaz...")

finally:
    try:
        if gamepad:
            gamepad.reset()
            gamepad.update()
    except Exception:
        pass