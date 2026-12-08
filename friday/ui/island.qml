import QtQuick
import QtQuick.Shapes

Item {
    id: root

    FrameAnimation {
        running: true
        onTriggered: backend.frame(frameTime)
    }
    Image {
        id: noiseTile
        source: backend.noiseSource
        fillMode: Image.Stretch
        cache: false
        visible: false
    }

    Canvas {
        id: bodyCanvas
        anchors.fill: parent
        readonly property color cTop: backend.bodyTop
        readonly property color cBot: backend.bodyBottom
        readonly property color cVeil: backend.veilColor

        function rgba(c, a) {
            var alpha = (a === undefined) ? c.a : a;
            return (
                "rgba("
                + Math.round(c.r * 255)
                + ","
                + Math.round(c.g * 255)
                + ","
                + Math.round(c.b * 255)
                + ","
                + alpha
                + ")"
            );
        }

        Connections {
            target: backend
            function onChanged() { bodyCanvas.requestPaint() }
        }

        onPaint: {
            var ctx = getContext("2d");
            ctx.clearRect(0, 0, width, height);
            var pts = backend.outline;
            if (!pts || pts.length < 3) return;
            ctx.beginPath();
            ctx.moveTo(pts[0].x, pts[0].y);
            for (var i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
            ctx.closePath();

            if (bodyCanvas.cTop.a > 0 || bodyCanvas.cBot.a > 0) {
                var gb = ctx.createLinearGradient(0, 0, 0, Math.max(1, backend.bodyH));
                gb.addColorStop(0.0, bodyCanvas.rgba(bodyCanvas.cTop));
                gb.addColorStop(1.0, bodyCanvas.rgba(bodyCanvas.cBot));
                ctx.fillStyle = gb;
                ctx.fill();
            }
            if (backend.glossOpacity > 0) {
                var gg = ctx.createLinearGradient(0, 0, 0, Math.max(1, backend.bodyH));
                gg.addColorStop(0.0, "rgba(255,255,255," + (0.09 * backend.glossOpacity) + ")");
                gg.addColorStop(0.38, "rgba(255,255,255," + (0.01 * backend.glossOpacity) + ")");
                gg.addColorStop(1.0, "rgba(255,255,255," + (0.04 * backend.glossOpacity) + ")");
                ctx.fillStyle = gg;
                ctx.fill();
            }
            if (backend.veilAlpha > 0) {
                ctx.fillStyle = bodyCanvas.rgba(bodyCanvas.cVeil, backend.veilAlpha);
                ctx.fill();
            }
        }
    }

    Shape {
        anchors.fill: parent
        visible: backend.noiseOn
        preferredRendererType: Shape.GeometryRenderer
        layer.enabled: true
        layer.samples: 4

        ShapePath {
            fillItem: noiseTile
            strokeColor: "transparent"
            PathPolyline { path: backend.outline }
        }
    }

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.GeometryRenderer
        layer.enabled: true
        layer.samples: 4

        ShapePath {
            fillColor: "transparent"
            strokeColor: backend.rimColor
            strokeWidth: 3.5
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathPolyline { path: backend.lightLine }
        }
        ShapePath {
            fillColor: "transparent"
            strokeColor: backend.lineColor
            strokeWidth: 1.2
            capStyle: ShapePath.RoundCap
            PathPolyline { path: backend.lightLine }
        }
    }

    Item {
        id: cover
        readonly property color tc: backend.textColor
        visible: backend.coverAlpha > 0
        opacity: backend.coverAlpha
        x: (root.width - backend.bodyW) / 2 + backend.coverPad
        y: backend.coverTop
        width: backend.coverSize
        height: backend.coverSize

        Rectangle {
            anchors.fill: parent
            radius: backend.coverRadius
            visible: coverShown.source.toString() === ""
            color: Qt.rgba(cover.tc.r, cover.tc.g, cover.tc.b, 0.12)
        }
        // A new cover is loaded in the background; the old one fades out, then the new one
        // fades in (COVER_OUT_MS + COVER_IN_MS). Only one picture is ever visible: two rounded
        // pictures drawn over each other add up their soft edges and flash a light outline.
        // An empty source clears at once.
        Image {
            id: coverShown
            anchors.fill: parent
            fillMode: Image.PreserveAspectFit
            cache: false
            smooth: true
            mipmap: true
        }
        Image {
            id: coverIncoming
            visible: false
            asynchronous: true
            cache: false
            onStatusChanged: {
                if (status === Image.Ready && source.toString() !== "") {
                    coverSwap.restart()
                }
            }
        }
        SequentialAnimation {
            id: coverSwap
            NumberAnimation {
                target: coverShown
                property: "opacity"
                to: coverShown.source.toString() === "" ? 1 : 0
                duration: coverShown.source.toString() === "" ? 0 : 250
                easing.type: Easing.InOutQuad
            }
            ScriptAction { script: coverShown.source = coverIncoming.source }
            NumberAnimation {
                target: coverShown
                property: "opacity"
                to: 1
                duration: 350
                easing.type: Easing.InOutQuad
            }
        }
        Connections {
            target: backend
            function onCoverChanged() {
                coverSwap.stop()
                if (backend.coverSource === "") {
                    coverShown.opacity = 1
                    coverShown.source = ""
                    coverIncoming.source = ""
                } else {
                    coverIncoming.source = backend.coverSource
                }
            }
        }
        Component.onCompleted: coverShown.source = backend.coverSource
    }

    Item {
        id: playerText
        readonly property var layout: backend.playerLayout
        readonly property color tc: backend.textColor
        // Shown texts are set by hand (not bound) so a new track can fade out and in.
        property string shownTitle: ""
        property string shownArtist: ""
        visible: backend.coverAlpha > 0
        opacity: backend.coverAlpha
        x: (root.width - backend.bodyW) / 2 + backend.textColumnLeft
        y: backend.coverTop
        width: Math.max(0, backend.bodyW - backend.textColumnLeft - backend.textColumnRight)
        height: backend.coverSize
        clip: true

        Item {
            id: textFade
            anchors.fill: parent

            Text {
                width: parent.width
                elide: Text.ElideRight
                maximumLineCount: 1
                textFormat: Text.PlainText
                color: playerText.tc
                font.pixelSize: playerText.layout[0]
                font.weight: Font.DemiBold
                font.family: backend.fontFamily
                text: playerText.shownTitle
            }
            Text {
                y: playerText.layout[3]
                width: parent.width
                elide: Text.ElideRight
                maximumLineCount: 1
                textFormat: Text.PlainText
                color: Qt.rgba(playerText.tc.r, playerText.tc.g, playerText.tc.b, playerText.layout[7])
                font.pixelSize: playerText.layout[1]
                font.family: backend.fontFamily
                text: playerText.shownArtist
            }
        }
        Rectangle {
            y: playerText.layout[4] + backend.seekBar[0]
            width: parent.width
            height: backend.seekBar[1]
            radius: height / 2
            visible: backend.trackProgress >= 0
            color: Qt.rgba(playerText.tc.r, playerText.tc.g, playerText.tc.b, playerText.layout[9])
        }
        Rectangle {
            y: playerText.layout[4] + backend.seekBar[0]
            width: parent.width * Math.max(0, backend.trackProgress)
            height: backend.seekBar[1]
            radius: height / 2
            visible: backend.trackProgress >= 0
            color: playerText.tc
        }
        Text {
            y: playerText.layout[6]
            color: Qt.rgba(playerText.tc.r, playerText.tc.g, playerText.tc.b, playerText.layout[8])
            font.pixelSize: playerText.layout[2]
            font.family: backend.fontFamily
            text: backend.trackElapsed
        }
        Text {
            y: playerText.layout[6]
            anchors.right: parent.right
            color: Qt.rgba(playerText.tc.r, playerText.tc.g, playerText.tc.b, playerText.layout[8])
            font.pixelSize: playerText.layout[2]
            font.family: backend.fontFamily
            text: backend.trackTotal
        }

        // Previous, play / pause, next (island_buttons.py). Python handles the mouse.
        Repeater {
            model: 3

            Item {
                id: playerButton
                readonly property var box: backend.buttonLayout
                opacity: backend.buttonOpacity
                readonly property real lit: backend.buttonHover[index] || 0
                readonly property real down: backend.buttonPress[index] || 0
                width: box[0]
                height: box[0]
                x: playerText.width / 2 + (index - 1) * box[1] - width / 2
                y: box[2] - height / 2

                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: playerText.tc
                    opacity: playerButton.box[3] * playerButton.lit
                             + (playerButton.box[4] - playerButton.box[3]) * playerButton.down
                }
                Shape {
                    anchors.fill: parent
                    scale: 1 - (1 - playerButton.box[5]) * playerButton.down
                    preferredRendererType: Shape.GeometryRenderer
                    layer.enabled: true
                    layer.samples: 4

                    ShapePath {
                        fillColor: playerText.tc
                        strokeColor: "transparent"
                        PathSvg { path: backend.buttonIcons[index] || "" }
                    }
                }
            }
        }

        // A new track: the old title fades out, then the new one fades in, at the pace of
        // the cover. Without a visible panel (or the first title) it is set at once.
        SequentialAnimation {
            id: textSwap
            NumberAnimation {
                target: textFade
                property: "opacity"
                to: 0
                duration: playerText.layout[10]
                easing.type: Easing.InOutQuad
            }
            ScriptAction {
                script: {
                    playerText.shownTitle = backend.trackTitle
                    playerText.shownArtist = backend.trackArtist
                }
            }
            NumberAnimation {
                target: textFade
                property: "opacity"
                to: 1
                duration: playerText.layout[11]
                easing.type: Easing.InOutQuad
            }
        }
        Connections {
            target: backend
            function onTrackChanged() {
                textSwap.stop()
                if (backend.coverAlpha < 0.05 || playerText.shownTitle === ""
                        || backend.trackTitle === "") {
                    playerText.shownTitle = backend.trackTitle
                    playerText.shownArtist = backend.trackArtist
                    textFade.opacity = 1
                } else {
                    textSwap.restart()
                }
            }
        }
        Component.onCompleted: {
            shownTitle = backend.trackTitle
            shownArtist = backend.trackArtist
        }
    }

    Item {
        x: backend.dotX
        y: backend.eyeY

        Shape {
            visible: backend.isEyes
            x: -backend.eyeBoxW / 2
            y: -backend.eyeBoxH / 2
            width: backend.eyeBoxW
            height: backend.eyeBoxH
            preferredRendererType: Shape.GeometryRenderer
            layer.enabled: true
            layer.samples: 4

            ShapePath {
                fillColor: backend.dotColor
                strokeColor: "transparent"
                PathPolyline { path: backend.eyeLeft }
            }
            ShapePath {
                fillColor: backend.dotColor
                strokeColor: "transparent"
                PathPolyline { path: backend.eyeRight }
            }
        }

        Item {
            visible: !backend.isEyes

            Repeater {
                model: backend.iconCount

                Item {
                    id: blob
                    readonly property int base: index * 5
                    readonly property real sw: backend.iconData[base + 2] || 0
                    readonly property real sh: backend.iconData[base + 3] || 0
                    width: sw
                    height: sh
                    x: (backend.iconData[base] || 0) - sw / 2
                    y: (backend.iconData[base + 1] || 0) - sh / 2
                    rotation: backend.iconAngle

                    Rectangle {
                        anchors.fill: parent
                        visible: !backend.iconSoft
                        radius: backend.iconData[blob.base + 4] || 0
                        color: backend.dotColor
                    }

                    Shape {
                        anchors.fill: parent
                        visible: backend.iconSoft
                        preferredRendererType: Shape.GeometryRenderer

                        ShapePath {
                            strokeColor: "transparent"
                            startX: 0
                            startY: 0
                            fillGradient: RadialGradient {
                                centerX: blob.sw / 2
                                centerY: blob.sh / 2
                                centerRadius: blob.sw / 2
                                focalX: blob.sw / 2
                                focalY: blob.sh / 2
                                GradientStop { position: 0.0; color: Qt.alpha(backend.dotColor, 0.9) }
                                GradientStop { position: 0.55; color: Qt.alpha(backend.dotColor, 0.35) }
                                GradientStop { position: 1.0; color: Qt.alpha(backend.dotColor, 0.0) }
                            }
                            PathLine { x: blob.sw; y: 0 }
                            PathLine { x: blob.sw; y: blob.sh }
                            PathLine { x: 0; y: blob.sh }
                            PathLine { x: 0; y: 0 }
                        }
                    }
                }
            }
        }
    }

    Item {
        x: (root.width - backend.bodyW) / 2 + backend.textLeft
        y: (backend.bodyH - backend.linesH) / 2
        width: backend.bodyW - backend.textLeft - backend.textRight
        height: backend.linesH
        clip: true
        opacity: backend.textAlpha

        Text {
            y: -backend.scroll
            width: backend.wrapW
            wrapMode: Text.WordWrap
            textFormat: Text.StyledText
            color: backend.textColor
            font.pixelSize: 13
            font.family: backend.fontFamily
            text: backend.markup
        }
    }

    Item {
        x: (root.width - backend.bodyW) / 2 + backend.lyricLeft
        width: Math.max(0, backend.bodyW - backend.lyricLeft - backend.lyricRight)
        height: backend.bodyH
        clip: true
        opacity: backend.lyricAlpha
        visible: backend.lyricAlpha > 0

        Repeater {
            model: 3

            Text {
                readonly property var row: backend.lyricRows[index]
                visible: row !== undefined
                text: row !== undefined ? row[0] : ""
                y: (backend.bodyH - backend.lyricH) / 2 + (row !== undefined ? row[1] : 0)
                opacity: row !== undefined ? row[2] : 0
                width: backend.lyricWrapW
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: backend.textColor
                font.pixelSize: 13
                font.family: backend.fontFamily
            }
        }
    }
    Item {
        id: indicatorBox
        readonly property color indColor: backend.indicatorAccent
        x: (root.width - backend.bodyW) / 2
        y: 0
        width: backend.bodyW
        height: Math.min(backend.bodyH, 34)
        opacity: backend.indicatorAlpha
        visible: backend.indicatorAlpha > 0
        Rectangle {
            visible: backend.indicatorKind === "language"
            anchors.right: parent.right
            anchors.rightMargin: backend.indicatorRight
            anchors.verticalCenter: parent.verticalCenter
            width: langText.implicitWidth + 14
            height: 20
            radius: 5
            color: Qt.rgba(indicatorBox.indColor.r, indicatorBox.indColor.g, indicatorBox.indColor.b, 0.16)
            Text {
                id: langText
                anchors.centerIn: parent
                text: backend.indicatorLabel
                color: indicatorBox.indColor
                font.pixelSize: 11
                font.weight: Font.DemiBold
                font.family: backend.fontFamily
                font.letterSpacing: 0.6
            }
        }
        Row {
            visible: backend.indicatorKind === "caps"
            anchors.right: parent.right
            anchors.rightMargin: backend.indicatorRight
            anchors.verticalCenter: parent.verticalCenter
            spacing: 5
            Shape {
                width: 10
                height: 10
                anchors.verticalCenter: parent.verticalCenter
                preferredRendererType: Shape.GeometryRenderer
                layer.enabled: true
                layer.samples: 4
                ShapePath {
                    fillColor: indicatorBox.indColor
                    strokeColor: "transparent"
                    PathSvg { path: "M 5 1 L 9 5 L 7 5 L 7 9 L 3 9 L 3 5 L 1 5 Z" }
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: backend.indicatorLabel
                color: indicatorBox.indColor
                font.pixelSize: 11
                font.weight: Font.DemiBold
                font.family: backend.fontFamily
                font.letterSpacing: 0.5
            }
        }
    }
    Item {
        id: volumeBox
        readonly property color volColor: backend.volumeAccent
        readonly property color tc: backend.textColor
        x: (root.width - backend.bodyW) / 2
        y: 0
        width: backend.bodyW
        height: Math.min(backend.bodyH, 34)
        opacity: backend.volumeAlpha
        visible: backend.volumeAlpha > 0

        Row {
            anchors.right: parent.right
            anchors.rightMargin: backend.volumeRight
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8

            Shape {
                width: 14
                height: 14
                anchors.verticalCenter: parent.verticalCenter
                preferredRendererType: Shape.GeometryRenderer
                layer.enabled: true
                layer.samples: 4
                ShapePath {
                    fillColor: volumeBox.volColor
                    strokeColor: "transparent"
                    PathSvg { path: "M 2 5 L 4.5 5 L 7.5 2.5 L 7.5 11.5 L 4.5 9 L 2 9 Z" }
                }
                ShapePath {
                    fillColor: "transparent"
                    strokeColor: (!backend.volumeMuted && backend.volumeLevel > 0.01) ? volumeBox.volColor : "transparent"
                    strokeWidth: 1.4
                    capStyle: ShapePath.RoundCap
                    PathSvg { path: "M 9.6 5.0 Q 11.2 7.0 9.6 9.0" }
                }
                ShapePath {
                    fillColor: "transparent"
                    strokeColor: (!backend.volumeMuted && backend.volumeLevel >= 0.45) ? volumeBox.volColor : "transparent"
                    strokeWidth: 1.4
                    capStyle: ShapePath.RoundCap
                    PathSvg { path: "M 11.3 3.4 Q 13.6 7.0 11.3 10.6" }
                }
                ShapePath {
                    fillColor: "transparent"
                    strokeColor: backend.volumeMuted ? volumeBox.volColor : "transparent"
                    strokeWidth: 1.4
                    capStyle: ShapePath.RoundCap
                    PathSvg { path: "M 9.5 5.0 L 13.0 9.0 M 13.0 5.0 L 9.5 9.0" }
                }
            }

            Item {
                width: 76
                height: 14
                anchors.verticalCenter: parent.verticalCenter

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    height: 4
                    radius: 2
                    color: Qt.rgba(volumeBox.tc.r, volumeBox.tc.g, volumeBox.tc.b, 0.18)
                }

                Rectangle {
                    id: volFill
                    anchors.verticalCenter: parent.verticalCenter
                    height: 4
                    radius: 2
                    width: backend.volumeLevel > 0.005 ? Math.max(4, Math.round(parent.width * backend.volumeLevel)) : 0
                    color: volumeBox.volColor
                }

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 9
                    height: 9
                    radius: 5
                    color: volumeBox.volColor
                    x: Math.max(0, Math.min(parent.width - width, volFill.width - width / 2))
                }
            }

            Text {
                width: 32
                horizontalAlignment: Text.AlignRight
                anchors.verticalCenter: parent.verticalCenter
                text: backend.volumeLabel
                color: volumeBox.tc
                opacity: backend.volumeMuted ? 0.55 : 0.9
                font.pixelSize: 11
                font.weight: Font.DemiBold
                font.family: backend.fontFamily
            }
        }
    }

    Item {
        id: notifBox
        readonly property color tc: backend.textColor
        readonly property bool compact: backend.notifCompact
        readonly property int iconSize: compact ? 28 : 32
        x: (root.width - backend.bodyW) / 2
        y: 0
        width: backend.bodyW
        height: backend.bodyH
        clip: true
        visible: backend.notifAlpha > 0
        scale: backend.notifPressed ? 0.985 : 1.0
        Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutQuad } }

        Repeater {
            model: 2

            Item {
                id: slotItem
                readonly property var entry: index === 0 ? backend.notifOutgoing : backend.notifCurrent
                readonly property string appName: entry.length > 0 ? entry[0] : ""
                readonly property string titleText: entry.length > 1 ? entry[1] : ""
                readonly property string bodyText: entry.length > 2 ? entry[2] : ""
                readonly property string iconUrl: entry.length > 3 ? entry[3] : ""
                readonly property string badgeChar: entry.length > 6 ? entry[6] : "W"

                width: notifBox.width
                height: notifBox.height
                y: entry.length > 4 ? entry[4] : 0
                opacity: entry.length > 5 ? entry[5] : 0
                visible: entry.length >= 7 && opacity > 0

                Item {
                    x: 50
                    anchors.verticalCenter: parent.verticalCenter
                    width: notifBox.iconSize
                    height: notifBox.iconSize

                    Rectangle {
                        anchors.fill: parent
                        radius: 8
                        visible: iconImg.status !== Image.Ready
                        color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.14)
                        border.width: 1
                        border.color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.12)
                        Text {
                            anchors.centerIn: parent
                            text: slotItem.badgeChar
                            color: notifBox.tc
                            font.pixelSize: notifBox.compact ? 12 : 14
                            font.weight: Font.DemiBold
                            font.family: backend.fontFamily
                        }
                    }

                    Image {
                        id: iconImg
                        anchors.fill: parent
                        source: slotItem.iconUrl
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        mipmap: true
                        cache: false
                        visible: slotItem.iconUrl !== "" && status === Image.Ready
                    }
                }

                Item {
                    readonly property int colLeft: 50 + notifBox.iconSize + 10
                    x: colLeft
                    y: notifBox.compact ? 11 : 10
                    width: Math.max(0, parent.width - colLeft - 18)
                    height: Math.max(0, parent.height - y - 10)

                    Item {
                        visible: notifBox.compact
                        anchors.fill: parent

                        Row {
                            width: parent.width
                            spacing: 6
                            Text {
                                width: Math.max(
                                    0,
                                    parent.width - compactMeta.width - (compactMeta.visible ? 6 : 0)
                                )
                                text: slotItem.titleText !== ""
                                    ? (slotItem.appName + " · " + slotItem.titleText)
                                    : slotItem.appName
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                textFormat: Text.PlainText
                                color: notifBox.tc
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                font.family: backend.fontFamily
                            }
                            Row {
                                id: compactMeta
                                spacing: 6
                                visible: backend.notifQueueCount > 0 || backend.notifHover
                                anchors.verticalCenter: parent.verticalCenter
                                Text {
                                    visible: backend.notifQueueCount > 0
                                    text: "+" + backend.notifQueueCount
                                    color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.6)
                                    font.pixelSize: 10
                                    font.family: backend.fontFamily
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    visible: backend.notifHover
                                    text: "\u2715"
                                    color: Qt.rgba(
                                        notifBox.tc.r,
                                        notifBox.tc.g,
                                        notifBox.tc.b,
                                        backend.notifCloseHover ? 0.95 : 0.55
                                    )
                                    font.pixelSize: 11
                                    font.family: backend.fontFamily
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                        }

                        Text {
                            y: 19
                            width: parent.width
                            visible: slotItem.bodyText !== ""
                            text: slotItem.bodyText
                            elide: Text.ElideRight
                            maximumLineCount: 1
                            textFormat: Text.PlainText
                            color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.78)
                            font.pixelSize: 11
                            font.family: backend.fontFamily
                        }
                    }

                    Item {
                        visible: !notifBox.compact
                        anchors.fill: parent

                        Item {
                            width: parent.width
                            height: 15
                            Text {
                                anchors.left: parent.left
                                anchors.right: cardMeta.left
                                anchors.rightMargin: 6
                                anchors.verticalCenter: parent.verticalCenter
                                text: slotItem.appName
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                textFormat: Text.PlainText
                                color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.62)
                                font.pixelSize: 11
                                font.weight: Font.Medium
                                font.family: backend.fontFamily
                            }
                            Row {
                                id: cardMeta
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 7
                                Text {
                                    visible: backend.notifQueueCount > 0
                                    text: "ещё +" + backend.notifQueueCount
                                    color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.58)
                                    font.pixelSize: 10
                                    font.family: backend.fontFamily
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Text {
                                    opacity: backend.notifHover ? (backend.notifCloseHover ? 0.95 : 0.55) : 0
                                    text: "\u2715"
                                    color: notifBox.tc
                                    font.pixelSize: 11
                                    font.family: backend.fontFamily
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                        }

                        Text {
                            y: 17
                            width: parent.width
                            text: slotItem.titleText
                            elide: Text.ElideRight
                            maximumLineCount: 1
                            textFormat: Text.PlainText
                            color: notifBox.tc
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            font.family: backend.fontFamily
                        }

                        Text {
                            y: 36
                            width: parent.width
                            visible: slotItem.bodyText !== ""
                            text: slotItem.bodyText
                            elide: Text.ElideRight
                            maximumLineCount: 1
                            textFormat: Text.PlainText
                            color: Qt.rgba(notifBox.tc.r, notifBox.tc.g, notifBox.tc.b, 0.78)
                            font.pixelSize: 12
                            font.family: backend.fontFamily
                        }
                    }
                }
            }
        }
    }
}
