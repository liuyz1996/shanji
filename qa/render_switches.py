"""Export an offline walkthrough of the actual Windows selection effects.

Use python -B -m qa.render_switches NEW_DIRECTORY FFMPEG from the source root.
The isolated WebEngine view supplies the pixels. A test-only clock seeks its
own animations so even slower machines can export each step. Not a benchmark.
"""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from PySide6.QtCore import QBuffer, QIODevice, QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPixmap
from PySide6.QtTest import QTest

from qa import desktop_parity


FPS = 60
WIDTH, HEIGHT = 1280, 1024
SCENES = (
    ("悬浮窗", "资料、待办、收藏和记忆"),
    ("资料管理", "切换常用项目和分类"),
    ("快速导入", "切换用途与连续改选"),
)


def font(size, bold=False):
    face = QFont("Microsoft YaHei UI")
    face.setPixelSize(size)
    if bold:
        face.setWeight(QFont.Weight.DemiBold)
    return face


def backdrop(index):
    canvas = QImage(WIDTH, HEIGHT, QImage.Format_RGB32)
    p = QPainter(canvas)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    gradient = QLinearGradient(0, 0, WIDTH, HEIGHT)
    gradient.setColorAt(0, QColor("#ebf3f5"))
    gradient.setColorAt(0.48, QColor("#e9f4ee"))
    gradient.setColorAt(1, QColor("#c4e6df"))
    p.fillRect(canvas.rect(), gradient)
    name, desc = SCENES[index]
    p.drawPixmap(QRect(64, 24, 44, 44), QPixmap("ui/shanji.svg"))
    p.setPen(QColor("#153c3e"))
    p.setFont(font(26, True))
    p.drawText(122, 55, "闪记")
    p.setPen(QColor("#577472"))
    p.setFont(font(20))
    p.drawText(193, 54, "v0.9.1")
    p.setPen(QColor("#075b53"))
    p.setFont(font(24, True))
    p.drawText(QRect(320, 18, 640, 55), Qt.AlignCenter, name)
    p.setPen(QColor("#3c6663"))
    p.setFont(font(19))
    p.drawText(QRect(855, 18, 360, 55), Qt.AlignRight | Qt.AlignVCenter, desc)
    p.end()
    return canvas


