use super::*;
struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let path = env::temp_dir().join(format!(
            "syntax-{}-{:?}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir(&path).unwrap();
        fs::File::create(path.join("state")).unwrap();
        let p = path.join("policy0");
        fs::create_dir(&p).unwrap();
        for (k, l) in KNOBS {
            fs::write(p.join(k), "powersave").unwrap();
            fs::write(p.join(l), "powersave performance").unwrap();
        }
        fs::write(path.join("scx"), "disabled").unwrap();
        Self(path)
    }
    fn start(&self) -> Power {
        Power::start(&self.0, &self.0.join("state")).unwrap()
    }
    fn value(&self, i: usize) -> String {
        read(&self.0.join("policy0").join(KNOBS[i].0)).unwrap()
    }
    fn wrapper(&self, tag: &str, scheduler: bool) -> Child {
        Command::new(env::current_exe().unwrap())
            .args(["--exact", "tests::fixture_process", "--ignored"])
            .env("FIXTURE_ROOT", &self.0)
            .env("TAG", tag)
            .env("WITH_SCX", if scheduler { "1" } else { "0" })
            .stdout(Stdio::null())
            .spawn()
            .unwrap()
    }
    fn ready(&self, name: &str) {
        let deadline = Instant::now() + Duration::from_secs(4);
        while !self.0.join(name).exists() {
            assert!(Instant::now() < deadline, "timeout: {name}");
            sleep(Duration::from_millis(10))
        }
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
#[test]
#[ignore = "subprocess entry point"]
fn fixture_process() {
    let root = PathBuf::from(env::var_os("FIXTURE_ROOT").unwrap());
    env::set_current_dir(&root).unwrap();
    let mut args = vec!["run", "--no-shader-cap"];
    if env::var("WITH_SCX").unwrap() == "1" {
        args.extend(["--scx", "./scheduler"])
    }
    args.extend(["--", "sh", "-c", "touch \"$TAG\"; exec sleep 8"]);
    let code = launch(
        args.into_iter().map(OsString::from),
        &root,
        &root.join("state"),
        &root.join("scx"),
    )
    .unwrap();
    std::process::exit(code.into())
}
fn send(child: &mut Child, sig: i32) {
    assert_eq!(unsafe { kill(child.id() as i32, sig) }, 0);
    assert_eq!(child.wait().unwrap().code(), Some(128 + sig))
}
#[test]
fn sigterm_wrapper_restores_cpu_and_stops_scheduler() {
    use std::os::unix::fs::PermissionsExt;
    let f = Fixture::new();
    let script = f.0.join("scheduler");
    fs::write(&script,"#!/bin/sh\ntrap 'touch stopped; exit 0' TERM\necho $$ > pid\ntouch ready\nwhile :; do sleep 0.03; done\n").unwrap();
    fs::set_permissions(script, fs::Permissions::from_mode(0o700)).unwrap();
    let mut c = f.wrapper("game", true);
    f.ready("ready");
    f.ready("game");
    assert_eq!(f.value(0), "performance");
    send(&mut c, TERM);
    assert_eq!(f.value(0), "powersave");
    assert!(f.0.join("stopped").exists());
    let pid = read(&f.0.join("pid")).unwrap().parse().unwrap();
    assert_eq!(unsafe { kill(pid, 0) }, -1);
}
#[test]
fn concurrent_runs_restore_only_on_last_exit() {
    let f = Fixture::new();
    let mut a = f.wrapper("first", false);
    f.ready("first");
    let mut b = f.wrapper("second", false);
    f.ready("second");
    assert_eq!(
        state(&mut fs::File::open(f.0.join("state")).unwrap())
            .unwrap()
            .0
            .len(),
        2
    );
    send(&mut a, TERM);
    assert_eq!(f.value(0), "performance");
    send(&mut b, INT);
    assert_eq!(f.value(0), "powersave");
    assert_eq!(read(&f.0.join("state")).unwrap(), "pids")
}
#[test]
fn enabled_scheduler_refused() {
    let f = Fixture::new();
    let path = f.0.join("scx");
    fs::write(&path, "enabled").unwrap();
    let e = launch(
        ["run", "--no-shader-cap", "--scx", "missing", "--", "true"]
            .into_iter()
            .map(OsString::from),
        &f.0,
        &f.0.join("state"),
        &path,
    )
    .unwrap_err();
    assert_eq!(e.to_string(), "sched_ext already enabled")
}
#[test]
fn governor_fallback_and_external_change() {
    let f = Fixture::new();
    fs::remove_file(f.0.join("policy0").join(KNOBS[0].1)).unwrap();
    {
        let _p = f.start();
        assert_eq!(f.value(1), "performance")
    }
    assert_eq!(f.value(1), "powersave");
    {
        let _p = f.start();
        fs::write(f.0.join("policy0/scaling_governor"), "external").unwrap()
    }
    assert_eq!(f.value(1), "external")
}
#[test]
fn tiers() {
    assert_eq!(
        [15, 16, 31, 32, 48, 95, 96].map(cap),
        [
            None,
            Some("4G"),
            Some("4G"),
            Some("8G"),
            Some("12G"),
            Some("12G"),
            Some("24G")
        ]
    )
}

#[test]
fn stale_and_reused_pids_recover() {
    let f = Fixture::new();
    let pid = std::process::id();
    fs::write(
        f.0.join("state"),
        format!(
            "pids 4294967295:1 {pid}:{}\npolicy0 0 powersave\n",
            birth(pid).unwrap().unwrap() + 1
        ),
    )
    .unwrap();
    fs::write(
        f.0.join("policy0/energy_performance_preference"),
        "performance",
    )
    .unwrap();
    {
        let _guard = f.start();
        assert_eq!(f.value(0), "performance");
    }
    assert_eq!(f.value(0), "powersave");
    assert_eq!(read(&f.0.join("state")).unwrap(), "pids");
}

#[test]
fn failed_boost_clears_owner_and_retries() -> io::Result<()> {
    use std::os::unix::fs::PermissionsExt;
    let f = Fixture::new();
    let policy = f.0.join("policy1");
    fs::create_dir(&policy)?;
    let knob = policy.join(KNOBS[1].0);
    fs::write(policy.join(KNOBS[1].1), "powersave performance")?;
    fs::write(&knob, "powersave")?;
    fs::set_permissions(&knob, fs::Permissions::from_mode(0o444))?;
    // Privileged test runners can bypass 0444. Use an invalid knob there.
    let privileged = fs::OpenOptions::new().write(true).open(&knob).is_ok();
    if privileged {
        fs::remove_file(&knob)?;
        fs::create_dir(&knob)?;
    }
    let path = f.0.join("state");
    let err = Power::start(&f.0, &path)
        .err()
        .expect("second policy must fail");
    if !privileged {
        assert_eq!(err.kind(), io::ErrorKind::PermissionDenied);
    }
    assert_eq!(f.value(0), "powersave");
    assert_eq!(read(&path)?, "pids");
    if privileged {
        fs::remove_dir(&knob)?;
        fs::write(&knob, "powersave")?;
    }
    fs::set_permissions(&knob, fs::Permissions::from_mode(0o644))?;
    {
        let _guard = f.start();
        assert_eq!(f.value(0), "performance");
        assert_eq!(read(&knob)?, "performance");
        assert_eq!(state(&mut fs::File::open(&path)?)?.0.len(), 1);
    }
    assert_eq!(f.value(0), "powersave");
    assert_eq!(read(&knob)?, "powersave");
    assert_eq!(read(&path)?, "pids");
    Ok(())
}
