from datetime import date

from policyengine_us.model_api import *


class il_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.143",
        "https://www.dhs.state.il.us/page.aspx?item=15234",  # PM 08-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=15235",  # WAG 08-01-02-d
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.income.child_care_deduction
        person = spm_unit.members
        dependent = person("is_tax_unit_dependent", period)
        # Per 89 Ill. Adm. Code 112.143(b)(1)(C), care of an incapacitated
        # adult is an exception to direct payment and flows through the
        # care deduction at the age-two-or-older tier.
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("age_in_month", period)
        childcare_expenses = spm_unit("childcare_expenses", period)
        limit = p.calc(age)

        # PM 08-01-02-d. At intake and on the regular roll, the state
        # usually pays providers directly for children under 13.
        older_dependent = dependent & (age >= 13)
        own_care = max_(person("care_expenses", period, options=[DIVIDE]), 0) * (
            incapacitated_adult | older_dependent
        )
        qualifying = max_(person("il_tanf_qualifying_childcare_expenses", period), 0)
        person_deduction = min_(own_care + qualifying, limit)
        # A zero entry leaves family costs available to older dependents.
        room = spm_unit.sum(older_dependent * (limit - person_deduction))
        no_entry = spm_unit.sum(qualifying) == 0
        family_care = no_entry * min_(max_(childcare_expenses, 0), room)
        deduction = spm_unit.sum(person_deduction) + family_care

        # Preserve the earlier applicant budget before the three-quarter rate.
        if period.start.date < date(2010, 7, 1):
            enrolled = spm_unit("is_tanf_enrolled", period)
            adult_care_expenses = add(spm_unit, period, ["care_expenses"])
            total_limit = spm_unit.sum(limit * (dependent | incapacitated_adult))
            applicant_deduction = min_(
                childcare_expenses + adult_care_expenses, total_limit
            )
            return where(enrolled, deduction, applicant_deduction)
        return deduction
