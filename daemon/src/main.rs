use std::{
    env,
    ffi::OsString,
    fs, io,
    os::unix::process::ExitStatusExt,
    path::{Path, PathBuf},
    process::{Child, Command, ExitCode},
};
use std::{
    io::{Read, Seek, Write},
    process::Stdio,
    sync::atomic::{AtomicI32, Ordering},
    thread::sleep,
    time::{Duration, Instant},
};
use syntax_rt::{free_gib, gpus};

const ROOT: &str = "/sys/devices/system/cpu/cpufreq";
const KNOBS: [(&str, &str); 2] = [
    (
        "energy_performance_preference",
        "energy_performance_available_preferences",
    ),
    ("scaling_governor", "scaling_available_governors"),
];
const USAGE: &str = concat!(
    "syntax-rt status | run [--scx <bin>] [--no-shader-cap] ",
    "[--isolate-nv-cache] -- <cmd> [args...]"
);
fn read(p: &Path) -> io::Result<String> {
    Ok(fs::read_to_string(p)?.trim().to_owned())
}
fn policies(root: &Path) -> io::Result<Vec<PathBuf>> {
    let mut paths = vec![];
    for item in fs::read_dir(root)? {
        let entry = item?;
        if entry
            .file_name()
            .to_string_lossy()
            .strip_prefix("policy")
            .is_some_and(|s| s.parse::<u32>().is_ok())
        {
            paths.push(entry.path())
        }
    }
    paths.sort();
    Ok(paths)
}

const SCX: &str = "/sys/kernel/sched_ext/state";
const STATE: &str = "/run/syntax-rt/state";
const TERM: i32 = 15;
const INT: i32 = 2;
static STOP: AtomicI32 = AtomicI32::new(0);
extern "C" fn stop(sig: i32) {
    STOP.store(sig, Ordering::Relaxed)
}
// Linux x86-64 libc ABI. Only the atomic store runs inside the handler.
unsafe extern "C" {
    fn signal(sig: i32, handler: extern "C" fn(i32)) -> usize;
    fn kill(pid: i32, sig: i32) -> i32;
}
fn handlers() -> io::Result<()> {
    for sig in [TERM, INT] {
        // SAFETY: static signal handler with the C calling convention.
        if unsafe { signal(sig, stop) } == usize::MAX {
            return Err(io::Error::last_os_error());
        }
    }
    Ok(())
}

