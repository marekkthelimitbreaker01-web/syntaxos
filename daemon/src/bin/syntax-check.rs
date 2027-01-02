use std::{fs, path::Path, process::Command};
use syntax_rt::{entries, free_gib, gpus, text};
type Report = Option<(bool, String)>;
fn show(name: &str, result: Report) {
    let (status, value) = match result {
        Some((ok, s)) => (if ok { "ok" } else { "warn" }, s),
        None => ("n/a", String::new()),
    };
    println!("{name:<14}{status:<6}{value}");
}
fn tier(hw: &str, cpu: &str) -> &'static str {
    let supported = |t: &str| {
        hw.lines()
            .any(|l| l.trim().starts_with(&format!("x86-64-{t} (supported,")))
    };
    if supported("v4") {
        let field = |key: &str| {
            cpu.lines()
                .filter_map(|l| l.split_once(':'))
                .find(|(k, _)| k.trim() == key)
                .map(|(_, v)| v.trim())
        };
        // GCC gcc/common/config/i386/cpuinfo.h: family 1Ah includes Zen 6 too.
        if field("vendor_id") == Some("AuthenticAMD")
            && field("cpu family") == Some("26")
            && matches!(
                field("model").and_then(|v| v.parse::<u32>().ok()),
                Some(0x00..=0x4f | 0x60..=0x77 | 0xd0..=0xd7)
            )
        {
            return "znver5";
        }
        if field("vendor_id") == Some("AuthenticAMD")
            && field("cpu family") == Some("25")
            && matches!(
                field("model").and_then(|v| v.parse::<u32>().ok()),
                Some(0x10..=0x1f | 0x60..=0xaf)
            )
        {
            return "znver4";
        }
        "v4"
    } else if supported("v3") {
        "v3"
    } else {
        "x86-64"
    }
}
fn ram() -> Report {
    let data = text("/proc/meminfo")?;
    let kib = data
        .lines()
        .find(|s| s.starts_with("MemTotal:"))?
        .split_whitespace()
        .nth(1)?
        .parse::<u64>()
        .ok()?;
    Some((
        kib >= 4 * 1048576,
        format!("{:.1} GiB usable", kib as f64 / 1048576.),
    ))
}
fn zram() -> Report {
    let swaps = text("/proc/swaps")?;
    let mut total = 0u64;
    for line in swaps.lines().skip(1) {
        let mut fields = line.split_whitespace();
        if fields.next()?.starts_with("/dev/zram") {
            total += fields.nth(1)?.parse::<u64>().ok()?
        }
    }
    Some((total > 0, format!("{} MiB active", total / 1024)))
}
fn rebar(p: &Path) -> Report {
    let mut bars = vec![];
    let mut maxed = true;
    for i in 0..6 {
        let Some(mask) = text(p.join(format!("resource{i}_resize"))) else {
            continue;
        };
        let bits = u64::from_str_radix(mask.trim_start_matches("0x"), 16).ok()?;
        if bits == 0 {
            continue;
        }
        let max = 1u64 << (63 - bits.leading_zeros());
        let current = fs::metadata(p.join(format!("resource{i}"))).ok()?.len() >> 20;
        maxed &= current == max;
        bars.push(format!("BAR{i} {current}/{max} MiB"));
    }
    (!bars.is_empty()).then(|| (maxed, bars.join(", ")))
}
fn secure(root: &Path) -> Report {
    let flag = |name: &str| {
        let bytes =
            fs::read(root.join(format!("{name}-8be4df61-93ca-11d2-aa0d-00e098032b8c"))).ok()?;
        match bytes.as_slice() {
            [_, _, _, _, v @ 0..=1] => Some(*v == 1),
            _ => None,
        }
    };
    let enabled = flag("SecureBoot")? && !flag("SetupMode")?;
    Some((enabled, if enabled { "enabled" } else { "disabled" }.into()))
}
fn pcr(root: &Path) -> Report {
    let digest = text(root.join("pcr-sha256/7"))?;
    let valid = digest.len() == 64 && digest.bytes().all(|c| c.is_ascii_hexdigit());
    Some((
        valid,
        if valid {
            "PCR 7 readable"
        } else {
            "invalid PCR 7"
        }
        .into(),
    ))
}
fn sensors(root: &Path, kind: &str) -> Report {
    let mut count = 0;
    let mut warnings = vec![];
    for dir in entries(root) {
        for path in entries(&dir) {
            let name = path.file_name()?.to_str()?;
            if !name.starts_with(kind) {
                continue;
            }
            let val = |p: &Path| text(p)?.parse::<i64>().ok();
            if name.ends_with("_alarm") || name.ends_with("_fault") {
                if let Some(n) = val(&path) {
                    count += 1;
                    if n != 0 {
                        warnings.push(name.to_owned())
                    }
                }
            } else if let Some(base) = name.strip_suffix("_input") {
                let Some(n) = val(&path) else { continue };
                if kind == "temp" {
                    if let Some(limit) = val(&dir.join(format!("{base}_crit"))) {
                        count += 1;
                        if n >= limit {
                            warnings.push(format!("{base} {} C", n / 1000))
                        }
                    }
                } else if let Some(min) = val(&dir.join(format!("{base}_min"))) {
                    count += 1;
                    if n < min {
                        warnings.push(format!("{base} {n} RPM"))
                    }
                }
            }
        }
    }
    if count == 0 {
        return None;
    }
    Some((
        warnings.is_empty(),
        if warnings.is_empty() {
            format!("{count} checks")
        } else {
            warnings.join(", ")
        },
    ))
}
fn session(cards: &[syntax_rt::Gpu]) -> &'static str {
    let legacy =
        |card: &syntax_rt::Gpu| matches!(card.profile(), Some("nvidia-390xx" | "nvidia-470xx"));
    let primary = cards
        .iter()
        .find(|card| text(card.path.join("boot_vga")).as_deref() == Some("1"));
    if primary
        .map(legacy)
        .unwrap_or_else(|| cards.iter().any(legacy))
    {
        "xfce.desktop"
    } else {
        "plasma.desktop"
    }
}

