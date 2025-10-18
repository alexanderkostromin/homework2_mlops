import json
from pathlib import Path
from datetime import datetime
from colorama import Fore, Style, init


class Logger:
    def __init__(self, log_file: str = "logs/monitoring.log", console_colors: bool = True):
        """
        Класс для логирования событий в файл и вывода сообщений в консоль.

        Args:
            log_file (str, optional): Путь к файлу для записи логов. По умолчанию используется "logs/monitoring.log".
            console_colors (bool, optional): Включает цветной вывод в консоль. По умолчанию True.
        """
        init(autoreset=True)

        log_path = Path(log_file)
        log_path.parent.mkdir(exist_ok=True, parents=True)
        self.log_file = log_path
        self.console_colors = console_colors

    def log_event(self, level: str, message: str):
        """
        Записывает событие в лог и выводит сообщение в консоль.

        Args:
            level (str): Уровень логирования (info, warning, error).
            message (str): Текст сообщения для записи и вывода в консоль.
        """
        event = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message
        }

        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

        color_level = {
            "info": Fore.GREEN,
            "warning": Fore.YELLOW,
            "error": Fore.RED
        }.get(level, Fore.WHITE)

        text = f"[{level.upper()}] {message}"
        print(self.color_text(text, color_level))

    def color_text(self, text: str, color: str) -> str:
        """
        Раскрашивает текст для вывода в консоль.

        Args:
            text (str): Текст, который нужно раскрасить.
            color (str): Цвет в который будет окрашен текст.

        Returns:
            str: Раскрашенный текст (если цвета отключены, то будет использоваться оригинальный цвет).
        """
        if not self.console_colors:
            return text
        colored = color + text + Style.RESET_ALL
        return colored
