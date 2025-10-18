import asyncio
import httpx
import time
import os
import json
import statistics
from pathlib import Path
from datetime import datetime
from .logger import Logger
from .config import Config


class FastAPIMonitor:
    def __init__(self, config_path: str = "config/monitoring_config.yaml"):
        """
        Инициализация мониторинга FASTAPI.

        Args:
            config_path (str, optional): Путь к YAML-файлу конфига. По умолчанию "config/monitoring_config.yaml".
        """
        # Загрузка конфига
        self.config = Config(config_path)
        service_conf = self.config.get("service")
        mon_conf = self.config.get("monitoring")
        log_conf = self.config.get("logging", {})
        thresholds = self.config.get("thresholds", {})

        # Параметры сервиса
        self.base_url = service_conf["base_url"]

        # Параметры мониторинга
        self.check_interval = mon_conf["check_interval_seconds"]
        self.samples_per_check = mon_conf["samples_per_check"]
        self.request_timeout = mon_conf["request_timeout_seconds"]

        # Метрики
        self.latencies = []
        self.errors = 0
        self.total_requests = 0
        self.consecutive_failures = 0

        # Пороги
        self.thresholds = thresholds or {
            "response_time_ms": {"warning": 2000, "critical": 5000},
            "p95_latency_ms": {"warning": 3000, "critical": 6000},
            "error_rate_percent": {"warning": 10, "critical": 25},
            "consecutive_failures": {"warning": 3, "critical": 5},
        }

        # Логгер
        log_file = log_conf.get("log_file", "logs/monitoring.log")
        console_colors = log_conf.get("console_colors", True)
        self.logger = Logger(log_file=log_file, console_colors=console_colors)

        # Файл для метрик
        metrics_file = log_conf.get("metrics_file", "logs/metrics.jsonl")
        Path(metrics_file).parent.mkdir(exist_ok=True, parents=True)
        self.metrics_file = metrics_file

        self.logger.log_event("info", f"Загрузка конфигурации мониторинга из {config_path}")
        self.logger.log_event("info", f"URL: {self.base_url}")
        self.logger.log_event("info", f"Интервал проверки: {self.check_interval} секунд")

    async def check_health(self) -> dict:
        """
        Выполняет проверку /health сервиса.

        Returns:
            dict: Результаты проверки.
        """
        url = f"{self.base_url}/health"
        start = time.perf_counter()
        result = {"endpoint": "/health"}

        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                response = await client.get(url)
            latency = (time.perf_counter() - start) * 1000
            result.update({
                "ok": response.status_code == 200,
                "status": response.status_code,
                "latency_ms": latency
            })
        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            result.update({
                "ok": False,
                "status": "error",
                "latency_ms": latency,
                "error": str(e)
            })

        return result

    async def check_predict(self, image_path: str) -> dict:
        """
        Выполняет проверку /predict сервиса.

        Args:
            image_path (str): Путь к файлу изображения.

        Returns:
            dict: Результаты проверки.
        """
        url = f"{self.base_url}/predict"
        start = time.perf_counter()
        result = {"endpoint": "/predict"}

        try:
            async with httpx.AsyncClient(timeout=self.request_timeout) as client:
                ext = os.path.splitext(image_path)[1].lower()
                content_type = "image/png" if ext == ".png" else "image/jpeg"
                with open(image_path, "rb") as f:
                    files = {"file": (os.path.basename(image_path), f, content_type)}
                    response = await client.post(url, files=files)

            latency = (time.perf_counter() - start) * 1000
            result.update({"status": response.status_code, "latency_ms": latency})

            if response.status_code == 200:
                json_resp = response.json()
                result["ok"] = json_resp.get("success") and "prediction" in json_resp.get("result", {})
                result["response"] = json_resp
            else:
                result.update({"ok": False, "response": response.text})

            msg = f"Предсказание: {os.path.basename(image_path)} | Статус: {response.status_code} | Время: {latency:.2f} мс"
            if result.get("ok"):
                msg += f" | Предсказание: {result['response']['result']['prediction']}"
            else:
                msg += " | Некорректный ответ API"
            self.logger.log_event("info", msg)

        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            result.update({"status": "error", "latency_ms": latency, "ok": False, "error": str(e)})
            self.logger.log_event("error", f"Ошибка запроса /predict: {e}")

        return result

    def update_metrics(self, latency: float, ok: bool):
        """
        Обновляет метрики мониторинга.

        Args:
            latency (float): Время отклика запроса.
            ok (bool): Успешность запроса.
        """
        self.total_requests += 1

        if ok:
            self.latencies = (self.latencies + [latency])
            self.consecutive_failures = 0
        else:
            self.errors += 1
            self.consecutive_failures += 1

    def calculate_p95(self):
        """
        Вычисление P95 на основе измерений.

        Returns:
            _type_: Время отклика, соответствующее P95.
        """
        if not self.latencies:
            return 0.0
        return statistics.quantiles(self.latencies, n=100)[94]

    def calculate_error_rate(self):
        """
        Вычисляет процент ошибок среди всех запросов.

        Returns:
            _type_: Процент неудачных запросов.
        """
        if self.total_requests == 0:
            return 0.0
        return (self.errors / self.total_requests) * 100

    def log_metrics(self, metrics: dict):
        """
        Сохраняет метрики мониторинга в файл.

        Args:
            metrics (dict): Словарь с метриками для записи.
        """
        with open(self.metrics_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(metrics, ensure_ascii=False) + "\n")

    def color_alert(self, value: float, warning: float, critical: float) -> str:
        if value >= critical:
            color = "\033[91m"
        elif value >= warning:
            color = "\033[93m"
        else:
            color = "\033[92m"
        return f"{color}{value}\033[0m"

    async def run_monitoring(self):
        """
        Цикл мониторинга сервиса.
        """
        print("\nЗапуск мониторинга FastAPI сервиса...\n")

        test_image = Path("../step2_fastapi_inference/test_images/demo.jpg")
        if not test_image.exists():
            self.logger.log_event("warning", f"Тестовое изображение не найдено: {test_image}")
            return

        while True:
            self.logger.log_event("info", "Проверка состояния сервиса...")

            health = await self.check_health()
            predict = await self.check_predict(str(test_image))

            self.update_metrics(health["latency_ms"], health["ok"])
            self.update_metrics(predict["latency_ms"], predict["ok"])

            p95 = self.calculate_p95()
            error_rate = self.calculate_error_rate()

            metrics = {
                "timestamp": datetime.now().isoformat(),
                "health_status": health["status"],
                "predict_status": predict["status"],
                "response_time_ms": predict["latency_ms"],
                "p95_latency_ms": p95,
                "error_rate_percent": error_rate,
                "consecutive_failures": self.consecutive_failures,
            }

            self.log_metrics(metrics)

            th = self.thresholds
            print(f"/health: {health['status']} | {health['latency_ms']:.2f} мс")
            print(f"/predict: {predict['status']} | {predict['latency_ms']:.2f} мс")
            print(f"Время отклика: {self.color_alert(metrics['response_time_ms'], th['response_time_ms']['warning'], th['response_time_ms']['critical'])} мс")
            print(f"Задержка P95: {self.color_alert(metrics['p95_latency_ms'], th['p95_latency_ms']['warning'], th['p95_latency_ms']['critical'])} мс")
            print(f"Процент ошибок: {self.color_alert(metrics['error_rate_percent'], th['error_rate_percent']['warning'], th['error_rate_percent']['critical'])}%")
            print(f"Ошибок подряд: {self.color_alert(metrics['consecutive_failures'], th['consecutive_failures']['warning'], th['consecutive_failures']['critical'])}")
            print("-" * 60)

            await asyncio.sleep(self.check_interval)


if __name__ == "__main__":
    monitor = FastAPIMonitor()
    asyncio.run(monitor.run_monitoring())
