"""
Позволяет запускать agent как модуль: python -m agent
"""

try:
    from agent.main import main
except ModuleNotFoundError:
    from main import main

if __name__ == "__main__":
    main()

