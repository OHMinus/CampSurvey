import unittest
from unittest.mock import MagicMock, patch
import services.roster_editor as roster_editor
import properties
import copy

class TestTaskGrouping(unittest.TestCase):

    @patch('services.roster_editor.ServiceAuthoricator')
    def test_get_tasks_grouping(self, mock_auth):
        # Mock setup
        mock_sheet = MagicMock()
        mock_auth.ServiceFactory.return_value.open_by_key.return_value = mock_sheet

        # Mock Task Def Sheet
        mock_task_sheet = MagicMock()
        mock_sheet.worksheet.side_effect = lambda name: mock_task_sheet if name == properties.TaskDefSheetName else mock_manager_sheet

        # Task Def Header
        # Match keys in properties.TaskLayout: title, deadline, closedate, html, submittedState, unsubmitState, thumbnail, detail
        task_def_header = ["タイトル", "締め切り日", "遮断日", "ページ", "提出済み文章", "未提出文章", "サムネイル", "詳細"]
        # Task Def Values (Header + 4 Tasks for testing categories)
        mock_task_sheet.get_values.return_value = [
            task_def_header,
            ["Task1", "2023/12/31", "2024/1/1", "page1.html", "Done1", "Do1", "thumb1.jpg", "Detail1"],
            ["Task2", "2023/12/31", "2024/1/1", "page2.html", "Done2", "Do2", "thumb2.jpg", "Detail2"],
            ["Task3", "2023/12/31", "2024/1/1", "page3.html", "Done3", "Do3", "thumb3.jpg", "Detail3"],
            ["Task4", "2023/12/31", "2024/1/1", "page4.html", "Done4", "Do4", "thumb4.jpg", "Detail4"]
        ]

        # Mock Manager Sheet
        mock_manager_sheet = MagicMock()
        # Manager Header
        manager_header = ["Line ID", "本名", "Task1", "Task2", "Task3", "Task4"]
        # Manager Values (Header + 1 User)
        # Task1: FALSE -> Require
        # Task2: TRUE -> Done
        # Task3: OPTIONAL -> Optional
        # Task4: N/A -> NA
        mock_manager_sheet.get_values.return_value = [
            manager_header,
            ["user123", "Test User", "FALSE", "TRUE", "OPTIONAL", "N/A"]
        ]

        # Override properties.TaskLayout for the duration of the test to ensure matching keys
        original_manager_layout = copy.deepcopy(properties.ManagerLayout)
        original_task_layout = copy.deepcopy(properties.TaskLayout)

        # Ensure properties match our mock headers
        # properties.TaskLayout keys: title, deadline, etc. values: "タイトル", etc.
        # properties.ManagerLayout keys: id, name, etc. values: "Line ID", etc.

        # Assuming properties.py has default values matching these strings.
        # But to be safe, we can force them.
        properties.ManagerLayout["id"] = "Line ID"

        try:
            # Execute
            tasks = roster_editor.SubmittionManager.GetTasks("user123")

            # Verify
            self.assertEqual(len(tasks), 4)

            t1 = next(t for t in tasks if t["title"] == "Task1")
            self.assertEqual(t1["category"], "require")
            self.assertEqual(t1["status"], "未完了")

            t2 = next(t for t in tasks if t["title"] == "Task2")
            self.assertEqual(t2["category"], "done")
            self.assertEqual(t2["status"], "完了")

            t3 = next(t for t in tasks if t["title"] == "Task3")
            self.assertEqual(t3["category"], "optional")
            self.assertEqual(t3["status"], "任意")

            t4 = next(t for t in tasks if t["title"] == "Task4")
            self.assertEqual(t4["category"], "na")
            self.assertEqual(t4["status"], "対象外")

        finally:
            properties.ManagerLayout = original_manager_layout
            properties.TaskLayout = original_task_layout

if __name__ == '__main__':
    unittest.main()
