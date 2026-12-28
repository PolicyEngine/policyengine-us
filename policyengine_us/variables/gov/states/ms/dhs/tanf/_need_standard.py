from policyengine_us.model_api import *


def need_standard(size, p):
    """The need standard for a number of people, $0 for nobody."""
    table_size = min_(max_(size, 1), p.max_table_size)
    additional_people = max_(size - p.max_table_size, 0)
    return where(
        size > 0, p.amount[table_size] + additional_people * p.additional_person, 0
    )
