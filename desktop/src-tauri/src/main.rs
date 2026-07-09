// Prevents additional console window on Windows in release builds.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs;
use std::path::PathBuf;
use std::sync::OnceLock;
use tauri::Manager;
use tauri_plugin_shell::ShellExt;

// Global handle to the sidecar child process so it can be killed on exit.
static SIDECAR_PID: OnceLock<u32> = OnceLock::new();

/// Returns the path to the NoteWeave lockfile that the Python backend writes its port to.
fn get_lockfile_path() -> Result<PathBuf, String> {
    if cfg!(target_os = "windows") {
        std::env::var("APPDATA")
            .map(|p| PathBuf::from(p).join("NoteWeave").join("core.lock"))
            .map_err(|_| "APPDATA environment variable not set".to_string())
    } else {
        std::env::var("HOME")
            .map(|p| {
                PathBuf::from(p)
                    .join(".local")
                    .join("share")
                    .join("noteweave")
                    .join("core.lock")
            })
            .map_err(|_| "HOME environment variable not set".to_string())
    }
}

/// Reads the port number from the lockfile written by the Python backend after startup.
/// Retries up to 20 times with 500ms delays (~10 seconds total) before giving up.
#[tauri::command]
fn get_backend_port() -> Result<String, String> {
    const MAX_RETRIES: u32 = 20;
    const RETRY_DELAY_MS: u64 = 500;

    let lock_path = get_lockfile_path()?;

    // Wait for the sidecar backend to write its lockfile
    let mut attempt: u32 = 0;
    while attempt < MAX_RETRIES {
        assert!(attempt < MAX_RETRIES, "Retry count must not exceed maximum");
        if lock_path.exists() {
            let port = fs::read_to_string(&lock_path)
                .map_err(|e| format!("Failed to read lockfile: {}", e))?;
            let port = port.trim().to_string();
            assert!(!port.is_empty(), "Lockfile must not be empty");
            return Ok(port);
        }
        std::thread::sleep(std::time::Duration::from_millis(RETRY_DELAY_MS));
        attempt += 1;
    }

    Err(format!(
        "Backend did not start within {}ms. Check that noteweave-core is present in the bundle.",
        MAX_RETRIES as u64 * RETRY_DELAY_MS
    ))
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            // Spawn the Python backend sidecar immediately on launch.
            // The sidecar binary must be in src-tauri/binaries/ at build time.
            let sidecar_cmd = app
                .shell()
                .sidecar("noteweave-core")
                .map_err(|e| format!("Failed to prepare sidecar: {}", e))?;

            let (mut _rx, child) = sidecar_cmd
                .spawn()
                .map_err(|e| format!("Failed to spawn sidecar: {}", e))?;

            // Store PID for cleanup on exit
            let pid = child.pid();
            assert!(pid > 0, "Sidecar process ID must be positive");
            let _ = SIDECAR_PID.set(pid);

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_backend_port])
        .run(tauri::generate_context!())
        .expect("Error while running NoteWeave desktop application");
}
