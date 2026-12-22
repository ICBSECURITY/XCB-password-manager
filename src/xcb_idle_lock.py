import builtins
import getpass
import os
import select
import sys
import termios
import time
import tty

WARNING_AFTER = 270
LOCK_AFTER = 300


class IdleSession:
    def __init__(self, verify_password):
        self.verify_password = verify_password
        self.last_activity = time.monotonic()
        self.warning_shown = False
        self.active = False
        self.original_input = builtins.input
        self.original_getpass = getpass.getpass

    @staticmethod
    def _format_time(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def _timer_line(self):
        elapsed = time.monotonic() - self.last_activity
        status = "[AVISO]" if elapsed >= WARNING_AFTER else "[ACTIVO]"
        return (
            f"{status} Inactividad: {self._format_time(elapsed)}"
            f" | Aviso en: {self._format_time(WARNING_AFTER - elapsed)}"
            f" | Bloqueo en: {self._format_time(LOCK_AFTER - elapsed)}"
        )

    def _read_line(self, prompt, hidden=False, monitor=True):
        fd = sys.stdin.fileno()

        if not os.isatty(fd) or not os.isatty(sys.stdout.fileno()):
            raise RuntimeError("Se necesita una terminal interactiva.")

        old_settings = termios.tcgetattr(fd)
        buffer = bytearray()
        dashboard = monitor and prompt.strip() == "XCB >"
        next_refresh = time.monotonic() + 1

        try:
            tty.setcbreak(fd)
            if dashboard:
                sys.stdout.write(self._timer_line() + "\n")
            sys.stdout.write(prompt)
            sys.stdout.flush()

            while True:
                if monitor:
                    elapsed = time.monotonic() - self.last_activity

                    if elapsed >= LOCK_AFTER:
                        minutes = LOCK_AFTER // 60
                        seconds = LOCK_AFTER % 60
                        duration = (
                            f"{minutes} min {seconds} s"
                            if minutes else f"{seconds} segundos"
                        )
                        sys.stdout.write(
                            f"\n\n[BLOQUEADO] Inactividad durante {duration}.\n"
                        )
                        sys.stdout.flush()
                        return None

                    if elapsed >= WARNING_AFTER and not self.warning_shown:
                        remaining = LOCK_AFTER - WARNING_AFTER
                        if not dashboard:
                            sys.stdout.write(
                                f"\\n[AVISO] Bloqueo en {remaining} segundos si no hay actividad.\\n"
                            )
                            sys.stdout.flush()
                        self.warning_shown = True

                if dashboard and time.monotonic() >= next_refresh:
                    esc = chr(27)
                    sys.stdout.write(
                        esc + "[s" + esc + "[1A" + "\r" + esc + "[2K"
                        + self._timer_line()
                        + esc + "[u"
                    )
                    sys.stdout.flush()
                    next_refresh = time.monotonic() + 1

                ready, _, _ = select.select([fd], [], [], 1)

                if not ready:
                    continue

                char = os.read(fd, 1)

                if not char:
                    raise EOFError("Terminal cerrada.")

                if char == b"\x03":
                    raise KeyboardInterrupt

                if char == b"\x04":
                    raise EOFError("Fin de entrada.")

                if char in (b"\n", b"\r"):
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return bytes(buffer).decode("utf-8")

                if char in (b"\x7f", b"\x08"):
                    if buffer:
                        text = bytes(buffer).decode("utf-8")
                        text = text[:-1]
                        buffer[:] = text.encode("utf-8")

                        sys.stdout.write("\r\x1b[2K" + prompt)
                        sys.stdout.write("*" * len(text) if hidden else text)
                        sys.stdout.flush()

                    if monitor:
                        self._activity()
                    continue

                if char[0] < 32 or char[0] == 127:
                    continue

                buffer.extend(char)

                try:
                    text = bytes(buffer).decode("utf-8")
                except UnicodeDecodeError as error:
                    if error.reason == "unexpected end of data":
                        continue
                    buffer.pop()
                    continue

                sys.stdout.write("*" if hidden else text[-1])
                sys.stdout.flush()

                if monitor:
                    self._activity()

        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

    def _activity(self):
        self.last_activity = time.monotonic()
        self.warning_shown = False

    def _unlock(self):
        while True:
            print("\n=== DESBLOQUEO DE XCB ===")

            candidate = self._read_line(
                "Contraseña maestra: ",
                hidden=True,
                monitor=False
            )

            try:
                valid = self.verify_password(candidate)
            except Exception:
                valid = False

            if valid:
                print("Almacén verificado. Sesión desbloqueada.")
                self._activity()
                return

            print("Contraseña incorrecta. Inténtalo de nuevo.")

    def read(self, prompt, hidden=False):
        if not self.active:
            return self.original_getpass(prompt) if hidden else self.original_input(prompt)

        while True:
            result = self._read_line(prompt, hidden=hidden)

            if result is not None:
                self._activity()
                return result

            self._unlock()

    def install(self):
        if self.active:
            return

        builtins.input = lambda prompt="": self.read(prompt, hidden=False)
        getpass.getpass = lambda prompt="Contraseña: ", **kwargs: self.read(
            prompt, hidden=True
        )
        self.active = True
        self._activity()

    def force_lock(self):
        if not self.active:
            raise RuntimeError("El bloqueo de sesión no está activo.")
        print("\n[BLOQUEO MANUAL] Se requiere la contraseña maestra.")
        self._unlock()

    def uninstall(self):
        builtins.input = self.original_input
        getpass.getpass = self.original_getpass
        self.active = False
