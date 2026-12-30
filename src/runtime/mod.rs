use super::*;
pub fn run(base: &Path, args: &[String]) -> Result<()> {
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
    let mut libs = prefixes.clone();
    libs.push(base.join("system"));
    let mut cmd = Command::new(base.join("system/ld-linux-x86-64.so.2"));
    let launch = base.join("launch");
    let python = launch.join("bin/python3.12");
    if app == "launch" {
        prefixes.insert(0, launch.clone());
        libs.insert(0, launch.join("lib"));
    }
    let paths = env::join_paths(libs)?;
    cmd.arg("--inhibit-cache").arg("--library-path").arg(&paths);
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
        cmd.arg(launch.join("launch-runner.py"));
    } else {
        cmd.arg(base.join("app").join(app));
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
    if kind == "cyclone" {
        if let Ok(uri) = env::var("ROSS_CYCLONE_URI") {
            if !uri.is_empty() {
                cmd.env("CYCLONEDDS_URI", uri);
            }
        }
    }
    cmd.env("RMW_IMPLEMENTATION", rmw)
        .env("AMENT_PREFIX_PATH", env::join_paths(prefixes)?)
        .env("LD_LIBRARY_PATH", paths)
        .env(
            "ROS_AUTOMATIC_DISCOVERY_RANGE",
            setting("ROSS_DISCOVERY", "LOCALHOST"),
        )
        .env("ROS_DOMAIN_ID", default_domain());
    Err(cmd.args(rest).exec().into())
}
