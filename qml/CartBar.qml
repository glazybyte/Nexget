import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Floating "cart" at the bottom of the window while apps are selected.
// "Review" opens a panel above it to remove items or save the selection as a profile.
Item {
    id: bar
    readonly property bool shown: store.cartCount > 0
    readonly property real barH: 68
    property bool reviewing: false
    property string msg: ""

    height: barH + (reviewing ? review.height + 10 : 0)
    visible: opacity > 0
    opacity: shown ? 1 : 0
    onShownChanged: if (!shown) reviewing = false
    transform: Translate { y: bar.shown ? 0 : 24; Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
    Behavior on opacity { NumberAnimation { duration: 160 } }

    function saveProfile() {
        if (nm.text.trim().length === 0) return
        if (store.saveCartAsProfile(nm.text)) {
            nm.text = ""
            bar.msg = "Saved to PC Setup Profiles"
            msgTimer.restart()
        }
    }
    Timer { id: msgTimer; interval: 3500; onTriggered: bar.msg = "" }

    // ---- review panel ----
    Rectangle {
        id: review
        visible: bar.reviewing
        anchors.top: parent.top
        width: parent.width
        readonly property real listH: Math.min(store.cartCount * 52, 208)
        height: 46 + 1 + listH + 66
        radius: 20
        color: "#1B1E2B"
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.12)

        Item {
            id: head
            width: parent.width; height: 46
            Text {
                x: 20; anchors.verticalCenter: parent.verticalCenter
                text: "Your selection"; color: Theme.text; font.pixelSize: 14; font.weight: Font.Medium
            }
            Text {
                visible: bar.msg !== ""
                anchors.right: parent.right; anchors.rightMargin: 20; anchors.verticalCenter: parent.verticalCenter
                text: "\u2713  " + bar.msg; color: Theme.green; font.pixelSize: 13
            }
        }
        Rectangle { y: 46; width: parent.width; height: 1; color: Theme.stroke }

        Flickable {
            id: lf
            y: 47; width: parent.width; height: review.listH
            clip: true
            contentHeight: lc.height
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            Column {
                id: lc
                width: lf.width
                Repeater {
                    model: store.cartApps
                    Item {
                        id: row
                        required property var modelData
                        width: lc.width; height: 52
                        HoverHandler { id: rh }
                        Rectangle { anchors.fill: parent; color: rh.hovered ? Theme.hover : "transparent" }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 20; anchors.rightMargin: 14
                            spacing: 12
                            AppIcon { mono: row.modelData.mono; tint: row.modelData.tint; iconUrl: row.modelData.iconUrl || ""; width: 34; height: 34; radius: 9 }
                            Text {
                                text: row.modelData.name; color: Theme.text; font.pixelSize: 14
                                Layout.fillWidth: true; elide: Text.ElideRight
                            }
                            Text { text: row.modelData.category; color: Theme.dim; font.pixelSize: 12 }
                            Rectangle {
                                Layout.preferredWidth: 28; Layout.preferredHeight: 28; radius: 14
                                color: xm.containsMouse ? Qt.rgba(1, 0.4, 0.4, 0.25) : "transparent"
                                Text { anchors.centerIn: parent; text: "\u2715"; font.pixelSize: 12; color: xm.containsMouse ? "#FF9A9A" : Theme.muted }
                                MouseArea {
                                    id: xm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: store.toggleCart(row.modelData.id)
                                }
                            }
                        }
                    }
                }
            }
        }

        Rectangle { y: 47 + review.listH; width: parent.width; height: 1; color: Theme.stroke }
        RowLayout {
            y: 48 + review.listH; width: parent.width; height: 65
            spacing: 10
            Item { Layout.preferredWidth: 10 }
            Rectangle {
                Layout.fillWidth: true; Layout.preferredHeight: 38
                radius: 19; color: Qt.rgba(0, 0, 0, 0.35)
                border.width: 1; border.color: nm.activeFocus ? "#4C7DFF" : Theme.stroke
                TextInput {
                    id: nm
                    anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.text; font.pixelSize: 14; clip: true; selectByMouse: true
                    onAccepted: bar.saveProfile()
                    Text { visible: !nm.length; anchors.verticalCenter: parent.verticalCenter; text: "Name this profile\u2026"; color: Theme.dim; font.pixelSize: 14 }
                }
            }
            Pill {
                label: "Save as profile"
                enabled: nm.text.trim().length > 0
                opacity: enabled ? 1 : 0.45
                onClicked: bar.saveProfile()
            }
            Item { Layout.preferredWidth: 4 }
        }
    }

    // ---- the bar ----
    Rectangle {  // soft shadow
        anchors.fill: barRect; anchors.margins: -1; anchors.topMargin: 6
        radius: barRect.radius + 1; color: Qt.rgba(0, 0, 0, 0.35)
    }
    Rectangle {
        id: barRect
        anchors.bottom: parent.bottom
        width: parent.width; height: bar.barH
        radius: 20
        color: "#1B1E2B"
        border.width: 1; border.color: Qt.rgba(76 / 255, 125 / 255, 1, 0.5)

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18; anchors.rightMargin: 14
            spacing: 14

            Item {  // overlapping icon stack
                readonly property int shownCount: Math.min(3, store.cartApps.length)
                Layout.preferredWidth: shownCount * 22 + 20
                Layout.preferredHeight: 40
                Repeater {
                    model: store.cartApps.slice(0, 3)
                    AppIcon {
                        required property var modelData
                        required property int index
                        x: index * 22; width: 36; height: 36; radius: 10
                        color: "#14161F"
                        mono: modelData.mono; tint: modelData.tint; iconUrl: modelData.iconUrl || ""
                        anchors.verticalCenter: parent.verticalCenter
                        z: 10 - index
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 40
                spacing: 2
                Text {
                    text: store.cartCount + (store.cartCount === 1 ? " app selected" : " apps selected")
                    color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium
                    Layout.fillWidth: true; elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: store.cartApps.map(function (a) { return a.name }).join(", ")
                    color: Theme.muted; font.pixelSize: 12; elide: Text.ElideRight
                }
            }
            Text {
                text: "Clear"
                color: cm.containsMouse ? "white" : Theme.muted; font.pixelSize: 14
                MouseArea { id: cm; anchors.fill: parent; anchors.margins: -8; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: store.clearCart() }
            }
            Pill {
                label: bar.reviewing ? "Hide" : "Review"
                implicitHeight: 40
                onClicked: bar.reviewing = !bar.reviewing
            }
            Pill {
                solid: true; implicitHeight: 40
                label: "Install " + store.cartCount + (store.cartCount === 1 ? " app" : " apps")
                onClicked: store.installCart()
            }
        }
    }
}
