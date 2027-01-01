use super::*;
use std::{
    collections::HashMap,
    os::unix::process::ExitStatusExt,
    process::Child,
    time::{Duration, Instant},
};

// Block signals before inspecting children so an exit between try_wait and
// sigtimedwait stays pending. The plan runner is single-threaded and exits
// after the plan. Restore the original mask in every spawned node.
struct Signals {
    blocked: libc::sigset_t,
    original: libc::sigset_t,
}
impl Signals {
    fn block() -> Result<Self> {
        unsafe {
            let mut blocked = std::mem::zeroed();
            let mut original = std::mem::zeroed();
            libc::sigemptyset(&mut blocked);
            for sig in [libc::SIGCHLD, libc::SIGINT, libc::SIGTERM] {
                libc::sigaddset(&mut blocked, sig);
            }
            if libc::sigprocmask(libc::SIG_BLOCK, &blocked, &mut original) != 0 {
                return Err(std::io::Error::last_os_error().into());
            }
            Ok(Self { blocked, original })
        }
    }
    fn spawn(&self, cmd: &mut Command) -> std::io::Result<Child> {
        let original = self.original;
        unsafe {
            cmd.pre_exec(move || {
                if libc::sigprocmask(libc::SIG_SETMASK, &original, std::ptr::null_mut()) != 0 {
                    return Err(std::io::Error::last_os_error());
                }
                Ok(())
            });
        }
        cmd.spawn()
    }
    fn wait(&self, delay: Option<Duration>) -> Result<i32> {
        let timeout = delay.map(|d| libc::timespec {
            tv_sec: d.as_secs() as libc::time_t,
            tv_nsec: d.subsec_nanos().into(),
        });
        let sig = unsafe {
            libc::sigtimedwait(
                &self.blocked,
                std::ptr::null_mut(),
                timeout.as_ref().map_or(std::ptr::null(), |v| v),
            )
        };
        if sig < 0 {
            let err = std::io::Error::last_os_error();
            if !matches!(err.raw_os_error(), Some(libc::EAGAIN | libc::EINTR)) {
                return Err(err.into());
            }
        }
        Ok(sig)
    }
}
struct Jobs(Vec<(usize, Child)>);
impl Drop for Jobs {
    fn drop(&mut self) {
        for (_, child) in &mut self.0 {
            // These are unreaped direct children, so the PID cannot be reused.
            unsafe {
                libc::kill(child.id() as i32, libc::SIGTERM);
            }
        }
        for (_, child) in &mut self.0 {
            let _ = child.wait();
        }
    }
}
struct Node {
    argv: Vec<String>,
    delay: Duration,
    retries: i32,
    interval: Duration,
}
fn argv(dir: &Path, id: usize) -> Result<Vec<String>> {
    let text = fs::read_to_string(dir.join(format!("{id:06}.argv")))?;
    let mut args: Vec<_> = text.split_terminator('\0').map(str::to_owned).collect();
    check_name(args.first().ok_or("Missing application")?)?;
    for i in 1..args.len() {
        if args[i - 1] == "--params-file" {
            let (a, b) = args[i]
                .strip_prefix("params-")
                .and_then(|s| s.strip_suffix(".yaml"))
                .and_then(|s| s.split_once('-'))
                .ok_or("Invalid parameters")?;
            let path = dir.join(&args[i]);
            if ![a, b]
                .iter()
                .all(|s| !s.is_empty() && s.bytes().all(|c| c.is_ascii_digit()))
                || !path.is_file()
            {
                return Err("Invalid parameters".into());
            }
            args[i] = path.to_str().ok_or("Invalid path")?.into();
        }
    }
    Ok(args)
}
fn seconds(s: &str) -> Result<Duration> {
    Ok(Duration::try_from_secs_f64(s.parse()?)?)
}
pub fn run(base: &Path, args: &[String]) -> Result<()> {
    let [kind, path] = args else {
        return Err("Expected middleware and plan".into());
    };
    let dir = fs::canonicalize(path)?;
    let mut nodes: HashMap<usize, Node> = HashMap::new();
    let mut children: HashMap<(&str, usize), Vec<usize>> = HashMap::new();
    let records = fs::read_dir(&dir)?.try_fold(0usize, |count, entry| {
        let path = entry?.path();
        Ok::<_, std::io::Error>(count + usize::from(path.extension().is_some_and(|s| s == "argv")))
    })?;
    let events = if dir.join("events").is_file() {
        fs::read_to_string(dir.join("events"))?
    } else {
        (1..=records)
            .map(|id| format!("{id} boot 0 0 0 0\n"))
            .collect()
    };
    for line in events.lines() {
        let fields: Vec<_> = line.split_whitespace().collect();
        let &[id, trigger, parent, delay, count, interval] = fields.as_slice() else {
            return Err("Invalid events".into());
        };
        let id: usize = id.parse()?;
        let parent: usize = parent.parse()?;
        let retries: i32 = count.parse()?;
        // Only boot events can have no parent. A dependency on a missing
        // node used to silently skip an entire branch of the launch plan.
        let valid_parent = match trigger {
            "boot" => parent == 0,
            "start" | "exit" => nodes.get(&parent).is_some_and(|node| node.retries == 0),
            _ => false,
        };
        if !valid_parent || id != nodes.len() + 1 || retries < -1 {
            return Err("Invalid event order".into());
        }
        let argv = argv(&dir, id)?;
        if !base.join("app").join(&argv[0]).is_file() {
            return Err(format!("Missing app: {}", argv[0]).into());
        }
        nodes.insert(
            id,
            Node {
                argv,
                delay: seconds(delay)?,
                retries,
                interval: seconds(interval)?,
            },
        );
        children.entry((trigger, parent)).or_default().push(id);
    }
    if records != nodes.len() {
        return Err("Event and argument counts differ".into());
    }
    let signals = Signals::block()?;
    let mut jobs = Jobs(vec![]);
    let mut timers = Vec::new();
    let mut events = vec![("boot", 0)];
    let mut result = 0;
    if !children.contains_key(&("boot", 0)) {
        return Err("No initial nodes".into());
    }
    loop {
        for event in events.drain(..) {
            for &id in children.get(&event).into_iter().flatten() {
                timers.push((
                    id,
                    Instant::now()
                        .checked_add(nodes[&id].delay)
                        .ok_or("Timer overflow")?,
                ));
            }
        }
        let now = Instant::now();
        let mut pending = Vec::new();
        for (id, deadline) in timers.drain(..) {
            if deadline > now {
                pending.push((id, deadline));
                continue;
            }
            let child = signals.spawn(
                Command::new(base.join("run"))
                    .args([kind.as_str(), "--app"])
                    .args(&nodes[&id].argv),
            )?;
            jobs.0.push((id, child));
            events.push(("start", id));
        }
        timers = pending;
        for i in (0..jobs.0.len()).rev() {
            if let Some(status) = jobs.0[i].1.try_wait()? {
                let (id, _) = jobs.0.swap_remove(i);
                let node = nodes.get_mut(&id).unwrap();
                if node.retries != 0 {
                    if node.retries > 0 {
                        node.retries -= 1
                    }
                    timers.push((
                        id,
                        Instant::now()
                            .checked_add(node.interval)
                            .ok_or("Timer overflow")?,
                    ));
                } else {
                    if !status.success() {
                        result = status
                            .code()
                            .unwrap_or_else(|| 128 + status.signal().unwrap_or(1));
                    }
                    events.push(("exit", id));
                }
            }
        }
        if !events.is_empty() {
            continue;
        }
        if jobs.0.is_empty() && timers.is_empty() {
            break;
        }
        let delay = timers
            .iter()
            .map(|(_, deadline)| deadline.saturating_duration_since(Instant::now()))
            .min();
        let sig = signals.wait(delay)?;
        if matches!(sig, libc::SIGINT | libc::SIGTERM) {
            result = 128 + sig;
            break;
        }
    }
    drop(jobs);
    std::process::exit(result)
}
