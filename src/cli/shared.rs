use super::*;

pub struct Bundle {
    pub root: PathBuf,
    pub dds: String,
    pub launch: bool,
    pub plugins: Vec<String>,
    pub libraries: Vec<PathBuf>,
}

fn directory(value: &str) -> Result<PathBuf> {
    let path = fs::canonicalize(value).map_err(|err| format!("Directory {value}: {err}"))?;
    if value.is_empty() || !path.is_dir() || path.to_string_lossy().contains([':', ';']) {
        return Err(format!("Invalid library search directory: {value}").into());
    }
    Ok(path)
}

impl Bundle {
    pub fn parse<'a>(base: &Path, args: &'a [String]) -> Result<(Option<Self>, &'a [String])> {
        if args.first().map(String::as_str) != Some("--bundle") {
            return Ok((None, args));
        }
        let root = directory(args.get(1).ok_or("Expected a shared bundle directory")?)?;
        let meta = fs::read_to_string(root.join("ros4d.shared")).map_err(|_| {
            "Missing ros4d.shared. Use pack --shared to create an application bundle"
        })?;
        let parts: Vec<_> = meta.split_whitespace().collect();
        let [version, dds @ ("fast" | "cyclone"), launch @ ("launch" | "run"), plugins @ ..] =
            parts.as_slice()
        else {
            return Err("Invalid ros4d.shared manifest".into());
        };
        if plugins.iter().any(|s| {
            !s.starts_with("lib")
                || !s.contains(".so")
                || !s
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || b"_.+-".contains(&c))
        }) {
            return Err("Invalid plugin filename in ros4d.shared".into());
        }
        if *version != env!("CARGO_PKG_VERSION") {
            return Err(format!(
                "Bundle requires ROS4D {version}, installed {}",
                env!("CARGO_PKG_VERSION")
            )
            .into());
        }
        let rmw = if *dds == "fast" {
            "librmw_fastrtps_cpp.so"
        } else {
            "librmw_cyclonedds_cpp.so"
        };
        if !base.join("runtime.list").is_file() || !base.join(dds).join(rmw).is_file() {
            return Err(format!("Install a ROS4D runtime with {dds} support").into());
        }
        if !root.join("app").is_dir() || !root.join("ros").is_dir() {
            return Err("Incomplete shared bundle".into());
        }
        let mut rest = &args[2..];
        let mut libraries = Vec::new();
        while rest.first().map(String::as_str) == Some("--lib-dir") {
            let path = rest.get(1).ok_or("Expected a directory after --lib-dir")?;
            if !Path::new(path).is_absolute() {
                return Err("--lib-dir requires an absolute path".into());
            }
            libraries.push(directory(path)?);
            rest = &rest[2..];
        }
        if !matches!(
            rest.first().map(String::as_str),
            Some("run" | "pkg" | "launch" | "check")
        ) {
            return Err("Expected run, launch, pkg or check after --bundle".into());
        }
        Ok((
            Some(Self {
                root,
                dds: dds.to_string(),
                launch: *launch == "launch",
                plugins: plugins.iter().map(|s| s.to_string()).collect(),
                libraries,
            }),
            rest,
        ))
    }
}
