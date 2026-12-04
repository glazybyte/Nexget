import QtQuick
import QtQuick.Controls

Menu {
    padding: 6
    background: Rectangle {
        implicitWidth: 220
        radius: 12
        color: "#1B1E2B"
        border.color: Qt.rgba(1, 1, 1, 0.12)
    }
    AppMenuItem { text: "View logs" }
    AppMenuItem { text: "Verify SHA-256" }
    AppMenuItem { text: "Verify Authenticode" }
    AppMenuItem { text: "Uninstall" }
}
