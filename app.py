import os
import sys
import time
import json
import tkinter as tk
import threading
import shutil
import winreg
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class FileChangeMonitor:
    def __init__(self, target_app_name, target_paths=None):
        self.target_app_name = target_app_name
        self.changes = {}
        self.is_monitoring = False
        self.observers = []
        self.event_handlers = []
        self.registry_monitor_thread = None
        self.registry_monitor_stop_event = None
        
        # Default paths to monitor
        self.target_paths = target_paths or [
            os.path.join(os.environ['APPDATA']),  # AppData\Roaming
            os.path.join(os.environ['LOCALAPPDATA']),  # AppData\Local
            os.path.join(os.environ['LOCALAPPDATA'], 'Programs'),  # AppData\Local\Programs
            os.path.join(os.environ['PROGRAMDATA']),  # ProgramData
            os.path.join(os.environ['PROGRAMFILES']),  # Program Files
            os.path.join(os.environ['PROGRAMFILES(X86)']),  # Program Files (x86)
        ]
        
        # Add specific paths for common applications
        if target_app_name.lower() == 'kiro':
            kiro_specific_paths = [
                os.path.join(os.environ['LOCALAPPDATA'], 'Programs', 'Kiro'),
                os.path.join(os.environ['LOCALAPPDATA'], 'Programs')
            ]
            for path in kiro_specific_paths:
                if path not in self.target_paths and os.path.exists(path):
                    self.target_paths.append(path)
            
            # Add C: drive monitoring for Kiro
            if "C:\\" not in self.target_paths:
                self.target_paths.append("C:\\")
                
            # Exclude system directories to avoid excessive monitoring
            self.exclude_paths = [
                "C:\\Windows",
                "C:\\Program Files",
                "C:\\Program Files (x86)"
            ]
        
        # Load previous changes if available
        self.changes_file = f"{self.target_app_name}_changes.json"
        self.load_changes()
    
    def load_changes(self):
        try:
            if os.path.exists(self.changes_file):
                with open(self.changes_file, 'r') as f:
                    self.changes = json.load(f)
        except Exception as e:
            print(f"Error loading changes: {e}")
    
    def save_changes(self):
        try:
            with open(self.changes_file, 'w') as f:
                json.dump(self.changes, f, indent=4)
        except Exception as e:
            print(f"Error saving changes: {e}")
    
    def start_monitoring(self):
        if self.is_monitoring:
            return
        
        self.is_monitoring = True
        
        # Load existing changes
        self.load_changes()
        
        # Start file system monitoring
        for path in self.target_paths:
            if os.path.exists(path):
                event_handler = AppFileEventHandler(self)
                observer = Observer()
                observer.schedule(event_handler, path, recursive=True)
                observer.start()
                self.observers.append(observer)
                self.event_handlers.append(event_handler)
        
        # Start registry monitoring
        self.registry_monitor_stop_event = threading.Event()
        self.registry_monitor_thread = threading.Thread(
            target=self.monitor_registry,
            args=(self.registry_monitor_stop_event,)
        )
        self.registry_monitor_thread.daemon = True
        self.registry_monitor_thread.start()
    
    def stop_monitoring(self):
        if not self.is_monitoring:
            return
            
        self.is_monitoring = False
        
        # Stop all observers
        for observer in self.observers:
            observer.stop()
        
        # Wait for all observer threads to finish
        for observer in self.observers:
            observer.join()
        
        self.observers = []
        self.event_handlers = []
        
        # Save changes
        self.save_changes()
    
    def monitor_registry(self, stop_event=None):
        # This is a simplified implementation
        # In a real application, you would need a more sophisticated approach to monitor registry changes
        # For now, we'll just check some common registry locations periodically
        
        def check_registry():
            while self.is_monitoring and (stop_event is None or not stop_event.is_set()):
                try:
                    # Check HKEY_CURRENT_USER\Software
                    self.check_registry_key(winreg.HKEY_CURRENT_USER, f"Software\\{self.target_app_name}")
                    
                    # Check HKEY_LOCAL_MACHINE\Software
                    self.check_registry_key(winreg.HKEY_LOCAL_MACHINE, f"Software\\{self.target_app_name}")
                    
                    # Sleep for a while before checking again
                    time.sleep(5)
                except Exception as e:
                    print(f"Error monitoring registry: {e}")
        
        # Start registry monitoring in a separate thread
        threading.Thread(target=check_registry, daemon=True).start()
    
    def check_registry_key(self, hkey, key_path):
        try:
            registry_key = winreg.OpenKey(hkey, key_path, 0, winreg.KEY_READ)
            
            # Record this registry key as a change
            reg_path = f"{hkey}\\{key_path}"
            if "registry" not in self.changes:
                self.changes["registry"] = {}
            
            self.changes["registry"][reg_path] = {
                "timestamp": datetime.now().isoformat(),
                "type": "registry_key"
            }
            
            # Check values in this key
            try:
                i = 0
                while True:
                    name, value, type_id = winreg.EnumValue(registry_key, i)
                    value_path = f"{reg_path}\\{name}"
                    
                    self.changes["registry"][value_path] = {
                        "timestamp": datetime.now().isoformat(),
                        "type": "registry_value",
                        "value_type": type_id
                    }
                    
                    i += 1
            except WindowsError:
                # No more values
                pass
                
            # Check subkeys
            try:
                i = 0
                while True:
                    subkey_name = winreg.EnumKey(registry_key, i)
                    self.check_registry_key(hkey, f"{key_path}\\{subkey_name}")
                    i += 1
            except WindowsError:
                # No more subkeys
                pass
                
            winreg.CloseKey(registry_key)
        except WindowsError:
            # Key doesn't exist
            pass
    
    def record_file_change(self, event):
        if not self.is_monitoring:
            return
            
        # Skip excluded paths
        if hasattr(self, 'exclude_paths'):
            for excluded in self.exclude_paths:
                if event.src_path.startswith(excluded):
                    return
                if hasattr(event, 'dest_path') and event.dest_path.startswith(excluded):
                    return
            
        # Check if the change is related to our target application
        # More sophisticated check that handles various application installation patterns
        if (self.target_app_name.lower() in event.src_path.lower() or 
            (self.target_app_name.lower() == 'kiro' and 
             ('programs\\kiro' in event.src_path.lower() or 
              'programs' in event.src_path.lower() and self._is_kiro_related_change(event.src_path)))):
            change_type = "modified"
            
            if event.event_type == "created":
                change_type = "created"
            elif event.event_type == "deleted":
                change_type = "deleted"
            elif event.event_type == "moved":
                change_type = "moved"
                
            # Record the change
            if "files" not in self.changes:
                self.changes["files"] = {}
                
            self.changes["files"][event.src_path] = {
                "timestamp": datetime.now().isoformat(),
                "type": change_type
            }
            
            # If it's a move event, record the destination as well
            if hasattr(event, 'dest_path'):
                self.changes["files"][event.dest_path] = {
                    "timestamp": datetime.now().isoformat(),
                    "type": "moved_to",
                    "source": event.src_path
                }
            
            # Save changes periodically
            self.save_changes()
    
    def remove_all_changes(self):
        removed_count = 0
        
        # Remove file changes
        if "files" in self.changes:
            for file_path, info in list(self.changes["files"].items()):
                try:
                    if info["type"] in ["created", "modified", "moved_to"] and os.path.exists(file_path):
                        if os.path.isfile(file_path):
                            os.remove(file_path)
                        elif os.path.isdir(file_path):
                            shutil.rmtree(file_path)
                        removed_count += 1
                        del self.changes["files"][file_path]
                except Exception as e:
                    print(f"Error removing {file_path}: {e}")
        
        # Remove registry changes
        if "registry" in self.changes:
            for reg_path, info in list(self.changes["registry"].items()):
                try:
                    parts = reg_path.split("\\", 1)
                    if len(parts) >= 2:
                        hkey_str, key_path = parts
                        
                        # Convert string HKEY to actual HKEY
                        hkey = None
                        if "HKEY_CURRENT_USER" in hkey_str:
                            hkey = winreg.HKEY_CURRENT_USER
                        elif "HKEY_LOCAL_MACHINE" in hkey_str:
                            hkey = winreg.HKEY_LOCAL_MACHINE
                        
                        if hkey and info["type"] == "registry_value":
                            # Delete registry value
                            key_path, value_name = key_path.rsplit("\\", 1)
                            key = winreg.OpenKey(hkey, key_path, 0, winreg.KEY_WRITE)
                            winreg.DeleteValue(key, value_name)
                            winreg.CloseKey(key)
                            removed_count += 1
                            del self.changes["registry"][reg_path]
                        elif hkey and info["type"] == "registry_key":
                            # Delete registry key
                            winreg.DeleteKey(hkey, key_path)
                            removed_count += 1
                            del self.changes["registry"][reg_path]
                except Exception as e:
                    print(f"Error removing registry entry {reg_path}: {e}")
        
        # Save changes after removal
        self.save_changes()
        
        return removed_count


    def _is_kiro_related_change(self, path):
        """Check if a file change is likely related to Kiro even if not in the main Kiro folder."""
        # Check for common patterns in Kiro installation
        kiro_indicators = [
            'kiro',
            'kiro.exe',
            'kiro_data',
            'kiro_config',
            'kiro_cache'
        ]
        
        # Check filename and parent directories
        path_lower = path.lower()
        filename = os.path.basename(path_lower)
        
        # Direct filename match
        for indicator in kiro_indicators:
            if indicator in filename:
                return True
        
        # Check if this is a new file in a monitored directory during Kiro installation
        if self.is_monitoring:
            # If we're actively monitoring and see changes in Programs folder,
            # it's likely related to the application we're monitoring
            if 'programs' in path_lower:
                return True
                
            # For C: drive monitoring, we need to be more selective
            # Only include changes that are likely related to Kiro
            if path_lower.startswith('c:\\'):
                # Check for common installation patterns
                if any(pattern in path_lower for pattern in ['\\temp\\', '\\downloads\\', '\\appdata\\']):
                    return True
                    
                # Check for new executables or libraries that might be related
                if filename.endswith(('.exe', '.dll', '.sys', '.dat', '.config', '.json')):
                    return True
            
        return False


