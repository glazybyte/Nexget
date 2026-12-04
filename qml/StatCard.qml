import QtQuick

Rectangle {
    property string label
    property string value
    property string hint
    property string icon
    height: 112
    radius: 14
    color: Qt.rgba(1, 1, 1, 0.04)
    border.width: 1
    border.color: Qt.rgba(1, 1, 1, 0.1)
    Icon { x: parent.width - 42; y: 18; d: Theme.icons[parent.icon]; size: 22; color: Theme.dim }
    Column {
        x: 20; y: 18; spacing: 2
        Text { text: parent.parent.value; color: "white"; font.pixelSize: 32; font.weight: Font.DemiBold }
        Text { text: parent.parent.label; color: Theme.text; font.pixelSize: 14 }
        Text { text: parent.parent.hint; color: Theme.dim; font.pixelSize: 12 }
    }
}
