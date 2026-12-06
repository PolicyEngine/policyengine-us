from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def eceap_income_and_basis(person, period, parameters, policy):
    year = period.this_year
    spm_unit = person.spm_unit
    income = spm_unit("wa_eceap_family_income", year).astype(np.float64)
    if policy.uses_fpg:
        return income, spm_unit("spm_unit_fpg", year).astype(np.float64)

    # PAO-43 and PAO-44 apply the foster-child exception to the child alone.
    foster_child = policy.income.foster_child_family_of_one & person(
        "is_in_foster_care", period
    )
    income = where(foster_child, 0, income)
    size = where(foster_child, 1, spm_unit("spm_unit_size", year))
    state = person.household("state_code_str", year)
    return income, smi(size, state, period, parameters)


class wa_eceap_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Income-eligible for Washington ECEAP under the standard pathway"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        "https://web.archive.org/web/20250527155545/https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/ECEAP-Federal-Poverty-Level-Chart.pdf",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/State-Median-Income-Chart.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        income, basis = eceap_income_and_basis(person, period, parameters, p)
        if p.uses_fpg:
            # 130% FPL ceiling (not 110%): families below 110% FPL have priority
            # for enrollment under RCW 43.216.505, while families between 110%
            # and 130% FPL are allowed for enrollment if space is available
            # under RCW 43.216.512 (no risk factor required). PolicyEngine does
            # not simulate space allocation, so both pathways are treated as
            # eligible. The 130-200% FPL with-risk-factor band is handled in
            # wa_eceap_risk_factor_eligible.
            threshold = basis * p.income.fpg_rate
        else:
            threshold = basis * p.income.smi_rate
        return np.round(income, 2) <= np.round(threshold, 2)
