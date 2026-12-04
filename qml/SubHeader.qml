import QtQuick

Item {
    id: sh
    readonly property bool filterable: store.page === "All Apps" || store.page === "Installed"
    implicitHeight: 52
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stroke }
    Text {
        x: 28; anchors.verticalCenter: parent.verticalCenter
        text: store.page; color: Theme.text; font.pixelSize: 18; font.weight: Font.Medium
    }
    Row {
        visible: sh.filterable
        x: 250 + 90; height: parent.height; spacing: 36
        Repeater {
            model: store.sources
            Item {
                id: t
                required property string modelData
                width: l.width; height: sh.height
                Text {
                    id: l; anchors.verticalCenter: parent.verticalCenter
                    text: t.modelData; font.pixelSize: 14
                    color: store.source === t.modelData || m.containsMouse ? "white" : Theme.muted
                }
                Rectangle { visible: store.source === t.modelData; anchors.bottom: parent.bottom; width: parent.width; height: 2; color: "#4C7DFF" }
                MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; onClicked: store.setSource(t.modelData) }
            }
        }
    }
}
