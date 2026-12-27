from policyengine_us.model_api import *


class snap_expense_payers_matter(Variable):
    value_type = bool
    entity = SPMUnit
    label = "SNAP counts shelter and dependent care costs by who pays them"
    definition_period = MONTH
    documentation = (
        "Whether SNAP prorates only the costs that an ineligible member pays or "
        "is billed for, as the federal rule says. If not, the model splits all "
        "of the SPM unit's costs evenly among its members. California, Kentucky "
        "and Washington have texts of their own for ineligible noncitizens, and "
        "the model keeps the even split for some of those households."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.income.ineligible_members
        state = spm_unit.household("state_code_str", period)
        person = spm_unit.members
        prorated = person("is_snap_prorated_income_member", period)
        income = add(
            person,
            period,
            [
                "snap_earned_income_person",
                "snap_gross_self_employment_income_person",
                "snap_unearned_income_person",
            ],
        )
        paid = person("rent", period.this_year).astype(float) + person(
            "real_estate_taxes", period.this_year
        ).astype(float)
        payer = person("pays_shelter_and_care_costs", period.this_year)
        contributes = prorated & ((income != 0) | (paid > 0) | payer)
        always_split = np.isin(state, p.even_expense_split_states)
        split_if_contributing = np.isin(
            state, p.even_expense_split_if_contributing_states
        )
        return ~(
            (always_split & spm_unit.any(prorated))
            | (split_if_contributing & spm_unit.any(contributes))
        )
