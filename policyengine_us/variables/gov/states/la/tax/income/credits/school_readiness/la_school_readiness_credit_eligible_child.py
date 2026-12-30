from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class la_school_readiness_credit_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for the Louisiana school readiness tax credit"
    documentation = (
        "Dependents under six qualify unless each has an explicit zero charge "
        "and no separate after-school bill, and either a dependent aged six "
        "or older has a positive charge "
        "or the return has no childcare expenses."
    )
    definition_period = YEAR
    reference = "https://dam.ldr.la.gov/taxforms/IT540WEB(2022)%20F%20D2.pdf#page=15"
    defined_for = StateCode.LA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.tax.income.credits.school_readiness
        dependent = person("is_tax_unit_dependent", period)
        age = person("age", period)
        age_eligible = age < p.age_threshold

        young = dependent & age_eligible
        charge = person("pre_subsidy_childcare_expenses", period)
        reported = reports_childcare_charge(person, period)
        # A separate after-school bill is a care expense beside a charge of 0.
        after_school = person("after_school_expenses", period) > 0
        free = reported & (charge == 0) & ~after_school
        all_free = ~person.tax_unit.any(young & ~free)
        paid_for_older = person.tax_unit.any(
            dependent & ~age_eligible & reported & (charge > 0)
        )
        no_childcare = person.tax_unit("tax_unit_childcare_expenses", period) == 0
        return young & ~(all_free & (paid_for_older | no_childcare))
