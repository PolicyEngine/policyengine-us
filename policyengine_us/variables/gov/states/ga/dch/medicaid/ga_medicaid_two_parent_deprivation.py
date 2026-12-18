from policyengine_us.model_api import *


class ga_medicaid_two_parent_deprivation(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Georgia Medicaid deprivation through a parent's unemployment or incapacity"
    documentation = (
        "Whether a child living with both parents counts as deprived of "
        "parental support for Georgia's parent and caretaker relative group. "
        "The tax filers stand for the child's parents, even when one is a "
        "stepparent or both are other relatives, such as grandparents. The "
        "filer with the higher earnings this year stands for the principal "
        "earner, whom the rule identifies from the 24 months before the "
        "application. A filer with no hours reported counts as working none."
    )
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/GA/GA-13-0020-MM1.pdf#page=17",
        # Applies the July 1996 text of sections 606 and 607(a).
        "https://www.law.cornell.edu/uscode/text/42/1396u-1#b_1_A",
        # Section 607(a) tests "the parent who is the principal earner".
        "https://www.govinfo.gov/content/pkg/USCODE-1994-title42/pdf/USCODE-1994-title42-chap6-subchapIV_2-partA-sec607.pdf#page=1",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/cfr/text/45/233.90#c_1_iv",
        # Defines the principal earner. The section left the CFR on
        # September 29, 2026, so this links the version before that.
        "https://www.ecfr.gov/on/2026-07-30/title-45/section-233.100#p-233.100(a)(3)(vi)(A)",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        is_parent = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        # 45 CFR 233.90(c)(1)(iv) accepts a Social Security or SSI disability
        # or blindness finding as proof of incapacity.
        is_incapacitated = any_(
            person, period, ["is_disabled", "is_blind", "is_ssi_disabled"]
        ) | (person("social_security_disability", period) > 0)

        # Candidate: us-ga:medicaid-parent-principal-earner-hours
        # Parents with equal earnings both count, since the agency picks one.
        earnings = where(is_parent, person("earned_income", period), -np.inf)
        highest_earnings = tax_unit.project(tax_unit.max(earnings))
        is_principal_earner = is_parent & (earnings == highest_earnings)
        monthly_hours = (
            person("weekly_hours_worked", period) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )
        p = parameters(period).gov.states.ga.dch.medicaid.parent
        is_unemployed = monthly_hours <= p.principal_earner_max_hours

        return tax_unit.any(
            (is_parent & is_incapacitated) | (is_principal_earner & is_unemployed)
        )
