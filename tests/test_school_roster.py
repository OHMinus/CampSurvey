import pytest
from services.schoolRoster import SchoolRoster

# Mock data simulating the records from the master Google Sheet
# The keys in 'info' should match properties.MasterListLayout keys (English)
MOCK_ROSTER_DATA = [
    {'info': {'displayName': 'Taro Line', 'name': 'Taro Yamada', 'email': 's1234567@student.gs.chiba-u.jp', 'grade': '0', 'sex': 'm', 'phone': '090-1234-5678'}},
    {'info': {'displayName': 'Jiro Line', 'name': 'Jiro Suzuki', 'email': 's2345678@student.gs.chiba-u.jp', 'grade': '1', 'sex': 'm', 'phone': '080-1234-5678'}},
    {'info': {'displayName': 'Saburo Line', 'name': 'Saburo Tanaka', 'email': 's3456789@student.gs.chiba-u.jp', 'grade': '2', 'sex': 'm', 'phone': '070-1234-5678'}},
]

def test_from_key_with_real_name(mocker):
    """
    Tests that FromKey correctly filters the roster by real name,
    creates a new sheet, and calls the roster maker.
    """
    # Mock the external service calls
    mocker.patch(
        'services.roster_editor.RosterEditor.GetRosterAllRecordAsDict',
        return_value=MOCK_ROSTER_DATA
    )
    mock_make_sheet = mocker.patch(
        'gcp.drive.Drive.MakeSheet',
        return_value='new_sheet_id_123'
    )
    mock_roster_maker = mocker.patch(
        'services.schoolRoster.SchoolRoster.RosterMaker'
    )

    # Mock ServiceAuthoricator.ServiceFactory for FromKey inner logic (add_worksheet etc)
    mock_service = mocker.Mock()
    mock_sheet = mocker.Mock()
    mock_worksheet = mocker.Mock()
    mock_service.open_by_key.return_value = mock_sheet
    mock_sheet.add_worksheet.return_value = mock_worksheet

    mocker.patch('gcp.sheet.ServiceAuthoricator.ServiceFactory', return_value=mock_service)


    names_to_find = ['Taro Yamada', 'Saburo Tanaka']
    # The key used for filtering is passed as is. If FromKey logic uses r["info"].get(key),
    # then key must match the dictionary key (English 'name').
    # But FromForm maps 'real_name' -> 'name'.
    key_to_use = 'name'

    # Pass SchoolRoster class as self because the code expects an object with RosterMaker method
    result_sheet_id = SchoolRoster.FromKey(self=SchoolRoster, names=names_to_find, key=key_to_use)

    # Assertions
    assert result_sheet_id == 'new_sheet_id_123'
    mock_make_sheet.assert_called_once()

    # Check that RosterMaker was called with the correctly filtered list
    expected_roster = [
        {'displayName': 'Taro Line', 'name': 'Taro Yamada', 'email': 's1234567@student.gs.chiba-u.jp', 'grade': '0', 'sex': 'm', 'phone': '090-1234-5678'},
        {'displayName': 'Saburo Line', 'name': 'Saburo Tanaka', 'email': 's3456789@student.gs.chiba-u.jp', 'grade': '2', 'sex': 'm', 'phone': '070-1234-5678'},
    ]
    # RosterMaker expects 'self' as first arg too.
    mock_roster_maker.assert_called_once_with(self=SchoolRoster, roster=expected_roster, id='new_sheet_id_123')

def test_from_key_with_no_matching_names(mocker):
    """
    Tests that FromKey works correctly when no names match,
    resulting in an empty roster being created.
    """
    mocker.patch(
        'services.roster_editor.RosterEditor.GetRosterAllRecordAsDict',
        return_value=MOCK_ROSTER_DATA
    )
    mock_make_sheet = mocker.patch(
        'gcp.drive.Drive.MakeSheet',
        return_value='new_sheet_id_456'
    )
    mock_roster_maker = mocker.patch(
        'services.schoolRoster.SchoolRoster.RosterMaker'
    )

    # Mock ServiceAuthoricator
    mock_service = mocker.Mock()
    mock_sheet = mocker.Mock()
    mock_worksheet = mocker.Mock()
    mock_service.open_by_key.return_value = mock_sheet
    mock_sheet.add_worksheet.return_value = mock_worksheet
    mocker.patch('gcp.sheet.ServiceAuthoricator.ServiceFactory', return_value=mock_service)

    names_to_find = ['Nonexistent Person']
    key_to_use = 'name'

    result_sheet_id = SchoolRoster.FromKey(self=SchoolRoster, names=names_to_find, key=key_to_use)

    # Assertions
    assert result_sheet_id == 'new_sheet_id_456'
    mock_make_sheet.assert_called_once()

    # RosterMaker should be called with an empty list
    mock_roster_maker.assert_called_once_with(self=SchoolRoster, roster=[], id='new_sheet_id_456')
