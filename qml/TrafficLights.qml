import QtQuick

Row {
    required property var window
    spacing: 8
    Repeater {
        model: [{ c: "#FF5F57", a: "close" }, { c: "#FEBC2E", a: "min" }, { c: "#28C840", a: "max" }]
        Rectangle {
            required property var modelData
            width: 12; height: 12; radius: 6
            color: modelData.c
            opacity: ma.containsMouse ? 0.8 : 1
            MouseArea {
                id: ma
                anchors.fill: parent
                hoverEnabled: true
                onClicked: {
                    const w = parent.parent.window
                    if (modelData.a === "close") w.close()
                    else if (modelData.a === "min") w.showMinimized()
                    else w.visibility = w.visibility === Window.Maximized ? Window.Windowed : Window.Maximized
                }
            }
        }
    }
}
