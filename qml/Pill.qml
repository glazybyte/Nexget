import QtQuick

Rectangle {
    id: r
    property string label
    property bool solid: false
    property int hpad: 40
    signal clicked()
    implicitWidth: t.implicitWidth + hpad
    implicitHeight: 34
    radius: 999
    color: solid ? (ma.containsMouse ? "#4F7DFF" : Theme.accent)
                 : (ma.containsMouse ? Qt.rgba(1, 1, 1, 0.1) : "transparent")
    border.width: solid ? 0 : 1
    border.color: Qt.rgba(1, 1, 1, 0.4)
    Behavior on color { ColorAnimation { duration: 120 } }

    Text {
        id: t
        anchors.centerIn: parent
        text: r.label
        color: "white"
        font.pixelSize: 14
        font.weight: Font.Medium
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: r.clicked()
    }
}
