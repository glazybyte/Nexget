import QtQuick

Rectangle {
    id: t
    property bool checked: false
    signal toggled()
    width: 44; height: 24; radius: 12
    color: checked ? Theme.accent : Qt.rgba(1, 1, 1, 0.16)
    Behavior on color { ColorAnimation { duration: 120 } }
    Rectangle {
        y: 3; width: 18; height: 18; radius: 9; color: "white"
        x: t.checked ? 23 : 3
        Behavior on x { NumberAnimation { duration: 120 } }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: t.toggled() }
}
