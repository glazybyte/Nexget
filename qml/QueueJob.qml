import QtQuick
import QtQuick.Layouts

Rectangle {
    id: j
    required property string appId
    required property string name
    required property string mono
    required property string tint
    required property string iconUrl
    required property string stage
    required property real progress
    width: parent.width
    height: jc.height + 36
    color: hh.hovered ? Theme.hover : "transparent"
    HoverHandler { id: hh }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stroke }
    Column {
        id: jc
        x: 20; y: 18; width: parent.width - 40; spacing: 12
        RowLayout {
            width: parent.width; spacing: 16
            AppIcon { mono: j.mono; tint: j.tint; iconUrl: j.iconUrl }
            Column {
                Text { text: j.name; color: Theme.text; font.pixelSize: 16; font.weight: Font.Medium }
                Text { text: j.stage + " · " + Math.round(j.progress) + "%"; color: Theme.accentSoft; font.pixelSize: 13; font.letterSpacing: 0.6 }
            }
            Item { Layout.fillWidth: true }
            Pill { label: "Cancel"; onClicked: store.cancel(j.appId) }
        }
        Rectangle {
            width: parent.width; height: 3; radius: 2; color: Qt.rgba(1, 1, 1, 0.12)
            Rectangle {
                width: parent.width * j.progress / 100; height: parent.height; radius: 2
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#4C7DFF" }
                    GradientStop { position: 1; color: "#B06BFF" }
                }
                Behavior on width { NumberAnimation { duration: 120 } }
            }
        }
        StageStrip { stage: j.stage; width: parent.width }
    }
}