fn main() {
    if std::env::args().nth(1).as_deref() == Some("--session") {
        println!("{}", session(&gpus(Path::new("/sys/bus/pci/devices"))));
        return;
    }
    println!("{:<14}{:<6}Detail", "Check", "State");
    let hw = Command::new("/lib64/ld-linux-x86-64.so.2")
        .arg("--help")
        .env("LC_ALL", "C")
        .output()
        .ok()
        .filter(|r| r.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).into_owned())
        .unwrap_or_default();
    show(
        "CPU",
        Some((
            true,
            tier(&hw, &text("/proc/cpuinfo").unwrap_or_default()).into(),
        )),
    );
    show("RAM", ram());
    show("ZRAM", zram());
    show(
        "Free disk",
        free_gib(Path::new("/")).map(|g| (g >= 16, format!("{g} GiB /"))),
    );
    // Exact PCI matches only. Unknown devices remain unclassified.
    let cards = gpus(Path::new("/sys/bus/pci/devices"));
    if cards.is_empty() {
        show("GPU", None);
        show("ReBAR", None)
    }
    for card in cards {
        let profile = card.profile();
        show(
            "GPU",
            Some((
                card.driver != "n/a" && profile.is_some(),
                format!("{}  {}", card.label(), profile.unwrap_or("n/a")),
            )),
        );
        show("ReBAR", rebar(&card.path));
    }
    show(
        "Secure Boot",
        secure(Path::new("/sys/firmware/efi/efivars")),
    );
    show("TPM SHA-256", pcr(Path::new("/sys/class/tpm/tpm0")));
    for (label, kind) in [("Thermal", "temp"), ("Fan", "fan")] {
        show(label, sensors(Path::new("/sys/class/hwmon"), kind))
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn folder(id: &str) -> std::path::PathBuf {
        let root = std::env::temp_dir().join(format!(
            "pci-{id}-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir(&root).unwrap();
        root
    }
    #[test]
    fn secure_boot_pcr_rebar_and_sensor_fixtures() {
        let root = folder("firmware");
        assert_eq!(secure(&root), None);
        for (key, v) in [("SecureBoot", 1), ("SetupMode", 0)] {
            fs::write(
                root.join(format!("{key}-8be4df61-93ca-11d2-aa0d-00e098032b8c")),
                [7, 0, 0, 0, v],
            )
            .unwrap();
        }
        assert!(secure(&root).unwrap().0);
        let bank = root.join("pcr-sha256");
        fs::create_dir(&bank).unwrap();
        fs::write(bank.join("7"), "AB".repeat(32)).unwrap();
        assert!(pcr(&root).unwrap().0);
        fs::write(bank.join("7"), "AB").unwrap();
        assert!(!pcr(&root).unwrap().0);
        fs::write(root.join("resource0_resize"), "0000000000000003").unwrap();
        let bar = fs::File::create(root.join("resource0")).unwrap();
        bar.set_len(1 << 20).unwrap();
        assert!(!rebar(&root).unwrap().0);
        bar.set_len(2 << 20).unwrap();
        assert!(rebar(&root).unwrap().0);
        let chip = root.join("hwmon0");
        fs::create_dir(&chip).unwrap();
        fs::write(chip.join("temp1_input"), "91000").unwrap();
        fs::write(chip.join("temp1_crit"), "90000").unwrap();
        fs::write(chip.join("fan1_alarm"), "1").unwrap();
        assert!(!sensors(&root, "temp").unwrap().0);
        assert!(!sensors(&root, "fan").unwrap().0);
        fs::remove_dir_all(root).unwrap();
    }
    fn fixture(id: &str, driver: &str, profile: &str) {
        let root = folder(id);
        let card = root.join("0000:01:00.0");
        fs::create_dir(&card).unwrap();
        let (v, d) = id.split_once(':').unwrap();
        for (key, value) in [("class", "030000"), ("vendor", v), ("device", d)] {
            fs::write(card.join(key), format!("0x{value}\n")).unwrap()
        }
        std::os::unix::fs::symlink(format!("../../drivers/{driver}"), card.join("driver")).unwrap();
        let devices = gpus(&root);
        assert_eq!(devices.len(), 1);
        assert_eq!(devices[0].driver, driver);
        assert_eq!(devices[0].profile(), Some(profile));
        fs::remove_dir_all(root).unwrap()
    }
    #[test]
    fn gt610_fermi_390xx() {
        fixture("10de:104a", "nvidia", "nvidia-390xx")
    }
    #[test]
    fn session_selection() {
        let root = folder("session");
        let gpu = |id: &str| syntax_rt::Gpu {
            id: id.into(),
            path: root.join(id),
            driver: String::new(),
        };
        assert_eq!(session(&[]), "plasma.desktop");
        for id in ["10de:104a", "10de:1180"] {
            assert_eq!(session(&[gpu(id)]), "xfce.desktop");
        }
        for id in ["8086:0412", "10de:2684", "1002:73bf"] {
            assert_eq!(session(&[gpu(id)]), "plasma.desktop");
        }
        fs::create_dir(root.join("8086:0412")).unwrap();
        fs::write(root.join("8086:0412/boot_vga"), "1").unwrap();
        assert_eq!(
            session(&[gpu("10de:104a"), gpu("8086:0412")]),
            "plasma.desktop"
        );
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn hd4600_hasvk() {
        fixture("8086:0412", "i915", "intel-hasvk")
    }
    #[test]
    fn rtx4090_nvidia_open() {
        fixture("10de:2684", "nvidia", "nvidia-open")
    }
    #[test]
    fn rx6800_radv() {
        fixture("1002:73bf", "amdgpu", "amd-radv")
    }
    #[test]
    fn cpu_tiers() {
        let hw = "x86-64-v4 (supported, searched)";
        let zen5 = "vendor_id: AuthenticAMD\ncpu family: 26\nmodel: 96";
        assert_eq!(tier(hw, zen5), "znver5");
        assert_eq!(tier(hw, &zen5.replace("96", "80")), "v4");
        assert_eq!(tier("", zen5), "x86-64");
        let zen = "vendor_id: AuthenticAMD\ncpu family: 25\nmodel: 97";
        assert_eq!(tier("", zen), "x86-64");
        assert_eq!(tier("x86-64-v3 (supported, searched)", zen), "v3");
        assert_eq!(tier("x86-64-v4 (supported, searched)", ""), "v4");
        assert_eq!(tier("x86-64-v4 (supported, searched)", zen), "znver4");
    }
}
