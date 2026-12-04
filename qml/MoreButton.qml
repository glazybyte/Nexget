import QtQuick

Rectangle {
    id: b
    signal clicked()
    width: 32; height: 32; radius: 16
    color: ma.containsMouse ? Theme.hover : "transparent"
    Text { anchors.centerIn: parent; text: "•••"; color: Theme.body; font.pixelSize: 12 }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: b.clicked()
    }
}
