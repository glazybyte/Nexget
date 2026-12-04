import QtQuick

PageScroll {
    PageTitle { title: "Install Queue"; subtitle: store.queueCount + " active job" + (store.queueCount === 1 ? "" : "s") + " · each job moves through the installer state machine" }
    Panel {
        Text { visible: store.queueCount === 0; padding: 24; text: "No active jobs. Install something from the catalog."; color: Theme.muted; font.pixelSize: 15 }
        Column { width: parent.width; Repeater { model: store.queueModel; QueueJob { } } }
    }
    SectionLabel { text: "Activity log" }
    Panel {
        pad: 22
        Text { visible: store.log.length === 0; text: "No activity yet."; color: Theme.muted; font.pixelSize: 14 }
        Repeater { model: store.log; Text { required property string modelData; text: modelData; color: Theme.body; font.pixelSize: 14 } }
    }
}
