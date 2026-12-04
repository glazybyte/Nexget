import QtQuick
import QtQuick.Controls

Item {
    id: root
    default property alias content: col.data
    readonly property real cw: width - 72   // usable content width
    property alias flick: fl
    Flickable {
        id: fl
        anchors.fill: parent
        clip: true
        contentWidth: width
        contentHeight: col.height + 56
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        Column { id: col; x: 36; y: 28; width: root.cw; spacing: 14 }
    }
}
