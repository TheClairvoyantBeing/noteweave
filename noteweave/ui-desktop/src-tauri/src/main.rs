// Prevents additional console window on Windows in release, do not remove!
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs;
use std::path::PathBuf;

#[tauri::command]
fn get_backend_port() -> Result<String, String> {
    // Resolve OS-specific application data directory for dynamic port lockfile
    let mut lockfile_path = PathBuf::new();
    if cfg!(target_os = "windows") {
        if let Ok(appdata) = std::env::var("APPDATA") {
            lockfile_path = PathBuf::from(appdata).join("NoteWeave").join("core.lock");
        } else {
            return Err("APPDATA environment variable not found".to_string());
        }
    } else {
        if let Ok(home) = std::env::var("HOME") {
            lockfile_path = PathBuf::from(home)
                .join(".local")
                .join("share")
                .join("noteweave")
                .join("core.lock");
        } else {
            return Err("HOME environment variable not found".to_string());
        }
    }

    if !lockfile_path.exists() {
        return Err("Core service lockfile not found. Is the backend service running?".to_string());
    }

    let port_str = fs::read_to_string(lockfile_path)
        .map_err(|e| format!("Failed to read lockfile: {}", e))?;
    
    Ok(port_str.trim().to_string())
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_backend_port])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
