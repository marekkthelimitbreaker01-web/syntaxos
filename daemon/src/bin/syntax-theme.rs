use std::{
    collections::BTreeMap,
    env, fs,
    io::{self, Write},
    path::{Path, PathBuf},
};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const COLORS: [&str; 10] = [
    "bg",
    "surface",
    "surface_hi",
    "border",
    "text",
    "text_dim",
    "accent",
    "ok",
    "warn",
    "err",
];
fn config() -> Result<PathBuf> {
    let absolute = |name: &str| {
        env::var_os(name)
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
    };
    Ok(absolute("XDG_CONFIG_HOME")
        .or_else(|| absolute("HOME").map(|p| p.join(".config")))
        .ok_or("missing config home")?
        .join("syntaxos"))
}
fn source(base: &Path, name: &str) -> Result<String> {
    if name.is_empty()
        || !name
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'-' | b'_'))
    {
        return Err("invalid name".into());
    }
    match fs::read_to_string(base.join("themes").join(name).join("theme.toml")) {
        Ok(data) => return Ok(data),
        Err(e) if e.kind() == io::ErrorKind::NotFound => (),
        Err(e) => return Err(e.into()),
    }
    Ok(match name {
        "slate" => include_str!("../../../ui/themes/slate/theme.toml"),
        "graphite" => include_str!("../../../ui/themes/graphite/theme.toml"),
        "paper" => include_str!("../../../ui/themes/paper/theme.toml"),
        _ => return Err("theme missing".into()),
    }
    .to_owned())
}
// Strict TOML subset: quoted strings, decimal dimensions, one font table.
fn parse(src: &str) -> Result<BTreeMap<String, String>> {
    let mut map = BTreeMap::new();
    let mut section = "";
    for raw in src.lines() {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        if line == "[font]" && section.is_empty() {
            section = "font.";
            continue;
        }
        let (k, v) = line.split_once('=').ok_or("invalid token")?;
        let key = format!("{section}{}", k.trim());
        let v = v.trim();
        let value = if matches!(key.as_str(), "radius" | "border_width" | "bar_height") {
            let n = v.split('#').next().unwrap().trim().parse::<u8>()?;
            if key == "bar_height" && n == 0 {
                return Err("invalid height".into());
            }
            n.to_string()
        } else {
            let (s, tail) = v
                .strip_prefix('"')
                .and_then(|s| s.split_once('"'))
                .ok_or("expected quoted value")?;
            if !tail.trim().is_empty() && !tail.trim().starts_with('#') {
                return Err("invalid suffix".into());
            }
            let valid = match key.as_str() {
                "mode" => matches!(s, "dark" | "light"),
                "font.ui" | "font.mono" => {
                    !s.trim().is_empty()
                        && s.chars().all(|c| c.is_alphanumeric() || " ._-".contains(c))
                }
                k if COLORS.contains(&k) => {
                    s.len() == 7
                        && s.starts_with('#')
                        && s[1..].bytes().all(|c| c.is_ascii_hexdigit())
                }
                _ => false,
            };
            if !valid {
                return Err(format!("invalid {key}").into());
            }
            s.to_owned()
        };
        if map.insert(key, value).is_some() {
            return Err("duplicate token".into());
        }
    }
    if map.len() != 16 {
        return Err("missing token".into());
    }
    Ok(map)
}
fn write(out: &Path, name: &str, body: &str) -> io::Result<()> {
    let tmp = out.join(format!(".{name}.{}", std::process::id()));
    let mut file = fs::File::create_new(&tmp)?;
    let result = file
        .write_all(body.as_bytes())
        .and_then(|_| file.sync_all())
        .and_then(|_| fs::rename(&tmp, out.join(name)));
    if result.is_err() {
        let _ = fs::remove_file(&tmp);
    }
    result
}
fn main() -> Result<()> {
    let mut args = env::args().skip(1);
    let usage = "syntax-theme apply <name> [--out DIR]";
    if args.next().as_deref() != Some("apply") {
        return Err(usage.into());
    }
    let name = args.next().ok_or(usage)?;
    let base = config()?;
    let out = match args.next().as_deref() {
        Some("--out") => PathBuf::from(args.next().ok_or(usage)?),
        None => base.join("generated"),
        _ => return Err(usage.into()),
    };
    if args.next().is_some() {
        return Err(usage.into());
    }
    let t = parse(&source(&base, &name)?)?;
    let [bg, surface, hi, border, text, dim, accent, _, _, err] = COLORS.map(|k| &t[k][1..]);
    let [mode, radius, width, height, ui, mono] = [
        "mode",
        "radius",
        "border_width",
        "bar_height",
        "font.ui",
        "font.mono",
    ]
    .map(|k| &t[k]);
    let mut lua=format!("return {{\n  mode = \"{mode}\",\n  radius = {radius},\n  border_width = {width},\n  bar_height = {height},\n  font = {{ ui = \"{ui}\", mono = \"{mono}\" }},\n");
    for k in COLORS {
        lua.push_str(&format!("  {k} = \"{}\",\n", t[k]))
    }
    lua.push_str("}\n");
    let i3 = format!(
        "font pango:{ui} 10
default_border pixel {width}
default_floating_border pixel {width}
client.focused #{accent} #{surface} #{text} #{accent} #{accent}
client.focused_inactive #{border} #{surface} #{dim} #{border} #{border}
client.unfocused #{border} #{bg} #{dim} #{border} #{border}
client.urgent #{err} #{surface} #{text} #{err} #{err}
client.background #{bg}
"
    );
    let resources = format!(
        "XTerm*faceName: {mono}
XTerm*faceSize: 10
XTerm*background: #{bg}
XTerm*foreground: #{text}
XTerm*cursorColor: #{accent}
XTerm*internalBorder: 6
"
    );
    let bar = format!(
        "bar {{
    mode dock
    position top
    height {height}
    font pango:{ui} 10
    tray_output none
    status_command i3status --config ~/.config/syntaxos/generated/i3status.conf
    colors {{
        background #{surface}
        statusline #{text}
        separator #{border}
        focused_workspace #{accent} #{hi} #{text}
        active_workspace #{border} #{surface} #{text}
        inactive_workspace #{surface} #{surface} #{dim}
        urgent_workspace #{err} #{surface} #{err}
    }}
}}
"
    );
    let rofi = format!(
        r#"* {{
    font: "{ui} 11";
    background-color: transparent;
    text-color: #{text};
}}
window {{
    background-color: #{bg};
    border: {width}px;
    border-color: #{border};
    border-radius: {radius}px;
    padding: 10px;
}}
mainbox {{ children: [ inputbar, listview ]; spacing: 6px; }}
inputbar {{ children: [ entry ]; background-color: #{surface}; padding: 6px; }}
entry {{ placeholder: "Search"; placeholder-color: #{dim}; }}
listview {{ lines: 8; columns: 1; }}
element {{ padding: 6px; }}
element selected {{ background-color: #{hi}; text-color: #{accent}; }}
element-text {{ text-color: inherit; highlight: bold; }}
"#
    );
    let foot = format!(
        "[main]
font={mono}
initial-color-theme={mode}
[colors-{mode}]
background={bg}
foreground={text}
selection-background={hi}
selection-foreground={text}
"
    );
    let fuzzel = format!(
        "[main]
font={ui}
[colors]
background={surface}ff
text={text}ff
match={accent}ff
selection={hi}ff
selection-text={text}ff
selection-match={accent}ff
border={border}ff
[border]
width={width}
radius={radius}
"
    );
    fs::create_dir_all(&out)?;
    for (name, body) in [
        ("theme.lua", lua),
        ("i3.include", i3),
        ("rofi.rasi", rofi),
        ("Xresources", resources),
        ("i3bar.include", bar),
        (
            "i3status.conf",
            include_str!("../../../ui/i3/i3status.conf").to_owned(),
        ),
        ("foot.ini", foot),
        ("fuzzel.ini", fuzzel),
    ] {
        write(&out, name, &body)?
    }
    Ok(())
}
