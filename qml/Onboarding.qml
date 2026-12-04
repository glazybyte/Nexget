import QtQuick
import QtQuick.Layouts

Item {
    id: ob
    required property var window
    signal finished()
    DragHandler { target: null; onActiveChanged: if (active) ob.window.startSystemMove() }
    TrafficLights { window: ob.window; x: 24; y: 27 }

    component Tile: Rectangle {
        id: tile
        property string icon
        property string title
        property string sub
        property bool selected: false
        signal clicked()
        Layout.fillWidth: true
        Layout.preferredHeight: 150
        radius: 14
        color: selected ? Qt.rgba(76 / 255, 125 / 255, 1, 0.15) : hh.hovered ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.04)
        border.width: 1
        border.color: selected ? "#4C7DFF" : hh.hovered ? Qt.rgba(1, 1, 1, 0.28) : Qt.rgba(1, 1, 1, 0.12)
        transform: Translate { y: hh.hovered ? -3 : 0; Behavior on y { NumberAnimation { duration: 120 } } }
        Behavior on color { ColorAnimation { duration: 120 } }
        HoverHandler { id: hh; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: tile.clicked() }
        Column {
            x: 20; y: 20; spacing: 4
            Rectangle {
                width: 44; height: 44; radius: 12
                color: Qt.rgba(10 / 255, 12 / 255, 20 / 255, 0.55)
                border.width: 1; border.color: tile.selected ? "#4C7DFF" : Qt.rgba(1, 1, 1, 0.14)
                Icon { anchors.centerIn: parent; size: 22; d: Theme.icons[tile.icon]; color: tile.selected ? Theme.accentSoft : Theme.body }
            }
            Item { width: 1; height: 6 }
            Text { text: tile.title; color: Theme.text; font.pixelSize: 16; font.weight: Font.Medium }
            Text { text: tile.sub; color: Theme.muted; font.pixelSize: 13 }
        }
        Rectangle {
            visible: tile.selected
            x: parent.width - 40; y: 14; width: 26; height: 26; radius: 13; color: Theme.accent
            Icon { anchors.centerIn: parent; size: 15; stroke: 2.4; d: Theme.icons.check; color: "white" }
        }
    }

    ColumnLayout {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(parent.width - 112, 1020)
        spacing: 0
        Image {
    source: "nexget_logo.png"
    Layout.preferredWidth: 64; Layout.preferredHeight: 64
    Layout.bottomMargin: 16
    fillMode: Image.PreserveAspectFit
}
        Text { text: "WELCOME · PERSONALIZE"; color: "#7C9CFF"; font.pixelSize: 12; font.letterSpacing: 1.2 }
        Text { text: "What do you need on this PC?"; color: "white"; font.pixelSize: 34; font.weight: Font.DemiBold; topPadding: 10; bottomPadding: 8 }
        Text {
            Layout.preferredWidth: 620; wrapMode: Text.WordWrap; lineHeight: 1.2; bottomPadding: 30
            text: "Pick the categories you care about. We'll put verified apps for them at the top of your catalog. You can change this anytime in Settings."
            color: "#B4B9CD"; font.pixelSize: 16
        }
        GridLayout {
            Layout.fillWidth: true
            columns: 4; columnSpacing: 18; rowSpacing: 18
            Repeater {
                model: store.categories
                Tile {
                    required property var modelData
                    icon: modelData.icon; title: modelData.name; sub: modelData.eg
                    selected: store.selected.indexOf(modelData.name) >= 0
                    onClicked: store.toggleCategory(modelData.name)
                }
            }
            Tile {
                icon: "plus"; title: "Not sure yet"; sub: "Start with popular essentials"
                onClicked: { store.skip(); ob.finished() }
            }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.topMargin: 40; spacing: 20
            Text {
                text: "Skip for now"; color: Theme.body; font.pixelSize: 14
                TapHandler { onTapped: { store.skip(); ob.finished() } }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
            }
            Item { Layout.fillWidth: true }
            Text { text: store.selected.length + " categories selected"; color: Theme.muted; font.pixelSize: 14 }
            Pill { label: "Show my recommendations"; solid: true; implicitHeight: 42; onClicked: ob.finished() }
        }
    }
}
