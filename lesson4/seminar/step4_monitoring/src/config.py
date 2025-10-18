import yaml
import os


class Config:
    def __init__(self, path: str = "config/monitoring_config.yaml"):
        """
        Класс для работы с конфигом из YAML-файла.

        Args:
            path (str, optional): Путь к YAML-файлу. По умолчанию "config/monitoring_config.yaml".
        """
        self.path = path
        self.data = self.load_config()

    def load_config(self) -> dict:
        """
        Загружает конфиг из YAML-файла.

        Raises:
            FileNotFoundError: Если файл конфига не найден.

        Returns:
            dict: Словарь с данными конфига.
        """
        if not os.path.exists(self.path):
            raise FileNotFoundError(f"Файл конфигурации не найден: {self.path}")
        with open(self.path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def get(self, key: str, default=None):
        """
        Получает значение по ключу из конфига.

        Args:
            key (str): Ключ конфига.
            default (_type_, optional): Значение по умолчанию, если ключ не найден. По умолчанию None.

        Returns:
            _type_: Значение из конфига или default.
        """
        return self.data.get(key, default)
