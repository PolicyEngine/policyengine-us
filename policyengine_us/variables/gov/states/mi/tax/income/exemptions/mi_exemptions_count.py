from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)


def left_out_of_heating_credit(person, period, parameters):
    """An unrelated resident whom the filer can't claim."""
    # The federal tests for a dependent can't be worked out before this year.
    if period.start.year < FIRST_MODELED_YEAR:
        return np.zeros(person.count, dtype=bool)
    return unclaimable_unrelated_person(person, period, parameters)


class mi_exemptions_count(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan exemptions count"
    defined_for = StateCode.MI
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",
        "https://www.legislature.mi.gov/Publications/TaxpayerGuide.pdf",
        "https://www.michigan.gov/treasury/-/media/Project/Websites/treasury/Uncategorized/2023/Economic-Reports-and-Notices-2023/Home-Heating-Expenses-Reported-by-Home-Heating-Credit-Filers/rpt-text_2021data.pdf#page=2",
        "https://web.archive.org/web/20220523104347/https://www.michigan.gov/-/media/Project/Websites/taxes/2022RM/IIT/BOOK_MI-1040CR-7.pdf?rev=d7990c15e0034d768a43c47b6d3ba0ac#page=7",
    )

    def formula(tax_unit, period, parameters):
        # MCL 206.527a(1)(c): "the number of exemptions claimed in the return".
        person = tax_unit.members
        excluded = left_out_of_heating_credit(person, period, parameters)
        special = person("mi_disabled_exemption_eligible_person", period) + person(
            "mi_qualified_disabled_veteran", period
        )
        size = tax_unit("tax_unit_size", period)
        return max_(size - tax_unit.sum(excluded), 0) + tax_unit.sum(
            special * ~excluded
        )