class AppFileEventHandler(FileSystemEventHandler):
    def __init__(self, monitor):
        self.monitor = monitor
        
    def on_created(self, event):
        self.monitor.record_file_change(event)
        
    def on_deleted(self, event):
        self.monitor.record_file_change(event)
        
    def on_modified(self, event):
        self.monitor.record_file_change(event)
        
    def on_moved(self, event):
        self.monitor.record_file_change(event)


class MonitorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        
        self.title("C-Monitor App")
        self.geometry("900x700")
        self.configure(bg="#f0f0f0")
        
        # Configure styles
        self.style = ttk.Style()
        self.style.theme_use("clam")
        
        # Configure custom styles
        self.style.configure("TFrame", background="#f0f0f0")
        self.style.configure("TLabelFrame", background="#f0f0f0", foreground="#333333")
        self.style.configure("TButton", padding=6, relief="flat", background="#4a6fa5", foreground="white")
        self.style.map("TButton", background=[("active", "#3a5a80")])
        self.style.configure("TLabel", background="#f0f0f0", foreground="#333333")
        self.style.configure("Treeview", background="white", foreground="#333333", fieldbackground="white")
        self.style.configure("Treeview.Heading", background="#4a6fa5", foreground="white")
        
        self.monitor = None
        self.create_widgets()
    
    def create_widgets(self):
        # Main frame with padding
        main_frame = ttk.Frame(self, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Header frame
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Title
        title_label = ttk.Label(header_frame, text="C-Monitor Application", font=("Segoe UI", 18, "bold"))
        title_label.pack(side=tk.LEFT)
        
        # Status indicator
        self.status_var = tk.StringVar(value="Ready")
        status_frame = ttk.Frame(header_frame)
        status_frame.pack(side=tk.RIGHT)
        
        self.status_indicator = tk.Canvas(status_frame, width=20, height=20, bg="#f0f0f0", highlightthickness=0)
        self.status_indicator.create_oval(5, 5, 15, 15, fill="#808080", outline="#808080", tags="indicator")
        self.status_indicator.pack(side=tk.LEFT, padx=(0, 10))
        
        status_label = ttk.Label(status_frame, textvariable=self.status_var, font=("Segoe UI", 10))
        status_label.pack(side=tk.LEFT)
        
        # App selection frame
        app_frame = ttk.LabelFrame(main_frame, text="Target Application", padding="10")
        app_frame.pack(fill=tk.X, pady=(0, 15))
        
        app_input_frame = ttk.Frame(app_frame)
        app_input_frame.pack(fill=tk.X)
        
        ttk.Label(app_input_frame, text="Application Name:", font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 10))
        
        self.app_name_var = tk.StringVar(value="Kiro")
        self.app_name_entry = ttk.Entry(app_input_frame, textvariable=self.app_name_var, width=30, font=("Segoe UI", 10))
        self.app_name_entry.pack(side=tk.LEFT, padx=(0, 10))
        
        # Quick select buttons
        quick_select_frame = ttk.Frame(app_frame)
        quick_select_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Label(quick_select_frame, text="Quick Select:", font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=(0, 10))
        
        kiro_button = ttk.Button(quick_select_frame, text="Kiro", width=12, command=lambda: self.app_name_var.set("Kiro"))
        kiro_button.pack(side=tk.LEFT, padx=(0, 5))
        
        # Control buttons frame
        control_frame = ttk.LabelFrame(main_frame, text="Controls", padding="10")
        control_frame.pack(fill=tk.X, pady=(0, 15))
        
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(fill=tk.X)
        
        # First row of buttons
        row1_frame = ttk.Frame(button_frame)
        row1_frame.pack(fill=tk.X, pady=(0, 5))
        
        self.start_button = ttk.Button(row1_frame, text="▶ Start Monitoring", command=self.start_monitoring)
        self.start_button.pack(side=tk.LEFT, padx=(0, 5))
        
        self.stop_button = ttk.Button(row1_frame, text="⏹ Stop Monitoring", command=self.stop_monitoring, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=(0, 5))
        
        self.remove_button = ttk.Button(row1_frame, text="🗑 Remove All Changes", command=self.remove_changes)
        self.remove_button.pack(side=tk.LEFT, padx=(0, 5))
        
        self.delete_created_button = ttk.Button(row1_frame, text="❌ Delete Created Files", command=self.delete_created_files)
        self.delete_created_button.pack(side=tk.LEFT, padx=(0, 5))
        
        # Second row of buttons
        row2_frame = ttk.Frame(button_frame)
        row2_frame.pack(fill=tk.X)
        
        self.restore_changes_button = ttk.Button(row2_frame, text="🔄 Restore Changes", command=self.restore_changes)
        self.restore_changes_button.pack(side=tk.LEFT, padx=(0, 5))
        
        self.reset_kiro_button = ttk.Button(row2_frame, text="🔄 Reset Kiro Files", command=self.reset_kiro_files)
        self.reset_kiro_button.pack(side=tk.LEFT, padx=(0, 5))
        
        self.uninstall_kiro_button = ttk.Button(row2_frame, text="🧨 Uninstall Kiro", command=self.uninstall_kiro)
        self.uninstall_kiro_button.pack(side=tk.LEFT, padx=(0, 5))
        
        # Changes display
        changes_frame = ttk.LabelFrame(main_frame, text="Detected Changes", padding="10")
        changes_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
        
        # Create treeview with scrollbars
        tree_container = ttk.Frame(changes_frame)
        tree_container.pack(fill=tk.BOTH, expand=True)
        
        self.tree = ttk.Treeview(tree_container, columns=("Path", "Type", "Timestamp"), show="headings", height=12)
        self.tree.heading("Path", text="Path")
        self.tree.heading("Type", text="Type")
        self.tree.heading("Timestamp", text="Timestamp")
        
        self.tree.column("Path", width=400)
        self.tree.column("Type", width=120)
        self.tree.column("Timestamp", width=150)
        
        # Add scrollbars
        vsb = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        
        # Grid layout for treeview and scrollbars
        self.tree.grid(column=0, row=0, sticky='nsew')
        vsb.grid(column=1, row=0, sticky='ns')
        hsb.grid(column=0, row=1, sticky='ew')
        
        tree_container.grid_columnconfigure(0, weight=1)
        tree_container.grid_rowconfigure(0, weight=1)
        
        # Path selection frame
        path_frame = ttk.LabelFrame(main_frame, text="Monitored Paths", padding="10")
        path_frame.pack(fill=tk.X)
        
        path_input_frame = ttk.Frame(path_frame)
        path_input_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.path_var = tk.StringVar()
        path_entry = ttk.Entry(path_input_frame, textvariable=self.path_var, width=50, font=("Segoe UI", 10))
        path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        
        browse_button = ttk.Button(path_input_frame, text="📁 Add Path", command=self.add_path)
        browse_button.pack(side=tk.LEFT, padx=(0, 5))
        
        # Paths listbox
        paths_container = ttk.Frame(path_frame)
        paths_container.pack(fill=tk.BOTH, expand=True)
        
        self.paths_listbox = tk.Listbox(paths_container, height=4, font=("Segoe UI", 9))
        self.paths_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        paths_scrollbar = ttk.Scrollbar(paths_container, orient="vertical", command=self.paths_listbox.yview)
        paths_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.paths_listbox.config(yscrollcommand=paths_scrollbar.set)
        
        remove_path_button = ttk.Button(path_frame, text="🗑 Remove Selected Path", command=self.remove_path)
        remove_path_button.pack(pady=(10, 0))
        
        # Footer frame
        footer_frame = ttk.Frame(main_frame)
        footer_frame.pack(fill=tk.X, pady=(20, 0))
        
        # Developer info
        dev_label = ttk.Label(
            footer_frame, 
            text="Designed and Developed by Elnakieb | ahmedelnakieb95@gmail.com | © 2024",
            font=("Segoe UI", 9),
            foreground="#666666"
        )
        dev_label.pack(side=tk.LEFT)
        
        # License info
        license_label = ttk.Label(
            footer_frame,
            text="MIT License",
            font=("Segoe UI", 9),
            foreground="#666666"
        )
        license_label.pack(side=tk.RIGHT)
        
        # Update the UI periodically
        self.after(1000, self.update_ui)
    
    def update_status_indicator(self, status):
        """Update the status indicator color"""
        colors = {
            "ready": "#808080",      # Gray
            "monitoring": "#4CAF50", # Green
            "stopped": "#808080",    # Gray
            "processing": "#FFC107"  # Yellow
        }
        
        color = colors.get(status, "#808080")
        self.status_indicator.delete("indicator")
        self.status_indicator.create_oval(5, 5, 15, 15, fill=color, outline=color, tags="indicator")
    
    def add_path(self):
        path = self.path_var.get().strip()
        
        if not path:
            path = filedialog.askdirectory(title="Select Directory to Monitor")
        
        if path and os.path.exists(path) and os.path.isdir(path):
            if self.monitor and path not in self.monitor.target_paths:
                self.monitor.target_paths.append(path)
                self.update_paths_list()
                self.path_var.set("")
        else:
            messagebox.showerror("Error", "Invalid directory path")
    
    def remove_path(self):
        if not self.monitor:
            return
            
        selected = self.paths_listbox.curselection()
        if selected:
            index = selected[0]
            if index < len(self.monitor.target_paths):
                del self.monitor.target_paths[index]
                self.update_paths_list()
    
    def update_paths_list(self):
        self.paths_listbox.delete(0, tk.END)
        
        if self.monitor:
            for path in self.monitor.target_paths:
                self.paths_listbox.insert(tk.END, path)
    
    def start_monitoring(self):
        app_name = self.app_name_var.get().strip()
        
        if not app_name:
            messagebox.showerror("Error", "Please enter an application name")
            return
        
        # Update status indicator
        self.update_status_indicator("processing")
        self.status_var.set("Starting monitoring...")
        self.update()
        
        # Create or update monitor
        if self.monitor is None:
            self.monitor = FileChangeMonitor(app_name)
        else:
            self.monitor.target_app_name = app_name
            self.monitor.changes_file = f"{app_name}_changes.json"
            self.monitor.load_changes()
        
        # Update paths list
        self.update_paths_list()
        
        # Start monitoring
        self.monitor.start_monitoring()
        
        # Update UI
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.status_var.set(f"Monitoring {app_name}")
        self.update_status_indicator("monitoring")
        
        # Update changes display
        self.update_changes_display()
    
    def stop_monitoring(self):
        if self.monitor:
            # Update status indicator
            self.update_status_indicator("processing")
            self.status_var.set("Stopping monitoring...")
            self.update()
            
            self.monitor.stop_monitoring()
        
        # Update UI
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.status_var.set("Monitoring stopped")
        self.update_status_indicator("stopped")
    
    def remove_changes(self):
        if not self.monitor:
            messagebox.showerror("Error", "No monitoring session active")
            return
        
        result = messagebox.askyesno(
            "Confirm Removal", 
            "Are you sure you want to remove all detected changes? This will delete files and registry entries."
        )
        
        if result:
            # Update status indicator
            self.update_status_indicator("processing")
            self.status_var.set("Removing all changes...")
            self.update()
            
            # Stop monitoring first
            was_monitoring = self.monitor.is_monitoring
            if was_monitoring:
                self.monitor.stop_monitoring()
            
            # Remove changes
            removed_count = self.monitor.remove_all_changes()
            
            # Update UI
            self.update_changes_display()
            self.status_var.set(f"Removed {removed_count} changes")
            self.update_status_indicator("ready" if not was_monitoring else "monitoring")
            
            # Restart monitoring if it was active
            if was_monitoring:
                self.monitor.start_monitoring()
                self.status_var.set(f"Removed {removed_count} changes. Monitoring resumed.")
                self.update_status_indicator("monitoring")
    
    def update_changes_display(self):
        # Clear current display
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        if not self.monitor:
            return
        
        # Add file changes
        if "files" in self.monitor.changes:
            for path, info in self.monitor.changes["files"].items():
                self.tree.insert("", tk.END, values=(path, f"File: {info['type']}", info["timestamp"]))
        
        # Add registry changes
        if "registry" in self.monitor.changes:
            for path, info in self.monitor.changes["registry"].items():
                self.tree.insert("", tk.END, values=(path, f"Registry: {info['type']}", info["timestamp"]))
    
    def update_ui(self):
        # Update changes display periodically if monitoring
        if self.monitor and self.monitor.is_monitoring:
            self.update_changes_display()
        
        # Schedule next update
        self.after(5000, self.update_ui)
    
    def delete_created_files(self):
        """Delete only created files (not modified or deleted files)"""
        if not self.monitor:
            messagebox.showerror("Error", "No monitoring session active")
            return
        
        result = messagebox.askyesno(
            "Confirm Deletion", 
            "Are you sure you want to delete all created files? This will only delete newly created files, not modified or deleted files."
        )
        
        if result:
            # Update status indicator
            self.update_status_indicator("processing")
            self.status_var.set("Deleting created files...")
            self.update()
            
            # Stop monitoring first
            was_monitoring = self.monitor.is_monitoring
            if was_monitoring:
                self.monitor.stop_monitoring()
            
            deleted_count = 0
            
            # Delete only created files
            if "files" in self.monitor.changes:
                for file_path, info in list(self.monitor.changes["files"].items()):
                    try:
                        if info["type"] == "created" and os.path.exists(file_path):
                            if os.path.isfile(file_path):
                                os.remove(file_path)
                                deleted_count += 1
                                del self.monitor.changes["files"][file_path]
                            elif os.path.isdir(file_path):
                                shutil.rmtree(file_path)
                                deleted_count += 1
                                del self.monitor.changes["files"][file_path]
                    except Exception as e:
                        print(f"Error deleting {file_path}: {e}")
            
            # Save changes after deletion
            self.monitor.save_changes()
            
            # Update UI
            self.update_changes_display()
            self.status_var.set(f"Deleted {deleted_count} created files")
            self.update_status_indicator("ready" if not was_monitoring else "monitoring")
            
            # Restart monitoring if it was active
            if was_monitoring:
                self.monitor.start_monitoring()
                self.status_var.set(f"Deleted {deleted_count} created files. Monitoring resumed.")
                self.update_status_indicator("monitoring")
    
    def restore_changes(self):
        """Restore changes to default state (attempt to revert changes)"""
        if not self.monitor:
            messagebox.showerror("Error", "No monitoring session active")
            return
        
        result = messagebox.askyesno(
            "Confirm Restoration", 
            "Are you sure you want to restore changes to default? This will attempt to revert all changes:\n"
            "- Delete created files\n"
            "- Restore deleted files (if backup exists)\n"
            "- Revert modified files (if backup exists)\n"
            "- Restore registry entries (if backup exists)"
        )
        
        if result:
            # Update status indicator
            self.update_status_indicator("processing")
            self.status_var.set("Restoring changes...")
            self.update()
            
            # Stop monitoring first
            was_monitoring = self.monitor.is_monitoring
            if was_monitoring:
                self.monitor.stop_monitoring()
            
            restored_count = 0
            
            # For this implementation, we'll focus on deleting created files
            # A full restoration would require backups which aren't implemented in this version
            if "files" in self.monitor.changes:
                for file_path, info in list(self.monitor.changes["files"].items()):
                    try:
                        # Delete created files
                        if info["type"] == "created" and os.path.exists(file_path):
                            if os.path.isfile(file_path):
                                os.remove(file_path)
                                restored_count += 1
                                del self.monitor.changes["files"][file_path]
                            elif os.path.isdir(file_path):
                                shutil.rmtree(file_path)
                                restored_count += 1
                                del self.monitor.changes["files"][file_path]
                                
                        # For deleted files, we can't restore without backups
                        # For modified files, we can't restore without backups
                    except Exception as e:
                        print(f"Error restoring {file_path}: {e}")
            
            # For registry changes, we can only remove created entries
            # We can't restore deleted or modified registry entries without backups
            if "registry" in self.monitor.changes:
                for reg_path, info in list(self.monitor.changes["registry"].items()):
                    try:
                        if info["type"] == "registry_key" or info["type"] == "registry_value":
                            parts = reg_path.split("\\", 1)
                            if len(parts) >= 2:
                                hkey_str, key_path = parts
                                
                                # Convert string HKEY to actual HKEY
                                hkey = None
                                if "HKEY_CURRENT_USER" in hkey_str:
                                    hkey = winreg.HKEY_CURRENT_USER
                                elif "HKEY_LOCAL_MACHINE" in hkey_str:
                                    hkey = winreg.HKEY_LOCAL_MACHINE
                                
                                if hkey and info["type"] == "registry_value":
                                    # Delete registry value
                                    key_path, value_name = key_path.rsplit("\\", 1)
                                    key = winreg.OpenKey(hkey, key_path, 0, winreg.KEY_WRITE)
                                    winreg.DeleteValue(key, value_name)
                                    winreg.CloseKey(key)
                                    restored_count += 1
                                    del self.monitor.changes["registry"][reg_path]
                                elif hkey and info["type"] == "registry_key":
                                    # Delete registry key
                                    winreg.DeleteKey(hkey, key_path)
                                    restored_count += 1
                                    del self.monitor.changes["registry"][reg_path]
                    except Exception as e:
                        print(f"Error restoring registry entry {reg_path}: {e}")
            
            # Save changes after restoration
            self.monitor.save_changes()
            
            # Update UI
            self.update_changes_display()
            self.status_var.set(f"Restored {restored_count} changes to default state")
            self.update_status_indicator("ready" if not was_monitoring else "monitoring")
            
            # Restart monitoring if it was active
            if was_monitoring:
                self.monitor.start_monitoring()
                self.status_var.set(f"Restored {restored_count} changes to default state. Monitoring resumed.")
                self.update_status_indicator("monitoring")
            
            messagebox.showinfo("Restoration Complete", f"Restored {restored_count} changes to default state.\n\nNote: Full restoration requires backups which are not implemented in this version.")

    def reset_kiro_files(self):
        """Dedicated method to remove all Kiro-related files and folders"""
        result = messagebox.askyesno(
            "Confirm Reset", 
            "Are you sure you want to remove all Kiro files and folders? This will delete:\n"
            "- All detected Kiro-related files\n"
            "- C:\\Users\\pc\\AppData\\Roaming\\Kiro folder\n"
            "- All Kiro folders in AppData\\Local and other locations"
        )
        
        if result:
            # Update status indicator
            self.update_status_indicator("processing")
            self.status_var.set("Resetting Kiro files...")
            self.update()
            
            # Stop monitoring first if active
            was_monitoring = False
            if self.monitor and self.monitor.is_monitoring:
                was_monitoring = True
                self.monitor.stop_monitoring()
            
            kiro_files_count = 0
            
            # Define all possible Kiro directories to remove
            kiro_directories = [
                os.path.join(os.environ.get('APPDATA', ''), 'Kiro'),  # C:\Users\pc\AppData\Roaming\Kiro
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Kiro'),  # C:\Users\pc\AppData\Local\Kiro
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Kiro'),  # Local Programs
                os.path.join(os.environ.get('PROGRAMDATA', ''), 'Kiro'),  # ProgramData
                os.path.join(os.environ.get('PROGRAMFILES', 'C:\\Program Files'), 'Kiro'),
                os.path.join(os.environ.get('PROGRAMFILES(X86)', 'C:\\Program Files (x86)'), 'Kiro'),
                os.path.join(os.environ.get('TEMP', ''), 'Kiro'),  # Temp folder
                os.path.join(os.environ.get('TMP', ''), 'Kiro'),   # Temp folder alternative
            ]
            
            # Remove all Kiro directories and their contents
            for dir_path in kiro_directories:
                try:
                    if os.path.exists(dir_path) and os.path.isdir(dir_path):
                        print(f"Removing directory: {dir_path}")
                        shutil.rmtree(dir_path)
                        kiro_files_count += 1
                        print(f"Successfully removed: {dir_path}")
                except Exception as e:
                    print(f"Error removing directory {dir_path}: {e}")
            
            # Remove detected Kiro files from monitoring
            if self.monitor and "files" in self.monitor.changes:
                for file_path, info in list(self.monitor.changes["files"].items()):
                    try:
                        if self.monitor._is_kiro_related_change(file_path) and info["type"] in ["created", "modified", "moved_to"]:
                            if os.path.exists(file_path):
                                if os.path.isfile(file_path):
                                    os.remove(file_path)
                                    kiro_files_count += 1
                                elif os.path.isdir(file_path):
                                    shutil.rmtree(file_path)
                                    kiro_files_count += 1
                            del self.monitor.changes["files"][file_path]
                    except Exception as e:
                        print(f"Error removing {file_path}: {e}")
            
            # Search for any remaining Kiro files in C: drive
            try:
                self._search_and_remove_kiro_files_in_c_drive()
                kiro_files_count += 1
            except Exception as e:
                print(f"Error searching C: drive: {e}")
            
            # Save changes after removal
            if self.monitor:
                self.monitor.save_changes()
            
            # Update UI
            if self.monitor:
                self.update_changes_display()
            self.status_var.set(f"Reset complete: Removed {kiro_files_count} Kiro files/folders")
            self.update_status_indicator("ready" if not was_monitoring else "monitoring")
            
            # Restart monitoring if it was active
            if was_monitoring and self.monitor:
                self.monitor.start_monitoring()
                self.status_var.set(f"Reset complete: Removed {kiro_files_count} Kiro files/folders. Monitoring resumed.")
                self.update_status_indicator("monitoring")
            
            messagebox.showinfo("Reset Complete", f"Successfully removed {kiro_files_count} Kiro files and folders.")

    def _search_and_remove_kiro_files_in_c_drive(self):
        """Search for and remove any remaining Kiro files in C: drive"""
        removed_count = 0
        
        # Common locations where Kiro files might be found
        search_locations = [
            "C:\\Users",
            "C:\\ProgramData", 
            "C:\\Temp",
            "C:\\Windows\\Temp"
        ]
        
        for location in search_locations:
            if os.path.exists(location):
                try:
                    for root, dirs, files in os.walk(location):
                        # Check directories
                        for dir_name in dirs[:]:  # Use slice to avoid modification during iteration
                            if 'kiro' in dir_name.lower():
                                dir_path = os.path.join(root, dir_name)
                                try:
                                    print(f"Removing Kiro directory: {dir_path}")
                                    shutil.rmtree(dir_path)
                                    removed_count += 1
                                    dirs.remove(dir_name)  # Don't recurse into removed directory
                                except Exception as e:
                                    print(f"Error removing directory {dir_path}: {e}")
                        
                        # Check files
                        for file_name in files:
                            if 'kiro' in file_name.lower():
                                file_path = os.path.join(root, file_name)
                                try:
                                    print(f"Removing Kiro file: {file_path}")
                                    os.remove(file_path)
                                    removed_count += 1
                                except Exception as e:
                                    print(f"Error removing file {file_path}: {e}")
                                    
                except Exception as e:
                    print(f"Error searching location {location}: {e}")
        
        return removed_count

    def uninstall_kiro(self):
        """Completely uninstall Kiro by removing all related files, folders, and registry entries"""
        result = messagebox.askyesno(
            "Confirm Uninstall", 
            "Are you sure you want to completely uninstall Kiro? This will remove:\n"
            "- All Kiro files and folders from all locations\n"
            "- C:\\Users\\pc\\AppData\\Roaming\\Kiro folder\n"
            "- All Kiro registry entries\n"
            "- All Kiro installation directories\n"
            "- All remaining Kiro files in C: drive"
        )
        
        if result:
            # Update status indicator
            self.update_status_indicator("processing")
            self.status_var.set("Uninstalling Kiro...")
            self.update()
            
            # Stop monitoring first if active
            was_monitoring = False
            if self.monitor and self.monitor.is_monitoring:
                was_monitoring = True
                self.monitor.stop_monitoring()
            
            kiro_files_count = 0
            
            # Define all possible Kiro directories to remove (comprehensive list)
            kiro_directories = [
                os.path.join(os.environ.get('APPDATA', ''), 'Kiro'),  # C:\Users\pc\AppData\Roaming\Kiro
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Kiro'),  # C:\Users\pc\AppData\Local\Kiro
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'Kiro'),  # Local Programs
                os.path.join(os.environ.get('PROGRAMDATA', ''), 'Kiro'),  # ProgramData
                os.path.join(os.environ.get('PROGRAMFILES', 'C:\\Program Files'), 'Kiro'),
                os.path.join(os.environ.get('PROGRAMFILES(X86)', 'C:\\Program Files (x86)'), 'Kiro'),
                os.path.join(os.environ.get('TEMP', ''), 'Kiro'),  # Temp folder
                os.path.join(os.environ.get('TMP', ''), 'Kiro'),   # Temp folder alternative
                # Additional common locations
                "C:\\Kiro",  # Root C: installation
                os.path.join(os.environ.get('USERPROFILE', ''), 'Kiro'),  # User profile
                os.path.join(os.environ.get('USERPROFILE', ''), 'Documents', 'Kiro'),  # Documents
                os.path.join(os.environ.get('USERPROFILE', ''), 'Desktop', 'Kiro'),  # Desktop
            ]
            
            # Remove all Kiro directories and their contents
            for dir_path in kiro_directories:
                try:
                    if os.path.exists(dir_path) and os.path.isdir(dir_path):
                        print(f"Removing directory: {dir_path}")
                        shutil.rmtree(dir_path)
                        kiro_files_count += 1
                        print(f"Successfully removed: {dir_path}")
                except Exception as e:
                    print(f"Error removing directory {dir_path}: {e}")
            
            # Remove detected Kiro files from monitoring
            if self.monitor and "files" in self.monitor.changes:
                for file_path, info in list(self.monitor.changes["files"].items()):
                    try:
                        if self.monitor._is_kiro_related_change(file_path) and os.path.exists(file_path):
                            if os.path.isfile(file_path):
                                os.remove(file_path)
                                kiro_files_count += 1
                            elif os.path.isdir(file_path):
                                shutil.rmtree(file_path)
                                kiro_files_count += 1
                            del self.monitor.changes["files"][file_path]
                    except Exception as e:
                        print(f"Error removing {file_path}: {e}")
            
            # Search for any remaining Kiro files in C: drive
            try:
                additional_removed = self._search_and_remove_kiro_files_in_c_drive()
                kiro_files_count += additional_removed
            except Exception as e:
                print(f"Error searching C: drive: {e}")
            
            # Remove all Kiro registry entries
            registry_count = 0
            if "registry" in self.monitor.changes:
                for reg_path, info in list(self.monitor.changes["registry"].items()):
                    try:
                        if "kiro" in reg_path.lower():
                            parts = reg_path.split("\\", 1)
                            if len(parts) >= 2:
                                hkey_str, key_path = parts
                                
                                # Convert string HKEY to actual HKEY
                                hkey = None
                                if "HKEY_CURRENT_USER" in hkey_str:
                                    hkey = winreg.HKEY_CURRENT_USER
                                elif "HKEY_LOCAL_MACHINE" in hkey_str:
                                    hkey = winreg.HKEY_LOCAL_MACHINE
                                
                                if hkey and info["type"] == "registry_value":
                                    # Delete registry value
                                    key_path, value_name = key_path.rsplit("\\", 1)
                                    key = winreg.OpenKey(hkey, key_path, 0, winreg.KEY_WRITE)
                                    winreg.DeleteValue(key, value_name)
                                    winreg.CloseKey(key)
                                    registry_count += 1
                                    del self.monitor.changes["registry"][reg_path]
                                elif hkey and info["type"] == "registry_key":
                                    # Delete registry key
                                    winreg.DeleteKey(hkey, key_path)
                                    registry_count += 1
                                    del self.monitor.changes["registry"][reg_path]
                    except Exception as e:
                        print(f"Error removing registry entry {reg_path}: {e}")
            
            # Additional registry locations to check and remove
            try:
                # Common registry locations for application data
                registry_locations = [
                    # Main application registry keys
                    (winreg.HKEY_CURRENT_USER, "Software\\Kiro"),
                    (winreg.HKEY_LOCAL_MACHINE, "Software\\Kiro"),
                    (winreg.HKEY_CURRENT_USER, "Software\\Classes\\Kiro"),
                    (winreg.HKEY_LOCAL_MACHINE, "Software\\Classes\\Kiro"),
                    
                    # File associations and protocols
                    (winreg.HKEY_CLASSES_ROOT, "Kiro"),
                    (winreg.HKEY_CLASSES_ROOT, "kiro"),
                    (winreg.HKEY_CLASSES_ROOT, ".kiro"),
                    
                    # Application settings
                    (winreg.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\Kiro.exe"),
                    (winreg.HKEY_LOCAL_MACHINE, "Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\Kiro.exe"),
                    
                    # Uninstall information
                    (winreg.HKEY_LOCAL_MACHINE, "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Kiro"),
                    (winreg.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Kiro"),
                    
                    # Run keys (autostart)
                    (winreg.HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Run\\Kiro"),
                    (winreg.HKEY_LOCAL_MACHINE, "Software\\Microsoft\\Windows\\CurrentVersion\\Run\\Kiro"),
                    
                    # Shell extensions
                    (winreg.HKEY_LOCAL_MACHINE, "Software\\Microsoft\\Windows\\CurrentVersion\\Shell Extensions\\Approved\\Kiro"),
                ]
                
                # Try to delete each registry location
                for hkey, key_path in registry_locations:
                    try:
                        self._delete_registry_key_recursive(hkey, key_path)
                        registry_count += 1
                    except Exception as e:
                        # Silently continue if a key doesn't exist
                        pass
                        
                # Also search for any keys containing "kiro" in their name
                self._search_and_delete_registry_keys_by_name(winreg.HKEY_CURRENT_USER, "Software", "kiro")
                self._search_and_delete_registry_keys_by_name(winreg.HKEY_LOCAL_MACHINE, "Software", "kiro")
                
            except Exception as e:
                print(f"Error removing additional registry entries: {e}")
            
            # Save changes after removal
            if self.monitor:
                self.monitor.save_changes()
            
            # Update UI
            if self.monitor:
                self.update_changes_display()
            self.status_var.set(f"Uninstalled Kiro: Removed {kiro_files_count} files/folders and {registry_count} registry entries")
            self.update_status_indicator("ready" if not was_monitoring else "monitoring")
            
            # Restart monitoring if it was active
            if was_monitoring and self.monitor:
                self.monitor.start_monitoring()
                self.status_var.set(f"Uninstalled Kiro: Removed {kiro_files_count} files/folders and {registry_count} registry entries. Monitoring resumed.")
                self.update_status_indicator("monitoring")
            
            messagebox.showinfo("Uninstall Complete", f"Successfully uninstalled Kiro:\n- Removed {kiro_files_count} files and folders\n- Removed {registry_count} registry entries")
    
    def _delete_registry_key_recursive(self, hkey, key_path):
        """Recursively delete a registry key and all its subkeys"""
        try:
            # Try to open the key first to check if it exists
            registry_key = winreg.OpenKey(hkey, key_path, 0, winreg.KEY_READ | winreg.KEY_WRITE)
            
            # Enumerate all subkeys and delete them recursively
            try:
                i = 0
                while True:
                    subkey_name = winreg.EnumKey(registry_key, 0)  # Always get the first one as they shift after deletion
                    self._delete_registry_key_recursive(hkey, f"{key_path}\\{subkey_name}")
            except WindowsError:
                # No more subkeys
                pass
            
            # Close the key before deleting it
            winreg.CloseKey(registry_key)
            
            # Delete the key itself
            winreg.DeleteKey(hkey, key_path)
            
            # Record this in changes
            if not hasattr(self.monitor, "changes") or "registry" not in self.monitor.changes:
                self.monitor.changes["registry"] = {}
            
            reg_path = f"{hkey}\\{key_path}"
            self.monitor.changes["registry"][reg_path] = {
                "timestamp": datetime.now().isoformat(),
                "type": "registry_key_deleted"
            }
            
        except WindowsError:
            # Key doesn't exist or can't be deleted
            pass
    
    def _search_and_delete_registry_keys_by_name(self, hkey, start_key, search_term):
        """Search for registry keys containing the search term and delete them"""
        deleted_count = 0
        try:
            # Open the starting key
            registry_key = winreg.OpenKey(hkey, start_key, 0, winreg.KEY_READ)
            
            # Get the number of subkeys
            subkey_count = winreg.QueryInfoKey(registry_key)[0]
            
            # Collect subkeys first (to avoid modification during iteration)
            subkeys = []
            for i in range(subkey_count):
                try:
                    subkey_name = winreg.EnumKey(registry_key, i)
                    subkeys.append(subkey_name)
                except WindowsError:
                    continue
            
            # Close the key
            winreg.CloseKey(registry_key)
            
            # Process each subkey
            for subkey_name in subkeys:
                # Check if this key contains the search term
                if search_term.lower() in subkey_name.lower():
                    # Delete this key and all its subkeys
                    try:
                        self._delete_registry_key_recursive(hkey, f"{start_key}\\{subkey_name}")
                        deleted_count += 1
                    except Exception as e:
                        print(f"Error deleting registry key {start_key}\\{subkey_name}: {e}")
                
                # Recursively search in this subkey
                deleted_count += self._search_and_delete_registry_keys_by_name(
                    hkey, f"{start_key}\\{subkey_name}", search_term
                )
                
        except WindowsError as e:
            # Key doesn't exist or can't be accessed
            pass
            
        return deleted_count


if __name__ == "__main__":
    app = MonitorApp()
    app.mainloop()