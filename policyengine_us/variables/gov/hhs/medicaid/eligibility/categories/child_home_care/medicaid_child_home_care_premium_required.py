from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class medicaid_child_home_care_premium_required(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    label = "Child home care Medicaid cost sharing applies before individual waivers"
    documentation = (
        "Use the selected home care category. Arkansas billing begins the month "
        "after initial approval. In Idaho the obligation can be identified "
        "even when the dollar assessment is unavailable. Neither this screen "
        "nor the amount paid determines the child's underlying medical need."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ark-tefra-ext-appvl-07232025.pdf#page=17",
        "https://humanservices.arkansas.gov/divisions-shared-services/medical-services/healthcare-programs/tefra/tefra-premiums-how-much-will-i-pay/",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=59",
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        state = person.household("state_code_str", year)
        supported = np.isin(state, ["AR", "ID"])
        if not supported.any():
            return False
        category = person("medicaid_category_monthly", period)
        selected = supported & (category == category.possible_values.CHILD_HOME_CARE)
        if not selected.any():
            return False
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_home_care
        income = person("medicaid_child_home_care_premium_income", year)
        size = where(
            state == "AR", person.household.nb_persons(), person.family.nb_persons()
        )
        line = fpg(size, "CONTIGUOUS_US", period, parameters)
        ar = (
            (state == "AR")
            & (period.start.month > person("ar_tefra_approval_month", year))
            & (income > p.AR.premium_income_fpl * line)
            & (income > p.AR.premium_thresholds[0])
        )
        idaho = (state == "ID") & (income > p.ID.premium_income_fpl * line)
        return selected & (ar | idaho)
