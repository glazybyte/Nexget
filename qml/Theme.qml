pragma Singleton
import QtQuick

QtObject {
    readonly property color glass: Qt.rgba(0x14 / 255, 0x16 / 255, 0x1F / 255, 0.97)
    readonly property color stroke: Qt.rgba(1, 1, 1, 0.08)
    readonly property color hover: Qt.rgba(1, 1, 1, 0.06)
    readonly property color text: "#E8E9F0"
    readonly property color body: "#C4C8DA"
    readonly property color muted: "#A3A8BD"
    readonly property color dim: "#8A90A8"
    readonly property color accent: "#3B6CF5"
    readonly property color accentSoft: "#B7C6FF"
    readonly property color green: "#34D399"
    // 24x24 stroke icons
    readonly property var icons: ({
        dash: "M4 4h7v7H4zM13 4h7v4h-7zM13 10h7v10h-7zM4 13h7v7H4z",
        apps: "M5 5h4v4H5zM10 5h4v4h-4zM15 5h4v4h-4zM5 10h4v4H5zM10 10h4v4h-4zM15 10h4v4h-4zM5 15h4v4H5zM10 15h4v4h-4zM15 15h4v4h-4z",
        upd: "M20 12a8 8 0 1 1-2.5-5.8M20 4v4h-4",
        queue: "M4 6h16M4 12h16M4 18h10",
        browsers: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
        dev: "M8 8l-4 4 4 4M16 8l4 4-4 4M14 5l-4 14",
        ai: "M12 3l2 5 5 2-5 2-2 5-2-5-5-2 5-2z",
        sec: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
        game: "M6 8h12a3 3 0 0 1 3 3v3a3 3 0 0 1-5 2l-1-2h-6l-1 2a3 3 0 0 1-5-2v-3a3 3 0 0 1 3-3zM8 11v3M6.5 12.5h3",
        mm: "M5 4l14 8-14 8z",
        ut: "M14 6a4 4 0 0 0-5 5L3 17l4 4 6-6a4 4 0 0 0 5-5l-3 3-3-1-1-3z",
        path: "M4 7h6l2 2h8v9H4z",
        prof: "M4 5h16v10H4zM9 19h6M12 15v4",
        mig: "M4 8h13l-3-3M20 16H7l3 3",
        off: "M4 6c0-2 16-2 16 0v12c0 2-16 2-16 0zM4 12c0 2 16 2 16 0",
        set: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2 2M16.4 16.4l2 2M5.6 18.4l2-2M16.4 7.6l2-2",
        bell: "M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4",
        search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
        plus: "M12 5v14M5 12h14",
        check: "M5 12l5 5 9-10"
    })
}
