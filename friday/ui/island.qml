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

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.GeometryRenderer
        layer.enabled: true
        layer.samples: 4

        ShapePath {
            strokeColor: "transparent"
            fillGradient: LinearGradient {
                x1: 0
                y1: 0
                x2: 0
                y2: Math.max(1, backend.bodyH)
                GradientStop { position: 0.0; color: backend.bodyTop }
                GradientStop { position: 1.0; color: backend.bodyBottom }
            }
            PathPolyline { path: backend.outline }
        }
        ShapePath {
            fillGradient: LinearGradient {
                x1: 0
                y1: 0
                x2: 0
                y2: Math.max(1, backend.bodyH)
                GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.09 * backend.glossOpacity) }
                GradientStop { position: 0.38; color: Qt.rgba(1, 1, 1, 0.01 * backend.glossOpacity) }
                GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.04 * backend.glossOpacity) }
            }
            strokeColor: backend.glossOpacity > 0 ? Qt.rgba(1, 1, 1, 0.08 * backend.glossOpacity) : "transparent"
            strokeWidth: 1.0
            PathPolyline { path: backend.outline }
        }
        ShapePath {
            fillColor: Qt.alpha(backend.veilColor, backend.veilAlpha)
            strokeColor: "transparent"
            PathPolyline { path: backend.outline }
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
        x: backend.dotX
        y: backend.bodyH / 2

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
}