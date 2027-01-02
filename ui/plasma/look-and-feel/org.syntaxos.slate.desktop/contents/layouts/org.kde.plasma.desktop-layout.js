// Plasma shell scripting API v1. Runs on initial layout creation.
var panel = new Panel();
panel.location = "bottom";
panel.height = 38;
panel.floating = false;
panel.floatingApplets = false;
panel.opacity = "opaque";
panel.addWidget("org.kde.plasma.kickoff");
var tasks = panel.addWidget("org.kde.plasma.icontasks");
var pins = ["applications:firefox.desktop", "applications:org.kde.dolphin.desktop",
            "applications:org.kde.konsole.desktop"];
if (applicationExists("steam.desktop")) {
    pins.push("applications:steam.desktop");
}
pins.push("applications:syntax-ctl.desktop");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", pins);
panel.addWidget("org.kde.plasma.systemtray");
panel.addWidget("org.kde.plasma.digitalclock");

var screens = desktopsForActivity(currentActivity());
for (var i = 0; i < screens.length; ++i) {
    var desktop = screens[i];
    desktop.wallpaperPlugin = "org.kde.image";
    desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktop.writeConfig("Image", "file:///usr/share/backgrounds/syntaxos/slate.png");
}
