import QtQuick

PageScroll {
    id: root
    PageTitle {
        title: "Dashboard"
        subtitle: "Overview of this PC and the install engine"
        Pill { label: store.checkingUpdates ? "Checking..." : "Check updates"; onClicked: { store.checkUpdates(); store.go("Updates") } }
    }
    Row {
        spacing: 16
        StatCard { width: (root.cw - 48) / 4; label: "Installed apps"; value: store.installedCount; hint: "Managed by Nexget"; icon: "apps" }
        StatCard { width: (root.cw - 48) / 4; label: "Updates available"; value: store.updateCount; hint: "Ready to install"; icon: "upd" }
        StatCard { width: (root.cw - 48) / 4; label: "Active jobs"; value: store.queueCount; hint: "In the install queue"; icon: "queue" }
        StatCard { width: (root.cw - 48) / 4; label: "Engine"; value: store.checkingUpdates ? "Scanning" : store.queueCount > 0 ? "Active" : "Ready"; hint: (store.isElevated ? "Admin · " : "Standard · ") + (store.settings.verifySha ? "SHA-256 on" : "Verification off"); icon: "sec" }
    }
    Row {
        spacing: 16
        Panel {
            width: (root.cw - 16) * 0.62; pad: 22
            SectionLabel { text: "Recent activity" }
            Text {
                visible: store.log.length === 0
                text: "Nothing yet. Installs, updates and exports will show up here."
                color: Theme.muted; font.pixelSize: 14
            }
            Repeater { model: store.log.slice(0, 8); Text { required property string modelData; text: modelData; color: Theme.body; font.pixelSize: 14 } }
        }
        Panel {
            width: (root.cw - 16) * 0.38 - 0.01; pad: 22
            SectionLabel { text: "Quick actions" }
            Pill { width: parent.width; label: "Apply a setup profile"; onClicked: store.go("PC Setup Profiles") }
            Pill { width: parent.width; label: "Open install queue"; onClicked: store.go("Install Queue") }
            Pill { width: parent.width; label: "Export a blueprint"; onClicked: store.go("Migration & Blueprints") }
            Pill { width: parent.width; label: "Offline repository"; onClicked: store.go("Offline Repository") }
        }
    }
}
