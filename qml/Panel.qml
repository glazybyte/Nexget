import QtQuick

Rectangle {
    id: p
    property int pad: 0
    default property alias content: inner.data
    width: parent ? parent.width : 0
    height: inner.height + 2 * pad
    radius: 14
    clip: true
    color: Qt.rgba(1, 1, 1, 0.03)
    border.width: 1
    border.color: Qt.rgba(1, 1, 1, 0.1)
    Column { id: inner; x: p.pad; y: p.pad; width: p.width - 2 * p.pad; spacing: 10 }
}
