from src.monitor import FastAPIMonitor
import asyncio


if __name__ == "__main__":
    monitor = FastAPIMonitor()
    asyncio.run(monitor.run_monitoring())
