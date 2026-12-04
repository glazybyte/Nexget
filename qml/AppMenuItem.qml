import QtQuick
import QtQuick.Controls

MenuItem {
    id: it
    implicitHeight: 36
    contentItem: Text {
        text: it.text
        leftPadding: 10
        verticalAlignment: Text.AlignVCenter
        color: it.text === "Uninstall" ? "#FF8A8A" : Theme.text
        font.pixelSize: 13
    }
    background: Rectangle {
        radius: 8
        color: it.highlighted ? Theme.hover : "transparent"
    }
}
