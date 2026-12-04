import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts

PageScroll {
    id: root
    property string importStatus: ""
    FileDialog {
        id: importDialog
        title: "Import profile preset"
        currentFolder: store.downloadsPath
        nameFilters: ["Preset JSON files (*.json)", "All files (*)"]
        onAccepted: {
            if (store.importProfile(selectedFile.toString())) {
                root.importStatus = "Imported preset — highlighted below"
                importTimer.restart()
            } else {
                root.importStatus = "Could not import preset file"
                importTimer.restart()
            }
        }
    }
    Timer { id: importTimer; interval: 4500; onTriggered: root.importStatus = "" }
    function reveal() {
        for (var i = 0; i < reps.count; i++) {
            var c = reps.itemAt(i)
            if (c && c.hl) {
                var y = c.mapToItem(flick.contentItem, 0, 0).y
                flick.contentY = Math.max(0, Math.min(y - 24, flick.contentHeight - flick.height))
                return
            }
        }
    }
    Timer { id: revealTimer; interval: 60; onTriggered: root.reveal() }
    Component.onCompleted: revealTimer.start()
    Connections { target: store; function onHighlightChanged() { revealTimer.restart() } }
    PageTitle {
        title: "PC Setup Profiles"
        subtitle: "Configure a fresh Windows PC in one click with verified installers"
        Pill { label: "Import profile preset"; solid: true; onClicked: importDialog.open() }
    }
    Text {
        visible: root.importStatus !== ""
        text: root.importStatus
        color: Theme.green
        font.pixelSize: 13
    }
    Grid {
        columns: 2; spacing: 20
        Repeater {
            id: reps
            model: store.profiles
            Rectangle {
                id: card
                required property var modelData
                readonly property bool allIn: modelData.missing > 0 && modelData.inCart === modelData.missing
                readonly property bool hl: store.highlighted.indexOf(modelData.name) >= 0
                readonly property bool justExported: store.profileExport.name === modelData.name
                width: (root.cw - 20) / 2; height: 236; radius: 14
                color: hl ? Qt.rgba(124 / 255, 156 / 255, 1, 0.16) : allIn ? Qt.rgba(76 / 255, 125 / 255, 1, 0.12) : hh.hovered ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.04)
                border.width: hl ? 2 : 1
                border.color: hl ? "#9DB4FF" : allIn ? "#4C7DFF" : hh.hovered ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.1)
                Behavior on color { ColorAnimation { duration: 120 } }
                HoverHandler { id: hh }
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 22; spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14
                        Rectangle {
                            width: 44; height: 44; radius: 12; color: Qt.rgba(10 / 255, 12 / 255, 20 / 255, 0.55)
                            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
                            Icon { anchors.centerIn: parent; size: 22; d: Theme.icons[card.modelData.icon]; color: Theme.accentSoft }
                        }
                        Text { text: card.modelData.name; color: Theme.text; font.pixelSize: 18; font.weight: Font.Medium; elide: Text.ElideRight; Layout.maximumWidth: 160 }
                        Rectangle {
                            visible: card.modelData.custom
                            Layout.preferredHeight: 20; Layout.preferredWidth: ctag.implicitWidth + 16; radius: 10
                            color: Qt.rgba(76 / 255, 125 / 255, 1, 0.16)
                            border.width: 1; border.color: Qt.rgba(76 / 255, 125 / 255, 1, 0.4)
                            Text { id: ctag; anchors.centerIn: parent; text: "Custom"; color: Theme.accentSoft; font.pixelSize: 11 }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            visible: card.modelData.custom
                            text: "Export"; font.pixelSize: 13
                            color: em.containsMouse ? "white" : Theme.muted
                            MouseArea { id: em; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: store.exportProfile(card.modelData.name) }
                        }
                        Text {
                            visible: card.modelData.custom
                            text: "Delete"; font.pixelSize: 13
                            color: dm.containsMouse ? "#FF9A9A" : Theme.muted
                            MouseArea { id: dm; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: store.deleteProfile(card.modelData.name) }
                        }
                    }
                    Text { text: card.modelData.desc; color: "#B4B9CD"; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                    Item {  // overlapping icon stack of the apps in this profile
                        id: stack
                        Layout.fillWidth: true; Layout.preferredHeight: 36
                        readonly property int total: card.modelData.icons.length
                        Repeater {
                            model: card.modelData.icons.slice(0, 6)
                            AppIcon {
                                required property var modelData
                                required property int index
                                x: index * 24; width: 34; height: 34; radius: 10; z: 10 - index
                                color: "#14161F"
                                mono: modelData.mono; tint: modelData.tint; iconUrl: modelData.iconUrl || ""
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                        Text {
                            visible: stack.total > 6
                            x: Math.min(stack.total, 6) * 24 + 14
                            anchors.verticalCenter: parent.verticalCenter
                            text: "+" + (stack.total - 6); color: Theme.muted; font.pixelSize: 13
                        }
                    }
                    Item { Layout.fillHeight: true }
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: card.justExported ? "Exported: " + store.profileExport.path
                                                    : (card.modelData.total - card.modelData.missing) + " of " + card.modelData.total + " installed"
                            color: card.justExported ? Theme.green : Theme.muted
                            font.pixelSize: 13; Layout.fillWidth: true
                            elide: card.justExported ? Text.ElideMiddle : Text.ElideRight
                        }
                        Pill {
                            label: card.modelData.missing === 0 ? "Applied" : card.allIn ? "\u2713  Selected" : "Select"
                            solid: card.allIn
                            onClicked: if (card.modelData.missing > 0) store.toggleProfileCart(card.modelData.name)
                        }
                    }
                }
            }
        }
    }
    Panel {
        pad: 22
        Text { text: "Want your own preset?"; color: Theme.text; font.pixelSize: 16; font.weight: Font.Medium }
        Text { text: "Select apps in the catalog, open your cart and save them as your own profile. Or import a shared preset JSON / export what's installed on this PC as a blueprint."; color: Theme.muted; font.pixelSize: 14; width: parent.width; wrapMode: Text.WordWrap }
        Row {
            spacing: 12
            Pill { label: "Import profile preset"; solid: true; onClicked: importDialog.open() }
            Pill { label: "Open Migration & Blueprints"; onClicked: store.go("Migration & Blueprints") }
        }
    }
}
