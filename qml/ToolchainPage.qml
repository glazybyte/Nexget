import QtQuick
import QtQuick.Layouts

PageScroll {
    PageTitle {
        title: "Dev Toolchain & PATH"
        subtitle: "Read-only view of the runtimes and PATH entries Nexget can see"
        Pill { label: "Rescan"; onClicked: store.rescan() }
    }
    SectionLabel { text: "Detected toolchains" }
    Panel {
        Repeater {
            model: store.toolchains
            ListRow {
                required property var modelData
                Rectangle { width: 8; height: 8; radius: 4; color: modelData.path ? Theme.green : Theme.dim }
                Text { text: modelData.name; color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium; Layout.preferredWidth: 120 }
                Text { text: modelData.path || "Not found on PATH"; color: modelData.path ? Theme.body : Theme.dim; font.pixelSize: 13; elide: Text.ElideMiddle; Layout.fillWidth: true }
            }
        }
    }
    SectionLabel { text: "PATH entries (" + store.pathEntries.length + ")" }
    Panel {
        Repeater {
            model: store.pathEntries
            ListRow {
                required property var modelData
                required property int index
                height: 44
                Text { text: index + 1; color: Theme.dim; font.pixelSize: 12; Layout.preferredWidth: 24 }
                Text { text: modelData.path; color: Theme.body; font.pixelSize: 13; elide: Text.ElideMiddle; Layout.fillWidth: true }
                Rectangle {
                    visible: !modelData.exists || modelData.dup
                    width: ct.implicitWidth + 20; height: 22; radius: 11
                    color: Qt.rgba(1, 0.54, 0.54, 0.14); border.width: 1; border.color: Qt.rgba(1, 0.54, 0.54, 0.4)
                    Text { id: ct; anchors.centerIn: parent; text: !modelData.exists ? "Missing" : "Duplicate"; color: "#FF9A9A"; font.pixelSize: 12 }
                }
            }
        }
    }
}
