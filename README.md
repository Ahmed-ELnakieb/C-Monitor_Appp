# C-Monitor App

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.6%2B-blue.svg" alt="Python Version">
  <img src="https://img.shields.io/badge/Platform-Windows-green.svg" alt="Platform">
  <img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License">
</p>

<p align="center">
  <strong>Advanced Application Change Monitor & Cleaner</strong>
</p>

<p align="center">
  Track, monitor, and clean up file system and registry changes made by any application on Windows
</p>

---

## 🌟 Overview

**C-Monitor App** is a powerful Python application designed to monitor and remove file system and registry changes made by specific applications on Windows. Originally optimized for the Kiro application, it now supports monitoring any application with comprehensive cleanup capabilities.

### 🔍 Key Features
- **Real-time File System Monitoring**: Track file creation, modification, deletion, and movement
- **Registry Change Detection**: Monitor registry keys and values related to target applications
- **Selective Cleanup Options**: Remove all changes or specific types of changes
- **Application-Specific Monitoring**: Focus on changes made by a particular application
- **Kiro Specialized Features**: Enhanced detection and cleanup for Kiro installations
- **Modern UI**: Clean, intuitive interface with visual status indicators

---

## 🚀 Getting Started

### Prerequisites
- Windows operating system
- Python 3.6 or higher
- Administrative privileges for registry operations

### Installation

1. Clone or download this repository:
```bash
git clone https://github.com/your-username/C-Monitor_Appp.git
```

2. Navigate to the project directory:
```bash
cd C-Monitor_Appp
```

3. Install required dependencies:
```bash
pip install -r requirements.txt
```

### Usage

Run the application using the provided batch file:
```bash
run_monitor.bat
```

Or manually execute:
```bash
python app.py
```

---

## 🎯 Features & Functionality

### Application Monitoring
- Monitor file system changes in user and system directories
- Track registry modifications under `Software\[ApplicationName]`
- Intelligent filtering for application-specific changes
- Real-time display of detected changes with timestamps

### Cleanup Options
- **Remove All Changes**: Delete all detected files and registry entries
- **Delete Created Files Only**: Remove only newly created files
- **Restore Changes**: Attempt to revert changes to default state
- **Kiro-Specific Tools**: Dedicated reset and uninstall options for Kiro

### Path Customization
- Pre-configured monitoring paths for common application directories
- Add custom directories for monitoring
- Kiro mode includes C: drive monitoring with smart filtering

---

## 🎨 Modern UI Features

The application features a refreshed, modern interface with:

- **Visual Status Indicators**: Color-coded status display
- **Intuitive Button Layout**: Organized controls with clear icons
- **Responsive Design**: Adapts to different window sizes
- **Enhanced Tree View**: Improved change display with better readability
- **Themed Controls**: Modern styling for all UI elements
- **Developer Information**: Clear attribution in the application footer

---

## 🛠️ Technical Details

### Architecture
- **Event-Driven Design**: Uses watchdog library for file system monitoring
- **Modular Components**: Separate modules for monitoring, UI, and cleanup
- **JSON Persistence**: Changes saved to `[application]_changes.json` for session continuity

### Technology Stack
- **Python 3.6+**: Core application language
- **watchdog 2.3.1**: File system monitoring
- **Tkinter**: GUI framework with modern styling
- **Windows Registry API**: Native registry access

### Monitoring Scope
- **File System**: AppData, Program Files, and custom directories
- **Registry**: HKEY_CURRENT_USER and HKEY_LOCAL_MACHINE Software keys
- **Kiro Mode**: Enhanced C: drive monitoring with intelligent filtering

---

## ⚠️ Limitations & Considerations

- Registry monitoring is periodic, not real-time
- Cannot detect changes made before monitoring starts
- Full change restoration requires backups (not implemented)
- Some system files may require administrator privileges
- Kiro C: drive monitoring may impact performance

---

## 👨‍💻 Developer Information

**Designed and Developed by:** Elnakieb  
**Contact:** [ahmedelnakieb95@gmail.com](mailto:ahmedelnakieb95@gmail.com)

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- Built with the [watchdog](https://github.com/gorakhargosh/watchdog) library for file system monitoring
- Inspired by the need for better application change tracking on Windows

---

<p align="center">
  <strong>© 2024 Elnakieb | MIT License</strong>
</p>