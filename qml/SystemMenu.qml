import QtQuick
import QtQuick.Controls

Menu {
    padding: 6
    background: Rectangle {
        implicitWidth: 240; radius: 12; color: "#1B1E2B"
        border.color: Qt.rgba(1, 1, 1, 0.12)
    }
    AppMenuItem { text: "Dev Toolchain & PATH"; onTriggered: store.go(text) }
    AppMenuItem { text: "Migration & Blueprints"; onTriggered: store.go(text) }
    AppMenuItem { text: "Offline Repository"; onTriggered: store.go(text) }
    AppMenuItem { text: "Settings"; onTriggered: store.go(text) }
}