struct Power {
    root: PathBuf,
    file: fs::File,
}
type Changes = Vec<(String, usize, String)>;
// Pair each wrapper PID with /proc starttime ticks to reject PID reuse.
type Owners = Vec<(u32, u64)>;
fn birth(pid: u32) -> io::Result<Option<u64>> {
    let data = match fs::read(format!("/proc/{pid}/stat")) {
        Ok(d) => d,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(e) => return Err(e),
    };
    // Field 2 is a parenthesized comm that can contain spaces and ')'.
    let invalid = || io::Error::other("invalid proc stat");
    let line = String::from_utf8_lossy(&data);
    let mut fields = line
        .rsplit_once(')')
        .ok_or_else(invalid)?
        .1
        .split_whitespace();
    if matches!(fields.next(), Some("Z" | "X")) {
        return Ok(None);
    }
    Ok(Some(
        fields
            .nth(18)
            .and_then(|v| v.parse().ok())
            .ok_or_else(invalid)?,
    ))
}
fn state(file: &mut fs::File) -> io::Result<(Owners, Changes)> {
    file.rewind()?;
    let mut data = String::new();
    file.read_to_string(&mut data)?;
    if data.is_empty() {
        return Ok((vec![], vec![]));
    }
    let invalid = || io::Error::other("invalid runtime state");
    let mut lines = data.lines();
    let header = lines.next().ok_or_else(invalid)?;
    let mut owners = vec![];
    for entry in header
        .strip_prefix("pids")
        .ok_or_else(invalid)?
        .split_whitespace()
    {
        let (id, start) = entry.split_once(':').ok_or_else(invalid)?;
        let pid = id.parse::<u32>().map_err(|_| invalid())?;
        let ticks = start.parse::<u64>().map_err(|_| invalid())?;
        match birth(pid) {
            Ok(Some(t)) if t == ticks => owners.push((pid, ticks)),
            Err(e) if e.kind() == io::ErrorKind::PermissionDenied => owners.push((pid, ticks)),
            Err(e) => return Err(e),
            _ => (),
        }
    }
    let mut changes = vec![];
    for line in lines.take_while(|s| !s.is_empty()) {
        let parts: Vec<_> = line.split_whitespace().collect();
        let [policy, index, old] = parts.as_slice() else {
            return Err(invalid());
        };
        if policy
            .strip_prefix("policy")
            .and_then(|v| v.parse::<u32>().ok())
            .is_none()
        {
            return Err(invalid());
        }
        let n = index
            .parse::<usize>()
            .ok()
            .filter(|n| *n < KNOBS.len())
            .ok_or_else(invalid)?;
        changes.push((policy.to_string(), n, old.to_string()));
    }
    Ok((owners, changes))
}
fn save(file: &mut fs::File, owners: &Owners, changes: &Changes) -> io::Result<()> {
    let mut text = String::from("pids");
    for (pid, ticks) in owners {
        text.push_str(&format!(" {pid}:{ticks}"));
    }
    text.push('\n');
    for (policy, index, old) in changes {
        text.push_str(&format!("{policy} {index} {old}\n"))
    }
    // End the record before truncating so a kill between writes cannot revive old rows.
    text.push('\n');
    file.rewind()?;
    file.write_all(text.as_bytes())?;
    file.set_len(text.len() as u64)
}
fn restore(root: &Path, changes: &Changes) {
    for (policy, i, old) in changes.iter().rev() {
        let path = root.join(policy).join(KNOBS[*i].0);
        let result = read(&path).and_then(|v| {
            if v == "performance" {
                fs::write(&path, format!("{old}\n"))
            } else {
                Ok(())
            }
        });
        if let Err(e) = result {
            eprintln!("restore {}: {e}", path.display())
        }
    }
}
fn boost(
    dir: &Path,
    changes: &mut Changes,
    file: &mut fs::File,
    owners: &Owners,
) -> io::Result<()> {
    let mut failure = None;
    for (i, (name, list)) in KNOBS.into_iter().enumerate() {
        let path = dir.join(name);
        let old = match read(&path) {
            Ok(v) => v,
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            Err(e) => {
                failure = Some(e);
                continue;
            }
        };
        if old == "performance" {
            return Ok(());
        }
        if old.split_whitespace().count() != 1
            || !read(&dir.join(list))
                .is_ok_and(|s| s.split_whitespace().any(|x| x == "performance"))
        {
            continue;
        }
        // Journal the old value before touching sysfs.
        changes.push((
            dir.file_name().unwrap().to_string_lossy().into_owned(),
            i,
            old,
        ));
        save(file, owners, changes)?;
        match fs::write(&path, "performance\n") {
            Ok(()) => return Ok(()),
            Err(e) => {
                changes.pop();
                save(file, owners, changes)?;
                // Keep trying the governor if EPP is read-only.
                failure = Some(e);
            }
        }
    }
    failure.map_or(Ok(()), Err)
}
fn open_state(path: &Path) -> io::Result<fs::File> {
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let open = |p: &Path, create: bool| -> io::Result<fs::File> {
        // Linux x86-64 O_NOFOLLOW | O_NONBLOCK. Reject links and special files.
        let f = fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create(create)
            .truncate(false)
            .mode(0o600)
            .custom_flags(0o400000 | 0o4000)
            .open(p)?;
        let m = f.metadata()?;
        if !m.is_file() || m.nlink() != 1 || m.mode() & 0o002 != 0 {
            return Err(io::Error::other("unsafe state file"));
        }
        Ok(f)
    };
    // tmpfiles provisions the shared file with group write permission.
    let shared = match open(path, false) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => {
            // Handle a writable directory before tmpfiles has created the lock.
            use std::os::unix::fs::PermissionsExt;
            match fs::OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .mode(0o660)
                .open(path)
            {
                Ok(f) => {
                    f.set_permissions(fs::Permissions::from_mode(0o660))?;
                    Ok(f)
                }
                Err(err) if err.kind() == io::ErrorKind::AlreadyExists => open(path, false),
                err => err,
            }
        }
        other => other,
    };
    match shared {
        Err(e)
            if matches!(
                e.kind(),
                io::ErrorKind::NotFound
                    | io::ErrorKind::PermissionDenied
                    | io::ErrorKind::ReadOnlyFilesystem
            ) =>
        {
            let Some(base) = absolute("XDG_RUNTIME_DIR") else {
                return Err(io::Error::other(
                    "shared state unavailable and XDG_RUNTIME_DIR unset",
                ));
            };
            let f = open(&base.join("syntax-rt.state"), true)?;
            eprintln!("warning: shared locking unavailable, using per-user syntax-rt.state");
            Ok(f)
        }
        other => other,
    }
}
impl Power {
    fn start(root: &Path, path: &Path) -> io::Result<Self> {
        let dirs = policies(root)?;
        let mut file = open_state(path)?;
        file.lock()?;
        let (mut owners, mut changes) = state(&mut file)?;
        let pid = std::process::id();
        let ticks = birth(pid)?.ok_or_else(|| io::Error::other("no wrapper PID"))?;
        let first = owners.is_empty();
        if first {
            restore(root, &changes);
            changes.clear();
        }
        owners.push((pid, ticks));
        save(&mut file, &owners, &changes)?;
        if first {
            for dir in dirs {
                if let Err(e) = boost(&dir, &mut changes, &mut file, &owners) {
                    restore(root, &changes);
                    owners.retain(|&owner| owner != (pid, ticks));
                    changes.clear();
                    save(&mut file, &owners, &changes).map_err(|cleanup| {
                        io::Error::other(format!("boost: {e}, state cleanup: {cleanup}"))
                    })?;
                    return Err(e);
                }
            }
        }
        file.unlock()?;
        Ok(Self {
            root: root.into(),
            file,
        })
    }
    fn release(&mut self) -> io::Result<()> {
        self.file.lock()?;
        let (mut owners, mut changes) = state(&mut self.file)?;
        let index = owners
            .iter()
            .position(|(p, _)| *p == std::process::id())
            .ok_or_else(|| io::Error::other("missing wrapper PID"))?;
        owners.swap_remove(index);
        if owners.is_empty() {
            restore(&self.root, &changes);
            changes.clear()
        }
        save(&mut self.file, &owners, &changes)
    }
}
impl Drop for Power {
    fn drop(&mut self) {
        if let Err(e) = self.release() {
            eprintln!("power cleanup: {e}")
        }
    }
}
fn terminate(child: &mut Child, sig: i32) -> io::Result<()> {
    if child.try_wait()?.is_some() {
        return Ok(());
    }
    // SAFETY: positive PID of our own unreaped child.
    if unsafe { kill(child.id() as i32, sig) } != 0 && child.try_wait()?.is_none() {
        return Err(io::Error::last_os_error());
    }
    let until = Instant::now() + Duration::from_millis(750);
    while Instant::now() < until {
        if child.try_wait()?.is_some() {
            return Ok(());
        }
        sleep(Duration::from_millis(15))
    }
    child.kill()?;
    child.wait()?;
    Ok(())
}
struct Scheduler(Child);
impl Drop for Scheduler {
    fn drop(&mut self) {
        if let Err(e) = terminate(&mut self.0, TERM) {
            eprintln!("scheduler cleanup: {e}")
        }
    }
}
fn absolute(var: &str) -> Option<PathBuf> {
    env::var_os(var)
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
}
fn cache() -> Option<PathBuf> {
    absolute("XDG_CACHE_HOME").or_else(|| absolute("HOME").map(|p| p.join(".cache")))
}
// Experimental budget: at most one quarter of free GiB per Mesa cache.
fn cap(gib: u64) -> Option<&'static str> {
    match gib {
        0..=15 => None,
        16..=31 => Some("4G"),
        32..=47 => Some("8G"),
        48..=95 => Some("12G"),
        _ => Some("24G"),
    }
}
fn disk() -> Option<u64> {
    free_gib(&absolute("MESA_SHADER_CACHE_DIR").or_else(cache)?)
}
fn key(cmd: &Command) -> String {
    if let Ok(id) = env::var("SteamAppId") {
        if let Ok(n) = id.parse::<u32>() {
            if n > 0 {
                return format!("steam-{n}");
            }
        }
    }
    let exe = Path::new(cmd.get_program());
    let bytes = exe.as_os_str().as_encoded_bytes();
    let hash = bytes.iter().fold(14695981039346656037u64, |h, b| {
        (h ^ *b as u64).wrapping_mul(1099511628211)
    });
    let name: String = exe
        .file_name()
        .unwrap_or_default()
        .to_string_lossy()
        .chars()
        .take(64)
        .map(|c| {
            if c.is_ascii_alphanumeric() || c == '-' {
                c
            } else {
                '_'
            }
        })
        .collect();
    format!("game-{name}-{hash:016x}")
}
fn shader(game: &mut Command, limit: bool, isolate: bool) -> io::Result<()> {
    if limit {
        let free = disk();
        if let Some(size) = free.and_then(cap) {
            let bytes = (size.trim_end_matches('G').parse::<u64>().unwrap() << 30).to_string();
            // UNVERIFIED: 390xx size support. Never opt a small cache volume out of cleanup.
            let skip = "__GL_SHADER_DISK_CACHE_SKIP_CLEANUP";
            if free.is_some_and(|n| n >= 200) && env::var_os(skip).is_none() {
                let nv = absolute("__GL_SHADER_DISK_CACHE_PATH").or_else(cache);
                if nv.and_then(|p| free_gib(&p)).is_some_and(|n| n >= 200) {
                    game.env(skip, "1");
                }
            }
            for (name, value) in [
                ("MESA_SHADER_CACHE_MAX_SIZE", size),
                ("__GL_SHADER_DISK_CACHE_SIZE", bytes.as_str()),
            ] {
                if env::var_os(name).is_none() {
                    game.env(name, value);
                }
            }
        }
    }
    if isolate && env::var_os("__GL_SHADER_DISK_CACHE_PATH").is_none() {
        let dir = cache()
            .ok_or_else(|| io::Error::other("cache path unavailable"))?
            .join("syntax-rt/nvidia")
            .join(key(game));
        fs::create_dir_all(&dir)?;
        game.env("__GL_SHADER_DISK_CACHE_PATH", dir);
    }
    Ok(())
}
fn status() {
    let dirs = policies(Path::new(ROOT)).unwrap_or_default();
    let cpu = |name: &str| {
        let mut values: Vec<_> = dirs
            .iter()
            .filter_map(|p| read(&p.join(name)).ok())
            .collect();
        values.sort();
        values.dedup();
        values.join(", ")
    };
    let selected = |path: &str, open: char, close: char| {
        read(Path::new(path))
            .unwrap_or_default()
            .split(open)
            .nth(1)
            .and_then(|s| s.split_once(close))
            .map(|p| p.0.to_owned())
            .unwrap_or_default()
    };
    let disk = disk();
    for (k, v) in [
        ("driver", cpu("scaling_driver")),
        ("governor", cpu(KNOBS[1].0)),
        ("epp", cpu(KNOBS[0].0)),
        ("sched_ext", read(Path::new(SCX)).unwrap_or_default()),
        (
            "preempt",
            selected("/sys/kernel/debug/sched/preempt", '(', ')'),
        ),
        (
            "thp",
            selected("/sys/kernel/mm/transparent_hugepage/enabled", '[', ']'),
        ),
        (
            "gpu",
            gpus(Path::new("/sys/bus/pci/devices"))
                .iter()
                .map(|g| g.label())
                .collect::<Vec<_>>()
                .join(", "),
        ),
        (
            "free_disk",
            disk.map(|n| format!("{n} GiB")).unwrap_or_default(),
        ),
        (
            "shader_cap",
            env::var("MESA_SHADER_CACHE_MAX_SIZE")
                .unwrap_or_else(|_| disk.and_then(cap).unwrap_or_default().into()),
        ),
    ] {
        println!("{k:<12}{}", if v.is_empty() { "n/a" } else { &v })
    }
}
fn launch(
    mut args: impl Iterator<Item = OsString>,
    root: &Path,
    state_path: &Path,
    scx_state: &Path,
) -> io::Result<u8> {
    let invalid = || io::Error::new(io::ErrorKind::InvalidInput, USAGE);
    match args.next().as_deref().and_then(|a| a.to_str()) {
        Some("status") if args.next().is_none() => {
            status();
            return Ok(0);
        }
        Some("run") => (),
        _ => return Err(invalid()),
    }
    let mut scx: Option<OsString> = None;
    let (mut limit, mut isolate) = (true, false);
    loop {
        match args.next().as_deref().and_then(|a| a.to_str()) {
            Some("--") => break,
            Some("--scx") if scx.is_none() => {
                scx = Some(
                    args.next()
                        .filter(|v| !v.is_empty() && !v.as_encoded_bytes().starts_with(b"-"))
                        .ok_or_else(invalid)?,
                )
            }
            Some("--no-shader-cap") => limit = false,
            Some("--isolate-nv-cache") => isolate = true,
            _ => return Err(invalid()),
        }
    }
    let mut game = Command::new(args.next().filter(|v| !v.is_empty()).ok_or_else(invalid)?);
    game.args(args);
    handlers()?;
    shader(&mut game, limit, isolate)?;
    if scx.is_some() {
        match read(scx_state).as_deref() {
            Ok("enabled") => return Err(io::Error::other("sched_ext already enabled")),
            Ok("disabled") => (),
            _ => return Err(io::Error::other("sched_ext unavailable")),
        }
    }
    let _power = Power::start(root, state_path)
        .map_err(|e| eprintln!("power unchanged: {e}"))
        .ok();
    let mut scheduler = scx
        .map(|bin| {
            Command::new(bin)
                .stdin(Stdio::null())
                .spawn()
                .map(Scheduler)
        })
        .transpose()?;
    if let Some(s) = &mut scheduler {
        if let Some(code) = s.0.try_wait()? {
            return Err(io::Error::other(format!("scheduler exited: {code}")));
        }
    }
    let pending = STOP.load(Ordering::Relaxed);
    if pending != 0 {
        return Ok(128 + pending as u8);
    }
    let mut child = game.spawn()?;
    loop {
        let sig = STOP.load(Ordering::Relaxed);
        if sig != 0 {
            terminate(&mut child, sig)?;
            return Ok(128 + sig as u8);
        }
        if let Some(result) = child.try_wait()? {
            return Ok(result
                .code()
                .unwrap_or_else(|| 128 + result.signal().unwrap_or(0))
                as u8);
        }
        if let Some(s) = &mut scheduler {
            if let Some(code) = s.0.try_wait()? {
                eprintln!("scheduler exited: {code}");
                scheduler = None;
            }
        }
        sleep(Duration::from_millis(50))
    }
}
fn main() -> ExitCode {
    match launch(
        env::args_os().skip(1),
        Path::new(ROOT),
        Path::new(STATE),
        Path::new(SCX),
    ) {
        Ok(c) => c.into(),
        Err(e) => {
            eprintln!("{e}");
            2.into()
        }
    }
}
#[cfg(test)]
mod tests;
