use std::{
    env, fs,
    os::unix::process::CommandExt,
    path::{Path, PathBuf},
    process::Command,
};
mod packages;
mod profile;
mod shared;
use profile::{save, Profile};
#[path = "../launch/plan.rs"]
mod plan;
#[path = "../runtime/mod.rs"]
mod runtime;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
fn setting(key: &str, fallback: &str) -> String {
    env::var(key)
        .ok()
        .filter(|s| !s.is_empty())
        .unwrap_or_else(|| fallback.into())
}
fn default_domain() -> String {
    setting("BENCH_DOMAIN_ID", "108")
}
fn valid_chars(s: &str) -> bool {
    s.bytes()
        .all(|c| c.is_ascii_alphanumeric() || b"_.-".contains(&c))
}
fn check_name(s: &str) -> Result<()> {
    if s.len() > 64 || !s.starts_with(|c: char| c.is_ascii_alphanumeric()) || !valid_chars(s) {
        return Err(format!("Invalid name: {s}").into());
    }
    Ok(())
}
fn main() {
    if let Err(e) = dispatch() {
        eprintln!("{e}");
        std::process::exit(2)
    }
}
fn dispatch() -> Result<()> {
    let exe = env::current_exe()?;
    let base = exe.parent().ok_or("Missing executable directory")?;
    let mut args = env::args();
    let argv0 = PathBuf::from(args.next().unwrap_or_default());
    let args: Vec<_> = args.collect();
    match argv0.file_name().and_then(|s| s.to_str()) {
        Some("run" | "run-portable") => runtime::run(base, &args, None),
        Some("run-plan") => plan::run(base, &args),
        _ => cli(base, &args),
    }
}
fn cli(base: &Path, args: &[String]) -> Result<()> {
    let (bundle, args) = shared::Bundle::parse(base, args)?;
    let app_base = bundle.as_ref().map_or(base, |b| b.root.as_path());
    let cfg = PathBuf::from(setting(
        "XDG_CONFIG_HOME",
        &format!("{}/.config", setting("HOME", "/tmp")),
    ));
    let cfg = ["ros4d", "rosd", "ross"]
        .into_iter()
        .map(|name| cfg.join(name))
        .find(|dir| dir.is_dir())
        .unwrap_or_else(|| cfg.join("ros4d"));
    let current_path = cfg.join("current");
    let mut current = fs::read_to_string(&current_path)
        .unwrap_or_default()
        .trim_end()
        .to_string();
    let mut it = args.iter().map(String::as_str);
    let mode = it.next().unwrap_or("");
    let mut add = false;
    let app = match mode {
        "pkg" => return packages::list(app_base, &args[1..]),
        "check" if bundle.is_some() && args.len() == 1 => {
            return runtime::check(base, bundle.as_ref().unwrap());
        }
        "pack" => {
            return Err(Command::new("/usr/bin/python3")
                .args(["-I", "-B", "-c", include_str!("pack.py")])
                .arg(base)
                .arg(env!("CARGO_PKG_VERSION"))
                .args(&args[1..])
                .exec()
                .into());
        }
        "use" if args.len() == 2 => {
            let name = &args[1];
            let mut p = Profile::load(&cfg, name)?;
            p.resolve(base)?;
            save(&cfg, &current_path, name)?;
            println!(
                "{name} domain={} rmw={} discovery={}",
                p.domain, p.rmw, p.scope
            );
            return Ok(());
        }
        "context" => match it.next() {
            Some("list") => {
                println!(
                    "  {:20} {:7} {:8} {:15} CONFIG",
                    "NAME", "DOMAIN", "RMW", "DISCOVERY"
                );
                let dir = cfg.join("contexts");
                if dir.is_dir() {
                    let mut names = fs::read_dir(dir)?
                        .map(|e| e.map(|f| f.path()))
                        .collect::<std::io::Result<Vec<_>>>()?;
                    names.sort();
                    for path in names.into_iter().filter(|p| p.is_file()) {
                        let name = path.file_name().unwrap().to_str().ok_or("Invalid name")?;
                        if name.starts_with('.') {
                            continue;
                        }
                        let p = Profile::load(&cfg, name)?;
                        let mark = if current == name { '*' } else { ' ' };
                        println!(
                            "{mark} {name:20} {:7} {:8} {:15} {}",
                            p.domain, p.rmw, p.scope, p.kind
                        );
                    }
                }
                return Ok(());
            }
            Some("add") => {
                add = true;
                it.next().ok_or("Expected context name")?
            }
            _ => return Err("Expected context list or add".into()),
        },
        "launch" | "freeze" => "launch",
        "run" => {
            let name = it.next().ok_or("Expected app or package")?;
            check_name(name)?;
            if app_base.join("app").join(name).is_file()
                && it.clone().next().is_none_or(|v| v.starts_with("-"))
            {
                name
            } else {
                let exe = it.next().ok_or_else(|| format!("Missing app: {name}"))?;
                check_name(exe)?;
                let target = app_base.join("app").join(exe);
                if !target.is_file()
                    || !["ros", "launch"].iter().any(|prefix| {
                        app_base
                            .join(prefix)
                            .join("lib")
                            .join(name)
                            .join(exe)
                            .canonicalize()
                            .is_ok_and(|path| path == target)
                    })
                {
                    return Err(format!("Unknown executable: {name}/{exe}").into());
                }
                exe
            }
        }
        "--version" => {
            println!("ros4d {}", env!("CARGO_PKG_VERSION"));
            return Ok(());
        }
        "" | "--help" => {
            print!("{}", include_str!("help.txt"));
            return Ok(());
        }
        _ => return Err("Unknown command, see ros4d --help".into()),
    };
    check_name(app)?;
    let (mut id, mut middleware, mut discovery, mut source) = (None, None, None, None);
    let mut rest = Vec::new();
    while let Some(opt) = it.next() {
        if mode == "run" && opt == "--ros-args" {
            rest.push(opt);
            rest.extend(it);
            break;
        }
        if opt == "--" {
            rest.extend(it);
            break;
        }
        if !opt.starts_with("--") {
            rest.push(opt);
            continue;
        }
        let mut value = || {
            it.next()
                .filter(|v| !v.is_empty())
                .ok_or_else(|| format!("Missing value for {opt}"))
        };
        match opt {
            "--domain" => id = Some(value()?),
            "--rmw" => middleware = Some(value()?),
            "--discovery" => discovery = Some(value()?),
            "--context" if !add => current = value()?.into(),
            "--dds-config" | "--dds-xml" | "--no-dds-config" | "--tag" => {
                if source.is_some() {
                    return Err("Choose only one DDS configuration".into());
                }
                source = Some(match opt {
                    "--dds-config" => (
                        "file",
                        env::current_dir()?
                            .join(value()?)
                            .to_str()
                            .ok_or("Invalid path")?
                            .to_owned(),
                    ),
                    "--dds-xml" => ("xml", value()?.into()),
                    "--tag" => ("tag", value()?.into()),
                    _ => ("none", String::new()),
                })
            }
            _ => {
                return Err(format!("Unknown option {opt} (use -- for application options)").into())
            }
        }
    }
    let mut p = if !add && !current.is_empty() {
        Profile::load(&cfg, &current)?
    } else {
        Profile {
            domain: default_domain(),
            rmw: if !base.join("cyclone").is_dir() && base.join("fast").is_dir() {
                "fast"
            } else {
                "cyclone"
            }
            .into(),
            scope: "localhost".into(),
            kind: "none".into(),
            data: String::new(),
        }
    };
    if let Some((kind, data)) = source {
        if kind == "tag" && p.domain == "auto" && id.is_none() {
            p.resolve(base)?;
        }
        p.kind = kind.into();
        p.data = data;
        if matches!(kind, "file" | "xml") {
            p.domain = "auto".into()
        } else if p.domain == "auto" {
            p.domain = default_domain()
        }
    }
    if let Some(v) = id {
        p.domain = v.into()
    }
    if let Some(v) = middleware {
        p.rmw = v.into()
    }
    if let Some(v) = discovery {
        p.scope = v.into()
    }
    if let Some(b) = &bundle {
        if middleware.is_some_and(|kind| kind != b.dds) {
            return Err(format!("This bundle requires --rmw {}", b.dds).into());
        }
        p.rmw.clone_from(&b.dds);
    }
    let saved = p.domain.clone();
    let uri = p.resolve(base)?;
    if add {
        if (id.is_none() && p.kind == "none") || !rest.is_empty() {
            return Err("Expected --domain N, --tag NAME or a DDS configuration".into());
        }
        return save(
            &cfg,
            &cfg.join("contexts").join(app),
            &format!("{saved} {} {} {}\n{}", p.rmw, p.scope, p.kind, p.data),
        );
    }
    let mut entry = "run";
    if app == "launch" {
        if mode == "freeze" {
            if rest.len() < 2 {
                return Err("Expected OUTPUT.ros4d and a launch file".into());
            }
            rest.insert(0, "--freeze");
        } else if rest
            .first()
            .is_some_and(|s| s.ends_with(".ros4d") || s.ends_with(".rosd") || s.ends_with(".ross"))
        {
            if rest.len() != 1 {
                return Err("Launch arguments are fixed at freeze time".into());
            }
            entry = "run-plan";
        }
        if let Some(b) = &bundle {
            if entry != "run" || !b.launch {
                return Err(
                    "Shared bundles require dynamic Launch and packing without --no-launch".into(),
                );
            }
        }
        if entry == "run" && (rest.is_empty() || !base.join("launch/launch-runner.py").is_file()) {
            return Err("Expected Launch bundle and a launch file".into());
        }
    } else if !app_base.join("app").join(app).is_file() {
        return Err(format!("Missing app: {app}").into());
    }
    if let Some(b) = bundle {
        let mut internal = vec![p.rmw.clone(), "--app".into(), app.to_string()];
        internal.extend(rest.into_iter().map(str::to_owned));
        return runtime::run(base, &internal, Some((&b, &p, &uri)));
    }
    let mut cmd = Command::new(base.join(entry));
    cmd.env("ROSS_CYCLONE_URI", uri)
        .env("BENCH_DOMAIN_ID", p.domain)
        .env("ROSS_DISCOVERY", p.scope.to_ascii_uppercase())
        .arg(p.rmw);
    if entry == "run" {
        cmd.args(["--app", app]);
    }
    Err(cmd.args(rest).exec().into())
}
