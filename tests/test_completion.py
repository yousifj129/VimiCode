import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from main import TextEditor


class CompletionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.window = TextEditor()
        self.addCleanup(self.window.close)
        self.script = self.enterContext(patch("main.jedi.Script"))
        self.complete = self.script.return_value.complete
        self.complete.return_value = [SimpleNamespace(name="example")]

    def open_tab(self, name):
        path = Path(self.directory.name, name)
        path.write_text("before")
        self.window.open_file(self.window.model.index(str(path)))
        self.script.reset_mock()
        return self.window.tab_widget.currentWidget()

    def wait_for_idle(self):
        loop = QEventLoop()
        QTimer.singleShot(400, loop.quit)
        loop.exec()

    def test_typing_and_line_breaks_analyze_the_latest_buffer_once(self):
        tab = self.open_tab("example.py")
        tab.insertPlainText("one")
        tab.insertPlainText("\n")
        tab.insertPlainText("two")
        self.complete.assert_not_called()
        self.wait_for_idle()
        self.complete.assert_called_once_with(line=2, column=3)
        self.assertEqual(self.script.call_args.kwargs["code"], tab.toPlainText())
        self.assertEqual(self.script.call_args.kwargs["path"], tab.file_path)
        self.assertEqual(self.window.completer.model().stringList(), ["example"])

    def test_switching_to_plain_text_cancels_pending_python_analysis(self):
        tab = self.open_tab("first.py")
        tab.insertPlainText("pending")
        self.open_tab("notes.txt")
        self.wait_for_idle()
        self.complete.assert_not_called()
        self.assertEqual(self.window.completer.model().stringList(), [])

    def test_closing_the_last_tab_cancels_pending_analysis(self):
        self.open_tab("file.py").insertPlainText("\n")
        self.window.close_tab(0)
        self.wait_for_idle()
        self.complete.assert_not_called()
