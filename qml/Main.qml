import QtQuick
import QtQuick.Window
import QtQuick.Layouts

Window {
    id: win
    visible: true
    width: Math.min(1200, Screen.desktopAvailableWidth - 60)
    height: Math.min(720, Screen.desktopAvailableHeight - 60)
    minimumWidth: 980; minimumHeight: 600
    title: "Nexget — Windows Setup & Management Center"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: "transparent"
    readonly property var pages: ({
        "Dashboard": "DashboardPage.qml", "All Apps": "Catalog.qml", "Updates": "UpdatesPage.qml",
        "Install Queue": "QueuePage.qml", "Installed": "InstalledPage.qml",
        "PC Setup Profiles": "ProfilesPage.qml", "Dev Toolchain & PATH": "ToolchainPage.qml",
        "Migration & Blueprints": "MigrationPage.qml", "Offline Repository": "OfflinePage.qml",
        "Settings": "SettingsPage.qml"
    })

    Rectangle {
        anchors.fill: parent
        radius: 16
        color: Theme.glass
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.1)

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 1
            spacing: 0
            visible: store.onboarded
            TopBar { Layout.fillWidth: true; window: win }
            SubHeader { Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
                Sidebar { Layout.preferredWidth: 250; Layout.fillHeight: true }
                Item {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    Loader {
                        id: pageLoader
                        anchors.fill: parent
                        source: win.pages[store.page] ?? "Catalog.qml"
                        onStatusChanged: if (status === Loader.Error) console.error("Nexget: failed to load", source)
                    }
                    CartBar {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 22
                        width: Math.min(720, parent.width - 72)
                    }
                    Text {
                        visible: pageLoader.status === Loader.Error
                        anchors.centerIn: parent
                        width: parent.width - 80
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                        color: "#FF9A9A"; font.pixelSize: 15
                        text: "Couldn't load " + pageLoader.source + "\nRun `python main.py` in a terminal to see the QML error."
                    }
                }
            }
        }
        Onboarding { anchors.fill: parent; visible: !store.onboarded; window: win; onFinished: store.finishOnboarding() }
    }

    MouseArea {  // bottom-right resize grip
        width: 18; height: 18
        anchors.right: parent.right; anchors.bottom: parent.bottom
        cursorShape: Qt.SizeFDiagCursor
        onPressed: win.startSystemResize(Qt.RightEdge | Qt.BottomEdge)
    }
}