class Movie:
    def __init__(self, output, ffmpeg):
        self.output = output
        self.count = 0
        command = [
            str(ffmpeg),
            "-hide_banner",
            "-loglevel",
            "error",
            "-n",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-framerate",
            str(FPS),
            "-i",
            "pipe:0",
            "-an",
            "-threads",
            "2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "15",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(output / "switches.mp4"),
        ]
        self.proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def scene(self, index):
        self.canvas = backdrop(index)
        self.index = index

    def frame(self, screen, repeat=1, save=""):
        picture = self.canvas.copy()
        p = QPainter(picture)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        max_w, max_h = [(720, 848), (1104, 885), (1052, 694)][self.index]
        size = screen.size().scaled(max_w, max_h, Qt.KeepAspectRatio)
        rect = QRect(
            (WIDTH - size.width()) // 2,
            92 + (901 - size.height()) // 2,
            size.width(),
            size.height(),
        )
        for i in range(28, 0, -1):
            p.setBrush(QColor(12, 71, 64, 1 + (28 - i) // 10))
            p.setPen(Qt.NoPen)
            shadow = (
                QRectF(rect)
                .translated(0, 10)
                .adjusted(-i * 0.78, -i * 0.48, i * 0.78, i * 0.86)
            )
            p.drawRoundedRect(shadow, 38 + i, 38 + i)
        p.drawPixmap(rect, screen, screen.rect())
        p.end()
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if not picture.save(buffer, "PNG"):
            raise RuntimeError("Frame encoding failed")
        data = bytes(buffer.data())
        if save:
            (self.output / (save + ".png")).write_bytes(data)
        for _ in range(repeat):
            self.proc.stdin.write(data)
            self.count += 1

    def finish(self):
        self.proc.stdin.close()
        if self.proc.wait(timeout=80):
            raise RuntimeError("Video export failed")
        print(self.count, "frames", round(self.count / FPS, 2), "seconds", flush=True)


# Only demo fixtures are supplied. All buttons, layouts and animation curves
# come from the unmodified desktop runtime loaded by the Qt test surface.
class MotionCapture(desktop_parity.PanelComparison):
    output = None
    ffmpeg = None

    def setup_cards(self):
        images = self.html("""
          return ['.is-board img','.is-diagram img'].map(selector=>{
            const source=el(selector),c=document.createElement('canvas');
            c.width=source.naturalWidth;c.height=source.naturalHeight;
            c.getContext('2d').drawImage(source,0,0);
            return c.toDataURL('image/png');
          });
        """)
        self.js(
            "const assets="
            + json.dumps(images)
            + ";"
            + desktop_parity.FIXTURES
            + """
          const examples=[
            [1,'微信','样板亮度再调高一点，周五前寄样。'],
            [1,'文件','照明电源选型表.xlsx','file'],
            [1,'邮件','请确认新一轮色温测试时间。'],
            [1,'文件','灯板结构说明.pdf','file'],
            [2,'微信','门锁主板尺寸不变，接口向左移 2 mm。'],
            [2,'文件','电源输入保护电路.png','img'],
            [2,'文件','主板测试记录.xlsx','file'],
            [2,'邮件','重新确认样机寄出日期。'],
            [2,'手动','核对测试接口位置','text',true],
            [1,'手动','整理第二轮试样意见','text',true]
          ];
          examples.forEach(([p,src,t,k='text',todo=false],i)=>{
            const sub = k==='img'?'电路图 · 58 KB' : k==='file' ?
              (t.endsWith('.pdf')?'PDF · 1.5 MB':'XLSX · 186 KB') : src;
            items.push({id:serial++,k,t,src,p,todo,sub,time:'10:'+String(56-i),img:k==='img'?assets[1]:undefined,
              created:items[0].created,star:i%3===0});
          });
          history=items.slice(0,5).map((record,i)=>({
            t:record.t,time:record.time,p:0,src:i===0?'加入收藏':'收下资料',value:{...record}
          }));
          render();
          sjMotion.cancel();
          window.prepareShot=(ms)=>{
            window.paintReady=false;
            for(const a of document.getAnimations()) {
              if(!a.effect?.target?.matches?.('.sj-flight,.sj-plate,#list,.bodytext,.sj-title,#blank b,article p,.sj-project-name')) continue;
              a.pause();
              a.currentTime=ms;
            }
            requestAnimationFrame(()=>requestAnimationFrame(()=>{window.paintReady=true;}));
          };
        """
        )
        self.assertFalse(
            self.js("return matchMedia('(prefers-reduced-motion: reduce)').matches"),
            "Reduced motion requested. Do not override the system setting.",
        )
        QTest.qWait(650)

    def read_frame(self, ms=None):
        if ms is not None:
            self.js("prepareShot(" + str(ms) + ")")
            for _ in range(55):
                if self.js("return paintReady"):
                    break
                QTest.qWait(10)
            else:
                self.fail("The compositor did not advance")
            QTest.qWait(26)
        x, y, w, h = self.js("""
          const r=shelf.getBoundingClientRect();
          return [r.x,r.y,r.width,r.height].map(Math.round)
        """)
        top = self.window.view.mapTo(self.window, QPoint(x, y))
        return self.window.grab(QRect(top.x(), top.y(), w, h))

    def play(self, selector, hold=26, steps=23, save=""):
        self.js(
            "click("
            + json.dumps(selector)
            + ");window.paintReady=false;queueMicrotask(()=>prepareShot(0))"
        )
        self.assertTrue(self.js("return !!el('[data-sj-glide]')"), selector)
        self.assertNotIn("undefined", self.js("return shelf.innerText"))
        for frame in range(steps):
            img = self.read_frame(round(frame * 1000 / FPS, 3))
            self.video.frame(img, save=save if frame == 5 else "")
        if hold:
            self.js("sjMotion.cancel()")
            QTest.qWait(150)
            self.video.frame(self.read_frame(), hold - 2)
        print("swap", selector, self.video.count, flush=True)

    def begin(self, index):
        QTest.qWait(570)
        self.video.scene(index)
        self.video.frame(self.read_frame(), 42, "scene-" + str(index))

    def test_compare(self):
        self.setup_cards()
        self.video = Movie(self.output, self.ffmpeg)
        self.addCleanup(self.video.finish)
        self.begin(0)
        self.play('nav [data-tab="1"]', save="floating")
        self.play('nav [data-tab="2"]')
        self.play('nav [data-tab="3"]')
        self.play('nav [data-tab="0"]', hold=0, steps=6)
        self.play('nav [data-tab="2"]', hold=22)
        self.play('nav [data-tab="0"]', hold=32)
        self.js("click('#sjSwitch')")
        self.begin(1)
        self.play('.sj-folder[data-project="1"]', hold=34, save="manager")
        self.play('.sj-folder[data-project="2"]', hold=34)
        self.play('nav [data-tab="1"]', hold=30)
        self.play('.sj-folder[data-project="0"]', hold=30)
        self.play('nav [data-tab="0"]', hold=33)
        self.js("click('#hide')")
        QTest.qWait(410)
        self.js("sjDesktop.importText('电源改为 12V，请按新方案重新报价。')")
        self.begin(2)
        self.play('#drop [data-purpose="1"]', hold=28, save="picker")
        self.play('#drop [data-purpose="2"]', hold=28)
        self.play('#drop [data-purpose="0"]', hold=0, steps=5)
        self.play('#drop [data-purpose="2"]', hold=23)
        self.play('#drop [data-purpose="1"]', hold=58)
        self.js("sjDesktop.dismissPicker()")


if __name__ == "__main__":
    MotionCapture.output = Path(sys.argv[1]).resolve()
    MotionCapture.ffmpeg = Path(sys.argv[2]).resolve(strict=True)
    MotionCapture.output.mkdir(parents=True, exist_ok=False)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
