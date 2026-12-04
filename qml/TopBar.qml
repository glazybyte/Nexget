import QtQuick
import QtQuick.Layouts

Item {
    id: bar
    required property var window
    readonly property int current: {
        const p = store.page
        if (p === "Installed") return 1
        if (p === "PC Setup Profiles") return 2
        if (p === "Install Queue") return 3
        if (["Dev Toolchain & PATH", "Migration & Blueprints", "Offline Repository", "Settings"].indexOf(p) >= 0) return 4
        return 0
    }
    readonly property var targets: ["All Apps", "Installed", "PC Setup Profiles", "Install Queue", ""]
    implicitHeight: 66
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stroke }
    DragHandler { target: null; onActiveChanged: if (active) bar.window.startSystemMove() }
    SystemMenu { id: sysMenu }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 24; anchors.rightMargin: 24
        spacing: 30
        TrafficLights { window: bar.window; Layout.preferredWidth: 140; Layout.alignment: Qt.AlignVCenter }

        Row {
            spacing: 26
            Layout.fillHeight: true
            Repeater {
                model: [{ t: "Catalog" }, { t: "Installed" }, { t: "Profiles", dot: true },
                        { t: "Queue", badge: true }, { t: "System" }]
                Item {
                    id: tab
                    required property var modelData
                    required property int index
                    height: bar.height
                    width: lbl.width + (modelData.dot ? 12 : modelData.badge ? 24 : 0)
                    Text {
                        id: lbl
                        anchors.verticalCenter: parent.verticalCenter
                        text: tab.modelData.t
                        font.pixelSize: 15
                        color: bar.current === tab.index || tm.containsMouse ? "white" : Theme.muted
                    }
                    Rectangle { visible: !!tab.modelData.dot; x: lbl.width + 4; y: 20; width: 6; height: 6; radius: 3; color: "#4C7DFF" }
                    Rectangle {
                        visible: !!tab.modelData.badge && store.queueCount > 0
                        x: lbl.width + 4; y: 18; width: 16; height: 16; radius: 8; color: "#4C7DFF"
                        Text { anchors.centerIn: parent; text: store.queueCount; color: "white"; font.pixelSize: 10 }
                    }
                    Rectangle {
                        visible: bar.current === tab.index
                        anchors.bottom: parent.bottom; width: parent.width; height: 2; radius: 1; color: "#4C7DFF"
                    }
                    MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true; onClicked: tab.index === 4 ? sysMenu.popup(tab, 0, tab.height - 8) : store.go(bar.targets[tab.index]) }
                }
            }
        }
        Item { Layout.fillWidth: true }

        Rectangle {
            Layout.preferredWidth: 380; Layout.preferredHeight: 38
            radius: 19
            color: Qt.rgba(0, 0, 0, 0.35)
            border.width: 1; border.color: sf.activeFocus ? "#4C7DFF" : Theme.stroke
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16; spacing: 10
                Icon { d: Theme.icons.search; color: Theme.dim }
                TextInput {
                    id: sf
                    Layout.fillWidth: true
                    color: Theme.text; font.pixelSize: 14; clip: true
                    selectByMouse: true
                    onTextEdited: {
                        store.setQuery(text)
                        // a profile name match wins when no app name matches (so typing app names never jumps away)
                        if (store.matchProfiles(text) && !store.hasApp(text))
                            store.go("PC Setup Profiles")
                        else if (text && store.page !== "All Apps" && store.page !== "Installed")
                            store.go("All Apps")
                    }
                    onAccepted: {
                        if (store.matchProfiles(text) && !store.hasApp(text))
                            store.go("PC Setup Profiles")
                        else if (text.trim().length >= 2) {
                            if (store.page !== "All Apps" && store.page !== "Installed")
                                store.go("All Apps")
                            store.searchMarketplace(text)
                        }
                    }
                    Text {
                        visible: !sf.length
                        text: "Search verified apps, WinGet marketplace, or profiles..."
                        color: Theme.dim; font.pixelSize: 14
                    }
                }
            }
        }
        Item {
            width: 24; height: 24
            Icon { d: Theme.icons.bell; color: Theme.text; size: 22 }
            Rectangle {
                visible: store.updateCount > 0
                x: 12; y: -8; width: 16; height: 16; radius: 8; color: "#4C7DFF"
                Text { anchors.centerIn: parent; text: store.updateCount; color: "white"; font.pixelSize: 10 }
            }
            MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; onClicked: store.go("Updates") }
        }
        Item {
            width: 24; height: 24
            Icon {
                d: Theme.icons.upd
                color: store.checkingUpdates ? Theme.accentSoft : "#7DE0A8"
                size: 22
            }
            MouseArea {
                anchors.fill: parent; anchors.margins: -6
                cursorShape: Qt.PointingHandCursor
                onClicked: store.checkUpdates()
            }
        }
    }
}
