use std::{
    fs,
    path::{Path, PathBuf},
    process::Command,
};
pub fn free_gib(path: &Path) -> Option<u64> {
    let mut p = path;
    while !p.try_exists().ok()? {
        p = p.parent()?
    }
    let out = Command::new("df")
        .env("LC_ALL", "C")
        .arg("-Pk")
        .arg(p)
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    let s = String::from_utf8(out.stdout).ok()?;
    let fields: Vec<_> = s.lines().nth(1)?.split_whitespace().collect();
    if !fields.get(4)?.ends_with('%') {
        return None;
    }
    Some(fields.get(3)?.parse::<u64>().ok()? / 1048576)
}
pub fn text(p: impl AsRef<Path>) -> Option<String> {
    Some(fs::read_to_string(p).ok()?.trim().to_owned())
}
pub fn entries(p: impl AsRef<Path>) -> Vec<PathBuf> {
    let mut result: Vec<_> = fs::read_dir(p)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.path())
        .collect();
    result.sort();
    result
}
pub struct Gpu {
    pub path: PathBuf,
    pub id: String,
    pub driver: String,
}
impl Gpu {
    pub fn label(&self) -> String {
        format!("{} {}", self.id, self.driver)
    }
    pub fn profile(&self) -> Option<&'static str> {
        // Restricted TOML subset checked against tomllib in tests/verify.py.
        include_str!("../../profiles/gpu/pci-map.toml")
            .lines()
            .find_map(|row| {
                let (id, profile) = row.split_once(" = ")?;
                (id.trim_matches('"') == self.id).then(|| profile.trim_matches('"'))
            })
    }
}
pub fn gpus(root: &Path) -> Vec<Gpu> {
    entries(root)
        .into_iter()
        .filter_map(|path| {
            let hex = |name: &str| {
                u32::from_str_radix(text(path.join(name))?.trim_start_matches("0x"), 16).ok()
            };
            if hex("class")? >> 16 != 3 {
                return None;
            }
            let id = format!("{:04x}:{:04x}", hex("vendor")?, hex("device")?);
            let driver = fs::read_link(path.join("driver"))
                .ok()
                .and_then(|p| Some(p.file_name()?.to_str()?.to_owned()))
                .unwrap_or_else(|| "n/a".into());
            Some(Gpu { path, id, driver })
        })
        .collect()
}

#[test]
fn pci_generations() {
    for (branch, ids) in [
        ("nvidia-390xx", "10de:104a 10de:0de7 10de:06c0"),
        ("nvidia-470xx", "10de:1180 10de:0fc6"),
        (
            "nvidia-580xx",
            "10de:13c2 10de:1340 10de:1b80 10de:1c82 10de:1d81 10de:1db1",
        ),
        (
            "nvidia-open",
            "10de:1e04 10de:1f82 10de:2206 10de:2484 10de:2684 10de:2685 10de:2b85 10de:2c02",
        ),
        ("intel-hasvk", "8086:0412 8086:0416 8086:0d26"),
        (
            "amd-radv",
            "1002:67df 1002:731f 1002:73bf 1002:744c 1002:15bf",
        ),
        ("", "10de:ffff 8086:104a 1002:0412 0000:0000"),
    ] {
        for id in ids.split_whitespace() {
            let gpu = Gpu {
                path: PathBuf::new(),
                id: id.into(),
                driver: String::new(),
            };
            assert_eq!(gpu.profile().unwrap_or_default(), branch, "{id}");
        }
    }
}
