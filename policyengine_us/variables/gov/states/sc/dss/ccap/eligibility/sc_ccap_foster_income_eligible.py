from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class sc_ccap_foster_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Foster child meets the South Carolina CCAP income limit"
    definition_period = MONTH
    defined_for = "is_in_foster_care"
    reference = (
        "https://scchildcare.org/media/ib0bkc0n/2026manualrevisionfinal.pdf#page=87",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=89",
        "https://scchildcare.org/media/l3mj1s4l/income-guidelines-effective-october12026.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        enrolled = person.spm_unit("sc_ccap_enrolled", period)
        state = person.household("state_code_str", period.this_year)
        rate = where(enrolled, p.exit_rate, p.entrance_rate)
        monthly_limit = np.floor(
            smi(1, state, period, parameters) * rate / MONTHS_IN_YEAR + 0.5
        )
        sources = p.countable_income.sources
        own_income = add(person, period, sources)
        # A one-person unit's monthly income can also be provided directly.
        size = person.spm_unit("spm_unit_size", period.this_year)
        monthly_income = where(
            size == 1,
            person.spm_unit("sc_ccap_countable_income", period),
            own_income,
        )
        return (state == StateCode.SC.name) & (monthly_income <= monthly_limit)
