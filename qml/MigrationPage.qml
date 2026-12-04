import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts

PageScroll {
    id: root
    property bool creating: false
    property string done: ""
    property string query: ""
    readonly property int pickedCount: store.pickedCount
    function reset() { creating = false; store.clearPicked(); nm.text = ""; sq.text = "" }
    FileDialog {
        id: importDialog
        title: "Import profile preset"
        currentFolder: store.downloadsPath
        nameFilters: ["Preset JSON files (*.json)", "All files (*)"]
        onAccepted: {
            if (store.importProfile(selectedFile.toString())) {
                root.creating = false
                root.done = "Imported to PC Setup Profiles"
            }
        }
    }
    PageTitle { title: "Migration & Blueprints"; subtitle: "Capture this PC's apps and re-create them anywhere" }
    Panel {
        pad: 22
        Text { text: "Create a new profile"; color: Theme.text; font.pixelSize: 16; font.weight: Font.Medium }
        Text {
            width: parent.width; wrapMode: Text.WordWrap
            text: "Pick any apps and save them as your own profile. It shows up in PC Setup Profiles, ready to select and export."
            color: Theme.muted; font.pixelSize: 14
        }
        Row {
            spacing: 14
            Pill { visible: !root.creating; label: "Create new"; solid: true; onClicked: { root.done = ""; root.creating = true } }
            Pill {
                visible: !root.creating
                label: store.detecting ? "Detecting..." : "Detect Your apps"
                enabled: !store.detecting
                opacity: enabled ? 1 : 0.6
                onClicked: { root.done = ""; root.creating = true; store.detectInstalledApps() }
            }
            Pill {
                visible: !root.creating
                label: "Import profile preset"
                onClicked: { root.done = ""; importDialog.open() }
            }
            Text { visible: root.done !== "" && !root.creating; anchors.verticalCenter: parent.verticalCenter; text: "\u2713  " + root.done; color: Theme.green; font.pixelSize: 13 }
            Pill { visible: root.done !== "" && !root.creating; label: "Open profiles"; onClicked: store.go("PC Setup Profiles") }
        }
        Column {
            id: builder
            visible: root.creating
            width: parent.width
            spacing: 14
            Rectangle {
                width: parent.width; height: 40; radius: 20
                color: Qt.rgba(0, 0, 0, 0.35)
                border.width: 1; border.color: nm.activeFocus ? "#4C7DFF" : Theme.stroke
                TextInput {
                    id: nm
                    anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 18
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.text; font.pixelSize: 14; clip: true; selectByMouse: true
                    Text { visible: !nm.length; anchors.verticalCenter: parent.verticalCenter; text: "Profile name\u2026"; color: Theme.dim; font.pixelSize: 14 }
                }
            }
            Rectangle {
                width: parent.width; height: 40; radius: 20
                color: Qt.rgba(0, 0, 0, 0.35)
                border.width: 1; border.color: sq.activeFocus ? "#4C7DFF" : Theme.stroke
                RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16; spacing: 10
                    Icon { d: Theme.icons.search; color: Theme.dim }
                    TextInput {
                        id: sq
                        Layout.fillWidth: true
                        color: Theme.text; font.pixelSize: 14; clip: true; selectByMouse: true
                        onTextChanged: root.query = text.trim().toLowerCase()
                        Text { visible: !sq.length; text: "Search apps\u2026"; color: Theme.dim; font.pixelSize: 14 }
                    }
                    Text {
                        visible: sq.length > 0; text: "\u2715"; font.pixelSize: 12
                        color: cx.containsMouse ? "white" : Theme.muted
                        MouseArea { id: cx; anchors.fill: parent; anchors.margins: -8; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: sq.text = "" }
                    }
                }
            }
            Text { visible: pick.height === 0 && !store.detecting; text: "No apps match your search."; color: Theme.muted; font.pixelSize: 14 }
            Text { visible: store.detecting; text: "Scanning installed software on this PC..."; color: Theme.accentSoft; font.pixelSize: 13 }
            Grid {
                id: pick
                columns: 2; spacing: 12
                width: parent.width
                Repeater {
                    model: store.migrationModel
                    Rectangle {
                        id: tile
                        required property string appId
                        required property string name
                        required property string mono
                        required property string tint
                        required property string iconUrl
                        required property string category
                        required property bool picked
                        readonly property bool on: picked
                        visible: root.query === "" || name.toLowerCase().indexOf(root.query) >= 0
                                 || category.toLowerCase().indexOf(root.query) >= 0
                        width: (pick.width - 12) / 2; height: 52; radius: 12
                        color: on ? Qt.rgba(76 / 255, 125 / 255, 1, 0.14) : tm.containsMouse ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.04)
                        border.width: 1
                        border.color: on ? "#4C7DFF" : Qt.rgba(1, 1, 1, 0.1)
                        Behavior on color { ColorAnimation { duration: 120 } }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 14; spacing: 12
                            AppIcon { mono: tile.mono; tint: tile.tint; iconUrl: tile.iconUrl; width: 32; height: 32; radius: 9 }
                            Text { text: tile.name; color: Theme.text; font.pixelSize: 14; Layout.fillWidth: true; elide: Text.ElideRight }
                            Text { text: tile.category; color: Theme.dim; font.pixelSize: 12; elide: Text.ElideRight; Layout.maximumWidth: 90 }
                            Rectangle {
                                Layout.preferredWidth: 22; Layout.preferredHeight: 22; radius: 11
                                color: tile.on ? Theme.accent : "transparent"
                                border.width: tile.on ? 0 : 1; border.color: Qt.rgba(1, 1, 1, 0.3)
                                Icon { visible: tile.on; anchors.centerIn: parent; size: 13; stroke: 2.4; d: Theme.icons.check; color: "white" }
                            }
                        }
                        MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: store.togglePicked(tile.appId) }
                    }
                }
            }
            Row {
                spacing: 12
                Pill {
                    label: "Save profile"; solid: true
                    enabled: nm.text.trim().length > 0 && root.pickedCount > 0
                    opacity: enabled ? 1 : 0.45
                    onClicked: if (store.createProfile(nm.text, store.pickedIds)) { root.done = "Saved to PC Setup Profiles"; root.reset() }
                }
                Pill {
                    label: store.detecting ? "Detecting..." : "Detect Your apps"
                    enabled: !store.detecting
                    opacity: enabled ? 1 : 0.6
                    onClicked: store.detectInstalledApps()
                }
                Pill { label: "Cancel"; onClicked: root.reset() }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.pickedCount + (root.pickedCount === 1 ? " app selected" : " apps selected")
                    color: Theme.muted; font.pixelSize: 13
                }
            }
        }
    }
    Panel {
        pad: 22
        Text { text: "Export a blueprint"; color: Theme.text; font.pixelSize: 16; font.weight: Font.Medium }
        Text { text: "Saves the list of installed apps as a JSON file in your Nexget folder."; color: Theme.muted; font.pixelSize: 14 }
        Pill { label: "Export blueprint"; solid: true; onClicked: store.exportBlueprint() }
        Text { visible: store.lastExport !== ""; text: "Saved to " + store.lastExport; color: Theme.accentSoft; font.pixelSize: 12; elide: Text.ElideMiddle; width: parent.width }
    }
    SectionLabel { text: "Saved blueprints" }
    Panel {
        Text { visible: store.blueprints.length === 0; padding: 24; text: "No blueprints yet."; color: Theme.muted; font.pixelSize: 15 }
        Repeater {
            model: store.blueprints
            ListRow {
                required property var modelData
                Text { text: modelData.name; color: Theme.text; font.pixelSize: 15; Layout.fillWidth: true; elide: Text.ElideRight }
                Text { text: modelData.count + " apps"; color: Theme.muted; font.pixelSize: 13 }
                Pill { label: "Apply"; onClicked: store.applyBlueprint(modelData.path) }
            }
        }
    }
}
