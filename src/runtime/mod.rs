use super::*;
use shared::Bundle;

fn library_dirs(base: &Path, kind: &str, bundle: Option<&Bundle>) -> Vec<PathBuf> {
    let mut dirs = vec![base.join(kind)];
    if let Some(b) = bundle {
        dirs.push(b.root.join("ros"));
    }
    dirs.push(base.join("ros"));
    dirs.push(base.join("system"));
    if let Some(b) = bundle {
        dirs.extend(b.libraries.iter().cloned());
    }
    dirs
}

fn plugins(base: &Path, b: &Bundle) -> Result<Vec<PathBuf>> {
    let mut search = library_dirs(base, &b.dds, Some(b));
    search.extend([
        PathBuf::from("/usr/lib/x86_64-linux-gnu"),
        PathBuf::from("/usr/lib"),
    ]);
    b.plugins
        .iter()
        .map(|name| {
            search
                .iter()
                .map(|dir| dir.join(name))
                .find(|path| path.is_file())
                .ok_or_else(|| {
                    format!("Missing declared plugin {name}. Specify --lib-dir /absolute/path")
                        .into()
                })
        })
        .collect()
}

pub fn check(base: &Path, b: &Bundle) -> Result<()> {
    let paths = env::join_paths(library_dirs(base, &b.dds, Some(b)))?;
    let mut files = plugins(base, b)?;
    let mut apps = 0;
    for dir in ["app", "ros"] {
        for entry in fs::read_dir(b.root.join(dir))? {
            let file = entry?.path();
            if file.is_file() {
                if dir == "app" {
                    apps += 1;
                }
                files.push(file);
            }
        }
    }
    if apps == 0 {
        return Err("No executables in shared bundle".into());
    }
    files.sort();
    files.dedup();
    for file in &files {
        let result = Command::new(base.join("system/ld-linux-x86-64.so.2"))
            .env_clear()
            .arg("--library-path")
            .arg(&paths)
            .arg("--list")
            .arg(file)
            .output()?;
        if !result.status.success() {
            return Err(format!(
                "{}: {}\nInstall missing libraries or specify --lib-dir /absolute/path",
                file.display(),
                String::from_utf8_lossy(&result.stderr).trim()
            )
            .into());
        }
    }
    println!("Resolved startup dependencies for {} ELF files ({}). Undeclared runtime plugins are not checked.", files.len(), b.dds);
    Ok(())
}

pub fn run(base: &Path, args: &[String], shared: Option<(&Bundle, &Profile, &str)>) -> Result<()> {
    let (kind, mut rest) = args.split_first().ok_or("Expected cyclone or fast")?;
    let rmw = match kind.as_str() {
        "cyclone" => "rmw_cyclonedds_cpp",
        "fast" => "rmw_fastrtps_cpp",
        _ => return Err("Choose cyclone or fast".into()),
    };
    let app = match rest.first().map(String::as_str) {
        Some("--app") => {
            let a = rest.get(1).ok_or("Missing app")?;
            check_name(a)?;
            rest = &rest[2..];
            a
        }
        Some(
            a @ ("timer_lambda"
            | "two_node_pipeline"
            | "cyclic_pipeline"
            | "add_two_ints_client"
            | "add_two_ints_server"
            | "fibonacci_action_client"
            | "fibonacci_action_server"),
        ) => {
            rest = &rest[1..];
            a
        }
        _ => "bench",
    };
    let plugin = base.join(kind);
    if !plugin.join(format!("lib{rmw}.so")).is_file() {
        return Err(format!("Missing {}", plugin.display()).into());
    }
    let mut prefixes = vec![plugin, base.join("ros")];
    let overlay = shared.map(|(b, _, _)| b);
    if let Some(b) = overlay {
        plugins(base, b)?;
    }
    let app_dir = overlay.map_or(base, |b| b.root.as_path()).join("app");
    let mut libs = library_dirs(base, kind, overlay);
    if let Some(b) = overlay {
        prefixes.insert(0, b.root.join("ros"));
    }
    let mut cmd = Command::new(base.join("system/ld-linux-x86-64.so.2"));
    let launch = base.join("launch");
    let python = launch.join("bin/python3.12");
    if app == "launch" {
        prefixes.insert(usize::from(overlay.is_some()), launch.clone());
        libs.insert(0, launch.join("lib"));
    }
    let paths = env::join_paths(libs)?;
    if overlay.is_none() {
        cmd.arg("--inhibit-cache");
    }
    cmd.arg("--library-path").arg(&paths);
    if app == "launch" {
        if python.is_file() {
            cmd.arg(python)
                .args(["-P", "-s", "-S", "-B"])
                .env("PYTHONHOME", &launch);
            for k in ["PYTHONPATH", "PYTHONUSERBASE", "PYTHONSTARTUP"] {
                cmd.env_remove(k);
            }
        } else {
            cmd = Command::new("/usr/bin/python3.12");
            cmd.args(["-I", "-S", "-B"]);
        }
        cmd.env_remove("ROS4D_SHARED_APP");
        if overlay.is_some() {
            cmd.env("ROS4D_SHARED_APP", &app_dir);
        }
        cmd.arg(launch.join("launch-runner.py"));
    } else {
        cmd.arg(app_dir.join(app));
    }
    for k in [
        "CYCLONEDDS_URI",
        "FASTDDS_DEFAULT_PROFILES_FILE",
        "FASTRTPS_DEFAULT_PROFILES_FILE",
        "ROS_STATIC_PEERS",
        "ROS_LOCALHOST_ONLY",
        "ROSS_CYCLONE_URI",
    ] {
        cmd.env_remove(k);
    }
    let (domain, scope, uri) = match shared {
        Some((_, p, uri)) => (
            p.domain.clone(),
            p.scope.to_ascii_uppercase(),
            uri.to_owned(),
        ),
        None => (
            default_domain(),
            setting("ROSS_DISCOVERY", "LOCALHOST"),
            setting("ROSS_CYCLONE_URI", ""),
        ),
    };
    if kind == "cyclone" && !uri.is_empty() {
        cmd.env("CYCLONEDDS_URI", uri);
    }
    cmd.env("RMW_IMPLEMENTATION", rmw)
        .env("AMENT_PREFIX_PATH", env::join_paths(prefixes)?)
        .env("LD_LIBRARY_PATH", paths)
        .env("ROS_AUTOMATIC_DISCOVERY_RANGE", scope)
        .env("ROS_DOMAIN_ID", domain);
    Err(cmd.args(rest).exec().into())
}
