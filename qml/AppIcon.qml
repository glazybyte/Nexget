import QtQuick

Rectangle {
    id: box
    property string mono
    property color tint: "white"
    property string iconUrl: ""
    width: 40; height: 40; radius: 10
    color: Qt.rgba(10 / 255, 12 / 255, 20 / 255, 0.55)
    border.width: 1.5
    border.color: tint
    Image {
        id: img
        anchors.centerIn: parent
        width: Math.round(parent.width * 0.64)
        height: Math.round(parent.height * 0.64)
        source: box.iconUrl
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        smooth: true
        mipmap: true
        visible: box.iconUrl !== "" && status === Image.Ready
    }
    Text {
        anchors.centerIn: parent
        visible: !img.visible
        text: parent.mono
        color: parent.tint
        font.pixelSize: 14
        font.weight: Font.DemiBold
    }
}
