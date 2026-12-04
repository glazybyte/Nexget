import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card
    required property string appId
    required property string name
    required property string mono
    required property string tint
    required property string iconUrl
    required property string desc
    required property string status
    required property string stage
    required property real progress
    required property bool inCart
    readonly property bool busy: status === "installing"
    readonly property bool selectable: status === "available"

    height: 178
    radius: 14
    clip: true
    color: inCart ? Qt.rgba(76 / 255, 125 / 255, 1, 0.12) : hh.hovered ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.04)
    border.width: 1
    border.color: inCart ? "#4C7DFF" : hh.hovered ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.1)
    transform: Translate { y: hh.hovered ? -3 : 0; Behavior on y { NumberAnimation { duration: 120 } } }
    Behavior on color { ColorAnimation { duration: 120 } }
    HoverHandler { id: hh }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 10
        RowLayout {
            spacing: 14
            AppIcon { mono: card.mono; tint: card.tint; iconUrl: card.iconUrl }
            Text { text: card.name; color: Theme.text; font.pixelSize: 16; font.weight: Font.Medium; Layout.fillWidth: true; elide: Text.ElideRight }
        }
        Text {
            text: card.busy ? card.stage + " · " + Math.round(card.progress) + "%" : card.desc
            color: card.busy ? Theme.accentSoft : "#B4B9CD"; font.pixelSize: 14
            wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
            lineHeight: 1.15
            Layout.fillWidth: true
            Layout.fillHeight: true
            verticalAlignment: Text.AlignTop
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignBottom
            spacing: 6
            Item { Layout.fillWidth: true }
            Pill {
                hpad: 28
                label: card.busy ? "Cancel" : card.status === "update" ? "Update" : card.status === "updated" ? "Open" : "Install"
                solid: card.status === "update"
                onClicked: card.busy ? store.cancel(card.appId)
                           : card.status === "update" ? store.update(card.appId)
                           : card.status === "updated" ? store.openApp(card.appId)
                           : card.status === "available" ? store.install(card.appId) : undefined
            }
            Pill {
                hpad: 28
                visible: card.selectable
                label: card.inCart ? "\u2713  Selected" : "Select"
                solid: card.inCart
                onClicked: store.toggleCart(card.appId)
            }
        }
    }
    Rectangle {
        visible: card.busy
        anchors.bottom: parent.bottom
        width: parent.width * card.progress / 100; height: 3
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#4C7DFF" }
            GradientStop { position: 1; color: "#B06BFF" }
        }
    }
}
