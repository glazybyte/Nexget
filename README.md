# NexGet (winmanager)

A sleek, modern Windows app manager that makes discovering, installing, and organizing your essential software effortless—all from one clean, native-feeling interface.

## Features

- **Curated App Discovery**: Browse recommended applications in a clean, organized hub.
- **Installed App Management**: View and manage your installed software in one place.
- **Modern Windows UI**: Built with Qt Quick (QML) and native Windows backdrop effects.

## Requirements

- Windows 10 / 11
- Python 3.10+
- `PySide6 >= 6.6`

## Getting Started

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the application:**
   ```bash
   python main.py
   ```

   > **Note:** By default, NexGet requests administrator privileges on launch. To run without elevation (e.g., during development), set:
   > ```bash
   > set NEXGET_NO_ELEVATE=1
   > python main.py
   > ```
