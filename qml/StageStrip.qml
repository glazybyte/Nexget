import QtQuick

Column {
    id: s
    property string stage
    readonly property int idx: Math.max(0, store.states.indexOf(stage))
    spacing: 6
    Row {
        spacing: 4
        Repeater {
            model: 10
            Rectangle {
                required property int index
                width: (s.width - 36) / 10; height: 4; radius: 2
                color: index <= s.idx ? "#4C7DFF" : Qt.rgba(1, 1, 1, 0.12)
            }
        }
    }
    Text { text: "Stage " + (s.idx + 1) + " of 10  ·  " + s.stage; color: Theme.dim; font.pixelSize: 12; font.letterSpacing: 0.5 }
}
