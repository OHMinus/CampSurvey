import pytest
from services.schoolRoster import SchoolRoster

# Mock data simulating the records from the master Google Sheet
MOCK_ROSTER_DATA = [
    {'Line表示名': 'Taro Line', '名前': 'Taro Yamada', 'email': 's1234567@student.gs.chiba-u.jp'},
    {'Line表示名': 'Jiro Line', '名前': 'Jiro Suzuki', 'email': 's2345678@student.gs.chiba-u.jp'},
    {'Line表示名': 'Saburo Line', '名前': 'Saburo Tanaka', 'email': 's3456789@student.gs.chiba-u.jp'},
]

def test_from_key_with_real_name(mocker):
    """
    Tests that FromKey correctly filters the roster by real name,
    creates a new sheet, and calls the roster maker.
    """
    # Mock the external service calls
    mocker.patch(
        'gcp.schoolRoster.RosterEditor.GetRosterAllRecordAsDict',
        return_value=MOCK_ROSTER_DATA
    )
    mock_make_sheet = mocker.patch(
        'gcp.drive.Drive.MakeSheet',
        return_value='new_sheet_id_123'
    )
    mock_roster_maker = mocker.patch(
        'gcp.schoolRoster.SchoolRoster.RosterMaker'
    )

    names_to_find = ['Taro Yamada', 'Saburo Tanaka']
    key_to_use = '名前'

    result_sheet_id = SchoolRoster.FromKey(names=names_to_find, key=key_to_use)

    # Assertions
    assert result_sheet_id == 'new_sheet_id_123'
    mock_make_sheet.assert_called_once()

    # Check that RosterMaker was called with the correctly filtered list
    expected_roster = [
        {'Line表示名': 'Taro Line', '名前': 'Taro Yamada', 'email': 's1234567@student.gs.chiba-u.jp'},
        {'Line表示名': 'Saburo Line', '名前': 'Saburo Tanaka', 'email': 's3456789@student.gs.chiba-u.jp'},
    ]
    mock_roster_maker.assert_called_once_with(roster=expected_roster, id='new_sheet_id_123')

def test_from_key_with_no_matching_names(mocker):
    """
    Tests that FromKey works correctly when no names match,
    resulting in an empty roster being created.
    """
    mocker.patch(
        'gcp.schoolRoster.RosterEditor.GetRosterAllRecordAsDict',
        return_value=MOCK_ROSTER_DATA
    )
    mock_make_sheet = mocker.patch(
        'gcp.drive.Drive.MakeSheet',
        return_value='new_sheet_id_456'
    )
    mock_roster_maker = mocker.patch(
        'gcp.schoolRoster.SchoolRoster.RosterMaker'
    )

    names_to_find = ['Nonexistent Person']
    key_to_use = '名前'

    result_sheet_id = SchoolRoster.FromKey(names=names_to_find, key=key_to_use)

    # Assertions
    assert result_sheet_id == 'new_sheet_id_456'
    mock_make_sheet.assert_called_once()

    # RosterMaker should be called with an empty list
    mock_roster_maker.assert_called_once_with(roster=[], id='new_sheet_id_456')
