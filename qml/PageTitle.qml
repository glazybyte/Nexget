import QtQuick

Item {
    id: t
    property string title
    property string subtitle
    default property alias trailing: rr.data
    width: parent ? parent.width : 0
    height: 56
    Column {
        anchors.verticalCenter: parent.verticalCenter
        spacing: 4
        Text { text: t.title; color: "white"; font.pixelSize: 24; font.weight: Font.DemiBold }
        Text { text: t.subtitle; color: Theme.muted; font.pixelSize: 14 }
    }
    Row { id: rr; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 10 }
}
