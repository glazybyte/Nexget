import QtQuick
import QtQuick.Layouts

Rectangle {
    id: r
    default property alias content: rl.data
    width: parent ? parent.width : 0
    height: 56
    color: hh.hovered ? Theme.hover : "transparent"
    HoverHandler { id: hh }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stroke }
    RowLayout { id: rl; anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 16; spacing: 16 }
}
