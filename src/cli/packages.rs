use super::*;
use std::collections::BTreeSet;

// Report only packages available inside the bundle, even on a ROS build host.
pub fn list(base: &Path, args: &[String]) -> Result<()> {
    let (executables, filter) = match args {
        [cmd] if cmd == "list" => (false, None),
        [cmd] if cmd == "executables" => (true, None),
        [cmd, name] if cmd == "executables" => {
            check_name(name)?;
            (true, Some(name.as_str()))
        }
        _ => return Err("Expected pkg list or pkg executables [PACKAGE]".into()),
    };
    let mut rows = BTreeSet::new();
    let mut found = false;
    for prefix in ["ros", "launch", "cyclone", "fast"] {
        let root = base.join(prefix);
        let index = root.join("share/ament_index/resource_index/packages");
        if !index.is_dir() {
            continue;
        }
        for marker in fs::read_dir(index)? {
            let marker = marker?;
            let name = marker
                .file_name()
                .into_string()
                .map_err(|_| "Invalid package name")?;
            if filter.is_some_and(|f| f != name) {
                continue;
            }
            found = true;
            if !executables {
                rows.insert(name);
                continue;
            }
            let dir = root.join("lib").join(&name);
            if !dir.is_dir() {
                continue;
            }
            for file in fs::read_dir(dir)? {
                let file = file?;
                let target = base.join("app").join(file.file_name());
                if target.is_file() && file.path().canonicalize().is_ok_and(|v| v == target) {
                    rows.insert(format!("{} {}", name, file.file_name().to_string_lossy()));
                }
            }
        }
    }
    if !found && filter.is_some() {
        return Err("Unknown package in this bundle".into());
    }
    for row in rows {
        println!("{row}");
    }
    Ok(())
}
