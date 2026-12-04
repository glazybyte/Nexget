import QtQuick

Rectangle {
    id: sb
    color: Qt.rgba(1, 1, 1, 0.03)
    Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.stroke }

    readonly property var sections: [
        { title: "Core", items: [["dash", "Dashboard"], ["apps", "All Apps"], ["upd", "Updates"], ["queue", "Install Queue"]] },
        { title: "Environment & Tools", items: [["path", "Dev Toolchain & PATH"], ["prof", "PC Setup Profiles"],
                                               ["mig", "Migration & Blueprints"], ["off", "Offline Repository"], ["set", "Settings"]] }
    ]

    Flickable {
        anchors.fill: parent
        anchors.margins: 12
        contentHeight: col.height
        clip: true
        Column {
            id: col
            width: parent.width
            Repeater {
                model: sb.sections
                Column {
                    id: sec
                    required property var modelData
                    width: col.width
                    Text {
                        text: sec.modelData.title
                        color: Theme.dim; font.pixelSize: 12
                        font.capitalization: Font.AllUppercase; font.letterSpacing: 0.8
                        topPadding: 18; bottomPadding: 8; leftPadding: 12
                    }
                    Repeater {
                        model: sec.modelData.items
                        SideItem {
                            required property var modelData
                            width: sec.width
                            icon: modelData[0]
                            label: modelData[1]
                            active: store.page === modelData[1]
                            badge: modelData[1] === "Updates" ? store.updateCount : modelData[1] === "Install Queue" ? store.queueCount : 0
                            onClicked: store.go(modelData[1])
                        }
                    }
                }
            }
        }
    }
}
