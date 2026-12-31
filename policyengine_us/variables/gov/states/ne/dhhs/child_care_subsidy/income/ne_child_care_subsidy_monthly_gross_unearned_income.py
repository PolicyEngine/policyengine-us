from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def annual_unearned_income(spm_unit, period, parameters):
    year = period.this_year
    if has_input_for_period(
        spm_unit.simulation, "ne_child_care_subsidy_gross_unearned_income", year
    ):
        return np.round(
            spm_unit("ne_child_care_subsidy_gross_unearned_income", year).astype(
                np.float64
            ),
            2,
        )
    p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.income
    person = spm_unit.members
    member = person("ne_child_care_subsidy_family_member", period)
    # Sum annual cents in double precision before taking a twelfth.
    unearned = np.zeros(person.count, dtype=np.float64)
    for source in p.sources.unearned:
        amount = person(source, year).astype(np.float64)
        unearned = np.add(unearned, np.round(amount, 2))
    annual = spm_unit.sum(unearned * member)
    return np.round(annual, 2)


class ne_child_care_subsidy_monthly_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy monthly gross unearned income"
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=3",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=4",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=12",
    )

    def formula(spm_unit, period, parameters):
        return annual_unearned_income(spm_unit, period, parameters) / MONTHS_IN_YEAR
