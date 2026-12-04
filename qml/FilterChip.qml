import QtQuick

// Selectable pill used for the catalog category tabs.
Rectangle {
    id: chip
    property string label
    property bool active: false
    signal clicked()
    height: 32
    width: t.implicitWidth + 28
    radius: 16
    color: active ? Qt.rgba(76 / 255, 125 / 255, 1, 0.18)
                  : ma.containsMouse ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.04)
    border.width: 1
    border.color: active ? Qt.rgba(76 / 255, 125 / 255, 1, 0.6)
                         : ma.containsMouse ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(1, 1, 1, 0.12)
    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on border.color { ColorAnimation { duration: 120 } }

    Text {
        id: t
        anchors.centerIn: parent
        text: chip.label
        color: chip.active ? Theme.accentSoft : ma.containsMouse ? "white" : Theme.muted
        font.pixelSize: 13
        font.weight: chip.active ? Font.Medium : Font.Normal
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: chip.clicked()
    }
}
