import pytest
from services.budget_manager import BudgetManager

# The new BudgetManager will have a method called 'calculate_minimum_cost'
# def calculate_minimum_cost(num_nights, num_dinners, num_lunches, num_breakfasts=0):

def test_1_night_3_meals():
    # 1泊3食: 1 night, 1d, 1l, 1b -> 7,700
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=1, num_lunches=1) == 7700

def test_1_night_dinner_breakfast():
    # 1泊夕朝食: 1 night, 1d, 1b, 0l -> 7,150
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=1, num_lunches=0) == 7150

def test_1_night_dinner_lunch():
    # 1泊夕昼食: 1 night, 1d, 1l, 0b -> 7,700
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=1, num_lunches=1) == 7700

def test_1_night_breakfast_lunch():
    # 1泊朝昼食: 1 night, 0d, 1l, 1b -> 6,710
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=0, num_lunches=1) == 6710

def test_1_night_breakfast():
    # 1泊朝食: 1 night, 0d, 0l, 1b -> 5,830
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=0, num_lunches=0) == 5830

def test_1_night_lunch():
    # 1泊昼食: 1 night, 0d, 1l, 0b -> 6,710
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=0, num_lunches=1) == 6710

def test_1_night_dinner():
    # 1泊夕食: 1 night, 1d, 0l, 0b -> 7,150
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=1, num_lunches=0) == 7150

def test_lodging_only():
    # 素泊り: 1 night, 0d, 0l, 0b -> 5,830
    assert BudgetManager.calculate_minimum_cost(num_nights=1, num_dinners=0, num_lunches=0) == 5830

def test_no_stay_but_meals():
    # 宿泊なし、食事のみ
    # dinner + lunch -> should not get pair discount
    assert BudgetManager.calculate_minimum_cost(num_nights=0, num_dinners=1, num_lunches=1) == 1320 + 880

def test_multiple_nights_full_meals():
    # 2 nights, 2d, 2l -> should get 2 pairs
    # (2 * 5830) + (2 * 1870) = 11660 + 3740 = 15400
    assert BudgetManager.calculate_minimum_cost(num_nights=2, num_dinners=2, num_lunches=2) == 15400

def test_multiple_nights_unbalanced_meals():
    # 3 nights, 2d, 3l -> should get 2 pairs, 1 leftover lunch
    # (3 * 5830) + (2 * 1870) + (1 * 880) = 17490 + 3740 + 880 = 22110
    assert BudgetManager.calculate_minimum_cost(num_nights=3, num_dinners=2, num_lunches=3) == 22110

def test_more_meals_than_nights():
    # 2 nights, 3d, 3l -> should get 2 pairs, 1 leftover dinner, 1 leftover lunch
    # (2 * 5830) + (2 * 1870) + (1 * 1320) + (1 * 880) = 11660 + 3740 + 1320 + 880 = 17600
    assert BudgetManager.calculate_minimum_cost(num_nights=2, num_dinners=3, num_lunches=3) == 17600

def test_zero_case():
    assert BudgetManager.calculate_minimum_cost(num_nights=0, num_dinners=0, num_lunches=0) == 0
