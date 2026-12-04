import QtQuick
import QtQuick.Controls

Flickable {
    id: fl
    clip: true
    contentWidth: width
    contentHeight: col.height + 56 + 90  // room for the floating cart bar
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { }

    component SectionLabel: Text {
        color: Theme.dim; font.pixelSize: 13
        font.capitalization: Font.AllUppercase; font.letterSpacing: 0.8
    }

    Column {
        id: col
        x: 36; y: 28
        width: fl.width - 72
        spacing: 10

        // ---- hero ----
        Rectangle {
            width: parent.width; height: 224; radius: 16; clip: true
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#2F5BFF" }
                GradientStop { position: 0.55; color: "#8B3BFF" }
                GradientStop { position: 1; color: "#FF3D9A" }
            }
            Rectangle {  // 3D-ish torus
                x: parent.width - 300; y: -40; width: 230; height: 230; radius: 115
                color: "transparent"; border.width: 44; border.color: Qt.rgba(0.75, 0.67, 1, 0.65)
            }
            Rectangle { x: parent.width - 380; y: 100; width: 56; height: 56; radius: 14; rotation: 25; color: Qt.rgba(1, 0.47, 0.35, 0.8) }
            Rectangle { x: parent.width - 60; y: 150; width: 22; height: 22; radius: 11; color: "#8A6BFF" }
            Column {
                x: 36; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                Text { text: "TURNKEY PC SETUP PROFILES"; color: Qt.rgba(1, 1, 1, 0.85); font.pixelSize: 12; font.letterSpacing: 1.2 }
                Text { text: "Developer, AI/ML & Gaming Presets"; color: "white"; font.pixelSize: 26; font.weight: Font.DemiBold }
                Text {
                    width: 430; wrapMode: Text.WordWrap; lineHeight: 1.2
                    text: "Configure a fresh Windows PC in one click with verified WinGet & silent installers."
                    color: Qt.rgba(1, 1, 1, 0.92); font.pixelSize: 14
                }
                Item { width: 1; height: 4 }
                Pill { label: "Explore Profiles"; solid: true; implicitHeight: 38; onClicked: store.go("PC Setup Profiles") }
            }
        }
        Item { width: 1; height: 12 }

        // ---- category tabs (multi-select; "All" clears the rest) ----
        SectionLabel { text: "Browse Apps" }
        Flow {
            width: parent.width
            spacing: 10
            Repeater {
                model: ["All"].concat(store.categories.map(function (c) { return c.name }))
                FilterChip {
                    required property string modelData
                    label: modelData
                    active: modelData === "All" ? store.filters.length === 0 : store.filters.indexOf(modelData) >= 0
                    onClicked: store.toggleFilter(modelData)
                }
            }
        }
        Text {
            visible: gridRep.count === 0
            text: store.searching ? "Searching WinGet marketplace..." : "No apps match the current filter."
            color: store.searching ? Theme.accentSoft : Theme.muted; font.pixelSize: 15
        }
        Grid {
            id: appGrid
            readonly property int cols: col.width >= 880 ? 3 : 2
            columns: cols; spacing: 20
            Repeater {
                id: gridRep
                model: store.catalogModel
                AppCard { width: (col.width - (appGrid.cols - 1) * 20) / appGrid.cols }
            }
        }
        Item { width: 1; height: 12 }

        // ---- installed & managed ----
        SectionLabel { text: "Installed & Managed" }
        Rectangle {
            width: parent.width; height: rows.height; radius: 14; clip: true
            color: Qt.rgba(1, 1, 1, 0.03)
            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.1)
            Column {
                id: rows
                width: parent.width
                Repeater { model: installedModel; AppRow { } }
            }
        }
    }
}
