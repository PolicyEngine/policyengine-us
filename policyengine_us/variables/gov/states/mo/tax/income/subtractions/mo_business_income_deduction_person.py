from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def business_deduction(person, period, parameters, include_farms):
    p = parameters(period).gov.states.mo.tax.income.deductions.business_income
    # Form MO-A, Part 1, line 17 has a separate worksheet column per filer.
    ordinary = person("self_employment_income", period)
    service = person("sstb_self_employment_income", period)
    # A combined amount on another return can mask this filer's Schedule E.
    partnership = person("partnership_income", period)
    corporation = person("s_corp_income", period)
    combined = "partnership_s_corp_income"
    entered = reported(person, combined, period)
    pass_through = where(entered, person(combined, period), partnership + corporation)
    farm = person("farm_operations_income", period)
    farm_rent = person("farm_rent_income", period)
    # Only Schedule E Part II carries a loss to the worksheet total.
    profit = max_(0, ordinary + service) + pass_through
    if include_farms:
        profit = profit + max_(0, farm) + max_(0, farm_rent)

    # Excluded and offsetting entries still identify a reported schedule.
    has_schedule = np.logical_or.reduce(
        [
            ordinary != 0,
            service != 0,
            entered,
            partnership != 0,
            corporation != 0,
            farm != 0,
            farm_rent != 0,
            person("rental_income", period) != 0,
            person("estate_income", period) != 0,
        ]
    )
    fallback = add(
        person,
        period,
        [
            "qualified_business_income",
            "sstb_qualified_business_income",
            "qbi_tip_income_exclusion",
        ],
    )
    filer = ~person("is_tax_unit_dependent", period)
    return filer * p.rate * max_(0, where(has_schedule, profit, fallback))


class mo_business_income_deduction_person(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Missouri business income subtraction for each filer"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.022",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2018.pdf#page=42",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2019.pdf#page=16",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2022.pdf#page=16",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2023.pdf#page=16",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2025.pdf#page=16",
    )
    defined_for = StateCode.MO

    def formula_2018(person, period, parameters):
        return business_deduction(person, period, parameters, include_farms=False)

    def formula_2023(person, period, parameters):
        return business_deduction(person, period, parameters, include_farms=True)
