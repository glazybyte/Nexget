import QtQuick
import QtQuick.Layouts

PageScroll {
    PageTitle { title: "Offline Repository"; subtitle: "Cache verified installers so setups work without a connection · " + store.repoPath }
    Panel {
        Repeater {
            model: store.allModel
            ListRow {
                id: row
                required property string appId
                required property string name
                required property string mono
                required property string tint
                required property string iconUrl
                required property string source
                required property bool cached
                AppIcon { mono: row.mono; tint: row.tint; iconUrl: row.iconUrl }
                Text { text: name; color: Theme.text; font.pixelSize: 15; font.weight: Font.Medium; Layout.preferredWidth: 200 }
                Text { text: source; color: Theme.muted; font.pixelSize: 13; Layout.preferredWidth: 120 }
                Rectangle { width: 8; height: 8; radius: 4; color: cached ? Theme.green : Theme.dim }
                Text { text: cached ? "Cached" : "Not cached"; color: Theme.body; font.pixelSize: 13; Layout.fillWidth: true }
                Pill { label: cached ? "Remove" : "Cache"; solid: !cached; onClicked: store.toggleCache(appId) }
            }
        }
    }
}
