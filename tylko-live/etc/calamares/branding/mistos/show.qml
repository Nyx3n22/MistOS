import QtQuick 2.15
import calamares.slideshow 1.0

Presentation {
    id: pokaz
    property bool pl: Qt.locale().name.substring(0, 2) === "pl"
    property var hasla: pl ? ["Kopiuję MistOS na dysk, to potrwa kilka minut", "Menu Start, wyszukiwarka i 16 gotowych motywów", "MistStore: programy i gry jednym kliknięciem", "MistAI: asystent, który działa na Twoim komputerze", "MistWeb: własna przeglądarka z blokowaniem reklam", "Po ponownym uruchomieniu instalator zniknie"]
        : ["Copying MistOS to the disk, this takes a few minutes", "Start menu, search and 16 ready-made themes", "MistStore: apps and games with one click", "MistAI: an assistant that runs on your computer", "MistWeb: our own browser with ad blocking", "After the restart the installer disappears"]
    property int nr: 0
    Timer { interval: 5000; running: true; repeat: true; onTriggered: { zmiana.restart() } }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient { GradientStop { position: 0; color: "#17171a" } GradientStop { position: 1; color: "#3a3a3f" } }
        Column {
            anchors.centerIn: parent; spacing: 26
            // bez ciaglej animacji: rysowana programowo zabieralaby procesor instalacji
            Image { source: "logo.png"; width: 120; height: 120; smooth: true; anchors.horizontalCenter: parent.horizontalCenter }
            Text { id: haslo; text: pokaz.hasla[pokaz.nr]; color: "white"; font.pixelSize: 26; font.bold: true; anchors.horizontalCenter: parent.horizontalCenter }
        }
        SequentialAnimation { id: zmiana
            NumberAnimation { target: haslo; property: "opacity"; to: 0; duration: 350 }
            ScriptAction { script: pokaz.nr = (pokaz.nr + 1) % pokaz.hasla.length }
            NumberAnimation { target: haslo; property: "opacity"; to: 1; duration: 450 } }
    }
}
