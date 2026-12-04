import QtQuick

PageScroll {
    PageTitle { title: "Installed"; subtitle: store.installedCount + " apps managed on this PC" }
    Panel { Column { width: parent.width; Repeater { model: installedModel; AppRow { } } } }
}
