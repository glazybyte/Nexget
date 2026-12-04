import QtQuick

PageScroll {
    PageTitle {
        title: "Updates"
        subtitle: store.updateCount + " update" + (store.updateCount === 1 ? "" : "s") + " available"
        Pill { label: "Update all"; solid: true; visible: store.updateCount > 0; onClicked: store.updateAll() }
    }
    Panel {
        Text {
            visible: store.updateCount === 0
            padding: 24; text: "Everything is up to date."; color: Theme.muted; font.pixelSize: 15
        }
        Column { width: parent.width; Repeater { model: store.updatesModel; AppRow { } } }
    }
}
