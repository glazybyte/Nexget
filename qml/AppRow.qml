import QtQuick
import QtQuick.Layouts

Rectangle {
    id: row
    required property string appId
    required property string name
    required property string mono
    required property string tint
    required property string iconUrl
    required property string status
    required property string stage
    required property real progress

    readonly property bool busy: status === "installing"
    readonly property string label: busy ? stage + " · " + Math.round(progress) + "%"
                                    : status === "update" ? "Update Available" : "Updated"
    readonly property color dot: busy ? "#7C9CFF" : status === "update" ? "#5B8CFF" : Theme.green

    width: parent.width
    height: 64
    color: hh.hovered ? Theme.hover : "transparent"
    HoverHandler { id: hh }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stroke }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 12
        spacing: 16
        AppIcon { mono: row.mono; tint: row.tint; iconUrl: row.iconUrl }
        Text {
            text: row.name; color: Theme.text
            font.pixelSize: 16; font.weight: Font.Medium
            Layout.preferredWidth: 200
            elide: Text.ElideRight
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.maximumWidth: 420
            Layout.leftMargin: 40
            spacing: 6
            RowLayout {
                spacing: 10
                Rectangle { width: 8; height: 8; radius: 4; color: row.dot }
                Text {
                    text: row.label
                    color: row.busy ? Theme.accentSoft : "#D5D8E6"
                    font.pixelSize: 13
                    font.letterSpacing: row.busy ? 0.6 : 0
                }
            }
            Rectangle {
                visible: row.busy
                Layout.fillWidth: true
                height: 3; radius: 2
                color: Qt.rgba(1, 1, 1, 0.12)
                Rectangle {
                    width: parent.width * row.progress / 100
                    height: parent.height; radius: 2
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#4C7DFF" }
                        GradientStop { position: 1; color: "#B06BFF" }
                    }
                    Behavior on width { NumberAnimation { duration: 120 } }
                }
            }
        }
        Pill {
            label: row.busy ? "Cancel" : row.status === "update" ? "Update" : "Open"
            solid: row.status === "update"
            onClicked: row.busy ? store.cancel(row.appId)
                       : row.status === "update" ? store.update(row.appId)
                       : store.openApp(row.appId)
        }
    }
}
