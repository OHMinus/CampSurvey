
import unittest
from unittest.mock import MagicMock, patch
import services.roster_editor as roster_editor
import properties

class TestPaymentDetails(unittest.TestCase):

    @patch('services.roster_editor.ServiceAuthoricator')
    @patch('services.roster_editor.properties')
    def test_get_payment_details(self, mock_properties, mock_auth):
        # Disable Mock Data to test logic
        mock_properties.USE_MOCK_DATA = False
        mock_properties.MasterListLayout = {"id": "LineID", "name": "Name", "useGoBus": "GoBus", "useReturnBus": "RetBus"}
        mock_properties.AttendanceLayout = {"stay": "Stay"}
        mock_properties.MasterID = "mock_sheet_id"
        mock_properties.MasterListSheetName = "Master"

        # Prices
        mock_properties.basicPrice = 1000
        mock_properties.busPrice = 5000
        mock_properties.hallPrice = 2000
        mock_properties.practicePrice = 500
        mock_properties.CampDuration = 5

        # Mock RosterEditor.GetRosterRecordAsDict
        with patch.object(roster_editor.RosterEditor, 'GetRosterRecordAsDict') as mock_get_record:
            mock_get_record.return_value = {
                "info": {
                    "name": "Test User",
                    "useGoBus": "True",
                    "useReturnBus": "False"
                },
                "attendance": {
                    "Day1": {"stay": "True"},
                    "Day2": {"stay": "False"},
                    "Day3": {"stay": "〇"}
                }
            }

            # Execute
            result = roster_editor.RosterEditor.GetPaymentDetails("user123")

            # Verify
            self.assertIsNotNone(result)
            self.assertEqual(result["user_name"], "Test User")

            # Check Breakdown
            # Basic: 1000
            # Bus: Go(True) -> 5000
            # Stay: 2 days (Day1, Day3) -> 2 * 2000 = 4000
            # Practice: 2 days (stay_count) -> 2 * 500 = 1000 (Corrected logic from prev step: Practice based on stay_count)

            # Total: 1000 + 5000 + 4000 + 1000 = 11000
            self.assertEqual(result["total"], 11000)

            labels = [item["label"] for item in result["breakdown"]]
            self.assertIn("基本参加費", labels)
            self.assertIn("往路バス代", labels)
            self.assertIn("宿泊費 (2泊)", labels)
            self.assertIn("練習費 (2日分)", labels)

if __name__ == '__main__':
    unittest.main()
