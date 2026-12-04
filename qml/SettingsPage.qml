import QtQuick
import QtQuick.Layouts

PageScroll {
    id: root
    PageTitle { title: "Settings"; subtitle: "Verification, install behavior and setup" }

    SectionLabel { text: "Security" }
    Panel {
        Repeater {
            model: [{ k: "verifySha", t: "Verify SHA-256", d: "Check every download against its published hash before running it." },
                    { k: "verifyAuth", t: "Verify Authenticode signature", d: "Require a valid publisher signature on installers." }]
            ListRow {
                required property var modelData
                height: 68
                ColumnLayout { Layout.fillWidth: true; spacing: 2
                    Text { text: modelData.t; color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium }
                    Text { text: modelData.d; color: Theme.muted; font.pixelSize: 13 } }
                Toggle { checked: store.settings[modelData.k]; onToggled: store.toggleSetting(modelData.k) }
            }
        }
    }
    SectionLabel { text: "Install behavior" }
    Panel {
        Repeater {
            model: [{ k: "silent", t: "Silent installs", d: "Use unattended installers whenever the package supports them." },
                    { k: "autoUpdate", t: "Auto-update apps", d: "Install available updates in the background." },
                    { k: "offlineFirst", t: "Use offline repository first", d: "Prefer cached installers over downloading." },
                    { k: "startup", t: "Launch at startup", d: "Start Nexget when you sign in." }]
            ListRow {
                required property var modelData
                height: 68
                ColumnLayout { Layout.fillWidth: true; spacing: 2
                    Text { text: modelData.t; color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium }
                    Text { text: modelData.d; color: Theme.muted; font.pixelSize: 13 } }
                Toggle { checked: store.settings[modelData.k]; onToggled: store.toggleSetting(modelData.k) }
            }
        }
        ListRow {
            height: 68
            ColumnLayout { Layout.fillWidth: true; spacing: 2
                Text { text: "Concurrent downloads"; color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium }
                Text { text: "How many installers can download at once."; color: Theme.muted; font.pixelSize: 13 } }
            Pill { label: "−"; implicitWidth: 34; onClicked: store.setConcurrency(store.concurrency - 1) }
            Text { text: store.concurrency; color: Theme.text; font.pixelSize: 16; horizontalAlignment: Text.AlignHCenter; Layout.preferredWidth: 24 }
            Pill { label: "+"; implicitWidth: 34; onClicked: store.setConcurrency(store.concurrency + 1) }
        }
    }
    SectionLabel { text: "Setup" }
    Panel {
        ListRow {
            height: 68
            ColumnLayout { Layout.fillWidth: true; spacing: 2
                Text { text: "Re-run first-time setup"; color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium }
                Text { text: "Choose your categories again and refresh recommendations."; color: Theme.muted; font.pixelSize: 13 } }
            Pill { label: "Restart setup"; onClicked: store.resetSetup() }
        }
    }
}
