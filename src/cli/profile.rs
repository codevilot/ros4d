use super::*;
use std::{io::Write, os::unix::fs::OpenOptionsExt, process::Stdio};

pub struct Profile {
    pub domain: String,
    pub rmw: String,
    pub scope: String,
    pub kind: String,
    pub data: String,
}
pub fn save(cfg: &Path, path: &Path, value: &str) -> Result<()> {
    fs::create_dir_all(cfg.join("contexts"))?;
    let tmp = cfg.join(format!(".new.{}", std::process::id()));
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&tmp)?;
    let result = writeln!(file, "{value}").and_then(|_| fs::rename(&tmp, path));
    if result.is_err() {
        let _ = fs::remove_file(tmp);
    }
    Ok(result?)
}
impl Profile {
    pub fn load(cfg: &Path, name: &str) -> Result<Self> {
        check_name(name)?;
        let data = fs::read_to_string(cfg.join("contexts").join(name))
            .map_err(|_| format!("Unknown context: {name}"))?;
        let (header, body) = data.split_once('\n').unwrap_or((&data, ""));
        let mut parts = header.split_whitespace();
        Ok(Self {
            domain: parts.next().ok_or("Invalid context")?.into(),
            rmw: parts.next().ok_or("Missing RMW")?.into(),
            scope: parts.next().ok_or("Missing discovery")?.into(),
            kind: parts.next().unwrap_or("none").into(),
            data: body.trim_end_matches('\n').into(),
        })
    }
    pub fn resolve(&mut self, base: &Path) -> Result<String> {
        let uri = if self.kind == "none" {
            String::new()
        } else {
            self.resolve_xml(base)?
        };
        if self
            .domain
            .parse::<u8>()
            .ok()
            .filter(|n| *n <= 232 && n.to_string() == self.domain)
            .is_none()
        {
            return Err("Domain must be 0..232".into());
        }
        if !matches!(self.rmw.as_str(), "cyclone" | "fast") {
            return Err("Choose cyclone or fast".into());
        }
        if !matches!(
            self.scope.as_str(),
            "localhost" | "subnet" | "system_default"
        ) {
            return Err("Choose localhost, subnet or system_default".into());
        }
        Ok(uri)
    }
    fn resolve_xml(&mut self, base: &Path) -> Result<String> {
        if self.rmw != "cyclone" {
            return Err(
                "Cyclone settings require --rmw cyclone; use --no-dds-config to clear them".into(),
            );
        }
        let data = &self.data;
        let xml = match self.kind.as_str() {
            "file" => {
                if data.contains(',') {
                    return Err("Commas in Cyclone file paths are unsupported".into());
                }
                fs::read_to_string(data)?
            }
            "xml" => data.clone(),
            "tag" if (1..=128).contains(&data.len()) && valid_chars(data) => {
                format!(
                    r#"<CycloneDDS><Domain Id="any"><Discovery><Tag>{data}</Tag></Discovery></Domain></CycloneDDS>"#
                )
            }
            _ => return Err("Invalid DDS source or tag".into()),
        };
        let mut child = Command::new(base.join("system/ld-linux-x86-64.so.2"))
            .arg("--library-path")
            .arg(base.join("system"))
            .arg(base.join("dds-domain"))
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let written = child.stdin.take().unwrap().write_all(xml.as_bytes());
        let out = child.wait_with_output()?;
        written?;
        if !out.status.success() {
            return Err("Invalid DDS XML".into());
        }
        let ids = String::from_utf8(out.stdout)?;
        if self.domain == "auto" {
            self.domain = match ids.trim() {
                "any" => default_domain(),
                s if s.contains('\n') => {
                    return Err("Multiple Domain entries: select one with --domain N".into())
                }
                s => s.into(),
            };
        }
        if !ids.lines().any(|id| id == "any" || id == self.domain) {
            return Err(format!("Domain {} does not match the DDS XML", self.domain).into());
        }
        Ok(if self.kind == "file" {
            format!("file://{data}")
        } else {
            xml
        })
    }
}
