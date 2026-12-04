import QtQuick
import QtQuick.Layouts

Rectangle {
    id: it
    property string icon
    property string label
    property bool active: false
    property int badge: 0
    signal clicked()
    height: 34
    radius: 10
    color: active ? Qt.rgba(1, 1, 1, 0.12) : ma.containsMouse ? Theme.hover : "transparent"

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 12; anchors.rightMargin: 10
        spacing: 12
        Icon { d: Theme.icons[it.icon]; color: it.active || ma.containsMouse ? "white" : Theme.body }
        Text {
            text: it.label
            color: it.active || ma.containsMouse ? "white" : Theme.body
            font.pixelSize: 14
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
        Rectangle {
            visible: it.badge > 0
            width: Math.max(20, bt.implicitWidth + 12); height: 18; radius: 9
            color: Theme.accent
            Text { id: bt; anchors.centerIn: parent; text: it.badge; color: "white"; font.pixelSize: 11 }
        }
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: it.clicked()
    }
}
