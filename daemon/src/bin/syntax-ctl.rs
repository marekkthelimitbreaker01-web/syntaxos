use std::{
    env,
    io::{self, Write},
    path::PathBuf,
    process::{Command, ExitCode},
};

const MENU: &str = "1 Preflight\n2 Runtime\n3 Theme\n4 Maintain\n5 Wi-Fi\n6 Audio\n7 Quit";
const THEMES: [&str; 3] = ["slate", "graphite", "paper"];

fn run(tool: &str, args: &[&str]) -> io::Result<()> {
    let status = Command::new(tool)
        .args(args)
        .status()
        .map_err(|e| io::Error::new(e.kind(), format!("{tool}: {e}")))?;
    if status.success() {
        Ok(())
    } else {
        Err(io::Error::other(format!("{tool}: {status}")))
    }
}

fn apply(name: &str) -> io::Result<()> {
    if !THEMES.contains(&name) {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    if matches!(
        env::var("XDG_CURRENT_DESKTOP").as_deref(),
        Ok("KDE" | "XFCE")
    ) {
        return run("syntax-theme", &["apply", name]);
    }
    if env::var_os("DISPLAY").is_some_and(|v| !v.is_empty()) {
        let path = PathBuf::from(env::var_os("HOME").ok_or(io::ErrorKind::NotFound)?)
            .join(".config/syntaxos/generated");
        run(
            "syntax-theme",
            &[
                "apply",
                name,
                "--out",
                path.to_str().ok_or(io::ErrorKind::InvalidInput)?,
            ],
        )?;
        run("syntax-x11-session", &["--reload"])
    } else {
        run("syntax-theme", &["apply", name])
    }
}

fn dispatch(args: &[&str]) -> io::Result<()> {
    match args {
        ["1" | "preflight"] => run("syntax-check", &[]),
        ["2" | "runtime"] => run("syntax-rt", &["status"]),
        ["3" | "theme", name] => apply(name),
        ["4" | "maintain"] => run("syntax-maint", &["--dry-run"]),
        ["5" | "wifi"] => run("nmtui", &[]),
        ["6" | "audio"] => match run("alsamixer", &[]) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => run("wpctl", &["status"]),
            result => result,
        },
        ["7" | "quit"] => Ok(()),
        _ => Err(io::ErrorKind::InvalidInput.into()),
    }
}

fn read(menu: &str) -> io::Result<String> {
    println!("{menu}");
    print!("> ");
    io::stdout().flush()?;
    let mut line = String::new();
    if io::stdin().read_line(&mut line)? == 0 {
        return Ok("quit".into());
    }
    Ok(line.trim().to_lowercase())
}
fn menu() -> io::Result<()> {
    loop {
        let choice = read(MENU)?;
        let result = match choice.as_str() {
            "7" | "quit" => return Ok(()),
            "3" | "theme" => {
                let name = read("1 slate\n2 graphite\n3 paper")?;
                match name.as_str() {
                    "1" => apply(THEMES[0]),
                    "2" => apply(THEMES[1]),
                    "3" => apply(THEMES[2]),
                    _ => apply(&name),
                }
            }
            "wi-fi" => dispatch(&["wifi"]),
            other => dispatch(&[other]),
        };
        if let Err(e) = result {
            eprintln!("{e}")
        }
    }
}
fn main() -> ExitCode {
    let args: Vec<_> = env::args().skip(1).collect();
    let result = if args.is_empty() {
        menu()
    } else {
        dispatch(&args.iter().map(String::as_str).collect::<Vec<_>>())
    };
    if let Err(e) = result {
        eprintln!("{e}");
        ExitCode::FAILURE
    } else {
        ExitCode::SUCCESS
    }
}
#[test]
fn reject_invalid_actions() {
    assert!(dispatch(&["maintain", "--apply"]).is_err());
    assert!(dispatch(&["theme", "../paper"]).is_err());
    assert!(dispatch(&["quit"]).is_ok());
}
